"""A Plivo phone agent: your speech, language and voice models, wired into one working call."""

import asyncio
import base64
import json
import os
import sys
import urllib.request
from collections.abc import Callable, Sequence
from functools import partial
from pathlib import Path
from typing import Literal
from urllib.parse import parse_qsl
from xml.sax.saxutils import escape

import uvicorn
from fastapi import FastAPI, HTTPException, Request, Response, WebSocket
from loguru import logger
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.frames.frames import EndWorkerFrame, FunctionCallResultProperties, LLMMessagesAppendFrame, TTSSpeakFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair, LLMUserAggregatorParams
from pipecat.runner.utils import parse_telephony_websocket
from pipecat.serializers.plivo import PlivoFrameSerializer
from pipecat.services.llm_service import FunctionCallParams, LLMService
from pipecat.services.plivo.tts import PlivoTTSService
from pipecat.services.stt_service import STTService
from pipecat.services.tts_service import TTSService
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport
from pipecat.turns.user_mute import MuteUntilFirstBotCompleteUserMuteStrategy
from pipecat.turns.user_turn_strategies import UserTurnStrategies
from pipecat.workers.runner import WorkerRunner

from plivo_agent.signature import is_from_plivo

# What every phone agent is told before its own prompt. Pass Agent(voice_rules=...) to replace it.
VOICE_RULES = (Path(__file__).parent / "voice_rules.md").read_text(encoding="utf-8").strip()
# The only two things that differ between an inbound and an outbound call.
OPENING_LINE = {"inbound": "Hello, thanks for calling.", "outbound": "Hello!"}
WHO_CALLED = {"inbound": "This person has just called you.", "outbound": "You have just called this person."}
# Told to the model while the opening line plays, so it does not greet twice.
CALL_CONNECTED = '{who_called} You have already said "{opening}". Now carry on as your instructions say.'
PLIVO_CALLS = "https://api.plivo.com/v1/Account/{auth_id}/Call/"
ANSWER_PATH = "/answer"
TRANSFER_PATH = "/transfer"
HEALTH_PATH = "/health"
STREAM_PATH = "/ws"
LARGEST_REQUEST = 64_000  # bytes, many times what Plivo sends about a call
# Plivo's reply to "what do I do with this call": stream both directions of its audio to us.
ANSWER_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Stream bidirectional="true" keepCallAlive="true" contentType="audio/x-mulaw;rate=8000">{stream_url}</Stream>
</Response>"""
# Plivo's reply when it asks the same about a caller the agent has put through: ring this person.
TRANSFER_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Dial callerId="{business}"><Number>{person}</Number></Dial>
</Response>"""


async def end_call(params: FunctionCallParams, goodbye: str) -> None:
    """Say goodbye and hang up.

    Args:
        goodbye: The last thing you say to the caller before the line closes, with anything you still have to tell them.
    """
    await _leave_the_call(params, goodbye)


async def transfer_call(params: FunctionCallParams, to: str, last_words: str) -> None:
    """Say the last words, then put the caller through to another phone number. Call it from a tool of your own.

    Calling it again changes nothing, even with another number, unless the first transfer failed.
    """

    async def ask_plivo_and_leave() -> None:
        # Plivo holds the transfer until the agent leaves. Asked any later, the call would be over.
        await asyncio.to_thread(params.app_resources["transfer"], to)
        await _leave_the_call(params, last_words)

    # Pipecat cancels a tool when the caller speaks, and the model may ask again. Only a failed transfer is repeated.
    leaving = params.app_resources.get("leaving")
    if not leaving or (leaving.done() and leaving.exception()):
        leaving = params.app_resources["leaving"] = asyncio.create_task(ask_plivo_and_leave())
    # Plivo may have the transfer when the tool is cancelled, so the agent still has to leave.
    await asyncio.shield(leaving)


async def _leave_the_call(params: FunctionCallParams, last_words: str) -> None:
    await params.result_callback(None, properties=FunctionCallResultProperties(run_llm=False))
    await params.llm.push_frame(TTSSpeakFrame(last_words))
    # Follows the words down the pipeline, so the agent leaves once they are played, or cut off by the caller.
    await params.llm.push_frame(EndWorkerFrame())


class Agent:
    """One phone agent that either answers calls or places them. Each call gets its own models, so pass functions that build them.

    public_url is the https address Plivo reaches this server at. PLIVO_AUTH_TOKEN must be set: it proves a request is Plivo's.
    Without tts the agent speaks with Koyal, Plivo's own voice model, which also needs PLIVO_AUTH_ID.
    """

    def __init__(
        self,
        *,
        prompt: str,
        direction: Literal["inbound", "outbound"],
        public_url: str,
        stt: Callable[[], STTService],
        llm: Callable[[], LLMService],
        tts: Callable[[], TTSService] | None = None,
        tools: Sequence[Callable] = (),
        turn_strategies: Callable[[], UserTurnStrategies] | UserTurnStrategies | None = None,
        voice_rules: str = VOICE_RULES,
    ) -> None:
        self._instructions = f"{voice_rules}\n\n{prompt}"
        self._direction = direction
        self._public_url = public_url.rstrip("/")
        self._auth_token = os.environ["PLIVO_AUTH_TOKEN"]
        self._opening_line = OPENING_LINE[direction]
        told = CALL_CONNECTED.format(who_called=WHO_CALLED[direction], opening=self._opening_line)
        self._call_connected = {"role": "developer", "content": told}
        speaks = tts or partial(PlivoTTSService, auth_id=os.environ["PLIVO_AUTH_ID"], auth_token=self._auth_token)
        self._build_stt, self._build_llm, self._build_tts = stt, llm, speaks
        self._tools = [end_call, *tools]
        self._turn_strategies = turn_strategies
        self.app = self._build_app()

    def run(
        self, host: str = "0.0.0.0", port: int | None = None, *, stream_url: Callable[[], str] | None = None
    ) -> None:
        """Serve calls until the process is stopped, on the port the host platform names in PORT, or 8000.

        If the agent itself runs elsewhere, such as on Pipecat Cloud, stream_url returns the address for each call's audio.
        """
        self._stream_url = stream_url or self._stream_url
        logger.remove()
        # Pipecat's DEBUG lines carry the prompt and everything the caller says, so they are off unless asked for.
        logger.add(sys.stderr, level=os.environ.get("LOGURU_LEVEL", "INFO"))
        uvicorn.run(self.app, host=host, port=port or int(os.environ.get("PORT", "8000")))

    def call(self, to: str, *, from_number: str) -> str:
        """Dial a number and return Plivo's id for the request. The agent must be running at its public_url."""
        if self._direction != "outbound":
            raise ValueError('only an agent made with direction="outbound" can place a call')
        call = {"to": to, "from": from_number, "answer_url": self._public_url + ANSWER_PATH}
        return self._ask_plivo("", call)["request_uuid"]

    def _transfer(self, call_id: str, to: str) -> None:
        self._ask_plivo(f"{call_id}/", {"legs": "aleg", "aleg_url": f"{self._public_url}{TRANSFER_PATH}/{to}"})

    def _ask_plivo(self, path: str, body: dict[str, str]) -> dict[str, str]:
        auth_id = os.environ["PLIVO_AUTH_ID"]
        credentials = base64.b64encode(f"{auth_id}:{self._auth_token}".encode()).decode()
        request = urllib.request.Request(
            PLIVO_CALLS.format(auth_id=auth_id) + path,
            data=json.dumps(body).encode(),
            headers={"Authorization": f"Basic {credentials}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.load(response)

    def _build_app(self) -> FastAPI:
        app = FastAPI()

        scheme, address = self._public_url.split("://", 1)
        stream_scheme = "ws" if scheme == "http" else "wss"
        self._stream_url = lambda: f"{stream_scheme}://{address}{STREAM_PATH}"
        # Plivo signs the stream's own address, and signed its http form until 23 November 2026.
        stream_urls = [f"{signed}://{address}{STREAM_PATH}" for signed in (stream_scheme, "http", "https")]

        @app.get(HEALTH_PATH)
        async def health() -> Response:
            return Response("ok")

        async def call_from_plivo(request: Request, path: str) -> dict[str, str]:
            """What Plivo says about the call. Anyone else gets an error."""
            body = b""
            async for chunk in request.stream():
                body += chunk
                # Parsing a stranger's huge request would hold up the audio of every live call.
                if len(body) > LARGEST_REQUEST:
                    raise HTTPException(413, "larger than any request of Plivo's")
            query = parse_qsl(request.scope["query_string"].decode(), keep_blank_values=True)
            form = parse_qsl(body.decode(), keep_blank_values=True)
            if not is_from_plivo(self._auth_token, [self._public_url + path], request.headers, query, form):
                raise HTTPException(403, "not signed by Plivo")
            return dict(form)

        @app.api_route(ANSWER_PATH, methods=["GET", "POST"])
        async def answer(request: Request) -> Response:
            await call_from_plivo(request, ANSWER_PATH)
            stream_url = await asyncio.to_thread(self._stream_url)
            return Response(ANSWER_XML.format(stream_url=escape(stream_url)), media_type="application/xml")

        @app.post(TRANSFER_PATH + "/{person}")
        async def transfer(request: Request, person: str) -> Response:
            call = await call_from_plivo(request, f"{TRANSFER_PATH}/{person}")
            # The person's phone shows the business's number, because Plivo vouches only for numbers on the account.
            business = call["To" if self._direction == "inbound" else "From"]
            return Response(TRANSFER_XML.format(business=business, person=escape(person)), media_type="application/xml")

        @app.websocket(STREAM_PATH)
        async def stream(websocket: WebSocket) -> None:
            if not is_from_plivo(self._auth_token, stream_urls, websocket.headers):
                return await websocket.close(code=1008)
            await websocket.accept()
            await self.talk(websocket)

        return app

    async def talk(self, websocket: WebSocket) -> None:
        """Hold one call, from Plivo's first message to the hang-up. A host that accepts the stream itself calls this."""
        transport, call_id = await self._plivo_transport(websocket)
        for_the_tools = {"transfer": partial(self._transfer, call_id)}
        worker = PipelineWorker(self._pipeline(transport), app_resources=for_the_tools)
        runner = WorkerRunner(handle_sigint=False)
        await runner.add_workers(worker)

        @transport.event_handler("on_client_connected")
        async def open_the_call(_transport, _client) -> None:
            thinks_meanwhile = LLMMessagesAppendFrame([self._call_connected], run_llm=True)
            await worker.queue_frames([TTSSpeakFrame(self._opening_line), thinks_meanwhile])

        @transport.event_handler("on_client_disconnected")
        async def stop(_transport, _client) -> None:
            await runner.cancel()

        await runner.run()
        logger.info("Call ended")

    async def _plivo_transport(self, websocket: WebSocket) -> tuple[FastAPIWebsocketTransport, str]:
        provider, call = await parse_telephony_websocket(websocket)
        if provider != "plivo":
            raise ValueError(f"expected a Plivo audio stream, got {provider!r}")
        logger.info(f"Call {call['call_id']} connected")
        # Plivo ends the call itself once this stream closes, so no hang-up request is needed.
        hands_off = PlivoFrameSerializer.InputParams(auto_hang_up=False)
        serializer = PlivoFrameSerializer(stream_id=call["stream_id"], params=hands_off)
        params = FastAPIWebsocketParams(audio_in_enabled=True, audio_out_enabled=True, serializer=serializer)
        return FastAPIWebsocketTransport(websocket, params), call["call_id"]

    def _pipeline(self, transport: FastAPIWebsocketTransport) -> Pipeline:
        llm = self._build_llm()
        llm.append_system_instruction(self._instructions)
        listening = LLMUserAggregatorParams(
            vad_analyzer=SileroVADAnalyzer(),
            user_turn_strategies=self._turn_strategies() if callable(self._turn_strategies) else self._turn_strategies,
            # A caller who says "hello?" into the opening silence would cancel the agent's first line.
            user_mute_strategies=[MuteUntilFirstBotCompleteUserMuteStrategy()],
        )
        caller, agent = LLMContextAggregatorPair(LLMContext(tools=self._tools), user_params=listening)
        return Pipeline(
            [transport.input(), self._build_stt(), caller, llm, self._build_tts(), transport.output(), agent]
        )

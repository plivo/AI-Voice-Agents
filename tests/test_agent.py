"""A call from Plivo's side: the answer XML, then the agent's first words coming back as Plivo audio."""

import asyncio
import io
import json
import sys
import threading
import time
from functools import partial
from typing import ClassVar

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from fastapi.websockets import WebSocketDisconnect
from httpx import ASGITransport, AsyncClient
from loguru import logger
from pipecat.frames.frames import (
    InterruptionFrame,
    LLMContextFrame,
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMTextFrame,
    TTSAudioRawFrame,
)
from pipecat.services.llm_service import FunctionCallFromLLM, LLMService
from pipecat.services.plivo.tts import PlivoTTSService
from pipecat.services.stt_service import STTService
from pipecat.services.tts_service import TTSService
from pipecat.turns.user_turn_strategies import UserTurnStrategies

from plivo_agent import VOICE_RULES, Agent, transfer_call
from plivo_agent.signature import sign

PLIVO_START = {"event": "start", "start": {"streamId": "stream-1", "callId": "call-1"}}


class SilentSTT(STTService):
    async def run_stt(self, audio):
        return
        yield


class ScriptedLLM(LLMService):
    """Says one line whenever it is asked for a reply, and records what it was asked."""

    asked: ClassVar[list] = []

    async def process_frame(self, frame, direction):
        await super().process_frame(frame, direction)
        if not isinstance(frame, LLMContextFrame):
            return await self.push_frame(frame, direction)
        self.asked.append(frame.context.get_messages())
        for reply in (
            LLMFullResponseStartFrame(),
            LLMTextFrame("Hello, this is the clinic."),
            LLMFullResponseEndFrame(),
        ):
            await self.push_frame(reply)


class ToolCallingLLM(ScriptedLLM):
    """Starts by calling one tool, then talks like ScriptedLLM."""

    def __init__(self, tool, **arguments):
        super().__init__()
        self._first_call = (tool, "tool-call-1", arguments)

    async def process_frame(self, frame, direction):
        if not (isinstance(frame, LLMContextFrame) and self._first_call):
            return await super().process_frame(frame, direction)
        await LLMService.process_frame(self, frame, direction)
        call, self._first_call = FunctionCallFromLLM(*self._first_call, frame.context), None
        await self.run_function_calls([call])


class ToneTTS(TTSService):
    said: ClassVar[list] = []

    async def run_tts(self, text, context_id):
        self.said.append(text)
        yield TTSAudioRawFrame(audio=b"\x00\x01" * 800, sample_rate=8000, num_channels=1, context_id=context_id)


async def get_a_person(params):
    """Put the caller through to a person."""
    await transfer_call(params, "+14155550100", last_words="Putting you through now.")


async def get_a_person_for_a_caller_who_talks_on(params):
    """Put the caller through to a person. The caller says something more, so Pipecat cancels this tool."""
    await params.llm.queue_frame(InterruptionFrame())
    await get_a_person(params)


async def get_a_person_again_and_again(params):
    """The model asks a second time while Plivo is still answering, and a third time while the last words play."""
    await asyncio.gather(get_a_person(params), get_a_person(params))
    await get_a_person(params)


async def get_a_person_after_a_wrong_number(params):
    """Plivo refuses the first number, so the agent is still there to try another."""
    with pytest.raises(OSError, match="400"):
        await transfer_call(params, "+1", last_words="Putting you through now.")
    await get_a_person(params)


TRANSFER_TOOLS = [
    get_a_person,
    get_a_person_for_a_caller_who_talks_on,
    get_a_person_again_and_again,
    get_a_person_after_a_wrong_number,
]


def make_agent(direction, tts=ToneTTS, public_url="https://bot.test", llm=ScriptedLLM, strategies=UserTurnStrategies):
    return Agent(
        prompt="Confirm the appointment.",
        direction=direction,
        public_url=public_url,
        stt=SilentSTT,
        llm=llm,
        tts=tts,
        tools=TRANSFER_TOOLS,
        turn_strategies=strategies,
    )


def signed(url, form=()):
    """The headers Plivo would put on a request to this address."""
    return {
        "x-plivo-signature-v3": sign("auth-token", url, "nonce-1", form=form),
        "x-plivo-signature-v3-nonce": "nonce-1",
    }


@pytest.fixture(autouse=True)
def plivo_credentials(monkeypatch):
    monkeypatch.setenv("PLIVO_AUTH_ID", "auth-id")
    monkeypatch.setenv("PLIVO_AUTH_TOKEN", "auth-token")


@pytest.fixture
def agent():
    return make_agent("inbound")


@pytest.fixture
def call_ended():
    ended = threading.Event()
    sink = logger.add(lambda line: "Call ended" in line and ended.set())
    yield ended
    logger.remove(sink)


@pytest.fixture
def sent_to_plivo(monkeypatch):
    """The last request that Plivo's API accepted."""
    sent = {}

    def api(request, timeout):
        time.sleep(0.1)  # as over a network, so that a call can go on meanwhile
        if b'/transfer/+1"' in request.data:
            raise OSError("HTTP Error 400: Bad Request")
        sent.update(url=request.full_url, body=json.loads(request.data), authorization=request.headers["Authorization"])
        return io.BytesIO(b'{"request_uuid": "req-1"}')

    monkeypatch.setattr("urllib.request.urlopen", api)
    return sent


def test_the_answer_tells_plivo_to_stream_the_call_to_the_public_address(agent, monkeypatch):
    monkeypatch.setattr("uvicorn.run", lambda *_, **__: None)
    call = {"To": "+14155550100", "CallUUID": "call-1"}
    headers = signed("https://bot.test/answer", form=call.items())

    agent.run()
    answer = TestClient(agent.app).post("/answer", data=call, headers=headers)

    assert 'contentType="audio/x-mulaw;rate=8000"' in answer.text
    assert ">wss://bot.test/ws</Stream>" in answer.text


def test_an_agent_on_plain_http_streams_the_call_over_plain_ws():
    agent = make_agent("inbound", public_url="http://localhost:8000")

    answer = TestClient(agent.app).post("/answer", headers=signed("http://localhost:8000/answer"))

    assert ">ws://localhost:8000/ws</Stream>" in answer.text


def test_an_agent_included_in_another_app_answers_at_its_public_address():
    app = FastAPI()
    app.include_router(make_agent("inbound", public_url="https://bot.test/voice").app.router, prefix="/voice")

    answer = TestClient(app).post("/voice/answer", headers=signed("https://bot.test/voice/answer"))

    assert ">wss://bot.test/voice/ws</Stream>" in answer.text


def test_the_answer_sends_each_call_to_the_host_the_agent_runs_on(agent, monkeypatch):
    keys = iter(["key-1", "key-2"])
    monkeypatch.setattr("uvicorn.run", lambda *_args, **_kwargs: None)

    agent.run(stream_url=lambda: f"wss://cloud.test/my-agent?a=1&token={next(keys)}")
    server, headers = TestClient(agent.app), signed("https://bot.test/answer")
    first, second = (server.post("/answer", headers=headers).text for _ in range(2))

    assert ">wss://cloud.test/my-agent?a=1&amp;token=key-1</Stream>" in first
    assert ">wss://cloud.test/my-agent?a=1&amp;token=key-2</Stream>" in second


def test_a_served_agent_does_not_log_what_is_said_on_calls(agent, monkeypatch, capsys):
    monkeypatch.setattr("uvicorn.run", lambda *_, **__: None)
    monkeypatch.delenv("LOGURU_LEVEL", raising=False)
    logger.add(sys.stderr, level="DEBUG")  # what loguru does by default

    agent.run()
    logger.debug("Transcription: my card number is 4111")
    logger.info("Call call-1 connected")

    logged = capsys.readouterr().err
    logger.remove()
    assert "4111" not in logged
    assert "Call call-1 connected" in logged


def test_a_host_platform_can_check_the_agent_is_up_without_a_signature(agent):
    assert TestClient(agent.app).get("/health").status_code == 200


@pytest.mark.parametrize("headers", [{}, signed("https://someone-else.test/answer")])
def test_a_request_plivo_did_not_sign_gets_no_answer_and_no_call(agent, headers):
    plivo = TestClient(agent.app)

    assert plivo.post("/answer", headers=headers).status_code == 403
    assert plivo.post("/transfer/+14155550100", headers=headers).status_code == 403
    with pytest.raises(WebSocketDisconnect), plivo.websocket_connect("/ws", headers=headers):
        pass


def test_a_request_larger_than_any_of_plivos_is_refused_before_it_is_read_in_full(agent):
    read = []

    async def pieces():
        for _ in range(100):
            read.append(b"a&" * 5_000)
            yield read[-1]

    # TestClient would join the pieces into one.
    stranger = AsyncClient(transport=ASGITransport(agent.app), base_url="https://bot.test")
    answer = asyncio.run(stranger.post("/answer", content=pieces()))

    assert answer.status_code == 413
    assert len(read) < 10


# Expected values were accepted by validate_v3_signature in Plivo's own Python SDK.
@pytest.mark.parametrize(
    ("query", "form", "expected"),
    [
        ([("b", "2"), ("a", "1")], [], "iWbVOK9DexoMo72dZBtAzApvPjDHrXVUc9eej/YDPZU="),
        ([], [("To", "+14155550100"), ("CallUUID", "c-1")], "JvCVe7opRuZ0lYXcNLpcvC3AX5HiEfQW/NZ8DclPnWk="),
        (
            [("leg", "in")],
            [("To", "+14155550100"), ("From", "+14065550199"), ("CallUUID", "c-1")],
            "5rUx1gaTsrDtTieC8ueG9iSMudaahnNZfQKW8Axqk6E=",
        ),
    ],
)
def test_the_signature_matches_plivos_own(query, form, expected):
    assert sign("test-token", "https://bot.test/answer", "12345", query, form) == expected


def test_the_prompt_follows_the_voice_rules(agent):
    assert agent._instructions == f"{VOICE_RULES}\n\nConfirm the appointment."


def test_an_agent_given_no_voice_speaks_with_koyal_on_the_plivo_account():
    koyal = make_agent("inbound", tts=None)._build_tts()

    assert isinstance(koyal, PlivoTTSService)
    assert koyal._url == "wss://api.plivo.com/v1/Account/auth-id/TTS/Realtime"


def test_an_agent_given_no_voice_names_the_plivo_credential_koyal_needs(monkeypatch):
    monkeypatch.delenv("PLIVO_AUTH_ID")

    with pytest.raises(KeyError, match="PLIVO_AUTH_ID"):
        make_agent("inbound", tts=None)


def test_dialing_without_a_plivo_credential_names_the_missing_one(monkeypatch):
    monkeypatch.delenv("PLIVO_AUTH_ID")

    with pytest.raises(KeyError, match="PLIVO_AUTH_ID"):
        make_agent("outbound").call("+14155550100", from_number="+14065550199")


@pytest.mark.parametrize(
    ("direction", "told", "first_words"),
    [
        ("inbound", "This person has just called you.", "Hello, thanks for calling."),
        ("outbound", "You have just called this person.", "Hello!"),
    ],
)
# Plivo signs the stream's own address, and signed its http form until 23 November 2026.
@pytest.mark.parametrize(
    ("public_url", "signed_address"),
    [
        ("https://bot.test", "wss://bot.test/ws"),
        ("https://bot.test", "http://bot.test/ws"),
        ("http://bot.test", "ws://bot.test/ws"),
    ],
)
def test_the_agent_speaks_first_knowing_who_called_whom_and_ends_the_call_on_hang_up(
    direction, told, first_words, public_url, signed_address, call_ended
):
    ToneTTS.said.clear()
    agent = make_agent(direction, public_url=public_url)
    with TestClient(agent.app).websocket_connect("/ws", headers=signed(signed_address)) as plivo:
        plivo.send_json(PLIVO_START)
        plivo.send_json({"event": "media", "media": {"payload": ""}})

        played = plivo.receive_json()
        plivo.close()
        # Leaving now would let the test client cancel the agent while it is still ending the call.
        hung_up_cleanly = call_ended.wait(timeout=5)

    assert hung_up_cleanly
    assert ScriptedLLM.asked[-1][0]["content"].startswith(told)
    assert ToneTTS.said[0] == first_words
    assert f'You have already said "{first_words}"' in ScriptedLLM.asked[-1][0]["content"]
    assert played["event"] == "playAudio"
    assert played["media"]["contentType"] == "audio/x-mulaw"
    assert played["streamId"] == "stream-1"


@pytest.mark.parametrize("shared", [False, True])
def test_each_call_gets_its_own_turn_strategies_unless_given_as_one_object(shared, call_ended):
    built = []

    def build():
        built.append(UserTurnStrategies())
        return built[-1]

    agent = make_agent("inbound", strategies=build() if shared else build)
    for _ in range(2):
        call_ended.clear()
        with TestClient(agent.app).websocket_connect("/ws", headers=signed("wss://bot.test/ws")) as plivo:
            plivo.send_json(PLIVO_START)
            plivo.close()
            assert call_ended.wait(timeout=5)

    assert len(built) == (1 if shared else 2)


def test_the_agent_says_its_goodbye_and_then_leaves_the_call(call_ended):
    ToneTTS.said.clear()
    agent = make_agent("inbound", llm=partial(ToolCallingLLM, "end_call", goodbye="See you on Thursday!"))

    with TestClient(agent.app).websocket_connect("/ws", headers=signed("wss://bot.test/ws")) as plivo:
        plivo.send_json(PLIVO_START)
        plivo.send_json({"event": "media", "media": {"payload": ""}})
        left_by_itself = call_ended.wait(timeout=5)

    assert left_by_itself
    assert ToneTTS.said == ["Hello, thanks for calling.", "See you on Thursday!"]


@pytest.mark.parametrize("tool", TRANSFER_TOOLS)
def test_a_transferred_caller_hears_the_last_words_and_plivo_rings_the_person(tool, sent_to_plivo, call_ended):
    ToneTTS.said.clear()
    agent = make_agent("inbound", llm=partial(ToolCallingLLM, tool.__name__))

    with TestClient(agent.app).websocket_connect("/ws", headers=signed("wss://bot.test/ws")) as plivo:
        plivo.send_json(PLIVO_START)
        plivo.send_json({"event": "media", "media": {"payload": ""}})
        left_by_itself = call_ended.wait(timeout=5)

    assert left_by_itself
    assert ToneTTS.said == ["Hello, thanks for calling.", "Putting you through now."]
    assert sent_to_plivo["url"] == "https://api.plivo.com/v1/Account/auth-id/Call/call-1/"
    assert sent_to_plivo["body"] == {"legs": "aleg", "aleg_url": "https://bot.test/transfer/+14155550100"}


@pytest.mark.parametrize("direction, business", [("inbound", "To"), ("outbound", "From")])
def test_plivo_is_told_to_ring_the_person_showing_the_business_number(direction, business):
    call = {"From": "14155550111", "To": "14155550111", business: "14065550199"}
    headers = signed("https://bot.test/transfer/+14155550100", form=list(call.items()))

    answer = TestClient(make_agent(direction).app).post("/transfer/+14155550100", data=call, headers=headers)

    assert '<Dial callerId="14065550199"><Number>+14155550100</Number></Dial>' in answer.text


def test_an_outbound_agent_asks_plivo_to_dial(sent_to_plivo):
    request_id = make_agent("outbound").call("+14155550100", from_number="+14065550199")

    assert request_id == "req-1"
    assert sent_to_plivo["url"] == "https://api.plivo.com/v1/Account/auth-id/Call/"
    assert sent_to_plivo["body"] == {
        "to": "+14155550100",
        "from": "+14065550199",
        "answer_url": "https://bot.test/answer",
    }
    assert sent_to_plivo["authorization"] == "Basic YXV0aC1pZDphdXRoLXRva2Vu"


def test_an_inbound_agent_refuses_to_dial():
    with pytest.raises(ValueError, match="outbound"):
        make_agent("inbound").call("+14155550100", from_number="+14065550199")

"""What Pipecat Cloud runs for each call."""

from pipecat.runner.types import WebSocketRunnerArguments

from agent import agent


async def bot(call: WebSocketRunnerArguments) -> None:
    await agent.talk(call.websocket)

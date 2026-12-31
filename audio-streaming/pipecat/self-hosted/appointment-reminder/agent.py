"""Calls a dental patient about tomorrow's appointment and writes down the answer."""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.openai.responses.llm import OpenAIResponsesLLMService
from pipecat.services.plivo.tts import PlivoTTSService
from plivo_agent import Agent

from tools import save_answer

load_dotenv()

agent = Agent(
    direction="outbound",
    public_url=os.environ["PUBLIC_URL"],
    prompt=Path(__file__).with_name("prompt.md").read_text(encoding="utf-8"),
    tools=[save_answer],
    stt=lambda: DeepgramSTTService(
        api_key=os.environ["DEEPGRAM_API_KEY"],
        settings=DeepgramSTTService.Settings(language="en-US"),
    ),
    llm=lambda: OpenAIResponsesLLMService(
        api_key=os.environ["OPENAI_API_KEY"],
        settings=OpenAIResponsesLLMService.Settings(model="gpt-6.1-terra"),
    ),
    tts=lambda: PlivoTTSService(
        auth_id=os.environ["PLIVO_AUTH_ID"],
        auth_token=os.environ["PLIVO_AUTH_TOKEN"],
        settings=PlivoTTSService.Settings(voice="lC7qzMoRE7SSjaNCVeff"),  # Hailey, US English
    ),
)

if __name__ == "__main__":
    if len(sys.argv) > 1:
        agent.call(sys.argv[1], from_number=os.environ["PLIVO_NUMBER"])
    else:
        agent.run()

"""Calls a patient to confirm an appointment.

Serve:  python examples/outbound_appointment.py
Dial:   python examples/outbound_appointment.py +14155550100   (needs PLIVO_NUMBER and PLIVO_AUTH_ID)
"""

import os
import sys

from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.openai.responses.llm import OpenAIResponsesLLMService

from plivo_agent import Agent

agent = Agent(
    direction="outbound",
    public_url=os.environ["PUBLIC_URL"],
    prompt="You are calling from a dental clinic to confirm the caller's appointment for tomorrow at 10 AM. If they cannot come, ask which day suits them and say the clinic will call back to confirm it. Once you have their answer, say goodbye.",
    stt=lambda: DeepgramSTTService(api_key=os.environ["DEEPGRAM_API_KEY"]),
    llm=lambda: OpenAIResponsesLLMService(
        api_key=os.environ["OPENAI_API_KEY"],
        settings=OpenAIResponsesLLMService.Settings(model="gpt-6.1-terra"),
    ),
)

if __name__ == "__main__":
    if len(sys.argv) == 1:
        agent.run()
    else:
        request_id = agent.call(sys.argv[1], from_number=os.environ["PLIVO_NUMBER"])
        print(f"Dialing {sys.argv[1]}, Plivo request {request_id}")

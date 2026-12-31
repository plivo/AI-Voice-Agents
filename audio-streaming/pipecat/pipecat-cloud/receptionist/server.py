"""The answer server. Plivo asks it where to send each call, and it answers with this agent on Pipecat Cloud."""

import json
import os
import tomllib
import urllib.request
from pathlib import Path

from agent import agent

NAME = tomllib.loads(Path(__file__).with_name("pcc-deploy.toml").read_text())["agent_name"]
START = f"https://api.pipecat.daily.co/v1/public/{NAME}/start"
HEADERS = {"Authorization": f"Bearer {os.environ['PCC_PUBLIC_KEY']}", "Content-Type": "application/json"}


def stream_url() -> str:
    """Ask Pipecat Cloud for an address that works for one call."""
    request = urllib.request.Request(START, data=json.dumps({"transport": "websocket"}).encode(), headers=HEADERS)
    with urllib.request.urlopen(request, timeout=10) as response:
        call = json.load(response)
    return f"{call['wsUrl']}/{call['token']}"


if __name__ == "__main__":
    agent.run(stream_url=stream_url)

# plivo-voice-agent

A working Plivo phone agent on [Pipecat](https://github.com/pipecat-ai/pipecat). You choose the speech-to-text and language models and write a short prompt. The agent speaks with [Koyal](https://www.plivo.com/docs/models/text-to-speech/overview), Plivo's own voice model, unless you give it another. The package answers the call, runs the conversation and hangs up.

```python
import os

from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.openai.responses.llm import OpenAIResponsesLLMService

from plivo_agent import Agent

agent = Agent(
    direction="inbound",
    public_url=os.environ["PUBLIC_URL"],
    prompt="You answer the phone for a dental clinic. Book the caller an appointment.",
    stt=lambda: DeepgramSTTService(api_key=os.environ["DEEPGRAM_API_KEY"]),
    llm=lambda: OpenAIResponsesLLMService(
        api_key=os.environ["OPENAI_API_KEY"],
        settings=OpenAIResponsesLLMService.Settings(model="gpt-6.1-terra"),
    ),
)
agent.run()
```

## Start from an example

Each of these folders is one whole agent. Its README takes you from the Plivo console to a test call.

| | Self-hosted, on your own machine or server | Pipecat Cloud, which hosts it for you |
|---|---|---|
| **Receptionist**: answers the phone and books a class | [Open](https://github.com/plivo/AI-Voice-Agents/tree/main/audio-streaming/pipecat/self-hosted/receptionist) | [Open](https://github.com/plivo/AI-Voice-Agents/tree/main/audio-streaming/pipecat/pipecat-cloud/receptionist) |
| **Appointment reminder**: calls people and writes down their answer | [Open](https://github.com/plivo/AI-Voice-Agents/tree/main/audio-streaming/pipecat/self-hosted/appointment-reminder) | [Open](https://github.com/plivo/AI-Voice-Agents/tree/main/audio-streaming/pipecat/pipecat-cloud/appointment-reminder) |
| **Lead collection**: answers the phone and takes down who to call back | [Open](https://github.com/plivo/AI-Voice-Agents/tree/main/audio-streaming/pipecat/self-hosted/lead-collection) | [Open](https://github.com/plivo/AI-Voice-Agents/tree/main/audio-streaming/pipecat/pipecat-cloud/lead-collection) |
| **Transfer to a human**: answers what it can and puts the caller through for the rest | [Open](https://github.com/plivo/AI-Voice-Agents/tree/main/audio-streaming/pipecat/self-hosted/transfer-to-human) | [Open](https://github.com/plivo/AI-Voice-Agents/tree/main/audio-streaming/pipecat/pipecat-cloud/transfer-to-human) |

Not sure? Take the self-hosted receptionist. To get one folder without the rest, with Node installed:

```sh
npx degit plivo/AI-Voice-Agents/audio-streaming/pipecat/self-hosted/receptionist receptionist
```

You then have the folder already, so in step 3 of its README run `cd receptionist` instead of the first two lines.

In every folder, `prompt.md` is what the agent knows, `tools.py` is what it can do besides talk, and `agent.py` picks the models. To use others, read [Swap a provider](https://github.com/plivo/AI-Voice-Agents/blob/main/guides/swap-providers.md).

### Let your coding agent pick

The [Plivo CLI](https://github.com/plivo/plivo-cli) teaches Claude Code, Codex and other coding agents how Plivo works:

```sh
brew install plivo/tap/plivo
plivo skill install voice-agent
```

For Codex, add `--agent codex` to the second command.

Then ask yours to set up the example that fits what you need, from https://github.com/plivo/AI-Voice-Agents.

## Install

To write an agent of your own:

```sh
pip install plivo-voice-agent "pipecat-ai[deepgram,openai]"
```

You need Python 3.12, 3.13 or 3.14. Pipecat does not run on 3.15 yet. The names in the brackets are the model providers your agent imports. Pipecat has [many more](https://docs.pipecat.ai/server/services/supported-services).

The package reads `PLIVO_AUTH_ID` and `PLIVO_AUTH_TOKEN` from the environment. Both are on the first page of the Plivo console.

## Options

`direction` is required: `"inbound"` answers calls, `"outbound"` places them. `stt`, `llm`, `tts` and `turn_strategies` are functions because every call needs its own copy.

| Argument | What it does |
|---|---|
| `tts` | The voice. Defaults to Koyal. See below to change the voice or the provider. |
| `tools` | Your own functions the agent may call, written as Pipecat direct functions. `tools.py` in each example has one. Pipecat cancels a tool that is still running when the caller speaks or the call ends, so hand slow work to a task or queue of your own. |
| `turn_strategies` | How the agent decides the caller has finished speaking. Defaults to Pipecat's local smart-turn model. |
| `voice_rules` | The rules every phone agent is given before your prompt. See `voice_rules.md`. |

### Make the agent call out

An outbound agent runs like an inbound one, and dials when you ask it to:

```python
agent = Agent(direction="outbound", ...)
agent.call("+14155550100", from_number="+14065550199")
```

Keep `agent.run()` going in another process, because Plivo asks it what to do when the person picks up. No Plivo application is needed: the agent gives Plivo its answer URL with each call. The [appointment reminder](https://github.com/plivo/AI-Voice-Agents/tree/main/audio-streaming/pipecat/self-hosted/appointment-reminder) does both.

### The voice

`plivo tts voices` lists the Koyal voices. To pick one:

```python
from pipecat.services.plivo.tts import PlivoTTSService

tts = lambda: PlivoTTSService(
    auth_id=os.environ["PLIVO_AUTH_ID"],
    auth_token=os.environ["PLIVO_AUTH_TOKEN"],
    settings=PlivoTTSService.Settings(voice="3gVUACYdS3ibtu8qPruB"),
)
```

Any other [Pipecat voice service](https://docs.pipecat.ai/server/services/supported-services) works the same way. Install its extra, such as `pipecat-ai[cartesia]`, and pass it as `tts`:

```python
tts = lambda: CartesiaTTSService(api_key=os.environ["CARTESIA_API_KEY"], settings=...)
```

### Put the caller through to a person

Give the agent a tool that calls `transfer_call`:

```python
from plivo_agent import transfer_call


async def transfer_to_human(params, last_words: str) -> None:
    """Put the caller through to a person.

    Args:
        last_words: The last thing you say to the caller before the person's phone rings.
    """
    await transfer_call(params, to="+14155550100", last_words=last_words)
```

The agent says its last words and leaves. Plivo then rings that number, and the person sees your Plivo number. If nobody answers, the call ends, so use a phone that always does.

Keep the number in your code. If the model may choose it, a caller can talk the agent into dialing any number on your bill.

### Run the agent on another host

A host such as [Pipecat Cloud](https://docs.pipecat.ai/pipecat-cloud/introduction) accepts the audio stream itself. There, pass that stream to the agent:

```python
async def bot(call):
    await agent.talk(call.websocket)
```

`agent.talk` does not check who opened the stream, so that host has to. On Pipecat Cloud:

- Set `websocket_auth = "token"` in `pcc-deploy.toml`, or anyone who learns the address can talk to the agent on your bill.
- Set `PIPECAT_LOG_LEVEL=INFO` and `PCC_WITHHOLD_CONTENT=true` in your Dockerfile, or Pipecat Cloud can keep your prompt and what callers say.
- If a tool handed work to a task, wait for it before `bot` returns, or it can be lost.

Plivo still asks your own server where to send each call. `stream_url` is your function that returns the address. It cannot be `async`, and with tokens on it has to [ask Pipecat Cloud for a new address on each call](https://docs.pipecat.ai/pipecat-cloud/guides/websocket-authentication):

```python
agent.run(stream_url=address_for_the_next_call)
```

## Only Plivo can reach the agent

Plivo signs every request with your auth token. `agent.run()` checks that signature on the answer URL and on the audio stream, and refuses anything else, so a stranger who finds the address cannot start a conversation on your bill. The check uses `public_url`, so it must be the exact address Plivo calls. [docs/plivo.md](https://github.com/plivo/AI-Voice-Agents/blob/main/docs/plivo.md) has the details.

## When it does not work

| What you see | Likely cause |
|---|---|
| The caller hears an error or nothing, and the agent's terminal shows `403` on `/answer` | `PUBLIC_URL` is not the address Plivo called. The tunnel address changed, or one of the two has a trailing slash or a different path. Or `PLIVO_AUTH_TOKEN` is wrong. |
| No request reaches the agent at all | The tunnel is not running, or the number is not attached to the application. Check with `plivo numbers list`. |
| The call connects but the agent is silent | A model key is missing or wrong. Run with `LOGURU_LEVEL=DEBUG` to see the provider's error. |
| `address already in use` at start | Another program has port 8000. Start the agent with `PORT=8010 python ...` and the tunnel with `--url http://localhost:8010`. |
| `KeyError: 'PUBLIC_URL'` at start | `.env` was not loaded. Call `load_dotenv()` first, as the examples do. |
| An India number does not connect | The number has no accepted compliance application. `plivo numbers compliance requirements --country IN --number-type local --user-type business` lists what Plivo asks for. |

`plivo voice calls list` and `plivo ask --call-uuid <uuid> "Why did this call fail?"` show Plivo's side of a call.

## Status

Version 0.3.1 is an early release, [on PyPI](https://pypi.org/project/plivo-voice-agent/). Inbound, outbound and transferred calls have been run on live Plivo numbers. Changes are listed in [CHANGELOG.md](https://github.com/plivo/AI-Voice-Agents/blob/main/CHANGELOG.md).

## Change an example

Each use case is written once, in `self-hosted`. What only Pipecat Cloud needs, `bot.py`, `server.py` and `Dockerfile`, is written once in `pipecat-cloud/receptionist`. After you edit one of these, copy it to the other folders. CI checks that the copies match. Each folder has its own `README.md`, `.env.example` and `pcc-deploy.toml`.

```sh
python3 tools/sync-use-cases.py
```

## Earlier examples

This repository used to hold standalone demo servers for Deepgram, OpenAI Realtime and Google Live. They are kept at the [`legacy-demos`](https://github.com/plivo/AI-Voice-Agents/tree/legacy-demos) tag. The Google Live examples have their own repositories: [Python](https://github.com/plivo/Google-Live-API-Python) and [NodeJS](https://github.com/plivo/Google-Live-API-NodeJS).

## License

[MIT](https://github.com/plivo/AI-Voice-Agents/blob/main/LICENSE)

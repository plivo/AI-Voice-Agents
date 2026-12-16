# plivo-voice-agent

A working Plivo phone agent on [Pipecat](https://github.com/pipecat-ai/pipecat). You choose the speech-to-text and language models and write a short prompt. The agent speaks with [Koyal](https://www.plivo.com/docs/models/text-to-speech/overview), Plivo's own voice model, unless you give it another. The package answers the call, runs the conversation and hangs up.

```python
agent = Agent(
    direction="inbound",
    public_url=os.environ["PUBLIC_URL"],
    prompt="You answer the phone for a dental clinic. Book the caller an appointment.",
    stt=lambda: DeepgramSTTService(api_key=os.environ["DEEPGRAM_API_KEY"]),
    llm=lambda: OpenAILLMService(api_key=os.environ["OPENAI_API_KEY"]),
)
agent.run()
```

This page takes you from nothing to a call with your agent. It uses the [Plivo CLI](https://github.com/plivo/plivo-cli) for the Plivo side and a Cloudflare tunnel for a public address, so you do not need the Plivo console open.

## 1. What you need

- Python 3.12, 3.13 or 3.14. Pipecat does not run on 3.15 yet.
- A [Plivo](https://www.plivo.com) account.
- Keys for your models. The examples use Deepgram and OpenAI. The voice is Koyal, which uses your Plivo account and needs no extra key.
- The Plivo CLI and `cloudflared`:

```sh
brew install plivo/tap/plivo cloudflared
```

Other systems: [Plivo CLI install](https://github.com/plivo/plivo-cli#install), [cloudflared downloads](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/).

**Numbers in India** need KYC and an accepted compliance application before they can take or place calls. `plivo numbers compliance requirements --country IN --number-type local --user-type business` lists what Plivo asks for.

## 2. Install

```sh
git clone https://github.com/plivo/AI-Voice-Agents.git
cd AI-Voice-Agents
python -m venv .venv && source .venv/bin/activate
pip install plivo-voice-agent "pipecat-ai[deepgram,openai]"
```

The clone is only for the examples and `.env.example`. The names in the brackets are the model providers your agent imports. Pipecat has [many more](https://docs.pipecat.ai/server/services/supported-services).

## 3. Your keys

```sh
cp .env.example .env
```

Fill in `.env`. Your Plivo auth ID and auth token are on the first page of the Plivo console (`plivo open` takes you there). Leave `PUBLIC_URL` empty for now.

## 4. A number

Sign in, then rent a number if you do not have one. Renting costs money, so the CLI does nothing without `--yes`.

```sh
plivo login
plivo numbers search --country US --type local
plivo numbers buy <number> --yes
```

`plivo numbers list` shows the numbers you already have.

## 5. A public address

Plivo must reach your machine over HTTPS. In a second terminal:

```sh
cloudflared tunnel --url http://localhost:8000
```

It prints an address like `https://four-random-words.trycloudflare.com`. Put it in `.env` as `PUBLIC_URL`, with no slash at the end. Leave this terminal open.

This free tunnel gets a **new address every time it starts**. When it changes, update `PUBLIC_URL` and repeat step 6. For an address that stays, use a [named tunnel](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/get-started/) on your own domain.

## 6. Point the number at the agent

Create a Plivo application whose answer URL is your address followed by `/answer`, and attach your number to it:

```sh
plivo account applications create --app-name my-agent --answer-url https://four-random-words.trycloudflare.com/answer --yes
plivo numbers update <number> --app-id <app_id> --yes
```

The first command prints the `app_id`. After the tunnel address changes, only the application needs the new one:

```sh
plivo account applications update <app_id> --answer-url https://new-address.trycloudflare.com/answer --yes
```

## 7. Run it and call the number

```sh
set -a && source .env && set +a
python examples/inbound_receptionist.py
```

Call your number from any phone. The agent greets you and books a trial class. The terminal shows one line when the call connects and one when it ends.

## 8. Make the agent call out

An outbound agent runs the same way and dials when you ask it to. It needs `PLIVO_NUMBER`, the number it calls from, in `.env`.

```sh
python examples/outbound_appointment.py                  # terminal 1: serve
python examples/outbound_appointment.py +14155550100     # terminal 2: dial
```

The second command prints Plivo's id for the call and the phone rings.

In your own code:

```python
agent = Agent(direction="outbound", ...)
agent.call("+14155550100", from_number="+14065550199")
```

No Plivo application is needed for outbound calls: the agent gives Plivo its answer URL with each call.

## Options

`direction` is required: `"inbound"` answers calls, `"outbound"` places them. `stt` and `llm` are functions because every call needs its own copy of each model.

| Argument | What it does |
|---|---|
| `tts` | The voice. Defaults to Koyal. See below to change the voice or the provider. |
| `tools` | Your own functions the agent may call, written as Pipecat direct functions. `examples/inbound_receptionist.py` has one. |
| `turn_strategies` | How the agent decides the caller has finished speaking. Defaults to Pipecat's local smart-turn model. |
| `voice_rules` | The rules every phone agent is given before your prompt. See `voice_rules.md`. |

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

## Only Plivo can reach the agent

Plivo signs every request with your auth token. The agent checks that signature on the answer URL and on the audio stream, and refuses anything else, so a stranger who finds the address cannot start a conversation on your bill. The check uses `public_url`, so it must be the exact address Plivo calls. [docs/plivo.md](docs/plivo.md) has the details.

## When it does not work

| What you see | Likely cause |
|---|---|
| The caller hears an error or nothing, and the agent's terminal shows `403` on `/answer` | `PUBLIC_URL` is not the address Plivo called. The tunnel address changed, or one of the two has a trailing slash or a different path. |
| No request reaches the agent at all | The tunnel is not running, or the number is not attached to the application. Check with `plivo numbers list`. |
| The call connects but the agent is silent | A model key is missing or wrong. Run with `LOGURU_LEVEL=DEBUG` to see the provider's error. |
| `address already in use` at start | Another program has port 8000. Start the agent with `PORT=8010 python ...` and the tunnel with `--url http://localhost:8010`. |
| `KeyError: 'PLIVO_AUTH_TOKEN'` at start | `.env` was not loaded into the shell. Run the `set -a` line from step 7 again. |
| An India number does not connect | The number has no accepted compliance application. See step 1. |

`plivo voice calls list` and `plivo ask --call-uuid <uuid> "Why did this call fail?"` show Plivo's side of a call.

## Deploy on AWS

The agent is one container with no database. [docs/aws.md](docs/aws.md) has the `Dockerfile` usage, the settings every deployment needs, measured sizes, and a CloudFormation template that runs the agent on Fargate behind CloudFront, at roughly $45 to $50 a month before traffic. The template passes AWS's checks but has not yet been run on a live account.

## Status

Version 0.1.0 is an early release, [on PyPI](https://pypi.org/project/plivo-voice-agent/). Inbound and outbound calls have been run on live Plivo numbers. Changes are listed in [CHANGELOG.md](CHANGELOG.md).

## Earlier examples

This repository used to hold standalone demo servers for Deepgram, OpenAI Realtime and Google Live. They are kept at the [`legacy-demos`](https://github.com/plivo/AI-Voice-Agents/tree/legacy-demos) tag. The Google Live examples have their own repositories: [Python](https://github.com/plivo/Google-Live-API-Python) and [NodeJS](https://github.com/plivo/Google-Live-API-NodeJS).

## License

[MIT](LICENSE)

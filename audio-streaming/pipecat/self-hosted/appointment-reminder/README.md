# Appointment reminder

An agent that calls a dental patient about tomorrow's appointment. It asks if they can make it, writes down the answer and hangs up. If voicemail answers, it leaves a message.

Plivo carries the call and speaks with Koyal, its own voice model. Deepgram turns speech into text, and OpenAI decides what to say.

## 1. Console

In the [Plivo console](https://console.plivo.com), sign up, add credit and rent a phone number with voice. For an Indian number, read [India and the US](#india-and-the-us) before you sign up.

Then collect your keys:

- Plivo Auth ID and Auth Token, on the console's first page
- [Deepgram](https://console.deepgram.com) API key
- [OpenAI](https://platform.openai.com/api-keys) API key, on an account with credit

## 2. CLI check

```sh
brew install plivo/tap/plivo cloudflared uv
plivo login
plivo numbers list
```

Your number should be in the list. Without Homebrew, install [Plivo CLI](https://github.com/plivo/plivo-cli#install), [cloudflared](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/) and [uv](https://docs.astral.sh/uv/getting-started/installation/) from their own pages.

## 3. Run the agent

On a Mac, you need Apple silicon and macOS 14 or newer.

```sh
git clone https://github.com/plivo/AI-Voice-Agents.git
cd AI-Voice-Agents/audio-streaming/pipecat/self-hosted/appointment-reminder
uv venv --python 3.13 && source .venv/bin/activate
uv pip install -r requirements.txt
cp .env.example .env
```

Plivo needs a public address for your machine. Open one in a second terminal and leave it running:

```sh
cloudflared tunnel --url http://localhost:8000
```

It prints an address like `https://four-random-words.trycloudflare.com`. Put it in `.env` as `PUBLIC_URL`, add your keys and your Plivo number as `PLIVO_NUMBER`, and start the agent:

```sh
python agent.py
```

Now open the address with `/health` at the end. When it says `ok`, Plivo can reach your agent. A new Cloudflare address can take 10 minutes to start working. Wait for it, because a restart gives you a new address and a new wait. Any other HTTPS tunnel works too.

## 4. Connect the number

There is nothing to do here. The agent calls from `PLIVO_NUMBER`, and outbound calls need no Plivo application.

## 5. Test call

Leave the agent running. In another terminal, in the same folder, make it call your own phone:

```sh
source .venv/bin/activate
python agent.py +14155550100
```

Say you can't make it and give another day. The agent's terminal shows:

```
Call <call id> connected
Patient's answer: Thursday
Call ended
```

Before you call real patients, read Plivo's rules for [the US](https://www.plivo.com/docs/audio-streaming/deploy/us-tcpa-dnc-compliance) or [India](https://www.plivo.com/docs/voice/concepts/india-calling). In the US, a call with an AI voice needs the person's consent.

## 6. Debug

Ask Plivo about a call, with the call id from the terminal:

```sh
plivo voice calls get <call id>
plivo ask --call-uuid <call id> "Why did this call fail?"
```

| What you see | What to do |
|---|---|
| `KeyError` or `ValueError` at start | `.env` is missing or not filled in. `PUBLIC_URL` needs the full address, with `https://`. |
| `address already in use` at start | Another program has port 8000. Run `PORT=8010 python agent.py` and point the tunnel at `http://localhost:8010`. |
| `HTTP Error` when you dial | `401`: `PLIVO_AUTH_ID` or `PLIVO_AUTH_TOKEN` is wrong. `400`: `PLIVO_NUMBER` is empty, or the number you dial is not complete, like `+14155550100`. |
| The phone rings, but the terminal shows nothing | The tunnel is closed, or `PUBLIC_URL` is an old address. |
| `403 Forbidden` on `/answer` | `PUBLIC_URL` is not the address Plivo called, or `PLIVO_AUTH_TOKEN` is wrong. |
| The agent goes quiet or hangs up at once | Find the error in the terminal. `401` or `Missing credentials`: that service's key is wrong or empty. `429`, or a message about credit or quota: its account usually has no credit left. A key already set in your shell wins over `.env`. |

## India and the US

Every step is the same. Only these differ:

| | US | India |
|---|---|---|
| Before you rent a number | Nothing | An organization in the India data region, which you pick when you create it, and KYC. [Renting Indian numbers](https://www.plivo.com/docs/numbers/rent-india-numbers) has the steps. |
| `language` in `agent.py` | `en-US` | `en-IN`, or `hi` for Hindi |
| `voice` in `agent.py` | `lC7qzMoRE7SSjaNCVeff` | `3gVUACYdS3ibtu8qPruB`, or `6uWzc4xFj31t4jNJUaED` for Hindi |
| Where the agent runs | Anywhere | In India |

For Hindi, also add this line to `prompt.md`: `Speak Hindi, written in Devanagari.` The first word, "Hello!", stays in English. `plivo tts voices` lists more voices and languages.

## Make it yours

- `prompt.md` is what the agent knows and how it runs the call.
- `tools.py` is what it can do. `save_answer` only writes a log line, so put your booking system there.
- `agent.py` picks the models. [Swap a provider](https://github.com/plivo/AI-Voice-Agents/blob/main/guides/swap-providers.md) shows how to use others.
- For real calls, run the agent on a server with its own HTTPS address and use that as `PUBLIC_URL`.

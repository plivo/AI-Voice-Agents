# Transfer to a human

An agent that answers the phone for an online furniture shop. It answers questions about delivery and returns itself, and puts the caller through to a person for anything else.

Plivo carries the call and speaks with Koyal, its own voice model. Deepgram turns speech into text, and OpenAI decides what to say.

## 1. Console

In the [Plivo console](https://console.plivo.com), sign up, add credit and rent a phone number with voice. For an Indian number, read [India and the US](#india-and-the-us) before you sign up.

Then collect your keys:

- Plivo Auth ID and Auth Token, on the console's first page
- [Deepgram](https://console.deepgram.com) API key
- [OpenAI](https://platform.openai.com/api-keys) API key, on an account with credit
- The phone number of the person who takes the calls. If nobody answers, the call ends, so use a phone that always answers or has voicemail.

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
cd AI-Voice-Agents/audio-streaming/pipecat/self-hosted/transfer-to-human
uv venv --python 3.13 && source .venv/bin/activate
uv pip install -r requirements.txt
cp .env.example .env
```

Plivo needs a public address for your machine. Open one in a second terminal and leave it running:

```sh
cloudflared tunnel --url http://localhost:8000
```

It prints an address like `https://four-random-words.trycloudflare.com`. Put it in `.env` as `PUBLIC_URL`, add your keys and the person's number as `HUMAN_NUMBER`, and start the agent:

```sh
python agent.py
```

Now open the address with `/health` at the end. When it says `ok`, Plivo can reach your agent. A new Cloudflare address can take 10 minutes to start working. Wait for it, because a restart gives you a new address and a new wait. Any other HTTPS tunnel works too.

## 4. Connect the number

```sh
plivo account applications create --app-name transfer-to-human \
  --answer-url https://four-random-words.trycloudflare.com/answer --yes
plivo numbers update <number> --app-id <app_id> --yes
```

The first command prints the `app_id`.

Each time you restart the tunnel, put its new address in `.env`, restart the agent and update the application:

```sh
plivo account applications update <app_id> --answer-url https://new-address.trycloudflare.com/answer --yes
```

## 5. Test call

Call your number from a phone that is not `HUMAN_NUMBER`, and ask for a person. The agent's terminal shows:

```
Call <call id> connected
Putting the caller through: wants to know where their sofa is
Call ended
```

Then the person's phone rings, showing your Plivo number. The agent has left, and the two of you can talk.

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
| `Must be a valid url` from the CLI | The address does not work yet. Wait until `/health` says `ok`. |
| Nothing in the terminal during a call | The tunnel is closed or the number is not connected. `plivo numbers list` shows the number's application. |
| `403 Forbidden` on `/answer` | `PUBLIC_URL` is not the address Plivo called, or `PLIVO_AUTH_TOKEN` is wrong. |
| The agent puts you through, then the call ends | Nobody answered, or `HUMAN_NUMBER` is wrong. It needs the country code, like `+14155550100`. |
| The agent goes quiet or hangs up at once | Find the error in the terminal. `401` or `Missing credentials`: that service's key is wrong or empty. `429`, or a message about credit or quota: its account usually has no credit left. A key already set in your shell wins over `.env`. |

## India and the US

Every step is the same. Only these differ:

| | US | India |
|---|---|---|
| Before you rent a number | Nothing | An organization in the India data region, which you pick when you create it, and KYC. [Renting Indian numbers](https://www.plivo.com/docs/numbers/rent-india-numbers) has the steps. |
| `language` in `agent.py` | `en-US` | `en-IN`, or `hi` for Hindi |
| `voice` in `agent.py` | `lC7qzMoRE7SSjaNCVeff` | `3gVUACYdS3ibtu8qPruB`, or `6uWzc4xFj31t4jNJUaED` for Hindi |
| Where the agent runs | Anywhere | In India |
| `HUMAN_NUMBER` | Any phone | A phone in India |

For Hindi, also add this line to `prompt.md`: `Speak Hindi, written in Devanagari.` The first words, "Hello, thanks for calling.", stay in English. `plivo tts voices` lists more voices and languages.

## Make it yours

- `prompt.md` is what the agent knows and how it runs the call.
- `tools.py` is what it can do. `transfer_to_human` logs why the caller needs a person and rings `HUMAN_NUMBER`. To ring sales for one thing and support for another, choose the number there.
- `agent.py` picks the models. [Swap a provider](https://github.com/plivo/AI-Voice-Agents/blob/main/guides/swap-providers.md) shows how to use others.
- For real calls, run the agent on a server with its own HTTPS address and use that as `PUBLIC_URL`.

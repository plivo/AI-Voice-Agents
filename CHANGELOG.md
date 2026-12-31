# Changelog

## 0.3.1 (31 December 2026)

- The README starts from eight example agents: four use cases, each for your own machine and for Pipecat Cloud. They replace the two older examples. They are in the repository, not in the installed package, whose code has not changed.

## 0.3.0 (31 December 2026)

- `transfer_call` puts the caller through to a person. Call it from a tool of your own.
- The agent can run on a host that accepts the audio stream itself, such as Pipecat Cloud: `agent.talk(websocket)` there, `agent.run(stream_url=...)` on the server that answers Plivo.
- The agent says its goodbye through `end_call`, which now takes the goodbye as an argument and then hangs up. Before, the agent could say goodbye and stay on the line. Some models can still say goodbye twice: Claude Sonnet 5.5 did in 14 of 60 tries, `gpt-6.1-terra` in none.
- A caller who stops in the middle of a sentence is asked to go on.
- If you pass your own `voice_rules`, take over three lines of ours: the one about unfinished sentences, and the last two in place of yours about `end_call`.
- Pass `turn_strategies` as a function, like `stt` and `llm`. One object shared by all calls let one caller's voice cut off the agent on the other calls.
- A request larger than any that Plivo sends is refused before it is read in full. Before, a stranger could silence every live call for seconds by sending one.

## 0.2.2 (16 December 2026)

- An agent whose `public_url` is plain `http://` streams over `ws://` and accepts that signed address, so it can be tested on a local machine without a tunnel.

## 0.2.1 (16 December 2026)

- The audio stream accepts the `wss://` address Plivo now signs. Earlier versions knew only the older `http://` form and would refuse the call's audio.

## 0.2.0 (16 December 2026)

- The agent speaks with Koyal, Plivo's own voice model, when no `tts` is given. Pass `tts` to use another provider.
- Needs Pipecat 1.18 or later, the first release with the Koyal service.

## 0.1.0 (16 December 2026)

- `Agent` serves an inbound or outbound Plivo phone agent on Pipecat with your own speech-to-text, language and voice models.
- The answer URL and the audio stream accept only requests with a valid Plivo V3 signature.
- A served agent logs one line when a call connects and one when it ends, and not the prompt or what is said.
- `Dockerfile` and a `/health` route.

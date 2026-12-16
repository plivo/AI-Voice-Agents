# Changelog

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

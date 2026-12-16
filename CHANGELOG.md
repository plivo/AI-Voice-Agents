# Changelog

## 0.2.0 (not yet released)

- The agent speaks with Koyal, Plivo's own voice model, when no `tts` is given. Pass `tts` to use another provider.
- Needs Pipecat 1.18 or later, the first release with the Koyal service.

## 0.1.0 (16 December 2026)

- `Agent` serves an inbound or outbound Plivo phone agent on Pipecat with your own speech-to-text, language and voice models.
- The answer URL and the audio stream accept only requests with a valid Plivo V3 signature.
- A served agent logs one line when a call connects and one when it ends, and not the prompt or what is said.
- `Dockerfile`, a `/health` route, and an AWS CloudFormation template.

# Changelog

## 0.1.0 (not yet released)

- `Agent` serves an inbound or outbound Plivo phone agent on Pipecat with your own speech-to-text, language and voice models.
- The answer URL and the audio stream accept only requests with a valid Plivo V3 signature.
- A served agent logs one line when a call connects and one when it ends, and not the prompt or what is said.
- `Dockerfile`, a `/health` route, and an AWS CloudFormation template.

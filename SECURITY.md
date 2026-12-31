# Security Policy

## Supported versions

Only the latest release receives security fixes.

## Reporting a vulnerability

Please do not open a public GitHub issue for a security problem. Use GitHub's private vulnerability reporting: the repository's **Security** tab, then **Report a vulnerability**.

Include what the problem is, how to reproduce it, and the version or commit.

## Scope notes

- **Plivo requests.** With `agent.run()`, the answer URL and the audio stream accept only requests with a valid Plivo V3 signature, checked with `PLIVO_AUTH_TOKEN` against `public_url` and not against the Host header. Any way to start a conversation without that signature is in scope.
- **Logs.** With `agent.run()`, the prompt and what is said on a call are not logged unless `LOGURU_LEVEL=DEBUG` is set. Warnings and errors are the exception: when the voice or a tool fails, Pipecat can log the sentence, the error text or the tool's arguments.
- **Another host.** With `agent.talk()`, both are up to the host that accepted the stream. The README says what to set on Pipecat Cloud.
- **Secrets.** The package reads `PLIVO_AUTH_ID` and `PLIVO_AUTH_TOKEN` from the environment and never logs them.

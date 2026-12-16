# How the agent talks to Plivo

You do not need this page to run an agent. It is for when you want to know what happens underneath, or have to debug it. It covers only what is specific to this package. For Plivo itself, the [Plivo docs](https://www.plivo.com/docs) are the reference, and `plivo docs search <words>` searches them from the terminal.

## The three addresses

The agent serves these under `public_url`:

| Path | Who calls it | What it does |
|---|---|---|
| `/answer` | Plivo, when a call is answered | Returns the XML below. GET or POST |
| `/ws` | Plivo, right after | The call's audio, both ways, over a WebSocket |
| `/health` | Your host platform | Answers 200. No signature needed |

## One call, step by step

1. A call reaches your number (inbound), or `agent.call()` asks Plivo to dial (outbound) and the person picks up.
2. Plivo requests `/answer`. The agent replies:

   ```xml
   <Response>
     <Stream bidirectional="true" keepCallAlive="true" contentType="audio/x-mulaw;rate=8000">wss://your-address/ws</Stream>
   </Response>
   ```

3. Plivo opens the WebSocket and sends the caller's audio. The agent sends its own voice back on the same connection.
4. When either side hangs up, the stream closes and the call ends. The agent does not send Plivo a hang-up request.

The audio is 8 kHz mu-law, which is phone quality. Your speech-to-text and voice models get and give audio at that rate.

## The signature check

Plivo signs each request with your auth token (its V3 signature), and the agent refuses a request without a valid one: `403` on `/answer`, and the WebSocket is closed with code 1008 before it is accepted.

The agent builds the signed address from `public_url`, not from the request's Host header, so a proxy in front of it cannot change the result. This is why `public_url` must be exactly the address Plivo calls:

- `https://host` and `https://host/` are different addresses to Plivo. Give `public_url` with no slash at the end.
- The answer URL is always `public_url` followed by `/answer`.
- For the WebSocket, Plivo signs the stream's own address, `wss://host/ws`. Before 23 November 2026 it signed `http://host/ws`, and the agent accepts both. When `public_url` is plain `http://`, for a test on your own machine, the stream is `ws://host/ws`.

The headers are `X-Plivo-Signature-V3`, `X-Plivo-Signature-Ma-V3` and `X-Plivo-Signature-V3-Nonce`. `src/plivo_agent/signature.py` is the whole check, in under 30 lines, and its output matches `validate_v3_signature` in Plivo's Python SDK.

Not tested: requests signed for a subaccount.

## Outbound calls

`agent.call(to, from_number=...)` sends one request to Plivo's Call API with `answer_url` set to `public_url` followed by `/answer`. It needs `PLIVO_AUTH_ID` as well as `PLIVO_AUTH_TOKEN`. The call then follows the same steps as an inbound one, so no Plivo application is involved.

## Recording a call

There are two ways, and the package does neither for you yet.

- **Plivo records.** Plivo's Record API captures the call as the phone network hears it. Search the Plivo docs for "record a call".
- **The agent records.** Pipecat's `AudioBufferProcessor` can keep a copy of what the agent hears and says. It hands you raw audio, and saving it is your code's job.

Tell the caller the call is recorded where the law requires it.

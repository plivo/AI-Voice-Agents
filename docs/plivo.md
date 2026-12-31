# How the agent talks to Plivo

You do not need this page to run an agent. It is for when you want to know what happens underneath, or have to debug it. It covers only what is specific to this package. For Plivo itself, the [Plivo docs](https://www.plivo.com/docs) are the reference, and `plivo docs search <words>` searches them from the terminal.

## The four addresses

The agent serves these under `public_url`:

| Path | Who calls it | What it does |
|---|---|---|
| `/answer` | Plivo, when a call is answered | Returns the XML below. GET or POST |
| `/ws` | Plivo, right after | The call's audio, both ways, over a WebSocket |
| `/transfer/<number>` | Plivo, when the agent puts a caller through | Returns the XML that rings that number. POST |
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

The audio on the line is 8 kHz mu-law, which is phone quality. Pipecat converts it: your speech-to-text gets 16 kHz, and your voice is asked for 24 kHz.

## The signature check

Plivo signs each request with your auth token (its V3 signature), and the agent refuses a request without a valid one: `403` on `/answer`, on `/transfer` and on the WebSocket.

The agent builds the signed address from `public_url`, not from the request's Host header, so a proxy in front of it cannot change the result. This is why `public_url` must be exactly the address Plivo calls:

- `https://host` and `https://host/` are different addresses to Plivo. Give `public_url` with no slash at the end.
- The answer URL is always `public_url` followed by `/answer`.
- For the WebSocket, Plivo signs the stream's own address, `wss://host/ws`. Before 23 November 2026 it signed `http://host/ws`, and the agent accepts both. When `public_url` is plain `http://`, for a test on your own machine, the stream is `ws://host/ws`.

The headers are `X-Plivo-Signature-V3`, `X-Plivo-Signature-Ma-V3` and `X-Plivo-Signature-V3-Nonce`. `src/plivo_agent/signature.py` is the whole check, in under 30 lines, and its output matches `validate_v3_signature` in Plivo's Python SDK.

Not tested: requests signed for a subaccount.

## Outbound calls

`agent.call(to, from_number=...)` sends one request to Plivo's Call API with `answer_url` set to `public_url` followed by `/answer`. It needs `PLIVO_AUTH_ID` as well as `PLIVO_AUTH_TOKEN`. The call then follows the same steps as an inbound one, so no Plivo application is involved.

## Putting a caller through

1. A tool calls `transfer_call()`, and the agent asks Plivo's Transfer API to move the call to `/transfer/<number>`. This needs `PLIVO_AUTH_ID` as well as `PLIVO_AUTH_TOKEN`.
2. The agent says its last words and closes the stream. Plivo waits for that.
3. Plivo requests `/transfer/<number>`. The agent replies:

   ```xml
   <Response>
     <Dial callerId="your-plivo-number"><Number>+14155550100</Number></Dial>
   </Response>
   ```

4. Plivo rings that number and connects the two. The call is over when either hangs up, or if nobody answers.

The person's phone shows your Plivo number, not the caller's. US carriers mark such a call as verified, and India requires it. In India the person must be on an Indian number too, because both ends of a call must be in the country.

## When the agent runs on another host

`agent.run(stream_url=...)` serves the same addresses, but `/answer` puts what your function returns between the `<Stream>` tags. It is called once per call, after the signature check, so it can return an address that works only once. The other host calls `agent.talk(websocket)` with the stream it accepted, and has to check for itself that the stream is Plivo's. Give the agent there the same `public_url`, because Plivo fetches `/transfer/<number>` from it.

## Recording a call

There are two ways, and the package does neither for you yet.

- **Plivo records.** Plivo's Record API captures the call as the phone network hears it. Search the Plivo docs for "record a call".
- **The agent records.** Pipecat's `AudioBufferProcessor` can keep a copy of what the agent hears and says. It hands you raw audio, and saving it is your code's job.

Tell the caller the call is recorded where the law requires it.

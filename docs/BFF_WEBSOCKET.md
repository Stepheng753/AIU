# BFF WebSocket Proxy Protocol

The Backend-For-Frontend (BFF) WebSocket proxy acts as a secure, latency-optimized gateway between the client (web application) and Google's Gemini Live API.

---

## 1. Gateway Handshake

To initiate a live interview session, the client establishes a WebSocket connection to the backend.

### Request URL
`wss://<host>/api/ws?token=<JWT_TOKEN>&category=<CATEGORY>&isResume=<IS_RESUME>&lastQuestion=<LAST_QUESTION>`

### Query Parameters
- `token`: Required. User's JSON Web Token for authentication.
- `category`: Optional. Conversation track identifier (`career`, `life_advice`, `family`, `health`). Defaults to `career`.
- `isResume`: Optional. Boolean flag (`true`/`false`) indicating if this connection is resuming a paused session.
- `lastQuestion`: Optional. URL-encoded string representing the last interviewer question to reiterate if resuming.

### Authentication
The backend extracts the `token` search parameter and verifies it against `jwt_secret` and the account status. The socket is accepted first and then closed with `1008` (`Auth token missing` or `Invalid token`).

---

## 2. Gemini Live Integration Config

Once authorized, the backend establishes an upstream connection to Google's Generative Service WebSocket endpoint:
`wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent?key=<api_key>`

### Setup Configuration Frame
Upon connection, the backend loads settings dynamically from [model_config.yaml](../config/model_config.yaml) and pushes the configuration frame to Gemini:
```json
{
  "setup": {
    "model": "models/gemini-3.1-flash-live-preview",
    "generationConfig": {
      "responseModalities": ["AUDIO"],
      "speechConfig": {
        "voiceConfig": {
          "prebuiltVoiceConfig": {
            "voiceName": "Iapetus"
          }
        }
      }
    },
    "inputAudioTranscription": {},
    "outputAudioTranscription": {},
    "systemInstruction": {
      "parts": [{ "text": "... <Dynamic Instructions based on category & history / resume status> ..." }]
    }
  }
}
```

---

## 3. Communication Frames

The proxy first sends `{"type":"proxy_status","status":"connected"}`. It then forwards frames both ways. Gemini sends binary frames, which are decoded and forwarded as text. Frames the client sends before the session is set up are dropped.

If Gemini cannot be reached the client gets `{"type":"proxy_error","error":"Gemini connection error"}` and close code `1011`. When Gemini closes, its code and reason are passed on; codes that may not be sent in a close frame become `1000` (no code given) or `1011`.

### Client to Server (Upstream)
The client sends user audio input chunks to the backend proxy as a base64-encoded PCM audio structure:
```json
{
  "realtimeInput": {
    "audio": {
      "mimeType": "audio/pcm;rate=16000",
      "data": "Base64EncodedPCMString=="
    }
  }
}
```
The BFF proxy forwards this payload unchanged to the Gemini Live endpoint.

### Server to Client (Downstream)
Gemini outputs response chunks back to the BFF, containing both synthesized voice audio and text transcriptions. The BFF forwards these downstream to the client:
```json
{
  "serverContent": {
    "modelTurn": {
      "parts": [
        {
          "inlineData": {
            "mimeType": "audio/pcm;rate=24000",
            "data": "Base64EncodedPCMResponseString=="
          }
        }
      ]
    },
    "turnComplete": false
  }
}
```
*Note: A transcription sub-object is also included when Gemini finishes synthesizing segments, which is mapped directly in the chat screen.*
```json
{
  "serverContent": {
    "turnComplete": true
  }
}
```
When `turnComplete` is true, the user is free to speak again.

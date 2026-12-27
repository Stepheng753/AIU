---
name: websocket-debugging
description: Logs, intercepts, and debugs WebSocket communication frames flowing through the BFF WebSocket Proxy between the web client and Google's Gemini Live API.
---

# Agent Skill: WebSocket Proxy Debugging

This guide outlines techniques for logging, intercepting, and debugging WebSocket communication frames flowing through the BFF WebSocket Proxy between the web client and Google's Gemini Live API.

---

## 1. Frame Logging in BFF Backend

The proxy is `backend/app/gemini_proxy.py`. To trace frames, temporarily log their keys where they are forwarded (`from_client` and `to_client`). Never log audio payloads, tokens or the upstream URL, which carries the API key.

```python
log.info("upstream %s", list(json.loads(data)))
```

---

## 2. Common Socket Issues & Resolutions

### Issue A: Handshake Aborted (HTTP 1008 / 403)
*   **Cause**: The authentication token appended to the connection search query is invalid or expired.
*   **Resolution**: Check the token's signature, expiration date, and secret parameters. Verification is `verify_token` in `backend/app/security.py`; it also rejects accounts that are not approved or whose password was reset.

### Issue B: Silent Handshakes (Upstream Gemini Failure)
*   **Cause**: Gemini Live fails to connect, or closes the connection immediately.
*   **Resolution**:
    1. Verify that `api_key` in `config/credentials/gemini.json` is active (restart after editing it).
    2. Confirm that the setup message built in `backend/app/prompts.py` matches the API schema (for example the model string `models/gemini-3.1-flash-live-preview` in `config/model_config.yaml`).
    3. Read the API logs (`docker logs aiu-api`) for `Gemini WS` messages; the browser's close event carries the upstream code and reason.

---

## 3. Chrome DevTools Network Inspection

You can inspect the frames in your browser's DevTools:
1. Open the browser's developer console (F12) on `http://localhost:5173`.
2. Navigate to the **Network** tab -> filter by **WS** (WebSockets).
3. Select the connection (e.g., `ws://localhost:5173/api/ws?token=...`).
4. Select the **Messages** sub-tab to inspect all outgoing frames containing client mic chunks and incoming frames containing system greetings in real-time.
5. If frames stop flowing, check the timeline to identify if the last packet was sent upstream or received downstream.

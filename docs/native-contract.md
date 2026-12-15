# Native guest and staff contract

The pilot includes the API and state contracts. Native screens, WebRTC sessions and client-side voice inference are scoped for a future native client.

| UI | Request | Presentation |
| --- | --- | --- |
| Guest scans stay invite | `POST /v1/join` with `code` from the QR payload | Store the returned short-lived session in secure storage. Scope the app to its room. |
| Guest opens room panel | `GET /v1/context` | Show the bound tools, temperature and door values with freshness. |
| Guest asks for towels | `POST /v1/requests` with `kind=towels`, integer `quantity` and stable `key` | Show received, in progress or completed from the scoped status feed. Retry with the same key after an uncertain response. |
| Guest sets the light | `POST /v1/actions` with `capability=light.set`, Boolean `value` and unique `key` | Pending until the device result is verified. Surface missing capabilities and unconfirmed results. |
| Guest asks for updates | `GET /v1/status?after=<last-received-sequence>&wait=10` | Apply ordered events by sequence. Reconnect after each response, including a timeout. Preserve the cursor per stay. Drop it on checkout. |
| Staff watches work | `GET /v1/work` | Response includes active coverage. Each card includes work ID, case ID, room, floor, queue, quantity, state, assignee, deadline, overdue flag and allowed actions. |
| Staff swipes or speaks | `POST /v1/work/{id}/claim`, `/accept` or `/complete` | Update after confirmation. On HTTP 403, show the floor, shift or recipient restriction. On HTTP 409, refresh the current state. Provide explicit buttons as well as swipe. |
| Reviewer transfers work | `POST /v1/work/{id}/handoff` with `target` | Keep the original assignee and deadline until the selected recipient accepts. Show pending acceptance and the overdue flag independently. |

The app processes the assistant voice turn locally and sends the resulting typed action or data query. WebRTC carries a separate live session when a human needs live media. App-local context can answer from a scoped cache while the device is offline. Any uncertain operation keeps its pending state until a verified outcome arrives. Real-time requests and statuses use the same contract whether the guest uses voice, a button or chat.

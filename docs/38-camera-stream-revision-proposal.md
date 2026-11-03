# Camera transport revision after actual phone failures

Date: 2026-11-03. Status: **PROPOSED; implementation requires agreement.** The
current HTTP phone-control path remains FAIL. Neither earlier same-host browser
passes nor JPEG compression establishes delivery on the user's phone.

The user subsequently requested [WebRTC research](39-webrtc-research-and-decision.md)
before selecting this WSS proposal. Neither WSS nor WebRTC is approved for
production implementation by that research request.

## Requirement and preserved failure

The actual phone must display genuine Gazebo images, Arm, sustain held direction
input, Stop and Capture. Frame IDs must identify the actual displayed bytes. Keep
the 1-second frame-age gate, 0.45-second host command/challenge lease, native
robot watchdog, original renderer and existing motion authority. No auto-rearm,
queued movement or fallback after model/source/transport failure is permitted.

The [actual phone follow-up](research/2026-11-03-phone-followup/report.md) records
HTTP quality-80 drive rejection at 1.011 s. The subsequent genuine quality-50
phone test also FAILS: drive ages 1.098 and 1.024 s; Arm ages 1.163 and 1.041 s.
The host receives actions and rejects their stale evidence. This establishes
that the commands reach the backend; it does not establish every pointer-event
or native lifecycle behavior. `NOT_CONTROLLER` is a consequence of revoked
control, not a separate proof of a broken arrow button.

## Proposed method: separate bounded binary camera WebSocket

Reuse the project's actual FastAPI/Starlette server and the browser WebSocket
API, behind the existing HTTPS tunnel. Keep the existing control WebSocket
separate. This is **project-owned transport/orchestration**, not an AI method,
paper reproduction, learned tracker or an upstream complete streaming product.

The implementation would use the original Starlette `WebSocket.accept`,
`send_bytes`, `receive_json` and disconnect lifecycle. It would not implement the
WebSocket protocol in project Python. Actual source acquired before implementation:
`https://github.com/Kludex/starlette`, tag `1.10.0`, revision
`8aa828ceaff764a2e57932fb42fdf105a47c4c83`, BSD-3-Clause, local
`.upstream/starlette-1.10.0/`. Relevant original source:
`starlette/websockets.py`, `starlette/testclient.py`,
`tests/test_websockets.py::test_websocket_send_and_receive_bytes`.

[Starlette's official interface](https://starlette.dev/websockets/) supplies
binary transport. [Cloudflare's official documentation](https://developers.cloudflare.com/network/websockets/)
supports proxied WebSocket connections. Neither guarantees this application's
latency. The [browser API documentation](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket)
explicitly warns that native receive-side backpressure is absent. Therefore
unbounded producer push is not an acceptable implementation.

Current sequence:

```text
Gazebo -> host latest slot -> status travels -> phone GET -> latest JPEG response
       -> browser decode/paint -> frame ID in Arm/drive -> server age check
```

Proposed sequence:

```text
Gazebo -> host latest slot -> separate persistent camera WSS -> decode/paint
                          <- bounded receipt/disposal acknowledgements
Control WSS remains independent: Arm/drive(displayed ID)/Stop -> server age check
```

Persistent binary streaming may remove HTTP scheduling/setup overhead and allow a
bounded window to keep the downstream link occupied. It **does not remove
propagation delay or TCP head-of-line blocking**. The design is a testable
candidate, not proof that changing protocol alone solves the phone failure.

## Explicit ownership, capacities and temporal contract

| Boundary | Proposed capacity / policy | Failure / observability |
| --- | --- | --- |
| Original capture -> camera sender | One replaceable latest frame; no replay FIFO | Preserve source IDs/clocks; count replacements |
| Camera sender -> network | At most two issued, not-yet-acknowledged frames; maximum payload 4 MiB each; at most four admitted streams | Count bytes/in-flight frames; reject excess subscriptions |
| Network -> browser decode | One active decode and one replaceable pending frame | A disposed frame is acknowledged as superseded, never as painted |
| Browser -> server acknowledgements | Bounded issued-ID ledger; duplicate/unknown IDs cannot create credits | Count painted/superseded/failed results; validate schema and source session |
| Control intent -> existing control socket | Existing leased latest intent; camera never owns or renews motion | Independent Stop/disconnect/watchdog; no rearm after faults |

One binary message would contain a bounded metadata length, versioned JSON
metadata and genuine existing JPEG bytes. Metadata includes actual frame ID,
capture clock, source age at send and actual codec/dimensions. No simulator truth
or new identity label is introduced. Use one binary message so metadata cannot
accidentally be paired with another image.

Credits are returned only for issued IDs and explicit outcomes: painted,
superseded or decode-failed. Only a completed decode/paint can update the displayed
ID used for actions. Superseded frames do not establish visual evidence. Keep the
previous object URL alive until its replacement decodes. Do not relabel an older
paint with the newest status ID.

The application window bounds issued payloads; TCP/kernel/browser internal buffers
still exist and must be measured rather than claimed absent. Send waits and
unacknowledged frames have a deadline derived from the unchanged source-age
budget. Over-age delivery closes/fails the camera capability explicitly. No
implicit HTTP fallback, unlimited resend, catch-up replay or speculative larger
age budget is allowed. Slow-source, slow-network and slow-decode failures are
recorded separately. Camera loss requests Stop while the independent host/robot
lease remains the final bound if transport itself fails.

Admission uses the same valid paired cookie and same-origin checks as control.
Bound source/session identity to each connection generation. An old stream's
late close/ACK must not revoke or validate a newer stream. Closing camera never
automatically creates a new control authority.

## Traceability and staged implementation

1. Keep HTTP as an explicit historical comparison; introduce versioned opt-in
   `camera_ws_v1`. Unsupported profile/server fails rather than selecting HTTP.
2. Domain component owns credits, issued IDs, replacement counters, source-clock
   checks, deadlines and cancellation. It does not import FastAPI or render code.
3. Application service reads the existing immutable runtime JPEG records and
   exposes a subscription. A latest-value notifier has bounded capacity.
4. Starlette adapter performs binary sends/ACK receives. Control stays on its
   independent connection and execution thread; storage/model jobs cannot block it.
5. Browser adapter validates envelope, schedules bounded decode and acknowledges
   disposal/paint. Existing camera display and source/capture references reuse
   actual received IDs. English UI exposes transport failure and required-update
   states instead of only a generic Arm button.
6. Trace actual source capture -> selected bytes -> wire send -> browser receive
   -> decode/paint -> command creation -> server receipt/rejection -> native
   simulator result. Keep host/phone clock uncertainty explicit; server receipt
   age is authoritative. Do not infer one-way delay as half a single RTT.

## Acceptance before choosing the new default

- Run the real upstream binary example/test, then paired framework/project
  transport examples with original inputs. Preserve exact source/runtime hashes.
- Test malformed/oversize envelopes, unknown/duplicate ACK, slow decoder, withheld
  ACK, stalled send, source pause, disconnect/restart, cancellation races and
  connection limits. Assert bounded in-flight work and explicit overload failure.
- Test actual touch pointer down/hold/release and joystick independently of
  transport. Compare mouse and emulated touch; neither proves hardware touch.
- Through the real tunnel on this actual phone, run at least 20 held/Stop actions
  and 20 exact-frame captures over five minutes. Within that tested operating
  envelope, no required action may fail through stale evidence/authority. Verify
  real simulator displacement and stopping separately from accepted host commands.
- Report source rate, received/painted rate, capture-to-paint proxy, authoritative
  frame age at action receipt, command expiry, first rejection, replacements,
  in-flight bounds and time-window trends. The current 5 Hz capture offer rate
  is not a claim of 5 painted FPS; any performance target revision needs agreement.
- Test unchanged quality 80 and explicitly selected quality 50 separately. Do not
  inherit model/image-quality certificates or silently lower quality to pass.
- If the user's phone still cannot remain within the existing age/lease budget,
  the feature remains FAIL. Investigate a concrete next option such as a measured
  WebRTC deployment with actual NAT/TURN requirements; do not advertise that
  unimplemented option as an existing fix.

## Current evidence boundary

The original upstream binary test passes in a separate `.venv-transport` using
its actual source; the first `.venv-dev` attempt failed on missing `httpx2` and
is preserved. [Source/diagnostic manifest](research/2026-11-03-phone-followup/sources-and-evidence.json).
The camera protocol above is not implemented. Acquisition/inspection and a binary
framework component test cannot establish it. The active compression-only phone
experiment was stopped after its reported failure; the user's original Gazebo
session was preserved. Current code adds an explicit JPEG setting, actual encoding
provenance and specific rejection history only. The research/inspection artifacts
are under `runs/phone-control-followup-2026-11-03/`.

# Gazebo phone-control failure: stale selection across the tunnel

Date: 2026-11-03. The user reported a phone displaying real Gazebo RGB but unable
to drive or Capture, with `A fresh, timestamped displayed frame is required`.
**The short public-tunnel regression now passes in same-host Chromium. Physical
phone control and sustained Internet acceptance remain unqualified.**

## Diagnosis and executed path

The supplied terminal output shows host startup and accepted WebSockets. It does
not establish successful Arm, motion or Capture. The `.venv` warning simply says
`uv` selected the required `.venv-dev`; it does not explain stale evidence.

The live session inspected was `runs/gazebo/20261103-174345-7aa12dba`.
Read-only measurements used its existing Gazebo RGB and public HTTPS origin.
No Arm or drive was sent in that initial comparison. Host camera-age P95 was
335 ms; displayed capture-to-paint proxy P95 through the tunnel was 754 ms,
max 898 ms. An additional return trip can push that displayed frame beyond the
unchanged 1-second server gate. The screenshot proves a rejected phone operation;
it does not supply a complete physical-phone timing trace.

Old path: server captures → sends frame ID in status → status travels to client →
client asks for that earlier ID → request travels back → server retrieves that old
image → transfer/decode → client sends its ID back for Arm/Capture. The latest-only
mailbox bounded queue depth, but this extra metadata round trip aged the selected
image before its transfer began. UI readiness also checked the host's newest
camera, allowing an older displayed frame to leave Arm/Capture enabled.

Updated path: status triggers one HTTP read → at request arrival the existing
`/api/frame.jpg` endpoint selects its current latest frame → actual response
`X-Frame-Id` and `X-Captured-At` follow those bytes through decode → subsequent
operations use that actual displayed ID. Explicit `?id=` reads remain unchanged
for immutable evidence/model consumers. One active read and one replaceable pending
trigger remain; no frame FIFO or cancellation-on-every-status was introduced.
No renderer, model, clock or capture identity is substituted.

The API now exposes its actual `camera.max_age_s`. Client preflight compares the
displayed capture clock with the host status capture/age plus elapsed monotonic
client time; it does not compare the phone's wall clock to the host clock. It is
only a lower-bound estimate because status delivery has latency. The host remains
authoritative on arrival. Arm/drive/Capture reject locally known stale evidence;
UI explains a stale displayed image. Missing host freshness configuration fails
closed. This requires restarting an older host and reconnecting, not rebuilding
the native launcher APK.

Server warnings now record `frame_rejected code=STALE_FRAME`, actual source age,
configured maximum and verification status. WebSocket rejections record action
and code. Tokens, challenges, cookies and complete payloads are not logged.
The one-second image freshness gate, 0.45-second command lease/challenge and
independent stop mechanisms were not relaxed.

## Actual measurements and scope

![Capture-to-paint comparison from actual browser records](age-comparison.png)

| Run | Paints | Paint-age p50 / p95 / max, ms | Result |
| --- | --- | --- | --- |
| Original local, read-only | 75 | 175 / 283 / 314 | Camera delivered |
| Original public, read-only | 53 | 591 / 754 / 898 | No movement attempted |
| Revised public, 5 short pulses | 88 | 458 / 554 / 811 | 5 Arm/Stop cycles; 5/5 Capture HTTP 201; no WS error |
| Revised public repeat | See summary | 462 / 614 / 637 | 5 cycles; 5/5 Capture HTTP 201; no WS error |
| Revised public 4-second Forward hold | See raw held run | Separate movement check | 67 nonzero command statuses; Stop; Capture HTTP 201; no WS error |

These are sequential short runs through separate temporary tunnel connections,
not a randomized paired transport benchmark. They do not establish a universal
latency gain, long-duration reliability, physical phone FPS or robot performance.
Paint is the existing decode/two-animation-frame proxy, not a display sensor.
Detailed counts/quantiles are in [summary.json](summary.json).

The revised app used an isolated store/port 18082 and an owned temporary tunnel,
reading the existing genuine Gazebo relay on 18767. No substitute renderer,
AI worker, paid API or additional simulation container was started. A separate
native ROS `GetModelState` query was used only for evaluation, never supplied to
control or vision. In the held run the world position changed from
`[-0.03759, -0.00065, -0.00899]` to `[0.02845, 0.00640, -0.00921]` m:
**0.0664 m displacement**. This establishes actual simulator movement for that
input; it is not a speed/direction quality qualification. The repeated short
pulses produced only about 7.7 mm net world displacement; those transient results
remain in the raw record and must not be described as accurate distance control.

![Actual revised public-tunnel Chromium console](browser-public.png)

## Verification and trace

- Actual sources: `web/src/useRobot.ts`, `latestFrame.ts`, `DrivePad.tsx`,
  `ConsoleTools.tsx`, `teach_and_find/mobile/runtime.py` and `api.py`.
- 184 Python tests, 22 browser tests, frontend typecheck/build and Python package
  build pass. The two new browser cases preserve a deliberately expired metadata
  ID and an old displayed timestamp while the host camera stays fresh. They
  verify latest-at-read identity, capture, and local rejection; their injected
  transport fixtures are labeled and are not physical-phone evidence.
- Live scripts/records are under `runs/phone-control-audit-2026-11-03/`:
  `probe.mjs`/`probe.json`, `verify.mjs`/`verify.json`, repeat and held variants,
  build/test logs and source hashes. The initial probe syntax error and a Python
  command launched outside the NumPy environment are retained failures; the
  actual subsequent commands used Node and `.venv-dev` respectively.
- The user-owned session on 18081 was left running. Only the owned test app on
  18082 and its specific tunnel were stopped; no Docker container was removed.
  No API key or pairing credential is included in this report.

## Apply to the user's running session

The existing Python process retains its old imported code. In its terminal:

```bash
# Ctrl+C stops the current make phone-gazebo session using its own cleanup.
make app-build
make phone-gazebo
```

Use the newly printed URL and pairing code in the app, then reconnect. The server
now loads the new freshness contract and the host serves the rebuilt frontend.
No `--active`, GPU or APK rebuild is needed. If the physical phone still fails,
retain the new age/action rejection logs and measure that phone route; do not
weaken the age/lease gate to conceal an insufficient network path.

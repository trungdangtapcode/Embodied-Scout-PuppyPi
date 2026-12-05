# Physical connection recovery and retained camera presentation

Date: 2026-11-12. Status: real Pi zero-only recovery subset executed;
physical-phone retry and meaningful body translation remain OPEN / FAIL.

## Later explicit user revision: 2.5-second acceptance profile

The first phone retry after recovery still failed. Actual Android diagnostics
recorded `STALE_CONTROL` on Arm and `DISPLAYED_FRAME_EXPIRED`, despite subsequent
painted-age samples around 691–791 ms. These later samples do not establish the
age at rejection. The user then explicitly requested a 2–3 second window and
said sub-1500 ms monitoring was acceptable. This updates the earlier contract
below; the prior one-second/450 ms acceptance limits are historical.

The deployed physical profile now explicitly uses `--control-window-s 2.5` and
`--frame-max-age-s 2.5`; `make pi-console` persists this via
`PI_CONTROL_WINDOW_S=2.5`. Browser Arm/status patience and camera-transfer budget
follow the advertised host window. The bounded challenge ring scales with this
window so ordinary snapshot churn does not evict challenges prematurely.
The movement ACK budget remains 250 ms, motion lease 450 ms and Pi watchdog
300 ms. Accepting older visual/control evidence is an explicit user-approved
tradeoff, not a claim of lower latency. It can admit an intent/image older than
the former profile; this is not certified collision-safe teleoperation.

Actual live `/api/state` verified challenge and image windows both 2.5 seconds,
lease 0.45 seconds, no control fault and `ready=true`. No new motion was sent.
See `phone-retry-recovery-fail-diagnostics.json` and `window-2500-live-state.json`
in the ignored run directory. Phone acceptance is pending again.
The earlier code passed 294 Python, eight scheduler and 77 browser checks plus
package/frontend builds. The later window revision passed frontend build and
targeted lint; that full suite has not been repeated after this final revision.

## Counterexample and measured scope

The user's `image10.png` and `image11.png` show separate failures: intermittent
host disconnection, and a live camera with a latched physical ACK timeout. These
private screenshots remain ignored and preserved. Splitting command and camera
SSH connections did not eliminate the failure. Earlier short successful Stop
probes did not establish sustained phone operation.

### November 19 actual Android recurrence

In the November 19 physical session, the host received actual Pi camera frames
and a zero preflight acknowledgement. During the Android trial a +1.2 cm/s
intent reached the host. Six heartbeats were admitted without a matching adapter
ACK. At 07:04:39.641 UTC the host latched `TimeoutError`; the next drive was
rejected because authority had already been revoked. Timestamped phone status
was still arriving. Later zero-only recovery got `ConnectionRefusedError`.
At inspection, the Pi SSH entry port 2222 and both forwarded relay ports
18769/18771 had no listeners. The host console on 18082 was still reachable.
The advancing age of a previously rendered frame did not indicate a live Pi.

These observations confirm the failure boundary between the host and Pi and
subsequent loss of both forwards. They do not establish which remote event
closed SSH, whether the unacknowledged command reached the Pi or whether the
robot physically moved or stopped. The split masters have the same upstream
SSH entry point. The operating phone-to-Pi path remains **FAIL**. A new APK
does not restore the Pi's transport. Raw diagnostics remain in
`runs/2026-11-19-physical-live/`.

After the user restored SSH, the same Pi relay was reachable. Its log showed one
+1.2 cm/s publication and subsequent zero publications in the fault sequence.
This adds native publication evidence, not an observed body displacement or a
matching host acknowledgement for that earlier movement. Both forwards were
restored and the current console's zero-only recovery succeeded. Host polling
observed readiness after 1.036 s. The same public URL returned a fresh frame.
No nonzero command was sent during restoration. A new sustained Android
driving result is still pending.

Actual zero-command measurements over the existing Pi relay:

| Actual diagnostic sample | ACKs | Median | P95 | Maximum | Above 250 ms |
|---|---:|---:|---:|---:|---:|
| App stopped; command socket only | 30/30 | 114 ms | Not reported | 299 ms | 1 |
| Concurrent actual camera; separate SSH masters | 60/60 | 157 ms | 180 ms | 483 ms | 1 |

Raw artifacts: `runs/2026-11-12-pi-deploy/zero-recovery-rtt.json` and
`zero-camera-load-rtt.json`. Diagnostic zero commands used a two-second socket
budget. No nonzero action was sent. These samples establish latency excursions
beyond the production movement ACK deadline, not bandwidth saturation or a
complete causal explanation of the user's phone failure. They are host–Pi
measurements; phone–tunnel time is additional and not measured here.

## User-requested recovery revision

The user requested more forgiving recovery and stable presentation. This revision
changes recovery/monitoring lifecycle, not the vendor locomotion algorithm:

1. A nonzero command still has the 250 ms ACK deadline. The 300 ms Pi watchdog,
   450 ms host lease/challenge, one-second displayed-source age, physical limits
   and commissioning burst remain unchanged. A timeout revokes authority;
   held motion is never retried or resumed automatically.
2. Waiting for a **zero-only** ACK uses the existing two-second relay I/O budget.
   New connection setup also has a two-second budget; total setup plus receipt
   can therefore take approximately four seconds, not two seconds end-to-end.
   A zero receipt never clears a previously latched fault on its own.
3. Authenticated `POST /api/control/recover` revokes all authority, cancels search
   and admits one recovery request. Duplicate pending requests coalesce. The
   existing command worker exclusively closes/replaces its connection and runs
   the genuine zero preflight. There is no parallel command sender, motion queue,
   automatic retry loop or automatic Arm.
4. Successful zero receipt clears the transport fault and records recovery success,
   ACK time and zero-command state. Camera freshness is independently required
   before explicit new Arm. An ACK means adapter acceptance, not measured stopping.
   Failed recovery retains the original fault timestamp, reports its own failure
   and keeps Arm disabled. Another attempt requires another explicit user action.
5. Browser status silence still revokes local motion authority after one second;
   the monitor socket is closed only after five seconds of silence. Its clock
   starts again at WebSocket open instead of including handshake time. This
   prevents rapid monitor teardown while preserving movement admission limits.
6. Camera reader ownership follows pairing, not every status-online transition.
   Transfers remain bounded (two active and one replaceable trigger). The last
   image/URL remains during transfer failure or disconnection, labeled as a last
   image with its original identity and increasing age. New metadata never makes
   old pixels fresh. Sign-out still closes readers and releases URLs.

## Trace and acceptance

Requirement → authenticated app recovery button → runtime single command worker
→ `RelayRobot.recover_control` → actual `RemotePuppyPiClient.stop_motion` → SSH
18771 → deployed ROS 1 relay → native vendor zero publication → actual ACK →
unarmed recovered UI. No new learned method or controller is claimed.

An isolated app used the actual Pi camera and command sockets. Its warmed REAL
command socket was deliberately shut down, causing the genuine runtime transport
failure. Chromium showed disabled Arm and the physical fault. Clicking Recover
received a real Pi zero ACK, cleared the fault and remained unarmed. A deliberate
1.7-second browser offline period retained a decoded image and disabled Arm;
after reconnection a new source image arrived. No synthetic camera, fake ACK,
nonzero action, GPU or paid API was used.

Artifacts: `recovery_app.py`, `recovery_browser.mjs`, `recovery-browser.json`,
`recovery-before.png`, `recovery-after.png`, `recovery-after-667.png` and
`recovery-offline-retained.png`, under `runs/2026-11-12-pi-deploy/`.
This bounded fault injection validates recovery wiring and presentation, not
sustained phone networking, tracking, physical stopping or body travel.

A subsequent actual public HTTP/2-tunnel Chromium run lasted 36.268 seconds:
469 status messages, one socket and no observed disconnect during the run,
147 camera paints (4.05 display FPS), largest paint gap 967 ms. Ten explicit
Stop gestures all received newly observed zero ACKs; observation took 251–630 ms
including browser action and HTTP polling. This is not a physical stopping-time
measurement or pure command-network latency. No control fault was recorded;
the final state was disarmed, fresh camera and `ready=true`. See
`recovery-public.json`, `recovery_public.mjs` and `recovery-public-900.png` in the
same ignored run directory. The production host was restored with the existing
tunnel/token, all AI workers off and no APK change. It remains running for the
user's next phone trial; do not send further probe Stops during that trial.

The user's prior stepping-without-translation result remains FAIL. Nonzero ACK
timeouts can still occur during latency excursions: this repair supplies safe
recovery, not a claim that the network is now jitter-free. Changing the movement
deadline or wire protocol requires a separate stale-command analysis and an
agreed revision; simply increasing that deadline is not this implementation.

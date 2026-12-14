# Room exploration request in Scout

**The robot did not explore the full room.** Both requests ended at the
30-call target limit. All 60 converted commands requested turns with zero
forward speed. The farthest sampled body position was 52.3 cm from the
starting position in a 6 × 5 m Gazebo room. Room coverage is unknown.

The operator asked to send a signal, check the result and capture the app.
This test exercised **Missions → Waypoints → Run VLA** with a concurrent
**Memory → 3D World** stream. The [mission settings](mission.png) label
automatic room exploration as unavailable. The [95% goal](../../87-exploration-settings.md)
is a stored preference. No room planner or coverage evaluator ran.

## What the browser sent

> Explore the entire room. Look around, visit all accessible areas, and stop when you have seen the whole room.

Playwright Chromium paired with a private production web build. It opened
a new map, started streaming, waited for two integrated frames and entered
the instruction. Each click issued one `POST /api/waypoints/follow` with an
HTTP 200 response. That response acknowledged the start of work. The
terminal Follow reason in both runs was `vla_target_limit`, with
`stop_flag=false`. The global limit was 500, the limit for a single target
was 30, the time limit was 600 seconds and the call rate cap was 2 Hz.

[Before sending](instruction.png) · [During a turn](turning.png) ·
[Last inference](end.png) · [Zero acknowledged in Drive](acknowledged.png)

The last inference screenshot still shows the previous Stop VLA control.
The terminal API response and the later Drive state agree that motion
ended. A proposed waypoint plot alone cannot verify actuation.

## What changed

| Observation | Slow camera | Faster camera |
| --- | ---: | ---: |
| Configured camera rate | 1.5 Hz | 10 Hz |
| Injected drops | Every fifth frame | None |
| Camera omissions / callbacks between baseline and settled state | 13 / 66 | 0 / 339 |
| Signal to observed Follow end | 41.55 s | 42.81 s |
| Distinct input frame IDs / inferences | 30 / 30 | 30 / 30 |
| Median app inference round trip | 1,377 ms | 1,438 ms |
| Median reported server latency | 176 ms | 182 ms |
| Proposed left / right turns | 16 / 14 | 17 / 13 |
| Proposed forward or reverse commands | 0 | 0 |
| Sampled body displacement at rest | 46.5 cm | 52.3 cm |
| Maximum sampled distance from start | 48.0 cm | 52.3 cm |
| Net heading change | +78.6° | +112.0° |
| ARTDECO integrated / submitted | 40 / 49 | 60 / 60 |
| Initial tracker misses / final lost frames | 10 / 9 | 1 / 0 |
| Keyframes / Gaussians | 22 / 138,252 | 30 / 187,956 |

Mapping ran across warmup, Follow and the short interval before Pause
with a 4 Hz stream cap. The tracker increments its miss count before
attempting relocalization, so one miss in each run was recovered. The
receipts count final integration outcomes. These two runs do not isolate a
causal effect of camera rate because the drop setting also changed.

The read-only body samples came from Gazebo ModelStates through
`/api/state` with `poseFresh=true`. Distances use the first and settled
world XY positions, with the maximum taken over 369 and 385 samples
respectively. The body shifted while turning. Displacement differs from
cumulative travel. The first independent high-rate probe ended at 40 s,
before Follow finished. Both runs use the same complete status sampling
path for the comparison. No simulator pose was sent to LightNav or ARTDECO.

## What the map shows

[Slow camera](slow-map.png) · [Faster camera](map.png) ·
[3D orbit](orbit.png) · [Rendered view](render.png)

![Scout top-down view after pausing the faster-camera run](map.png)

The rendered view's **Coverage 100%** describes the fraction of pixels in
that view with inverse depth above 0.001. See
[`gpu_worker.py`](../../../teach_and_find/world_model/gpu_worker.py).
It cannot establish the proportion of the room observed. The top-down
display is a preview. Its point count, proposed frontiers and the fraction
of uploaded images integrated cannot measure full-room coverage either.

The [LightNav transport](../../../teach_and_find/inference/lightnav.py)
opens a WebSocket, logs in, resets the camera to pinhole and sends
`next` with sequence 1, one current JPEG and the instruction on every call.
The host [Follow loop](../../../teach_and_find/waypoints.py) converts
ten returned robot-local poses into normalized commands. It receives
neither an exploration target from the map nor a completion verdict.
The model has no cross-call visual history on this route. Increasing the
budget alone supplies none of those inputs.

## Independent movement checks

1. In a new 10 Hz simulation the browser saved a three-call target limit
   and submitted “Move straight forward. Do not turn.” LightNav returned a
   curved path ending at x = 0.721 m, y = 0.402 m and yaw = 0.525 rad.
   The converter requested forward 0.803 and turn 0.394. The
   [joystick gate](../../../teach_and_find/control.py) accepts normalized
   turn values of −1, 0 or +1. It rejected the first command with
   [INVALID_MOTION](rejected.png). The SDK command counter stayed at zero.
   The UI says “Capture failed” even though the input and prediction exist.
   This is a separate integration issue. The 60 exploration turns had
   valid values and did not encounter this rejection.
2. After the rejected run, the map stayed paused. Chromium used Drive on
   the same simulated robot, armed, held [Forward](manual.png) for 1,486 ms,
   released and pressed [STOP](stopped.png). The host requested 15 cm/s.
   Body displacement projected onto the start heading was 19.17 cm.
   Drive confirmed zero and disarmed. This qualifies one manual movement
   in Gazebo. No physical PuppyPi participated.

## Reproduction and evidence

The run date is 2026-12-15 in Tokyo. The [audit data](evidence.json)
records UTC times, session IDs, job IDs, source hashes, measured positions
and counts. This was a dirty checkout based on `9036b95`. The local
evidence directory is `runs/room-signal-UK0cyYhU/`. It contains the
pre-run charter, browser scripts, `trial1` and `trial3` for exploration,
`forward` and `manual` for the two diagnostics, and the original failures.
Each numbered JPEG in `inputs/` was retrieved from the exact job image
endpoint and verified against its recorded SHA-256. Each matching JSON
includes ten waypoints, raw tokens and frame identity. The paired
`commands.log` records the proposed drive values before validation.

The simulator ran `scripts/gazebo_session.py run` with
`hiwonder_sdk_qemu_v1`, `joystick-autogait`, `furnished_room_v1`, app
port 18093 and relay 18794. The host control window, command lease and
frame age arguments were 4 seconds. The separate native simulator profile
retained its own values. Chromium used CPU rendering. The private GPU
services on an RTX PRO 6000 Blackwell used SSH port 2224 and loopback
forwards 18589 for LightNav and 18588 for ARTDECO.

| Component | Identity used for the diagnostic |
| --- | --- |
| [LightNav source checkout](https://github.com/lightorigins/LightNav-0.5) | `56fceb8ee07b0cdbc46230719829bf0813a7fe33` |
| Worker | `lightnav-serve --model_path /model --task vlnce --backend hf`, checkpoint directory `1e850805d8a4512e06a01a2492b477ab88ff942c` |
| LightNav image | `sha256:46dc35a6a8e7f33b2368367260a787954b85df2dd86c4e6aab661f02aa4eca2b` |
| [ARTDECO source checkout](https://github.com/InternRobotics/ARTDECO) | `bb654395826e50ac9e4671682d901377115a24ce` |
| ARTDECO diagnostic image | `sha256:67528cf5422227e0c5b72399f5b07ed4c8c3262a777007164635b8e9eec994a6` |

The first screenshot script timed out looking for Snap to robot before
opening 3DGS View. A second browser verified the same paused session
`8ef8e430ee` and captured its render without issuing motion. A separate
10 Hz browser attempt timed out before the camera appeared and sent no
instruction. The next browser waited up to 30 seconds for the initial
image and completed the run. That change only affected the test wait.
The diagnostic launchers were stopped. Container, network and port checks
found no matching test resources. The operator sessions were left alone.

**Open work.** Agree on a controller-specific conversion for partial
turns, then repeat the direct instruction and compare requested and measured
motion. Separately define the source of free and unknown space, reachable
targets, coverage denominator, navigation policy and completion test before
claiming autonomous room exploration.

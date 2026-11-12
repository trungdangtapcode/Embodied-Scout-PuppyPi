# MiniCPM snapshot query comparison on a retained Gazebo frame

Date: 2026-11-11. The operator asked which queries had run and how the model
responded to a cube. This comparison uses the original MiniCPM-RobotTrack
agent and checkpoints on CPU, with original FP32 SigLIP. It does not use CUDA,
actuate the robot, restart the app or change the supported worker.

## Earlier app requests

Every one of the six warm [INT8 app requests](../2026-11-11-siglip-int8-app/report.md)
used `Follow the target person and keep a safe distance.` The camera image
changed and the scene contained no person. The forward values below are
proposals in the worker response. The motion command stayed zero.

| Frame sequence | Proposed forward (m/s) | Last waypoint x (m) | Model step (ms) |
|---:|---:|---:|---:|
| 743 | 0.476 | 0.218 | 171 |
| 750 | 0.471 | 0.212 | 156 |
| 758 | 0.426 | 0.163 | 166 |
| 766 | 0.473 | 0.205 | 169 |
| 773 | 0.460 | 0.171 | 154 |
| 781 | 0.582 | 0.266 | 167 |

The [camera-first video](../../design/2026-11-11-waypoint-camera/report.md)
used the same text on another frame and produced a 0.573 m/s forward proposal.
The earlier agent-only two-image experiment also used the same text. None of
those runs had compared cube queries.

## Same-image CPU comparison

All rows below use frame `8f01509e-1473-4ab3-8ad6-21c615af4a40:781`, the
actual app JPEG retained as `runs/2026-11-11-siglip-int8-app/probe-6.jpg`.
SHA-256 `335788d77b0b8815c1853f755938c64f0850c124668e3d5b257087c4dfa48f1d`.
The frame contains a blue cube on the left and an orange cube near the center.
The original snapshot history resets on each request. Each row returned eight
waypoints. The person query was repeated last with identical waypoints.

| Exact query | Proposed forward (m/s) | Last waypoint forward (cm) | Last waypoint left (cm) |
|---|---:|---:|---:|
| `Follow the target person and keep a safe distance.` | 0.575 | 25.4 | 3.1 |
| `Follow the cube` | 0.632 | 30.5 | 4.0 |
| `Follow the blue cube` | 0.627 | 29.5 | 3.4 |
| `Follow the orange cube` | 0.627 | 30.3 | 4.3 |

[Input image and robot-local path comparison](same-frame-query-paths.png).
The blue and orange paths differ by at most **1.21 cm** in XY at corresponding
waypoint indices. The requests changed the numeric predictions, but the test
does not establish selection of the named cube. It is one frame with no
ground-truth trajectories and no closed-loop following evaluation.

## Why the person request still produced forward motion

The executed agent conditions its trajectory head on RGB features and the
text query. Its `step()` output contains waypoint triples and a velocity
computed by the original direct controller. This path exposes no explicit
target-present verdict and does not gate the conversion on such a verdict.
For example, the original CPU person response has `x = 0.05751 m` at index 1.
The controller divides by `1 × 0.1 s` to obtain the forward proposal of
`0.5751 m/s`. It is a model prediction even on a scene where the requested
person is absent. The same behavior in original FP32 SigLIP shows that INT8
is unnecessary for this counterexample. The underlying learned reason for
that prediction is undetermined. [Pinned agent step](https://github.com/OpenBMB/MiniCPM-Robot/blob/f666593066641d2c0cef06bc17bfb1e954547674/MiniCPM-RobotTrack/realworld/sample/http_minicpm_robot_track_server.py#L591)

The CPU-only reproducer, exact raw outputs and plotting script are in
`runs/2026-11-11-waypoint-query-check/`. The raw result SHA-256 is
`0308d92f7a252caf2b5fdb47037664e14058f2c1c18303cc4d25112e8aa89cc1`.

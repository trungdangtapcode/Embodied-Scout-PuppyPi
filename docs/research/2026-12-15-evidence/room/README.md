# LightNav room experiments

Start with the [PDF](../../2026-12-15-room-navigation-study/brief.pdf),
[report](../../2026-12-15-room-navigation-study/report.md) or the
[print source](brief.html). The print source uses a relative base URL so the
figures resolve after checkout. This is a historical snapshot of a Gazebo study.
No physical robot or live model is required to read the files.

## Follow one rejection through the system

1. Read the [actual prompt, input identity and ten poses](mission/forward/inputs/01.json)
   and inspect the [source JPEG](mission/forward/inputs/01.jpg).
2. Compare the [browser result](mission/forward/result.json) with the
   [Follow transitions](mission/forward/follow.jsonl) and the
   [simulator body samples](mission/forward/poses.jsonl). A prediction,
   an accepted command and a measured displacement are different quantities.
3. Compare [manual input](mission/manual/result.json), the
   [replayed prediction](comparison/replay-original.json) and the
   [stock retry](comparison/livebase/result.json).
4. The [first instrumentation attempt](comparison/both1/result.json)
   still rejected the command. Compare [both axes](comparison/both2/result.json)
   and [turn alone](comparison/turn1/result.json). These branches are isolated
   diagnostics. The corresponding compressed patches sit in
   [the joystick directory](comparison/joystick/).

## Reconstruct the study

| Question | Paths |
| --- | --- |
| Which scenarios were planned? | [First charter](mission/charter.md), [comparison charter](comparison/charter.md), [research plan](comparison/research-plan.md) |
| What did the original mission do? | [Slow trial](mission/trial1/result.json), [camera failure](mission/trial2/result.json), [faster trial](mission/trial3/result.json) |
| Which frames entered the policy? | The 81 job JSON/JPEG pairs under `mission` and `comparison` were sampled for inference. They are not a camera recording. |
| What changed with history? | [Query plan](paired/paired-plan.json), [wire replies](paired/paired-results.jsonl), [paired analysis](paired/paired-analysis.json), [selected turn frame](paired/0129.jpg) and [walk frame](paired/0202.jpg) |
| What was timed? | [Transport observations](transport/latency.jsonl), [paced remote test](transport/remote-paced.jsonl) and [pipe trial](transport/pipe.jsonl) |
| How did the map tests differ? | [Ten grids evaluated at two scales](grids/validated.json), [A* review](grids/astar-review.json), [launch parameters](protocol/grids/verify_launch.py), [original ROS probe](protocol/grids/launch/frontier_probe.cpp) |

The [manifest](manifest.json) identifies exact original paths and duplicate
browser harnesses. The protocols are grouped by responsibility. Their original
imports, hard-coded lab paths and environment variables describe the trial.
Do not launch those frozen scripts as product services. Use the
[hosted scenario guide](../../../../tests/acceptance/world_model/README.md)
for current runs. The comparison used different coordinate origins and ROS
settings during investigation. Keep `initial`, `origin` and `launch` separate.

Run `python3 -m scripts.experiments.evidence.verify` from the project root.
The check matches job hashes, prediction endpoints, wire order and grid inputs
to the report. It does not rerun inference, SLAM or path planning. The
[paired experiment](paired/) includes the 26 distinct frames on which the
policy was queried. The plan records the hashes and timestamps of all 128
selected frames. Use `--sources` on the lab machine to check the other inputs
as well. Full temporal streams, weights and running services remain external.
Room completion and physical behavior remain unverified.

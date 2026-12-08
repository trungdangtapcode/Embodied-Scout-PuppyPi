# LightNav-0.5 with duplicated versus captured frames

Repeating the final image 64 times was enough to reproduce the behavior
of the 64-frame native clip for all three tested commands. The model
stopped on the forward and reverse requests and still turned on the
right-turn request. A change in pixel values over time was unnecessary
for this behavior on this input.

## Controlled inputs

All four conditions ended with the exact same RGB pixels and used the
same `vlnce` profile, pinhole camera and checkpoint body. The native clip
came from the 10 Hz Gazebo capture in the earlier WebSocket audit. The
duplicate conditions replayed the final image as separate observations
at consecutive model frame indices. Those observations are a controlled
input for this experiment.
[Native capture and previous output](../2026-12-08-lightnav05-wire-audit/report.md).

| Condition | Observations | Distinct RGB hashes | Packing observed for reverse |
| --- | ---: | ---: | --- |
| Single final image | 1 | 1 | One group, automatically padded as `[0, 0]`, one label at 0.0 s |
| Two copies of final image | 2 | 1 | One group, `[0, 1]`, one label at 0.1 s |
| 64 copies of final image | 64 | 1 | Four groups, 23 time labels, 1,065 prompt tokens |
| 64 consecutive Gazebo frames | 64 | 29 | Same groups, labels and prompt length as the 64 copies |

The upstream SlowFast sampler duplicates the last index when a group
has an odd frame count. Padding the single input to one pair yields a
different sequence and temporal prompt from sending 64 observations.
[Original packing code](https://github.com/lightorigins/LightNav-0.5/blob/56fceb8ee07b0cdbc46230719829bf0813a7fe33/src/lightnav/slowfast.py#L201-L228).

## Model output

| Exact query | One image | Two copies | 64 copies | 64 captured frames |
| --- | --- | --- | --- | --- |
| `Move straight backward. Do not turn.` | 149.15° right in place | 144.10° right, slight positive translation | Stop | Stop |
| `Move straight forward. Do not turn.` | End waypoint +108.73 cm forward off the initial pose, yaw +14.68° | Same trajectory | Stop | Stop |
| `Turn right in place without moving forward or backward.` | 116.80° right in place | Same trajectory | 149.15° right in place | Same trajectory |

![Predicted translation and heading for all four inputs](repeat-frame-waypoints.png)

Each 64-observation result matched the other 64-observation condition
exactly in generated tokens and waypoints. For forward and reverse,
the model produced `<pwait>` and the exact decoder Stop tuple
`[69, 178, 56]`. For turning right, it generated `<rotr>` and nonzero yaw.
The finding is specific to this image and these commands. The test does
not isolate the effect of prompt length, relative timestamps, pooling or
repeated visual tokens within the change from one to 64 observations.

## Execution evidence

The pinned author's source and original BF16 checkpoint ran in an
isolated container on the remote RTX PRO 6000 Blackwell via SSH 2222.
The harness used the original HF SDPA agent, SlowFast packing and
waypoint serializer. It ran all 12 cases twice, reversing the order of
the histories in the second round. The generated tokens, waypoint values,
Stop flags and pointing outputs matched across rounds. No movement
commands reached a robot or simulator. The container was removed.
[Raw evidence and frame hashes](evidence.json).

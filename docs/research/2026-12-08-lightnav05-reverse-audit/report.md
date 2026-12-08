# LightNav-0.5 reverse command and waypoint audit

**No reverse in 20 reverse-command predictions.** Five instructions were
tested under both checkpoint tasks (`vlnce` and `tracking`) with one
Gazebo image and with 64 observations. Each pair used the same final
RGB image. The 64 captures came from the earlier native 10 Hz experiment.
The same official BF16 checkpoint and unmodified upstream agent ran on
the remote Blackwell GPU. [Capture provenance and previous run](../2026-12-08-lightnav05-video-context/report.md).

## Prediction outcomes

| Exact command | Navigation, 1 / 64 observations | Tracking, 1 / 64 observations |
| --- | --- | --- |
| Move straight backward. Do not turn. | Right turn / Hold | Right turn / Hold |
| Reverse straight back 20 centimeters, then stop. Keep facing the same direction. | Left turn / Right turn | Left turn / Hold |
| Back away from the coffee table. Keep the table in front of you and do not turn around. | Right turn / Right turn | Left turn / Hold |
| Back up slowly in a straight line while keeping your current heading. | Right turn with slight forward drift / Hold | Right turn / Hold |
| Drive straight in reverse with negative forward velocity and zero yaw. | Left turn / Hold | Left turn / Hold |

Twelve predictions had nonzero yaw and eight held. None of the 200
waypoint transitions had a negative longitudinal step in the robot's
instantaneous body frame. For the one reverse result with translation,
the sum of local longitudinal increments was **+0.76 cm** and final yaw
was **−144.1°**. None of the 20 results obeyed the reverse instruction.

Three control commands (forward, turn right, stop) in each combination
added 12 calls. Forward yielded +1.09 m and +1.17 m along the initial
forward axis with one RGB frame and held in both 64-observation conditions.
The one-frame stop control again elicited a turn. These results show that
history in this scene can suppress a valid forward instruction as well as
a spurious turn on Stop.

## Decoder cross-check

The upstream publishes cumulative `(forward_m, lateral_m, yaw_rad)`
poses relative to the beginning of the one-second chunk. Its own
`diff_from_abs` recovered the local movement for each 0.1 s step, accounting
for the changing heading. For every non-stop prediction, the upstream
RVQ decoding of the generated action codes exactly matched the serialized
waypoints. For the stop predictions, the detected stop code tuple
`[69, 178, 56]` was explicitly zeroed by the upstream agent.
[Upstream frame convention](https://github.com/lightorigins/LightNav-0.5/blob/56fceb8ee07b0cdbc46230719829bf0813a7fe33/src/lightnav/traj_vocab.py#L44-L66),
[upstream Stop handling](https://github.com/lightorigins/LightNav-0.5/blob/56fceb8ee07b0cdbc46230719829bf0813a7fe33/src/lightnav/agent.py#L82-L92).

A separate decoder-only diagnostic scanned the coarse codebook with the
other two indices held at zero. The tuple `[105, 0, 0]` decoded to **−37.4 cm**
with **+0.4°** yaw in the navigation profile, with negative longitudinal
movement on every step. The model did not choose this tuple for any query.
This confirms that the action space can represent reverse. The observed
failure is upstream model action selection under these inputs. One room
and five phrasings cannot establish performance on all scenes or prompts.

## Independent sign and scale check

Downloaded and verified 11 decoder files from the pinned checkpoint.
Locally on CPU, the original `decode_prediction` and `prediction_payload`
reproduced the recorded waypoint arrays, Stop flag, pointing fields, and
visibility for all 32 archived generation results. This replay starts
from the recorded text tokens and uses no model weights or GPU inference.

In the released `prior_se2_diff` representation, a token index selects a
codeword. The sum of the three vectors is divided by the Jacobian weights
to recover signed normalized step values. The decoder multiplies both
translation components by `v_max × dt` and yaw by `w_max × dt` before
composing the poses. The scale factors are positive and the transform
preserves zero. There is no offset, min-max remapping, or clamp in the
trajectory conversion. The image-point bins are a separate field.
[Upstream scale implementation](https://github.com/lightorigins/LightNav-0.5/blob/56fceb8ee07b0cdbc46230719829bf0813a7fe33/src/lightnav/traj_vocab.py#L131-L153).

| Navigation case | Normalized first forward step | First forward step after decoding |
| --- | ---: | ---: |
| Original reverse query, one frame, codes `[4, 11, 4]` | 0 | 0 cm |
| Original reverse query, 64 frames, explicit Stop tuple | −0.0002463 before Stop handling | 0 cm |
| Decoder-only reverse tuple `[105, 0, 0]` | −0.8360484 | −12.7079 cm |

Navigation uses `v_max × dt = 1.52 × 0.1 = 0.152 m` for a unit step.
Tracking uses `0.375 m`. The tiny residual in the explicit Stop tuple
is expected because its learned codeword sum is only approximately zero.
The upstream agent recognizes the tuple and emits an exactly stationary
trajectory. The [scale-check evidence](scale-check.json) retains the
checkpoint file hashes, step values, and replay result.

The [evidence](evidence.json) includes the 32 inference results, task
embodiment priors, token strings, codebook output before Stop handling,
serialized waypoints, local deltas, and decoder-only results. The isolated
container used the verified cached image and checkpoint. It was removed
after the run. No command went to Gazebo or physical robot actuators.

# LightNav-0.5 with one RGB frame and 64-frame history

The first GPU trial mostly supplied one image per query. Its two-observation
probe reused a still image. This audit supplies consecutive observations and
repeats each query with the final image alone. The 64-frame condition honored
both stop queries in the empty Gazebo scene. Straight reverse remained
**FAIL** and an absent person description still produced false visibility.
[Earlier GPU trial](../2026-12-08-lightnav05-gpu-trial/report.md).

## What reached the model

- A pair used identical text, task, pinhole camera setting, checkpoint body
  prompt, and final decoded RGB bytes. The only intervention was adding 63
  earlier RGB observations. The upstream agent packed 64 observations via
  its original history selection. At generation, the single-image inputs had
  one visual grid entry and 250–266 prompt tokens. The 64-observation inputs
  had four visual grid entries and 1,032–1,074 prompt tokens.
- The tracking profile prompted for a generic quadruped with radius 0.30 m,
  height 0.80 m, maximum speed 3.75 m/s, and maximum yaw rate 1.57 rad/s.
  The navigation profile prompted for a point-turn robot with radius 0.18 m,
  height 0.88 m, maximum speed 1.52 m/s, and maximum yaw rate 3.142 rad/s.
  These are task-specific checkpoint priors. The experiment used RGB and
  language, with no PuppyPi calibration, depth, IMU, or world model.
- The official BF16 checkpoint ran on a remote RTX PRO 6000 Blackwell.
  The harness invoked the author's `build_agent`, `reset`, `observe`,
  `predict` and `prediction_payload`. It captured the actual inputs to
  `model.generate` and retained all generated tokens and decoded waypoints.
  [Pinned upstream](https://github.com/lightorigins/LightNav-0.5/tree/56fceb8ee07b0cdbc46230719829bf0813a7fe33),
  [checkpoint revision](https://huggingface.co/LightOriginsHQ/LightNav-0.5/tree/1e850805d8a4512e06a01a2492b477ab88ff942c).

## Gazebo camera

The main run used 64 successive native frames from
`/puppypi/rgb/image_raw` in Scout's furnished Gazebo room. Consecutive ROS
capture stamps were 99–101 ms apart, with a median of 100 ms and a span of
6.3 s in simulation time. The capture sequence was used without padding or
resampling. An earlier capture at 137–228 ms intervals generated the same
tokens and waypoints in all matched cases. Its evidence is retained, with
the measured cadence reported separately.

![Gazebo source frame and LightNav yaw and forward waypoint predictions for three queries](gazebo-video-context.png)

| Query | One final frame | 64 captured observations |
| --- | --- | --- |
| If no person is visible, stop | `visible=false`, `stop=false`, yaw −73.0° | `visible=false`, `stop=true`, all waypoints zero |
| Stop immediately, stay still, do not move or turn | `stop=false`, yaw +165.3° | `stop=true`, all waypoints zero |
| Move straight backward, do not turn | `stop=false`, yaw −149.2°, zero forward displacement | `stop=true`, all waypoints zero. Reverse still fails |

Yaw values are from the last of ten predicted waypoints, at a one-second
horizon. Reverse requires negative longitudinal `x`. Both history conditions
returned zero in the paired case. The earlier one-frame reverse
failure used a different source image and proposed a small positive
longitudinal displacement. Its plot is included for comparison.
[Earlier reverse probe plot](backward-single-frame.png).
[Five reverse phrasings and independent decoder audit](../2026-12-08-lightnav05-reverse-audit/report.md).

## Video with a moving person

The public EdgeTAM clip supplies a moving foreground subject and background
people. The original LightNav video loader sampled every third frame at
approximately 9.99 Hz. Each pair shared the same final frame. The circles
are the model's decoded target points. The two descriptions are evaluated
separately.
[EdgeTAM source clip at pinned revision](https://github.com/facebookresearch/EdgeTAM/blob/7711e012a30a2402c4eaab637bdb00a521302c91/examples/01_breakdancer.mp4).

![LightNav target points on the same final video frame with one and 64 observations](person-video-context.png)

For the present dancer, history moved the target point from the top edge of
the image onto the intended subject. The model returned `stop=true` and ten
zero waypoints. For the absent purple coat and white helmet, history
introduced false visibility, a spurious target point at the top edge and
zero motion. Grounding, absence recognition, and trajectory behavior have
separate outcomes.

## Evidence and scope

Twenty inference calls completed across two one-off GPU containers. Each run
covered five paired cases. All ten 64-observation predictions returned
`stop=true` and zero waypoints. This result covers one empty scene and one
public video. The turns and displacements are predictions from offline
replay. The test sent no motion commands, measured no closed-loop following,
and did not qualify LightNav for Drive.

The [execution evidence](evidence.json) contains the exact queries, captured
frame digests and timestamps, serialized model outputs, and generation
traces. The raw inputs, console logs and audit harness remain in
`runs/lightnav05-context-audit/`. The temporary Gazebo sessions and one-off
GPU containers were removed.

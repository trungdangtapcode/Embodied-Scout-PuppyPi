# LightNav-0.5 reverse on four additional RGB images

The original checkpoint predicted an in-place turn on all four new
images when asked to reverse. The four cases cover two archived Gazebo
views and two real indoor photos. The original decoder returned zero
forward and lateral displacement at every waypoint in those four runs.

## Exact inputs and predictions

Every row is a pair of one-image calls to the `vlnce` profile with
`camera=pinhole` and the checkpoint's default `point_turn` embodiment.
The reverse instruction was `Move straight backward. Do not turn.`
The comparison instruction was `Move straight forward. Do not turn.`
The server's wire-format serializer retained all ten waypoints, spaced
0.1 s apart. The figure uses the original decoder's per-step body-frame
translation and the output's yaw relative to the start.

![Exact RGB inputs and the model's signed predicted steps and yaw](other-image-waypoints.png)

### Spatial trajectory and model action

![Top-down plans for both queries on each image](top-down-trajectories.png)

Each blue point is one future pose from the forward query. The orange
positions from the reverse query all overlap at the origin. The arrows
show the final body heading for each predicted trajectory.

![Slow replay of the eleven displayed poses, including the origin](sun-corridor-trajectory.gif)

The [corridor replay](sun-corridor-trajectory.gif) uses the capture pose as
the origin and then displays each of the ten decoded poses. It slows the
one-second prediction for inspection. The still input photo and the
robot-frame diagram are separate views.

The language model produces discrete RVQ action tokens. The decoder
converts each token tuple into a continuous trajectory of positions and
headings. The protocol publishes that trajectory in
`data.actions.actions`. The author's MuJoCo demo uses those poses as an
MPC reference and computes velocity commands separately.
[Waypoint format](https://github.com/lightorigins/LightNav-0.5/blob/56fceb8ee07b0cdbc46230719829bf0813a7fe33/docs/PROTOCOL.md#waypoints)
· [Demo controller input](https://github.com/lightorigins/LightNav-0.5/blob/56fceb8ee07b0cdbc46230719829bf0813a7fe33/mujoco_demo/vln_mujoco/server.py#L473-L505).

### Results by input

| Image | Predicted reverse query | Predicted forward query |
| --- | --- | --- |
| Gazebo two-box view | Zero translation, 165.28° left | Mainly rotates 144.10° right, with 0.76 cm summed longitudinal steps |
| Gazebo offset view | Zero translation, 148.59° right | End waypoint 146.52 cm forward and 8.97 cm left, with +2.54° yaw |
| NYU storage room | Zero translation, 166.34° left | Rotates left and then advances, ending at +106.08° yaw |
| SUN corridor | Zero translation, 166.34° left | End waypoint 133.38 cm forward and 14.11 cm left, with −2.24° yaw |

Changing the scene affected the response, including the turn direction
and the forward-control distance. It did not produce straight reverse
in these four tests. The sample covers still images and one wording of
each command. It establishes no broad accuracy or suitability guarantee.

The two simulator images are from the [original Gazebo camera audit](../2026-11-03-gazebo-app/source-proof.md)
and the [camera calibration run](../2026-11-16-claude-continuation/report.md).
The real images are Open3D's samples of NYU RGB-D and SUN RGB-D. Only the
color image from each archive reached the model. The NYU PPM was converted
losslessly to PNG. [Open3D sample provenance](https://www.open3d.org/html/tutorial/data/index.html).

## Execution and reproduction

The SSH connection on port 2222 timed out before the server banner, so
the run used local CPU. All 22 checkpoint files at revision
`1e850805d8a4512e06a01a2492b477ab88ff942c` were verified against published
hashes. Upstream source revision `56fceb8ee07b0cdbc46230719829bf0813a7fe33`
ran via `build_agent` and the original HF SDPA backend using BF16,
PyTorch 2.10.0+cpu, Transformers 5.9.0, and eight CPU threads.

The HF engine unconditionally synchronizes CUDA around generation. The
isolated upstream copy required a [two-guard timing patch](cpu-timing.patch)
to run with CPU-only Torch. The patch gates only those two CUDA
synchronizations. Preprocessing, generation and waypoint decoding ran
with the original implementations and checkpoint. The patch can be
checked or applied with `git apply --unidiff-zero` against the pinned revision.

Before interpreting the four new pairs, the same run replayed the
previous furnished-room frame with both instructions. The generated
text, Stop flag and every waypoint matched the prior GPU WebSocket result
for both controls. These comparisons establish anchor parity for two
inputs. They do not establish device equivalence on arbitrary inputs.
[Prior GPU WebSocket audit](../2026-12-08-lightnav05-wire-audit/report.md).

[Evidence](evidence.json) provides source hashes, generation traces and
all ten inference results, including the two GPU comparison anchors.
The experiment-specific model files and Python environment were removed
after execution. The small input and log artifacts remain in
`runs/lightnav05-image-generalization/`. The run issued no robot motion
commands and did not deploy LightNav to Scout.

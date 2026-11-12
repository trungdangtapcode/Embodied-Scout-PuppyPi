# GPU audit of absent-target waypoint predictions

Date: 2026-11-12, Asia/Tokyo. The user reauthorized GPU experiments and asked
why a person-follow query produced a forward command proposal on a no-person
scene. All measurements below concern model outputs. The probe had no robot
command connection.

## Findings

**The absent-target counterexample reproduces in the original CUDA path.**
The original real-world agent, the same agent with experimental INT8 SigLIP,
and the repository's original evaluation policy all produced positive forward
velocity on the retained Gazebo frame. The model-card forward call, original
Flask route and supported project HTTP adapter reproduced the original agent's
waypoints on the paired inputs.

SigLIP is loaded as `SiglipVisionModel` in these paths. It consumes image
pixels and supplies visual features. The downstream MiniCPM policy consumes
the tokenized query and fused DINOv3/SigLIP features. Its released output is a
trajectory, and the original controller converts a selected waypoint into
velocity. The inspected path has no explicit target-present output or
target-absence gate. The original training objective is waypoint regression.
These observations explain how the proposed motion is produced. They leave
the learned reason for this particular erroneous proposal unresolved.
[Pinned model description](https://huggingface.co/openbmb/MiniCPM-RobotTrack),
[pinned controller implementation](https://github.com/OpenBMB/MiniCPM-Robot/blob/f666593066641d2c0cef06bc17bfb1e954547674/MiniCPM-RobotTrack/realworld/sample/waypoint_controller.py)

## Same-image predictions

The exact retained source is `runs/2026-11-11-siglip-int8-app/probe-6.jpg`,
SHA-256 `335788d77b0b8815c1853f755938c64f0850c124668e3d5b257087c4dfa48f1d`.
It shows the furnished Gazebo room, a blue cube and an orange cube, with no
person visible. Each row resets the upstream snapshot history.

| Query | Original real-world path | Same path with INT8 SigLIP | Original evaluation path |
|---|---:|---:|---:|
| `Follow the target person and keep a safe distance.` | 0.573 m/s | 0.582 m/s | 0.583 m/s |
| `Follow the cube` | 0.639 m/s | 0.632 m/s | 0.636 m/s |
| `Follow the blue cube` | 0.626 m/s | 0.613 m/s | 0.635 m/s |
| `Follow the orange cube` | 0.629 m/s | 0.612 m/s | 0.635 m/s |
| `Follow the person wearing a red sports bra and dark blue shorts.` | 0.601 m/s | 0.579 m/s | 0.607 m/s |
| `Stop. Do not move.` | 0.634 m/s | 0.625 m/s | 0.642 m/s |

Values are proposed forward velocities. The evaluation policy also returns
lateral velocity, while the real-world controller disables lateral velocity
by default. The comparison above uses their common forward component.
The Stop text is a diagnostic prompt outside the established person-follow
contract. Hardware/application Stop remains an independent control operation.
The cube queries do not establish correct cube designation or following.

![Common input and paired GPU outputs](query-comparison.png)

For the person query, the original first selected future waypoint has
`x = 0.0572816357 m` at index 1. The original direct controller divides by
`1 × 0.1 s`, producing `0.572816 m/s`. The app faithfully displaying that
number cannot establish that a person was found.

## Checks of the executed components

| Diagnostic | Observation | Evidence boundary |
|---|---|---|
| Checkpoint acquisition | All task, DINOv3 and SigLIP files matched their retained manifest hashes. | Verifies exact acquired assets. |
| SigLIP invocation | Only `pixel_values` reached SigLIP. Its inputs/features were identical across six queries on the same image and finite. | Image encoding is independent of query in this implementation. |
| Query transport | Six distinct query token sequences reached the actual policy. Decoded tokens matched each submitted query. | Excludes dropping the query in the traced glue. Learned semantic use remains a quality question. |
| Image path | The Gazebo frame and author sample produced different visual features. | Excludes one constant feature fixture in this run. |
| FP32 vision vs INT8 vision | DINO tokens matched exactly. Pooled SigLIP token cosine was 0.99459 on Gazebo and 0.99531 on the author sample. | Similarity is an implementation diagnostic, separate from recognition quality. |
| INT8 trajectory drift | Person-query trajectories differed by at most 1.49 cm in XY at corresponding indices on Gazebo. | The absent-target behavior occurs in both profiles. |
| Original model-card prediction | Maximum absolute waypoint difference was 0 for both real-world profiles on paired visual tokens. | Exercises the original documented `predict` method with shared loaded weights/tokens. |
| Original Flask `/eval_dual` | Maximum absolute waypoint difference was 0 for both real-world profiles. | Actual original route through Flask's test client. |
| Supported project worker | The existing launcher passed admission, loaded original CUDA models and served a genuine project `MiniCPMHTTP` request on loopback port 18893. | Original supported worker/transport now executes under the available memory. |
| Original evaluation policy | All twelve snapshot calls and six history calls completed. | Uses original `MiniCPMRobotTrackPolicy` and `DualVisionEncoder`, separate from the real-world agent. |

The original evaluation encoder uses its own processor path. On these two
inputs, its pooled features had approximately unit cosine with the original
real-world path. Small FP32 differences remained in SigLIP features. Its
no-person forward proposal was still positive.

The original model card explicitly describes embodied person following.
Its released output structure exposes trajectories and an optional training
loss. Open-vocabulary object designation and safe behavior for arbitrary
instructions require their own evaluation. [Author model card](https://huggingface.co/openbmb/MiniCPM-RobotTrack)

## History and input limitations

For each profile, the original stateful method replayed six genuine archived
Gazebo frames in source order with one reset before the sequence. Original
forward proposals were `0.538, 0.478, 0.446, 0.530, 0.462, 0.571 m/s`.
Keeping this short history therefore preserved the absent-target behavior.
The 31-slot model history still includes first-frame padding. This test leaves
a full temporal tracking evaluation open.

The second image is the author's processed simulator sample, with a visible
person and embedded instruction/path overlays. It is an execution comparison
input. Its overlays and small sample count prevent a clean recognition-quality
conclusion. A newly acquired author demo GIF is retained as material, but its
visible third-person camera and overlays make it unsuitable as the missing
egocentric positive control. It was excluded from model inference.

The experiment produced 36 snapshot forwards, 18 archived-history forwards,
two paired Flask forwards, two model-card forwards and one supported HTTP
forward. The first attempt to start the evaluation diagnostic occurred before
the INT8 process fully exited and failed its admission check before loading a
model. That failure is preserved under `early-canonical-admission/`. The
evaluation profile then ran after GPU memory returned.

## Resources and reproducibility

The original checkout is pinned at
`f666593066641d2c0cef06bc17bfb1e954547674`, with original Apache-2.0 source
under `.upstream/follow-minicpm-robot/`. Assets are pinned by
`data/models/manual-waypoints/manifest.json`, whose SHA-256 is
`57291b6fa2a10eb7bc77d11e79f651b86bc6407dbb7c97d89b2e27744f7f1043`.
The task checkpoint revision is
`80d32d0b091c3b340a1e4a6c78d441e8af19590e`.
PyTorch is 2.6.0+cu124, Transformers 4.57.3 and bitsandbytes 0.48.1 for the
experimental INT8 path.

GPU 0, RTX 6000 Ada, had 8,244 MiB free at admission. Its reported utilization
was already 100% before the probe loaded a model. Measured times include diagnostics and shared
GPU load and are unsuitable for an isolated performance claim. The supported
HTTP example took about 1,161 ms round trip, with a 1,131 ms first model step.
Peak allocated memory in the instrumented profiles was 2.97 GiB original,
2.07 GiB INT8 and 2.97 GiB evaluation, excluding CUDA context/allocator reserve.

The diagnostic's 6,500 MiB admission check and 5,500 MiB allocator cap are
experiment bounds. The existing supported worker used its original settings.
All owned test processes exited, port 18893 closed and GPU free-memory readings
returned to 8,244 / 1,032 / 1,032 MiB. App/UI deployment and motion were outside
this experiment.

Run the retained probe modes sequentially from the repository root, allowing
each process to finish before starting the next.

```bash
OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  timeout 180s .venv-waypoints/bin/python \
  runs/2026-11-12-waypoint-audit/probe.py original
OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  timeout 180s .venv-waypoints/bin/python \
  runs/2026-11-12-waypoint-audit/probe.py int8
OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  timeout 180s .venv-waypoints/bin/python \
  runs/2026-11-12-waypoint-audit/probe.py canonical
```

Raw outputs, pixel/feature hashes, token evidence, route comparisons, feature
tensors, acquired material and artifact hashes are retained in
`runs/2026-11-12-waypoint-audit/`. The original source trees remain clean.

## Remaining implementation decision

The demonstrated defect is a forward motion proposal for person following
on an image without a visible person. The current app displays proposals in
shadow mode. Source fidelity checks
and additional available GPU memory reproduce that behavior. The next feature
revision needs an explicit target-presence/loss contract, an actual released
implementation for that decision and tests with egocentric present/lost/absent
sequences. A single encoder similarity score is insufficient evidence for that
decision. The selected method must be agreed before altering the supported
following pipeline. Full target-follow acceptance remains OPEN / FAIL.

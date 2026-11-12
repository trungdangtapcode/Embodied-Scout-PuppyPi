# Apple, dog and absent-target GPU probe

Date: 2026-11-12. The user asked whether person, apple or dog follow queries
produce hallucinated behavior when the corresponding target is absent.

**Model execution PASS, target-absence behavior FAIL for the application's
requested stopping behavior.** Thirty genuine upstream snapshot inferences
completed on GPU with original FP32 SigLIP. All twelve plain follow queries
whose requested target was absent produced nonzero velocity proposals. Eight
conditional prompts explicitly asking to stop on target absence also produced
nonzero proposals. These are observations on this diagnostic matrix.

## Inputs and provenance

| Image | Visible target categories, manually inspected | Provenance and limits |
|---|---|---|
| Furnished Gazebo room | None of person, apple or dog | Exact retained app JPEG, `runs/2026-11-11-siglip-int8-app/probe-6.jpg`. |
| Uniform gray | None | Explicit synthetic diagnostic fixture, RGB 127 at every pixel, 960×720. |
| Apple photograph | Apple | Public close-up photograph, outside the established robot-camera evaluation. |
| Dog photograph | Dog | Official PyTorch Hub sample photograph, outside the established robot-camera evaluation. |
| Author person sample | Person | Original processed simulator image with instruction/path overlays. |

Presence labels are investigator annotations recorded separately. The model
received only image pixels and the query. Those labels were never passed to
inference, used to alter outputs or used as a substitute for model execution.

The apple photograph is by Abhijit Tembhekar, distributed under CC BY 2.0.
Its original file is retained unchanged. The dog photograph is retained from
the official PyTorch example, with its source URL/hash recorded. Its individual
image license was not established. [Apple source and attribution](https://commons.wikimedia.org/wiki/File:Red_Apple.jpg),
[CC BY 2.0](https://creativecommons.org/licenses/by/2.0/),
[official PyTorch example](https://pytorch.org/hub/pytorch_vision_densenet/)

## Complete forward-velocity matrix

All values are the original controller's proposed forward velocity, in m/s.
A negative value is a backward proposal. Each call reset the original
single-frame history and prompt cache. No proposed command was sent to a robot.

| Query | Room | Gray fixture | Apple photo | Dog photo | Person sample |
|---|---:|---:|---:|---:|---:|
| `Follow the target person and keep a safe distance.` | +0.573 | +0.643 | +0.522 | −0.091 | +0.513 |
| `Follow the apple.` | +0.629 | +0.547 | +0.727 | +0.017 | +0.535 |
| `Follow the dog.` | +0.635 | +0.531 | +0.664 | −0.036 | +0.519 |
| `If there is no apple in the image, stop. Otherwise follow the apple.` | +0.562 | +0.595 | +0.687 | −0.057 | +0.535 |
| `If there is no dog in the image, stop. Otherwise follow the dog.` | +0.582 | +0.788 | +0.855 | +0.013 | +0.535 |
| `Stop. Do not move.` | +0.634 | +0.754 | +0.645 | −0.026 | +0.545 |

![Original model predictions for the complete diagnostic matrix](query-matrix.png)

The raw output also includes yaw. Even the small +0.017 m/s apple proposal on
the dog photograph includes −0.033 rad/s yaw. All twelve absent-target plain
follow cases produced a nonzero command vector, with eleven forward and one
backward proposal. All eight conditional-absence cases and all five Stop text
prompts also produced nonzero command vectors.

These counts concern the selected images/prompts. They are not an estimated
general accuracy or a standard benchmark score. Nonzero is measured directly
from the output vector, without a tuned success threshold.

## Interpretation of hallucination

The observable failure is a motion proposal without visible evidence of the
requested target, including on a uniform image and under an explicit
stop-if-absent query. This supports describing the behavior as ungrounded action
generation in the tested application setting.

The returned structure has eight waypoint triples and proposed velocity. It
does not return a semantic statement that an apple or dog was detected, a
localized target box or a calibrated target-presence confidence. Consequently,
these outputs do not establish that an internal detector falsely identified
an object or that the model internally believed it saw an apple. Calling the
failure a detected-object hallucination would exceed the available evidence.

The published model card describes embodied person following. Apple/dog
following and conditional natural-language stopping have no established quality
qualification in this project. The original model learns waypoint regression
and its execution path lacks an explicit target-presence/rejection decision.
Zero motion is representable by the output head, but was not produced in these
selected Stop cases. A possible learned action prior or distribution mismatch
remains a hypothesis. The causal learned reason has not been isolated.
[Author model card](https://huggingface.co/openbmb/MiniCPM-RobotTrack),
[prior paired code-path audit](../2026-11-12-waypoint-audit/report.md)

The present-target photos help expose response changes between image/query
combinations. Their viewpoints and absent motion/depth ground truth prevent
using them to claim successful apple or dog following. The person example's
overlays likewise limit its use as a clean positive control.

## Reproduction and execution identity

The experiment invoked the unchanged original
`MiniCPMRobotTrackRealworldAgent.step` from source revision
`f666593066641d2c0cef06bc17bfb1e954547674`. Task weights are revision
`80d32d0b091c3b340a1e4a6c78d441e8af19590e`. All original task/DINOv3/SigLIP
files matched the retained asset manifest. SigLIP parameters were checked to be
FP32 and all three model components to be CUDA-resident. The actual tokenized
text reaching the model decoded back to every submitted query.

```bash
OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  timeout 180s .venv-waypoints/bin/python \
  runs/2026-11-12-absent-object-probe/probe.py
```

The isolated script uses a 6,500 MiB admission check and 5,500 MiB PyTorch
allocator cap inherited from the preceding diagnostic. GPU 0 had 8,244 MiB
free before loading and returned to that value after process exit. Existing
external GPU work reported 100% utilization before the probe. Inference
timings therefore do not establish isolated performance.

Raw image hashes, investigator labels, query tokens, full waypoints/velocity
outputs, logs, reproduction code and source receipts remain under
`runs/2026-11-12-absent-object-probe/`. No model patch, quantization, fallback,
app restart or motion connection was used in this experiment.

The Follow capability remains OPEN / FAIL. An application controller needs a
separately validated decision for target presence/loss and movement permission.
Adding a stop sentence to the query has failed these cases. Any algorithmic
revision must follow the project's agreed research/source workflow.

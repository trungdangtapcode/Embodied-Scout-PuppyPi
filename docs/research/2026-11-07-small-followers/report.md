# MiniCPM/VLX-Go source-path investigation

Date: **2026-11-07**. User requested further investigation of MiniCPM-RobotTrack
and VLX-Go and confirmation that the comparison is saved in Markdown.
Deliverables: [standalone assessment](../../61-minicpm-vlx-go-puppypi-assessment.md)
and the new consolidated view in [document 60](../../60-following-candidate-comparison.md).
**Research only; no model execution or app integration.**

## Acquired and inspected originals

| Material | Actual state |
| --- | --- |
| OpenBMB source | Existing original sparse checkout `.upstream/follow-minicpm-robot/`, pin `f666593066641d2c0cef06bc17bfb1e954547674` |
| VLX-Go source | Existing original sparse checkout `.upstream/follow-vlx-go/`, pin `1818ba22e2c8e472653b60fa57eaea9bd14743c5` |
| MiniCPM task manifest, fresh check | HTTP 200; original revision remains `80d32d0b091c3b340a1e4a6c78d441e8af19590e` |
| VLX task manifest, fresh check | HTTP 200; original revision remains `c4a5b311200a0ceafb7b2061e8ae33705ab0bce7` |
| Exact HF custom code/config | **11 successful HTTP 200 fetches**, pinned to those revisions; no execution |
| Prior parameter/resource evidence | Reused linked manifest/header/access inventory from 2026-11-06; not relabeled as a fresh authenticated encoder check |
| Existing host environment | `.venv-dev/pyvenv.cfg` reports Python 3.12.13; no environment mutation |

Original HF files acquired include MiniCPM's configuration/backbone/model Python
and VLX-Go's configuration/model/history/multimodal Python, not guessed APIs.
The [inventory](source-inventory.json) records original URLs/revisions, relevant
source-file hashes, exact fetch receipts and **16 raw artifact hashes** under
ignored `runs/2026-11-07-small-followers/`. Sparse checkouts are not installed
runtimes. No algorithm patches were applied.

Primary releases: [MiniCPM source](https://github.com/OpenBMB/MiniCPM-Robot),
[MiniCPM model](https://huggingface.co/openbmb/MiniCPM-RobotTrack),
[VLX-Go source](https://github.com/om-ai-lab/VLX-Go),
[VLX-Go model](https://huggingface.co/omlab/VLX-Go-1.0).

## Material findings beyond the earlier comparison

- **Different temporal packing:** MiniCPM's original server appends current coarse
  features before prediction and repeats the first feature for short history.
  VLX-Go uses past-only coarse history, zero-filled validity masks, and appends
  current features only after a finite prediction. A common rewritten history
  preprocessor would not preserve both original methods.
- **Self-contained exports:** actual downloaded custom code constructs the
  embedded trained backbone/config and learned waypoint head. Generic training
  class construction or a second base-checkpoint download is not equivalent to
  using the original deployed export. Vision encoders remain separate mandatory
  assets for both methods.
- **Execution boundary:** MiniCPM's original controller has a native no-lateral
  option; Go2 YAML adds other platform-specific scaling. VLX-Go's original
  runtime returns waypoint index 1 / 0.1 s including lateral velocity. The
  current simulator rejects lateral commands; no adaptation was implemented.
- **Process/environment boundary:** MiniCPM package Python `<3.12`/NumPy `<1.24`
  constraints differ from this host's Python 3.12.13 and VLX's NumPy `>=1.24`.
  Separate future worker environments are proposed, not created. Sample-server
  dependencies such as Flask/OpenCV also require a real closure/load check.
- **No loss certificate:** inspected responses contain waypoints/velocity/timings,
  not verified target presence or identity. Freshness is not stop-on-target-loss.
  Exact operator-mask Follow, same-instance recovery and physical transfer remain
  missing gates. Both inspected inference interfaces are language-conditioned.
- **Original safety semantics need explicit admission:** MiniCPM may select CPU
  after an unavailable requested CUDA device and may return zero for an invalid
  controller shape. These were read, not run/adopted. A project explicit-device
  profile must fail clearly rather than presenting a substitute success.

Read the assessment for full traceability, original entry points, source-specific
startup/reset/history semantics, resource/benchmark limits and staged acceptance.

## Requirement trace and outcome

| Link | Evidence |
| --- | --- |
| User requirement | Investigate the two small followers and save/reveal the comparison in Markdown |
| Method | Original cloned source + exact pinned model custom code + fresh manifest checks |
| Actual input | Original public source/config/manifest/guide; no camera input submitted to a model |
| Executed processing | Read-only fetching, file hashing and static code/config inspection |
| User-visible output | Consolidated table and standalone assessment with explicit proposal/execution distinction |
| Model/software execution | No import, weight loading, original example, adapter or benchmark execution |
| Quality/performance | Prior author-reported values only, with checkpoint/profile/hardware caveats |
| Application | Existing phone host/APK/store/manual control and stationary tracking guard unchanged |
| Remaining gates | Authorized complete assets/terms, original example, paired adapter, loss/target semantics, execution design and actual evaluation |

No dependencies installed, paid API used, GPU allocated, Docker/server started,
phone restarted, robot command sent or model trained. Read-only acquisition jobs
completed; ignored source/material artifacts remain preserved. No author contact
or remote publication. Documentation changes remain uncommitted in this turn.
Required validation: `make check` and direct receipt/hash/revision checks.

Completed validation: `make check` passed Ruff, local documentation links,
131 existing commit subjects and tracked/staged whitespace checks. Direct checks
passed 16 raw artifact hashes, 13 successful acquisition receipts, two source
revisions and selected file hashes, plus new-file whitespace. These checks do
not establish model loading, inference, realtime behavior or following quality.

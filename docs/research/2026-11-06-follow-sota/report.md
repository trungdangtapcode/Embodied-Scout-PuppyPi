# Following SOTA research acquisition record

As of 2026-11-06. **Source/material inspection only; no inference or benchmark
reproduction.** [Decision and comparison](../../56-following-sota-snapshot.md).

Acquired original paper HTML for LightNav-0 v2, ReferTrack v1, CoMaTrack,
CST-WM v2, TRACE v2, VP-EVT, TrackVLA++ and USS v2. Full materials and locally
parsed reading text remain under `runs/2026-11-06-follow-sota/`. Publication
cutoff, metrics, modality/prompt interfaces and protocol differences were checked
rather than sorting paper abstracts as a universal leaderboard.

Original LightNav and ReferTrack repositories were cloned as sparse source
checkouts, then their actual inference/loader/decoder/deployment paths were read.
Pins, dates, original file hashes and material hashes are in
[the source inventory](source-inventory.json). Both pins predate the research
cutoff. No dependencies from either repository were installed into project venvs.

Public HF API blob metadata was fetched for official model repositories linked
from these author checkouts. Their model revision, file sizes and **upstream-
reported** LFS SHA-256 values are recorded; large weight contents were not
retrieved, recomputed or verified. Only small model/eval/action-decoder JSON
configs were downloaded. Model release metadata is not successful model loading,
checkpoint/source compatibility, original-example execution or evaluated quality.

The USS project is client-rendered. Its fetched HTML alone has no readable body;
we also fetched the same-origin JS bundle to inspect the actual resource button.
It contains a disabled Code button and a `soon` label, with no GitHub/HF release
link found there. This records the inspected page's state, not a claim that every
possible private/alternate distribution is absent.

Primary benchmark basis: LightNav Table VIII, separately checked against the
ReferTrack paper and README. LightNav's extra navigation tasks are not counted
as additional tracking metrics. AT is unreported for LightNav in that table.
TRACE's corrected evaluator and paired deltas are not directly ranked against
external methods under another evaluator. No independent seed/control/robot
comparison was performed by this project.

The main source audit finds a material application gap: language-conditioned
LightNav and person-catalog ReferTrack do not constitute an operator mask-bound
Follow API. A change to target designation or control authority remains a design
revision, not ordinary transport glue. Existing SAM/Cutie and stationary-motion
checks remain in force. The original critical capability review remains OPEN.

No GPU, paid API, application/robot server or Docker container was started. No
physical network endpoint or existing phone session was used. Default required
verification for these documentation-only changes is `make check`; ordinary
synthetic tests cannot establish these unexecuted model capabilities.

# Camera registration: actual implementation and execution

Date: 2026-11-04 JST. User-approved implementation of
[the original proposal](../../40-camera-object-registration-proposal.md).
**Registration software executes end to end with original SAM 2.1 tiny on native
Gazebo images. Overall qualification remains OPEN:** the prescribed 20-scene
segmentation evaluation, 30-sequence phone/tunnel latency qualification and actual
physical-phone acceptance have not run. No new gallery identity qualification,
continuous tracking, navigation, world-model or phone-control success is claimed.

## User-visible execution

![Actual public HTTPS registration, original SAM mask, Chromium touch 900×420](release-public-selection.png)

This is a product screenshot from the supported managed launcher over a real
Cloudflare HTTPS tunnel. RGB is rendered by Gazebo using the retained vendor
model and the project's furnished world; it is not a Python-authored substitute
camera. Box coordinates are supplied by the operator/test driver. Original SAM
produces three mask alternatives; the chosen region does not predict its name.

![Actual crop review before approval](release-public-crop.png)

![Two approved views in an actual earlier local registration](two-view-review.png)

![Actual Replay registration at 667×375](replay-select-667.png)

Additional actual screenshots: [portrait selection](replay-select-390.png),
[desktop selection](replay-select-1440.png), [portrait name/review](replay-review-390.png),
[landscape name/review](replay-review-667.png), [desktop name/review](replay-review-1440.png),
[Library after public reload](release-public-library.png),
[three-reference append at 667×375](append-review-667.png) and
[reference provenance](library-provenance.png). These are Chromium screenshots,
not photographs or Android APK screenshots. Earlier two-view screenshots use a
previous frontend build; the `release-*` and `replay-*` sets use the final build.

## Requirement → executed path → result

| Requirement / mechanism | Actual execution and evidence | State / limit |
| --- | --- | --- |
| Exact displayed camera image | `POST /enrollments/{id}/captures` validates the displayed frame with the unchanged 1 s gate, copies its original JPEG, persists canonical RGB PNG plus decoder/pixel hash; native Gazebo frame/session is in [final public result](release-e2e-results.json) | PASS recorded software scope; no newer frame substituted |
| Reuse original selected model | `SamImageModel` imports pinned original `SAM2ImagePredictor`, calls original `set_image`/`predict`; [paired result](paired-upstream-results.json) includes actual file/config/checkpoint hashes | PASS execution/fidelity on three paired prompts; no identity-quality inference |
| Choose and review a region | Full-viewport task uses canonical source coordinates, original masks, explicit candidate and crop approval; generation-bound image-load readiness prevents approval of stale/unloaded imagery | PASS browser regressions and native app run; physical phone unverified |
| Several reference views | Pause, explicit manual reposition, Stop, resume, capture/approve two distinct native frames; [saved result](registered-result.json) | PASS two-view native/Gazebo software case; grouping is an operator assertion |
| True append | [Append result](append-result.json) changes gallery revision 1→2, retains the first two references and appends a third | PASS software case; new gallery remains recognition-unqualified |
| Durable commit and retry | Single DB transaction publishes Library references/lineage/gallery/draft state; actual Save 201, idempotent retry and reload recorded; duplicate-name/revision/rollback covered by tests | PASS recorded software scope |
| Replay input retains provenance | Capture → Replay UI → original SAM → Save; delete parent capture after pinning, canonical evidence remains readable; [actual result](final-replay-results.json) | PASS; source stays `recorded_capture`, not fresh camera |
| Restart persistence | Restart managed app with the same store: saved reference/source survive, interrupted same-device draft becomes paused after re-pair; [result](restart-persistence-results.json) | PASS same-origin/reused-store case; new tunnel origins do not inherit unsaved ownership |
| No model fallback | Remove configured checkpoint: worker exits 1 with `SAM_CHECKPOINT_MISSING`, no result; forced deadline exits 1 and reaps child; [deadline result](deadline-results.json) | PASS explicit failure; requested CUDA was not run |
| Cancel/restart cannot publish late result | Cancel/purge during observed original-SAM running job; worker stays ready, saved references intact; kill required worker during another running job, manager fails closed and removes owned container | PASS [cancel](cancel-running-results.json) and [interruption](interruption-results.json) |
| Stationary safety / independent Stop | Open requests acknowledged zero; editing blocks Arm, pause permits explicit Drive; 20 native idle/Stop/ACK cases pass | PASS [native idle regression](idle-stop-results.json); ACK is adapter acceptance, not measured physical stopping |
| Resource stability | Real model, 600 s sustained offered load at 25 Hz in 30 explicit draft cycles; max one running/one pending | PASS bounded-work experiment; not phone latency or segmentation quality |

The source image, region and output are actual model inputs/outputs. Names such as
“orange case” are test-driver/operator labels. Gazebo object labels, poses and
evaluation truth do not enter the SAM process. Unknown view angles stay null.

## Source and runtime boundaries

Original repository: [facebookresearch/sam2](https://github.com/facebookresearch/sam2),
Apache-2.0, revision `2b90b9f5ceec907a1c18123530e92e794ad901a4`.
Local source `.upstream/enrollment-sam2` is pinned and checked clean. Materials,
source/license inspection and the original notebook example are retained in the
[research acquisition manifest](../2026-11-04-camera-enrollment/manifest.json).
No upstream source patch or independently rewritten segmentation algorithm.

- Checkpoint: `sam2.1_hiera_tiny.pt`, SHA-256
  `7402e0d864fa82708a20fbd15bc84245c2f26dff0eb43a4b5b93452deb34be69`.
- Config: `configs/sam2.1/sam2.1_hiera_t.yaml`, SHA-256
  `f932eac1c6241e910031b2f000a81cd9f8a8d4896e2277ab5ffb721f378b188d`.
- Actual predictor file SHA-256:
  `f13e5f9d94e5c8d9d2c3622dab20c8f334c089ef2ee5ea8e199da7d332b029ba`.
- CPU, float32, four Torch threads; dynamic multimask/hole/sprinkle postprocessing
  remains explicitly disabled as in the agreed existing image profile. No GPU run.

The genuine notebook truck image/point runs through original SAM tiny on CPU;
this is an adapted execution of that example, not a claim that the entire notebook
or official web demo ran unchanged. Three paired project prompts produce
bit-identical original/adapter masks, maximum score difference **0**, maximum
logit difference **0**. The shared tracking-preview wrapper also matches; no new
Cutie temporal run or tracking qualification follows from this.

| Runtime | Executed work |
| --- | --- |
| Phone browser / packaged console WebView | Existing Preact app, full-viewport native dialog, SVG box/points/mask/crop review; no model execution |
| Host `.venv-dev` | FastAPI authorization, Stop/ACK and source pinning, owned drafts/revisions, atomic SQLite/Library writes; no Torch import |
| `.venv-tracking` supervisor | Heartbeat, one active computation and replaceable pending prompt, deadline/cancellation and child cleanup; no Torch import |
| Supervised model child | Actual original SAM inference and one image feature cache; no Cutie, motion or network downloads |
| Existing native Gazebo Docker | Vendor robot assets, Gazebo physics/RGB and native gait/KDL relay; enrollment does not implement a renderer |

`/proc/<pid>/maps` inspection after actual inference found libtorch only in the
model child, absent from API and supervisor. During development, sending
`torch.__version__` as a `TorchVersion` object across the Pipe imported Torch in the
supervisor; casting metadata to plain `str` repaired that isolation defect.
The corresponding earlier RSS result is retained separately, not rewritten.

## Load, timing and failures

![Measured sustained load: queue bounds, worker-family memory and source age](sustained-load.png)

The [600.05 s sustained run](sustained-summary.json) offered prompts continuously
at 25 Hz in 30 twenty-second draft cycles. Each cycle explicitly cancelled and
cleared its own discarded draft. There were 7,680 admitted prompts and 7,070
explicit budget rejections. These are admission counts, not completed inference
counts. Intermediate pending prompts were replaced; older results were discarded.
Max pending = 1, max running = 1; worker remained ready. Summed worker-family RSS
peaked at 1,249.7 MiB, with first/last 60-second medians both 1,121.4 MiB. Summed
RSS can double-count shared pages; it is not exclusive physical memory.

Source age at the host: P50/P95/max **142/262/329 ms**. Combined diagnostic samples
(selection request plus DB/state/RSS reads) had P95 **27.7 ms**; this is neither
touch-to-mask nor network/phone latency. Raw samples are in
[sustained-results.json](sustained-results.json). The prior
[burst-then-600-second observation](overload-summary.json) is a separate experiment,
not sustained inference evidence; its earlier memory peak was 1,476.8 MiB.

The final public HTTPS touch run's prompt-to-enabled-mask gate was **2,400.8 ms**;
the earlier managed public run measured 2,903 ms. Each is one sample and includes
polling/image readiness. The local initial encode/predict was about 1.52/0.078 s;
a cached correction about 0.052 s. These component measurements do **not** pass
the proposed 30-sequence P95 budgets or establish warm Freeze-to-mask performance.

Preserved development failures and repairs:

- Native Stop on an already-disarmed idle channel could fail to produce a fresh
  ACK. Explicit Stop now requests zero regardless of current ownership; an ACKed
  halt closes its idle socket. No movement retry, rearm or safety-age relaxation.
- Same candidate/identical mask bytes and delayed source/crop loads exposed stale
  readiness. Approval now binds to image/job/candidate/render generation and
  actual load callbacks. A dedicated browser rendering fixture delays load
  callbacks; it does not establish model or network performance.
- Per-session stores made references disappear from the next app session's view.
  Registration now defaults to a durable store; explicit existing-store restart
  passes. A second managed host on the same store fails before starting Docker/API.
- Early diagnostics had a missing browser base URL, a missing TypeScript view
  field and a cached-load test that assumed another HTTP request. Logs remain in
  ignored raw artifacts; later passing runs, not those failed scripts, support
  the final claims.

Missing checkpoint, forced deadline and native interruption results are explicit
failure experiments, not accidental hardware slowness or accuracy measurements.
Missing-source validation also runs before model import in default tests.

## Reproduction, validation and remaining gates

```bash
make enrollment-setup
make app-build
make phone-gazebo-register
# Local equivalent: make gazebo-register
# Preserve an older store explicitly:
UV_PROJECT_ENVIRONMENT=.venv-dev uv run --locked --extra dev --extra app \
  python scripts/gazebo_session.py run --registration --tunnel \
  --data-dir /absolute/path/to/existing/store
```

The complete supported launcher, actual native camera and original worker were
exercised together. Public run identity is in [managed-release-run.json](managed-release-run.json).
Runs used the pre-existing Gazebo image
`sha256:841393c71b679ec51e6d7b690e6a5eef60bc53094fddf71f6db416afa9f822f6`.
The working tree was based on proposal commit `4f18bac`; code/artifact hashes and
final validation are recorded in [execution-manifest.json](execution-manifest.json).
Raw scripts, stores, pairing cookies and unredacted logs remain ignored under
`runs/camera-registration-implementation-2026-11-04/` and the exact managed run
directories. Public evidence omits pairing codes, cookies and temporary URLs.

Final validation: **206 Python tests, 30 browser tests and 4 scheduler tests PASS**;
frontend typecheck/build and Python wheel/sdist build PASS. `make check` checks
Ruff, documentation targets, commit titles and whitespace; the
[validation record](validation.json) retains raw-log hashes. Default tests use
explicit synthetic/fixture inputs; original-model/native execution is documented
separately above. See [cleanup.json](cleanup.json) for exact process/container
cleanup. The app is left off as requested; unrelated services/user environments
and the prior user-created Gazebo container are preserved.

Still OPEN, without weakening the proposal:

- Freeze the required 20-scene segmentation set, obtain independent target masks,
  then measure first/corrected IoU and interaction count against the original gate.
- Measure at least 30 complete phone/tunnel sequences, including keyboard,
  background/reconnect and network faults; report stage latencies and proposed
  P95 budgets independently of component service time.
- Test the actual Android phone/APK. Browser touch/viewport emulation is insufficient.
- Evaluate camera-derived galleries through genuine downstream vision/search;
  registration never certifies identity. Earlier gallery certificates are blocked
  for new registration IDs/revisions. Default handcrafted Library descriptors
  remain explicitly disclosed compatibility artifacts, not a learned substitute.

These are remaining acceptance work, not a silent change to the agreed scope.

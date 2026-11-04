# Camera object registration: source-backed research and implementation proposal

Date: 2026-11-04 JST. **PROPOSED; application implementation not started.**
Historical research-stage status above is retained. The user subsequently
approved this method and requested implementation, then asked to stop the app
while implementing. See the [implemented workflow](41-camera-object-registration.md)
and [actual execution report](research/2026-11-04-camera-registration/report.md).
The acceptance gates below are unchanged; software execution does not close the
independent segmentation-quality, full phone-latency or physical-device gates.

The user requested replacing upload-only Teach with camera capture, object
selection, naming and reference storage. Component CPU inference was executed;
this does not establish an integrated registration workflow or identity quality.
The [critical review](review/2026-10-31-fatal-critical-lethal-capability-integrity.md)
remains OPEN. Current phone control testing is independent and must not be disturbed.

## Recommendation and user outcome

Use **Register object → Freeze frame → Select object → Review view → Name and save**.
Start from Observe's actual decoded camera image or an existing Replay capture.
Use the original pinned SAM 2.1 tiny image predictor for box/point-to-mask selection.
Require explicit operator approval of the mask and resulting rectangular reference.
Add further independently selected views to the same draft. Keep Upload references
as an explicit alternative input source, without requiring it for camera registration.

This is human-guided reference enrollment with actual learned region selection.
SAM segments an indicated region; the operator supplies the name and the assertion
that several views depict the same physical object. Neither registration nor a
high SAM mask score proves identity, train a new model, certify view coverage,
create an automatic sighting or establish the object's current location.

![Landscape registration design, not implemented](research/2026-11-04-camera-enrollment/registration-proposal.png)

The figure is an authored design specimen using a historical Gazebo image and
an actually inferred SAM mask. It is not an application screenshot or phone test.

## What exists and what must change

Inspected project revision: `90ea9f4`. Read the status, roadmap, fatal review,
[tracking selection design](26-interactive-target-tracking.md),
[search contract](29-complete-teach-search-memory.md) and current code directly.

| Existing component | Actual behavior | Gap for this request |
| --- | --- | --- |
| `web/src/main.tsx` Teach modal | Required file input, name, multipart POST `/api/objects` | No camera/replay-to-enrollment action, draft or view review |
| `mobile/recordings.py` and `console_api.py` | Capture the selected fresh frame's actual JPEG, time and provenance; replay persisted images | Registration must retain/copy that evidence before the source recording can be deleted |
| `TrackingConsole.tsx` | Frozen anchor, box/foreground/background prompts, inverse SVG coordinate transform, model previews | Tracking lifecycle includes temporal work; enrollment must not start Cutie or a live tracking feed |
| `TrackingModels.preview` | Original SAM `set_image` and `predict`; re-encodes on every prompt | SAM-only reusable boundary; cache image features for an unchanged immutable image |
| `library.py` / `reference_views` | Store reference PNG, legacy descriptor and optional angle; teach can replace a whole gallery | No source-frame/mask/prompt/model/actor lineage; append needs revision protection and explicit semantics |
| `vision_service.py` | Reads original reference images, explicitly ignores legacy CV2 embeddings | New reference revisions must invalidate old jobs/certificates rather than inherit qualification |

A frontend call that merely converts a live canvas to an uploaded blob is
insufficient: it loses the canonical frame binding and does not add learned
selection, ownership or durable lineage. Do not silently replace the selected
image with a more recent frame to make Freeze succeed.

## Primary research and exact source reuse

- [SAM 2 paper, Ravi et al., arXiv:2408.00714v2](https://arxiv.org/abs/2408.00714v2):
  promptable segmentation with interactive prompts. This proposal uses its released
  image predictor, not a newly invented segmentation algorithm.
- [Pinned SAM 2 source](https://github.com/facebookresearch/sam2/tree/2b90b9f5ceec907a1c18123530e92e794ad901a4),
  revision `2b90b9f5ceec907a1c18123530e92e794ad901a4`, Apache-2.0 code/checkpoints.
  Clone: `.upstream/enrollment-sam2`. Original `sam2_image_predictor.py`, builder,
  transforms, tiny configuration and image notebook were read locally.
- [Original predictor](https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/sam2/sam2_image_predictor.py):
  call `set_image(rgb_uint8)` once per immutable image, then `predict` with source
  pixel XY points, foreground/background labels and/or XYXY box. Retain its
  original preprocessing, logits, binary masks and mask-quality scores. Upstream
  supports cached image features and repeated prompting directly.
  Its transform converts RGB to tensor, resizes to configured square resolution,
  applies original mean/std, scales source-pixel prompts with `normalize_coords=True`,
  interpolates output logits back to original height/width and thresholds at zero.
  Preserve this path; do not resize phone coordinates independently a second time.
- [Original demo](https://github.com/facebookresearch/sam2/tree/2b90b9f5ceec907a1c18123530e92e794ad901a4/demo):
  interaction layer, positive/negative prompts, source/display transform and
  backend session handling were inspected. The demo coordinate helper clamps
  out-of-image inputs; retain the project's explicit rejection contract rather
  than transplant that behavior. The full React/Flask/GraphQL video
  demo was **not run or integrated**; Preact/FastAPI remain project-owned glue.
- Checkpoint: `sam2.1_hiera_tiny.pt`, SHA-256
  `7402e0d864fa82708a20fbd15bc84245c2f26dff0eb43a4b5b93452deb34be69`.
  Reuse the existing explicit CPU/float32 profile with dynamic postprocessing
  disabled and hole/sprinkle processing at zero; do not change these settings
  while claiming paired equivalence. No new weights downloaded or trained.

### Alternatives examined

| Candidate | Evidence | Decision for this proposal |
| --- | --- | --- |
| Existing SVG selection + original SAM image predictor | Existing code inspected; actual paired CPU probe below | Recommended: supports the required learned mask and fits current UI/runtime |
| [Cropper.js 2.1.0](https://github.com/fengyuanchen/cropperjs/tree/268be1a7f91fffa9d6676388f3e6d636780466dc) | Author clone `.upstream/camera-enrollment-cropperjs`; MIT; pointer handling, selection, transform and `$toCanvas` inspected | Not selected. Useful rectangular crop editor, but no learned mask. Its browser canvas transform/export introduces a second canonical image path; no need for it alongside existing SVG prompts. Not installed or executed |
| Full original SAM video demo / Cutie | Original demo and current tracking adapter inspected | Do not use a temporal session just to label one still image. Existing tracking timing FAIL is independent |
| Box-only registration | Ordinary explicit human annotation, no learned segmentation | Possible separately agreed mode, **not the default or a model-failure fallback**. Excluded from the recommended SAM-assisted acceptance gate |

Original material, clone logs, notebook excerpts, licenses, revisions and hashes
are retained in `runs/camera-enrollment-2026-11-04/`. The
[source/evidence manifest](research/2026-11-04-camera-enrollment/manifest.json)
identifies them. A bibliography is not treated as execution evidence.

## Actual diagnostic: CPU, original code, no control activity

![Actual upstream SAM output on saved Gazebo RGB](research/2026-11-04-camera-enrollment/selection-diagnostic.png)

Research-only execution used `.venv-tracking`, CUDA hidden before importing Torch,
four CPU threads, float32 and the verified tiny checkpoint. No model imported into
the running phone app, no paid API, no Docker experiment and no motor commands.

1. Ran the original notebook's truck image and `[500, 375]` positive-point example
   through its original predictor, explicitly selecting tiny/CPU rather than the
   notebook's large/GPU configuration. This is an adapted example execution, not
   an unmodified full notebook or upstream benchmark reproduction.
2. Loaded the exact historical `saved-gazebo.jpg` from the prior Mission Console
   run. It is a rendered authored scene, not current phone input or a real room.
3. Evaluated a manually supplied box, box+foreground point and box+foreground/
   background points on the orange block. These prompts are researcher input,
   not model identity or simulator truth.
4. Compared original cached prediction against the existing project's actual
   `TrackingModels.preview` method, invoked with only its required SAM dependencies
   rather than initializing Cutie. **All three mask sets were bit-identical;
   maximum score difference was zero.** This is paired component evidence only.

| Measurement | Actual one-process probe |
| --- | --- |
| Model initialization | 1.040 s |
| Original truck example image encoding / prompt prediction | 1.424 s / 0.084 s |
| Gazebo image encoding | 1.301 s |
| Cached prediction, three prompt configurations | 0.051 / 0.054 / 0.054 s |
| Existing preview (re-encodes), same three prompts | 1.321 / 1.392 / 1.347 s |

These are local component service times, **not phone latency, P95, segmentation
accuracy or an enrollment performance guarantee**. There is no labeled mask test
set in this probe. Highest-score candidate was chosen only for the diagnostic
figure; the proposed product requires the operator to approve a candidate.
Scores are predicted mask quality, never identity probability. The CPU result
supports feasibility of deliberate single-image selection; it does not repair
continuous tracking or prove a GPU profile.

Raw script, masks, logits, per-call times and run log remain under the ignored
run directory. [Selected results](research/2026-11-04-camera-enrollment/probe-results.json).

## UI direction within the existing SCOUT system

- Domain: camera frame, target extent, reference view, gallery, evidence lineage,
  operator approval. The frozen image is the focal element.
- Color world: existing graphite body, optical-black image surround, ivory text,
  amber selection, red independent Stop and muted grey metadata. Preserve tokens.
- Signature: a source-bound frozen view and a visible strip of operator-approved
  reference angles; choosing a view never mutates the other images underneath it.
- Replace the upload modal with a dedicated landscape workspace; avoid a long
  wizard covering the image, streaming backgrounds under a crop, and a fictional
  quality/coverage meter. Use existing SVG icons and 44 px touch targets.
- Keep selection and naming/review as two focused screens. Show remaining worker
  state next to the image; keep technical source/model details in an inspectable
  evidence disclosure. User labels stay in their original language.

## Interaction and failure contract

1. **Enter Register.** Reach it from Observe and Library. Opening the workspace
   requests Stop through the existing independent path, clears held input and
   waits for authoritative disarm/zero-command acknowledgement. Acknowledgement
   is adapter receipt, not measured physical stopping. Failed acknowledgement
   prevents fresh acquisition; closing Register never restores motion authority.
2. **Freeze.** After admission, choose the actually decoded displayed frame ID.
   Reuse exact-JPEG capture semantics and the unchanged one-second pin freshness
   limit. If the exact frame has expired or left the buffer, report the failure
   and offer Retry. No latest-frame substitution. Pause the selection canvas,
   not Gazebo, source acquisition or the independent Stop path.
3. **Select.** Retain the exact captured JPEG bytes/hash, decode once with a
   recorded server decoder profile and save a canonical lossless RGB PNG. Render
   that PNG for annotation and supply its same RGB pixels to SAM. This explicitly
   changes the editor representation; it does not claim browser/server JPEG
   decoders are bit-identical or change the source Capture bytes. Start with an
   explicit box tool, also allow foreground/background
   taps. Use source-space SVG plus inverse `getScreenCTM`; reject letterbox taps,
   invalid boxes, NaN, pointer cancel and unsupported transforms. Rotation changes
   layout, not saved coordinates. Defer pinch zoom until its transform tests pass.
4. **Preview and correct.** Show the actual model mask on that exact frozen image,
   with candidate alternatives, Undo and Reset. No fake mask during loading. One
   prompt revision owns each result. Late results from old prompts/images cannot
   replace the current preview. Mask-empty, worker/source/weight failure stays
   explicit; never turn the input rectangle into a successful model mask.
5. **Use this view.** User accepts a mask. Compute its native-resolution enclosing
   rectangle (integer min/max, max exclusive), present that crop for confirmation,
   and retain unmasked RGB inside it. Preserve the mask separately. No automatic
   white/transparent background, resized references, extra padding, morphology or
   new DINO preprocessing. Those changes need separate paired evaluation.
6. **Add another view.** Return to acquisition for a fresh camera image while
   keeping accepted views in the draft. The operator may move the object/camera.
   For robot repositioning, explicitly leave acquisition, return to Drive, arm
   manually, move, Stop, then resume the draft; the enrollment service cannot
   drive or auto-rearm. No automatic orbit, generated views or asserted angle.
7. **Review and save.** Name the object; display all accepted view crops (1–8).
   Require confirmation that the views depict the intended same object. Save
   atomically; show `Registered · 3 reference views` only after durable commit.
   Duplicate-name conflict preserves the draft. Double tap/retry is idempotent.
8. **Existing capture / upload.** Replay can explicitly register a historical
   capture with its age/provenance visible; it need not pass a live-age limit.
   Upload is a separate source marked user file with unknown capture time where
   metadata is missing. Neither can be relabeled as a fresh robot camera image.

Do not add a new 1-second expiry to human annotation: once pinned successfully,
the immutable historical image may be reviewed for minutes. Live control still
uses only current fresh evidence and the existing independent authority gates.

## Architecture, API and durable evidence

![Proposed runtime boundaries and execution path](research/2026-11-04-camera-enrollment/architecture.png)

| Runtime | Responsibility |
| --- | --- |
| Phone / existing Preact WebView | Freeze intent, source-coordinate prompts, mask/crop review, draft name and views; no PyTorch |
| Host `.venv-dev` / FastAPI | Auth, evidence pinning, draft revisions, bounded admission and atomic registration |
| Isolated selection worker / existing `.venv-tracking` dependencies | Original SAM 2.1 image inference only; one resident image feature cache; no Cutie/video feed |
| Existing ROS/Gazebo Docker or future Pi camera adapter | Actual source RGB and independent motion/watchdog; no new renderer or enrollment logic |
| Existing optional vision/search workers | Later detection/comparison using image references under their own explicit profiles and quality gates |

Factor the existing SAM builder/preview into a small verified SAM-only adapter;
keep tracking importing that adapter so the inference implementation does not
fork. Cache key includes canonical decoded RGB digest/decoder profile, source JPEG digest, model/
checkpoint/config/precision identity. Changing any key resets original predictor
state. Memory cache is ephemeral; worker restart requires explicit re-encoding.
The proposal changes orchestration/cache ownership, not the upstream algorithm.

**Proposed endpoints, not existing APIs:**

- `POST /api/enrollments`: request key and method `sam21_image_registration_v1`.
- `POST /api/enrollments/{id}/captures`: either a displayed frame ID or an explicit
  stored capture ID; expected draft revision; canonical durable evidence returned.
- `PUT /api/enrollments/{id}/selection`: source-image ID, full prompt, expected
  revision. Return a bounded asynchronous job reference, not wait for inference.
- `POST /api/enrollments/{id}/views`: approve exact image/prompt/mask revision.
- `POST /api/enrollments/{id}/commit`: name, expected revision, idempotency key;
  return actual object ID and gallery revision only after transaction commit.
- `GET /api/enrollments/{id}` and `DELETE /api/enrollments/{id}`: explicit status
  and cancellation. Successful cancellation cannot later publish a reference.

Use a new storage migration for draft, selection/job and reference-lineage records.
Record original source blob/hash, canonical RGB PNG/pixel hashes and decoder
profile, native dimensions,
frame/camera/session, mode, capture/receive time and uncertainty, parent recording,
prompt/revision, selected mask/hash, raw scores, output crop/hash, model/source/
checkpoint/config and approving actor/time. Angle stays null unless supplied with
explicit provenance. Existing uploaded references get `legacy_source_unknown`,
not invented camera metadata. Preserve old observations and certificates.

Reference images remain the source of truth for the learned vision path. Existing
`ObjectLibrary.teach` computes a **handcrafted spatial descriptor** in the default
profile. If reused for compatibility, retain and disclose that derived legacy
artifact; never label it DINOv2, use it as fallback, or fabricate placeholder
embeddings. Add optional lineage/transaction support rather than blind SQL inserts
from the endpoint. Learned workers already read reference images and compute their
own genuine features. Append-view must have a real append contract, not silently
call `teach(object_id=...)` and replace the whole gallery.

Any reference addition/replacement creates a new gallery revision. Existing jobs
keep immutable gallery snapshots; old search certificates cannot qualify a new
camera-acquired gallery, including its changed JPEG/crop distribution. Registration
may succeed while downstream identity quality remains unqualified. The UI and API
must represent those states separately.

## Resource and lifecycle contract proposed for implementation

All operational values go in Settings, not new scattered constants. Values below
are initial design budgets, not measured performance guarantees.

| Boundary | Capacity / overload / deadline / ownership |
| --- | --- |
| Drafts | One active editable draft globally for v1; eight accepted views; 30-minute idle expiry; 64 MiB draft evidence budget; explicit busy/quota errors; one authenticated owner |
| SAM work | One active computation plus one replaceable latest prompt; complete prompt is cumulative, not a dropped-point delta; 32-point maximum; intermediate revisions counted as replaced |
| Cache | One immutable image's upstream feature state; changing image evicts it; no cross-owner image reuse; source/config fingerprint checked |
| Job deadline | 30 s initial ceiling; soft cancellation discards results, and a supervised process can terminate an over-deadline call before accepting further work; no unbounded retries |
| Cancel | Revoke generation immediately; running native call may finish but cannot publish; clear pending work and release ownership/cache; no automatic restart of cancelled jobs |
| Status | One latest snapshot, at most 4 Hz polling, one in-flight read; hidden screens pause polling; failures remain visible on return |
| Persistence | No inference or disk writes while holding the runtime/control lock; pin/copy source identity under lock, persist outside; durable view/lineage commit atomic |
| Restart | Pending worker jobs become interrupted explicitly; saved draft images remain available for re-encoding; never resume motion or publish stale masks |
| Delete | Registered references own durable source/mask lineage independently of Replay retention; deleting a recording cannot orphan registration evidence |
| Shared model load | Enrollment must not contend invisibly with live tracking. Explicitly reject conflicting selection/tracking admission in v1; no duplicate heavy models in the control process |

Counters/measurements: active/pending/peak, prompt replacements, encode/cache hit,
service time, freeze request-to-pin, prompt-to-visible-mask, source age at pin,
commit latency, cancellation and evidence bytes. Compare image digest and generation
on every result. No FIFO of continuous camera frames enters this workflow.

## Implementation order and acceptance gates

1. **Pinning and provenance.** Add draft/source records, owned immutable acquisition,
   historical capture import and exact JPEG lineage. Verify stale/missing frame,
   wrong owner, recording deletion, restart, duplicate request and failed disk write.
2. **Actual SAM selection.** Extract shared original adapter, expose bounded
   selection-only worker and feature caching. Paired original/adapter masks/scores
   must match on the same pixels/prompts. Remove checkpoint/source and require
   explicit failure; no rectangle or CPU substitution for requested CUDA.
3. **Phone interaction.** Implement landscape Freeze/Select/Review/Register using
   existing SCOUT tokens, SVG controls and 44 px hit targets. Test 667×375, 900×420,
   portrait, letterboxing, DPR 1/2/3, resize, cancellation, slow/out-of-order replies
   and keyboard name entry. Final actions stay reachable with the keyboard open.
4. **Multi-view commit.** Accept 1–8 user-approved views, empty-mask rejection,
   duplicate names, stale revisions, idempotent Save, true append and atomic reload.
   Preserve name/view grouping as human assertions, not identity predictions.
5. **Integration evaluation.** Freeze a segmentation set before tuning: at least
   20 scenes spanning clutter, small targets, similar objects, occlusion and
   wrong prompts; manually annotate target masks separately from inference. Report
   first/corrected IoU and interaction count. Proposed gate: final operator-approved
   mask IoU ≥0.85 on at least 90% of these development cases; not an identity gate.
6. **Performance/device acceptance.** Proposed budgets on the chosen deployment:
   warm Freeze-to-mask P95 ≤3 s, cached correction-to-mask P95 ≤750 ms, Save P95
   ≤1 s across at least 30 sequences, including actual phone/tunnel and network
   faults. Cold start separately reported. Resource caps, cancellation and Stop
   must hold during a 10-minute overload run. A failed budget remains FAIL; do not
   hide it behind a faster component time or relax freshness.
7. **Downstream claims.** Run a separate held-out gallery comparison for uploaded
   versus camera-derived crops through the existing real vision/search method.
   Until it passes, show `References registered; recognition quality unqualified`.
   Do not promote autonomous search, continuous tracking or physical identity.

The first four phases deliver registration software only when their end-to-end
checks pass. This research turn supplies source acquisition, paired component
execution, figures and the proposed contract. Implementation, selection quality,
phone usability and downstream identity gates remain **NOT RUN / UNVERIFIED**.

## Approval boundary

The user approved researching camera registration, not a new identity verifier or
algorithm substitution. Recommended concrete method for confirmation is:
**original SAM 2.1 tiny, immutable exact-JPEG source with a recorded canonical
RGB/PNG annotation representation, explicit operator mask/crop
approval, user-grouped multi-view references and durable provenance; no temporal
tracking or automatic motion for registration.** Runtime/UX implementation should
follow that method after confirmation. No product behavior was changed here.

Repository validation for this research-only change: `make check` PASS (Ruff,
889 local documentation targets, commit history and whitespace). Product runtime
and tests were not changed; the full app/Python suites were not rerun. Chromium
rendered the authored 900×420 specimen with no page overflow and 44 px candidate
hit areas; this is design rendering, not validation of interactive behavior.
The short diagnostic processes exited. No background model service or container
was created; the user's retained remote-control session was not altered.

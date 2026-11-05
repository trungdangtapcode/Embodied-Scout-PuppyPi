# Registration mask editor: implementation contract

The user approved implementing document 50 in the real application on 2026-11-05.
This record preserves the method before implementation. Qualification evidence will
be added separately; this contract is not an execution result.

## Supported methods

The existing SAM 2.1 tiny engine, source, weights, precision, preprocessing and
zero-threshold binary output remain unchanged. Existing jobs retain version 1.
New selection requests explicitly carry request schema version 2:

- **Show alternatives:** original `predict(multimask_output=True)`, no mask input.
  Recommend the candidate with the highest original predicted mask quality;
  preserve raw candidate order, all scores and explicit operator approval.
- **Refine this mask:** full point/box prompt plus the selected parent's original
  `logits[candidate][None, :, :]`, `multimask_output=False`. Validate the exact
  draft, source, completed parent, checkpoint, logits hash and shape. Missing or
  incompatible evidence fails; never silently run a fresh selection instead.
- **Edit mask:** explicit operator action on a completed mask. Original OpenCV
  `fillPoly`, `line` and `circle` rasterize a lasso or brush. Original
  `floodFill` with fixed range and four-connected, mask-only semantics implements
  Color Wand. Tolerance is an RGB channel difference, not confidence. Add,
  subtract and lasso replace are explicit. No point-weight slider, cleanup
  substitute, GrabCut, magnetic lasso or replacement learned model is included.

The engine configuration is independent of this versioned request schema.
Worker protocol 2 is included in the heartbeat/configuration signature: an old
worker cannot be accepted for new requests. Compatible original v1 completed
logits can be explicit parents; their historical job/profile stays unchanged. Job
configuration snapshots and requests are immutable; no historical job is upgraded.
Manual output has no model quality score or SAM logits. It cannot be supplied as
SAM logits. The original source, SAM results and every edit/restore operation remain
in the lineage exported with an approved view. Identity remains an operator assertion.

## Ownership, bounds and failure

Only the authenticated draft owner can mutate the current source/revision.
Registration retains acknowledged Stop and motion exclusion. Model work remains
in the existing supervised SAM process: one computation plus one replaceable
complete pending request, exact immutable parent captured at admission, existing
timeout and cancellation. No Torch enters the API. Stop is independent.

Manual edits are a separate bounded workload: one admitted edit per host,
nonblocking rejection of concurrent edit admission, at most 2,048 source-pixel
vertices, radius 1–128 pixels, tolerance 0–255 and at most 256 retained job
revisions per draft. Compute occurs outside SQL transactions and the robot lock;
publish checks revision, source and lifecycle again. No gesture FIFO or automatic
retry. Existing image, draft, blob, view and idle quotas remain in force. Undo
restores an explicitly identified earlier immutable result as a new revision;
it never deletes history or restarts inference implicitly.

The UI keeps the frozen image's source-pixel coordinate system through zoom/pan.
A second finger cancels a pending drawing gesture. A completed gesture is a local
preview until Apply; cancel/reset never submits it. Annotation is disabled during
publication. Source, job, candidate and rendering-generation readiness continue
to gate crop approval. New selection discards no saved evidence.

## Acceptance trace

Requirement → Camera registration dialog → explicit alternatives/refine/edit
request → owner-bound pinned canonical RGB and parent hashes → original SAM or
original OpenCV call → rendered mask and method disclosure → approved crop and
Library lineage. Tests must cover source/revision/owner mismatches, stale callback
and cancellation, bounded requests, failed logits, undo, save and retained blobs.
Pair original predictor and adapter on the preserved phone case; exercise the
real worker/API/editor/Library in a disposable app, inspect screenshots, then
publish the verified bundle/backend. Synthetic UI fixtures cannot certify model
quality, and desktop tests cannot certify physical-phone interaction.

## Operating the deployed application

Open **Observe → Register object**, acknowledge Stop, then Freeze frame. The
existing APK loads the host UI; no APK reinstall is needed for this revision.

1. Draw a Box or add Include/Exclude points. The app displays the original mask
   alternatives and scores; highest estimated quality is recommended. Select any
   candidate explicitly if another region is better.
2. To iterate with SAM, tap **Refine this mask**, then add a point or adjust the
   box. That edit uses the selected original mask logits. **Show alternatives**
   explicitly starts fresh three-branch selection without a prior.
3. For exact human corrections, tap **Edit mask**. Draw a closed freehand Lasso
   (Add/Subtract/Replace), Brush Add/Erase, or tap a Color Wand seed and adjust RGB
   tolerance (four-connected contiguous region; no global/non-contiguous toggle).
   Radius is in original image pixels. The pending geometry is a preview;
   **Apply edit** is fixed at the bottom. Cancel and Undo are on the image toolbar.
4. Move/pinch/zoom/Fit retain source coordinates. Two fingers cancel an active
   drawing stroke. Apply or cancel the pending edit before approving a mask.
5. Tap **Use this mask → Confirm this view**, enter a name, explicitly confirm
   that the views belong together, then Save to library. The Library's provenance
   includes the original masks, logits, edits, Undo branches and approving actor.

Manual edits carry no SAM quality score and cannot become SAM logits. To return
to SAM after manual editing, explicitly undo to an original SAM result or use
SAM prompts / Show alternatives. No automatic model-failure substitute is used.

## Execution and qualification

See the [actual application report](research/2026-11-05-mask-editor/report.md).
The source-bound software subset and upstream pairing pass; independent held-out
segmentation, physical-phone ergonomics/latency and physical-robot acceptance
remain OPEN. A two-second manual-compute publication deadline is checked after
the bounded raster call; it is not a claim of preempting an in-flight OpenCV call.

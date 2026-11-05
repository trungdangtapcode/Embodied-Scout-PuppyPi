# Tracking presentation repair: stable paired evidence and visible annotation

Date: 2026-11-05. The user reports blinking and missing annotations in the actual
GPU app video. This contract precedes implementation. It changes presentation,
not SAM/Cutie, model inputs, temporal sampling, masks, scores or motion authority.

## Diagnosis and working design brief

The existing `ProcessedFrame` is keyed by every observation sequence. Each poll
unmounts the old view, initializes readiness false and hides its SVG while two
resources load. It creates repeated blank intervals. Rendering a faint fill alone
also omits the existing worker's actual `xyxy` mask extent and any target label.

The operator needs a steady camera instrument to inspect a selected target.
Domain: camera raster, selected region, mask boundary, evidence age, source ID,
tracking session and Stop. Retain SCOUT graphite/optical black, amber selection,
red failure, existing Manrope and 4 px spacing. Signature: every visible image,
mask, extent and source readout belongs to one committed observation. Avoid a
scrolling report above the camera, flashing full-frame loading states and invented
confidence/semantic names. Reuse the existing WorkspaceShell and controls.

## Rendering contract

- One active pair fetch/decode/composition plus one replaceable latest pending
  metadata record. New arrivals do not cancel active work. Count replacements.
  No unbounded replay, decoded cache or metadata map.
- Keep the previous complete image/mask/annotation while the next pair loads.
  Decode source and mask, verify their exact source-sized dimensions and binary
  mask representation, then compose offscreen and commit to a persistent canvas
  atomically. Never combine an old mask with a newer image.
- Resources are owned by the prepared pair, released on replacement/reset/unmount.
  The active request has a 5 s presentation deadline; cancel/error must release
  its resources and cannot paint into a newer session/generation. Stop aborts
  pending presentation independently of its backend request and retains only
  clearly historical evidence. A failed replacement is not a fabricated success.
- Label delayed/stopped/failed evidence and keep its own source ID and estimated
  age visible. Add request elapsed and local monotonic elapsed to server-reported
  age conservatively; no cross-device clock synchronization is inferred.
- Emit a paint event only for a newly committed observation that survives through
  the actual paint boundary. Repainting controls/resizing does not mint new model
  frames or upgrade old evidence to current output.

## Annotation and layout

Mask fill and an outline derive only from the saved original binary mask. Box
corners derive from the worker's original `xyxy` mask extent, not an extra detector
or human repair. The stable label is the actual selected-session identifier, not
an inferred object name/identity. No confidence percentage is fabricated. Empty
masks show no box and explicitly report no foreground mask; never reuse an old box.
Annotation toggles affect presentation only; original evidence/export is unchanged.

Use the existing camera/task split: whole-frame contain with a fixed evidence
strip; only the task pane scrolls. Source selection retains exact pixel mapping,
original Panzoom navigation and model/candidate decode readiness. Keep Stop and
primary task actions reachable at 900×420, 667×375 and portrait/desktop sizes.

## Acceptance

Reproduce old blank intervals from the original recorded video. Browser tests
must delay source and mask independently, reorder arrivals, overload decoding,
reuse identical mask bytes, inject missing/corrupt/wrong-sized assets, cancel and
change session, and verify that pixels/annotation/readouts remain one observation.
Check no blank interval after the first committed pair, bounded work, source age,
actual rectangles, whole-frame fit and keyboard/Back/Stop behavior. Retain failures.
Run required checks/builds/browser tests against disposable stores/static paths.
Use actual stored model outputs for a presentation replay, labeled as replay;
then a bounded actual GPU app recording within the user's confirmed GPU-test scope.
Neither fixtures nor replay qualify new model quality or physical-phone latency.

## Execution and current boundary

Implemented as presentation-only resource ownership and native camera/task layout.
[Actual execution, video, retained failures and measurements](research/2026-11-05-tracking-presentation/report.md)
cover the short original-model GPU app path and separate browser regressions.
The keep-running phone host remains on its preserved UI/CPU registration profile;
this isolated build is not a continuous GPU deployment or physical acceptance.

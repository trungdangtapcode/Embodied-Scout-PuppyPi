# Zoom and pan the frozen registration image

Date: 2026-11-05. The user requested gallery-like interaction after the phone
registration screenshot showed an image too small to select accurately.
**Implemented, tested and deployed to the existing phone host after explicit user instruction.**
This changes image presentation and input handling, not the approved SAM method.

## Interaction contract

- Fit initially contains the complete frozen canonical image. Zoom is 1–8× relative
  to that fitted view, not an assertion of native pixel magnification.
- Pinch with two fingers in any selection tool. Two fingers also move the image.
- **Move** enables one-finger dragging; double-tap in Move toggles focal zoom/Fit.
  **Box**, **Include**, and **Exclude** retain one-finger annotation.
- Zoom ±, mouse-wheel focal zoom and Fit are available independently of inference.
  Undo, Reset selection and Retake remain separate operations.
- A second finger cancels a pending annotation before any prompt is submitted.
  Points commit on release, not the first finger's down event. Cancel, lost pointer
  capture, blur, tool changes and image replacement cannot commit an old gesture.
- Status/candidate/error layout changes retain zoom and the viewed source region.
  Orientation changes refit and cancel the active gesture. Pinning another source
  resets the view; ordinary view navigation never pins a newer camera image.

The image/mask/box/points share one transformed ancestor. Screen input goes through
that exact SVG's inverse `getScreenCTM()` into original canonical source pixels.
No viewport coordinates, DPR multiplication, enlarged screenshot, new crop or
resampled image is sent to SAM. Existing source/job/candidate/render-generation
load-readiness and explicit mask/crop approval remain mandatory.

## Genuine framework reuse

Original [Panzoom](https://github.com/timmywil/panzoom), pinned package
`@panzoom/panzoom@4.6.2`, MIT license, is imported by
[ImageViewport](../web/src/shared/ImageViewport.tsx). The source was cloned into ignored
`.upstream/panzoom` at `1c8de6bc5d644419f22319243cb013aa2dda9ef7`.
The package's `src/panzoom.ts`, `src/types.ts`, `src/pointers.ts` and MIT license
are byte-identical to the inspected checkout. The original README example ran
before integration; the app calls its real `Panzoom`, pointer handlers,
`zoomToPoint`, `zoomWithWheel`, `pan`, `reset` and containment implementation.
There is no independently rewritten focal-zoom or pinch algorithm.

Project-owned glue arbitrates annotation versus navigation, maintains pointer
ownership, converts SVG screen coordinates and preserves view position during
layout changes. It is ordinary presentation code, not SAM inference or an academic
algorithm. Original Panzoom geometry uses a tightly fitted parent; the outer
viewport clips expanded pixels while the fitted parent stays contained. This
preserves whole-image Fit without forcing the initial image to cover/crop the
entire available panel. No upstream source patch is applied.

The new MIT notice ships at `/licenses/panzoom-MIT.txt`. Source/package hashes,
the original example, commands and original failed development probes are in
ignored `runs/2026-11-05-registration-viewport/`.

## Actual execution

[Recorded execution](research/2026-11-05-registration-viewport/execution.json)
separates presentation fixtures from genuine native Gazebo/SAM execution.

The native comparison froze one exact 960×720 Gazebo image. Two distinct original
SAM jobs received the same operator-authored box, once at Fit and once at 3.3×.
Maximum coordinate deviation was below 0.001 source pixel. All three output mask
hashes were identical between jobs. The second job reused the original image
embedding cache and executed a new original prediction; it was not an old-result
substitute. The original `SAM2ImagePredictor` file/checkpoint/config hashes,
source pixel hash, exact requests, distinct job IDs and timings are retained.

The selected source remains original SAM 2.1 tiny, float32 CPU, revision
`2b90b9f5ceec907a1c18123530e92e794ad901a4`, with checkpoint SHA-256
`7402e0d864fa82708a20fbd15bc84245c2f26dff0eb43a4b5b93452deb34be69`.
The adapter/model/preprocessing and region-selection semantics are unchanged.
This is coordinate/presentation equivalence on one source, **not segmentation
accuracy, object identity or a physical-phone usability certificate**.

Actual isolated app at Fit, then 3.3×, using the same source and original mask:

![Actual native Gazebo registration at Fit](research/2026-11-05-registration-viewport/fit-900.png)

![Actual native Gazebo registration zoomed to 3.3x](research/2026-11-05-registration-viewport/zoom-900.png)

[667×375 native capture](research/2026-11-05-registration-viewport/zoom-667.png).
These are app screenshots from the separate native test session, not generated
mockups and not the user's physical phone.

## Acceptance and limits

- All 52 browser scenarios pass, including seven viewport-specific cases: actual
  Chromium multi-touch pinch, no accidental first-finger point, transformed box
  and point coordinates, DPR 3, Move/double-tap, zoom limits/containment, Fit,
  pointer ownership/cancel, blur and orientation. They use disclosed UI fixtures;
  the pre-existing missing-SAM path still fails explicitly.
- Native Gazebo plus original SAM: paired prompts/masks and crop/refine/discard
  passed; no page errors. No writes were made to the user's active draft/store.
- 239 Python tests, TypeScript/frontend build and repository checks pass. The APK
  shell, backend, tunnel, stored source and model worker need no update for this UI.
- Physical Android gesture ergonomics and device browser compatibility remain
  unverified until the user tries the deployed version. No quality gate for
  recognition, identity, tracking or the critical incident is changed.

Development failures remain under the run directory. The initial fitted box used
numeric CSS sizes; Preact 11 does not append length units, so dimensions stayed
zero. Explicit `px` fixed that integration bug before delivery. A later Fit test
incorrectly compared against the pre-error-banner viewport; it now verifies full
containment/centering in the actual available area. A test racing the disabled
maximum-zoom button now waits for the actual published scale before the next
click. These fixes do not weaken the pixel-coordinate or model-failure gates.

The user subsequently explicitly instructed deployment. The exact tested bundle
was published with new assets first and the index last, preserving old assets and
the APK download. The actual public root, JavaScript, stylesheet and MIT license
returned HTTP 200 with matching tested hashes. See the
[deployment verification](research/2026-11-05-registration-viewport/deployment.json).
The backend manager, tunnel, cookie origin and data store stayed unchanged. No
agent browser paired or edited the active draft during verification.

To receive this version, reopen the console using the same Connection URL, enter
Observe → Register object, and check for **Move**, **1.0×**, zoom ± and Fit.
The physical-phone gesture/result gate remains pending; HTTP verification is not
a claim that the user has already loaded or successfully operated the new UI.

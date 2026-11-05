# Registration refinement and mask editor: actual application execution

Date: 2026-11-05. Implements the user-approved revision researched in
[document 50](../../50-segmentation-refinement-research.md), under the explicit
[implementation contract and operating guide](../../51-registration-mask-editor.md).
**The software subset runs in the app and is deployed. Segmentation quality and
this revision's physical-phone acceptance remain OPEN.** No recognition/search,
identity, continuous tracking or physical robot result follows from registration.

![Actual application: human lasso preview with a fixed Apply action](native-lasso-preview.png)

All screenshots are actual Chromium product execution over native Gazebo RGB.
They are not generated mockups or physical-phone screenshots. The robot model is
Hiwonder's retained asset; room/camera placement and classical gait are project
components, as disclosed in the application.

## What executes

| User action | Executed mechanism | Evidence / limit |
| --- | --- | --- |
| Freeze and choose | Exact native camera JPEG → canonical RGB → original SAM 2.1 tiny → all original candidates/scores; highest predicted-quality branch recommended | Source/capture lineage retained; quality estimates are not accuracy or identity |
| Refine a selected mask | Full point/box prompt plus explicit parent's original 256×256 low-resolution logits; original single-mask predictor branch | Paired original/adapter/app masks, scores and logits match exactly; no implicit fresh request or cleanup fallback |
| Draw a lasso | Operator's freehand source-pixel vertices → original OpenCV `fillPoly`; Add/Subtract/Replace | Human-authored region, not a SAM polygon inference API |
| Brush Add / Erase | Source-pixel radius/path → original OpenCV `line` and `circle` | Explicit preview and Apply; no inherited model quality score |
| Color Wand | Original OpenCV `floodFill`, fixed RGB range, four-connected, mask-only; tolerance and Add/Subtract | Contiguous color region; can leak into similar colors. No global/non-contiguous toggle or semantic identity claim |
| Undo | Explicit previous immutable result restored as a new revision | Exact restored mask checked; original active ancestry and the undone branch remain in the saved lineage |
| Save | Current decoded mask → crop review → operator identity/grouping → transactional Library record | Actual HTTP 201, reload and retained source/masks/edits; new references remain recognition-unqualified |

Original SAM source is Apache-2.0,
[`facebookresearch/sam2`](https://github.com/facebookresearch/sam2), revision
`2b90b9f5ceec907a1c18123530e92e794ad901a4`. The checkpoint remains
`sam2.1_hiera_tiny.pt`, SHA-256
`7402e0d864fa82708a20fbd15bc84245c2f26dff0eb43a4b5b93452deb34be69`.
Original OpenCV 4.13.0 functions execute; the inspected source checkout is
[`opencv/opencv`](https://github.com/opencv/opencv), revision
`fe38fc608f6acb8b68953438a62305d8318f4fcd` (Apache-2.0).
Local acquisitions, materials, licenses and hashes remain in
`.upstream/enrollment-sam2`, `.upstream/opencv-segmentation` and
`runs/2026-11-05-segmentation-refinement/source-manifest.json`.

Backend commit: `f1b7073`; UI/build isolation: `08094c1`.
[Machine-readable execution](execution.json) records actual calls, source and
output hashes, timing, test results and remaining gates. Native development
execution preceded the commits; it used the same final source content, not an
older release merely identified by a later commit. The deployed managed launcher
records `08094c1`; public HTML/JS/CSS hashes match the tested bundle.

## Preserved phone counterexample

The original exact 960×720 phone/Gazebo JPEG was copied from the read-only evidence
backup to a separate store. The new supervised CPU worker reproduced all three
old masks exactly. It recommended original raw candidate 2 (UI “Mask 3”), rather
than always resetting to raw candidate 0. A further human negative click at
`[326, 257]` with that parent's original logits produced one refined mask, original
predicted-quality estimate `0.9081324`. This is **not IoU, accuracy or a quality
pass**: the case has no independent ground-truth annotation.

The fresh worker call took 2.047 s (including encoding); cached refinement took
0.067 s. These are component service times on the copied old case. They exclude
phone transport, UI, persistence, polling and operator time.

![Actual native application: all original alternatives and estimates](native-alternatives.png)

![Actual native application: original parent-logit refinement](native-refined.png)

The separate paired test calls the original predictor on the exact native app
pixels/prompts/prior logits. It compares every published binary mask, raw score
and raw low-resolution logit array with the adapter and direct upstream call.
Both fresh and refinement pairs are bitwise equal. This establishes method
fidelity on those inputs, not generalization or scene-quality acceptance.

## Actual application timing and retained output

The final native run used CPU SAM, native Gazebo, JPEG 50, the supervised worker,
application API/storage and Chromium touch at 900×420. Times run from the script's
interaction boundary to the relevant enabled/render-ready action:

| Operation | Measured browser duration |
| --- | ---: |
| Box → alternatives ready | 3,021 ms |
| Additional point → refined mask ready | 331 ms |
| Apply lasso | 144 ms |
| Apply Brush Add | 155 ms |
| Apply Brush Erase | 160 ms |
| Apply Color Wand | 162 ms |

These are individual local native-app measurements, **not p50/P95, phone/network
measurements or throughput guarantees**. The first SAM image needs encoding;
subsequent same-image requests use the exact-source image-feature cache.

Undo returned 201 and restored the exact prior mask. Final Save returned 201,
the Library reloaded the reference, and its lineage contains both genuine SAM
jobs, operator edits, the restore operation and the undone Wand branch. Operator
supplied the name and grouping. There were no JavaScript page errors.

![Actual Color Wand result and operator-edit disclosure](native-wand.png)

![Actual crop approval](native-crop.png)

![Actual Library after Save and reload](native-library.png)

Viewport runs include [667×375](native-edit-667.png),
[390×844](native-edit-390.png) and [1440×900](native-edit-1440.png).
Apply/approval remains fixed while tool options own the contained scroll region.
Undo and cancel are on the image toolbar; two-finger navigation cancels an active
stroke. Zoom changes presentation, not source pixels or model input.

## Failures found and repaired during implementation

1. **First Undo check was insufficient.** The UI submitted the entire stored parent
   record to a strict two-field API; it returned 422. An early script continued
   with the unchanged Wand mask. That run did not prove Undo. The repaired UI sends
   only `job_id`/`candidate`; the final run asserts the actual 201 and exact restored
   mask. Original failed evidence is retained in
   `runs/2026-11-05-mask-editor/first-run-undo-not-applied.json`.
2. **Deferred cleanup erased a new Wand seed.** A tool-change effect could run
   after the next tap and clear its preview, leaving Apply disabled. Geometry is
   now bound to the current source/job/candidate/tool/mode and explicitly cleared
   on transitions, without delayed destructive effects. The native failure and
   regression remain in the workspace.
3. **Protocol/lifecycle hazards caught before deployment:** old worker heartbeats
   cannot qualify for protocol 2; unknown request schemas fail without inference;
   invalid edits release temporary motion exclusion; edit admission is nonblocking
   and Stop stays independent. Missing/incompatible logits fail explicitly.

## Checks, deployment and remaining gates

`make check`, `make test` (248 tests), `make build`, `make app-build` and
`make app-test` (58 browser plus 8 scheduler checks) pass. Tests include strict
API/ownership/revision/source bounds, cancellation during raster computation,
quota/deadline failures, bounded edit admission with concurrent Stop, retained
Library lineage/cleanup, fast tool changes, two-finger cancellation and source
coordinates after zoom. Default tests use explicit fixtures, not pretend SAM.

The phone host was restarted with the existing durable store. Its one object,
one saved reference and all 113 pre-existing enrollment blobs were preserved;
new columns snapshot historical job profiles rather than reinterpret them.
Original SAM CPU worker is ready. Public HTTPS read-only browser smoke passes;
three loaded asset hashes match the tested build. APK 0.2.0 is unchanged.
Private URL/pairing and full run artifacts are in
`runs/2026-11-05-mask-editor/phone-ready.json` and the adjacent directory.

Only the final owned phone session is left running. Disposable Gazebo/worker
sessions and their containers were stopped/removed; unrelated containers,
`.venv/`, checkpoints, upstream sources, user images and evidence remain intact.
The existing 64 MiB Telemetry recording failure is not repaired or concealed.

Required **unverified gates remain**: independently annotated held-out clutter,
touching/low-contrast/similar-color segmentation evaluation; 30-sequence actual
phone p50/P95 and touch/Back/background acceptance; physical PuppyPi execution.
This revision does not close those gates, the recognition/search gate or the
original capability-integrity review.

# Registration selection: diagnosis, configuration and editor research

Implementation follow-up: the user subsequently approved implementation. See the
[versioned contract](51-registration-mask-editor.md) and
[actual app/deployment evidence](research/2026-11-05-mask-editor/report.md).
The research-era state and diagnostic limitations below are preserved.

Date: 2026-11-05. Trigger: the user's `image9.png` shows repeated Exclude clicks
without a satisfactory mask. **This is research and a proposed method revision,
not a deployed segmentation repair.** The running app, draft, source, worker,
checkpoint and inference parameters were left unchanged. There were no paid API,
GPU or Docker experiments.

## Preserved case and exact replay

A read-only SQLite backup captured the same 960×720 Gazebo source as the phone's
08:54:18 UTC frozen image. The prompt contains one box, two Include and thirteen
Exclude points. Its box is approximately `[240.58, 235.52, 534.06, 435.42]`;
it contains chair/table/background as well as the intended red block.

The original pinned SAM 2.1 tiny predictor reproduced all three production binary
masks **pixel-for-pixel** on CPU. A forward pre-hook observed the actual box corner
labels `[2, 3]` preceding the fifteen click labels at the original prompt encoder.
Removing the box while retaining the points changed every returned mask. This
rules out an omitted box in this observed adapter call; it does not certify all
possible UI coordinate/lifecycle paths.

| Raw candidate | Model quality estimate | Foreground pixels | Exclude reference pixels inside mask |
| --- | --- | --- | --- |
| Mask 1 / original index 0 | 0.4572 | 21,574 | 2/13 |
| Mask 2 / original index 1 | 0.7664 | 15,728 | 0/13 |
| Mask 3 / original index 2 | 0.7728 | 15,485 | 0/13 |

Both Include reference pixels are inside all three masks. These checks use the
nearest rounded original source pixel; they are not semantic accuracy or IoU.
All scores are the model's own estimates, not calibrated correctness probabilities.
Mask 2/3 still include a visible chair fragment above/left of the intended block.

![Exact phone case: all original candidates](research/2026-11-05-segmentation-refinement/phone-three-masks.png)

The app's `useRegistration.sendPrompt` resets the preview to `setCandidate(0)`
after each submitted revision. It does not rank candidates by their model scores;
the editor does not display those scores. Consequently, another corrective click
can return the operator to this poor first branch even after selecting another
candidate. This is a presentation/selection-design defect. Genuine model execution
does not establish that the correction workflow is satisfactory.

## What the original SAM interface actually means

Inspected pinned source:

- [Image predictor](https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/sam2/sam2_image_predictor.py)
  accepts point coordinates/labels, box, optional prior mask logits, multi-mask
  selection and output-format/coordinate options.
- [Prompt encoder](https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/sam2/modeling/sam/prompt_encoder.py)
  embeds negative/positive points and the two box corners with learned embedding
  types. These are prompts, not guaranteed pixel labels or a hard crop.
- [Original interactive example](https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/notebooks/image_predictor_example.ipynb)
  chooses a preceding candidate's low-resolution logits and passes them into the
  next prediction with updated clicks. It also demonstrates single-mask output.

There is **no public per-click Include/Exclude weight parameter**. Multiplying
learned prompt embeddings or duplicating clicks to simulate a strength slider
would be a custom, unevaluated method; do not call that a supported setting.
Changing marker radius/opacity would only change its display.

The current adapter calls `predict(..., multimask_output=True)` without
`mask_input`. It stores the original low-resolution logits but never consumes
them on the next edit. It caches image embeddings, which is useful for latency,
but an embedding cache is not iterative mask refinement.

### Relevant parameters versus current app support

| Control | Upstream meaning | Current supported app state |
| --- | --- | --- |
| Include / Exclude | Foreground/background prompt types, labels 1/0 | Present, at most 32 points per draft prompt |
| Box | Two learned corner prompts | Present; no hard outside-box exclusion |
| `multimask_output` | Three ambiguity branches or one output branch | Always True; no operator refinement mode |
| `mask_input` | Prior low-resolution logits, normally 1×256×256 | Saved logits are not fed back |
| `mask_threshold` | Logit cutoff for the binary result, default 0 | Default 0; no app control |
| `max_hole_area`, `max_sprinkle_area` | Connected-component cleanup in low-resolution masks | Both 0; disabled |
| Backbone / checkpoint | Distinct trained tiny/small/base+/large configurations upstream | Exact tiny config/checkpoint pinned; another weight file alone fails verification |
| `normalize_coords`, `return_logits` | Input-coordinate/output contracts | Not quality sliders; changing them requires corresponding adapter semantics |

`points_per_side`, `pred_iou_thresh`, `stability_score_thresh` and `crop_n_layers`
belong to the separate automatic-mask-generator API. They do not tune the
current click/box predictor merely by appearing in an application settings form.
The pinned tiny architecture has a configured 1024 image size; an arbitrary
resolution change is not a validated quality/performance profile.

### CPU postprocessing is an actual blocked component

The original connected-component extension uses CUDA tensors. In an isolated CPU
probe, enabling both cleanup areas at 8 produced `cannot import name '_C'` and
the upstream warning that it was skipping postprocessing. **Cleanup acceptance:
FAIL**, although raw SAM prediction returned. The present app explicitly disables
these stages, so this probe does not reveal an active-app fallback.

Do not expose nonzero cleanup controls as functioning CPU features, suppress the
warning or advertise the unprocessed output as cleaned. Reusing OpenCV cleanup
instead would be a separate, explicitly named method revision, not execution of
this original extension. See [the upstream transforms](https://github.com/facebookresearch/sam2/blob/2b90b9f5ceec907a1c18123530e92e794ad901a4/sam2/utils/transforms.py).

## Original-model experiments on the copied source

The decoder runs were about 0.05–0.08 seconds after image encoding in this batch,
with four Torch CPU threads. Encoding is measured separately in the evidence.
These are component timings, not phone latency or a sustained FPS benchmark.

| Diagnostic, never deployed | Observed result |
| --- | --- |
| Current points + box, original three branches | Exact production-mask reproduction |
| Same input, original single-mask branch | Estimate 0.868; no original Exclude reference pixel violation, but chair residue remains |
| Same input + original Mask 3 logits, single-mask branch | Estimate 0.896; chair residue remains |
| Above + one explicit diagnostic Exclude on the chair `[326,257]` | Estimate 0.908; visibly less chair residue |
| New human-authored tight box `[332,282,454,414]`, no clicks | Three estimates 0.966/0.971/0.978; visibly closer to the intended block |
| Replay original click order with preceding-mask input | Final estimate 0.922; residual chair remains |
| Increase cutoff to 1 or 2 | Removes some foreground as well as leakage; at 2 the first branch loses an Include reference pixel |

The new box and added Exclude are diagnostic **human prompts**, not simulator
identity/geometry, automatic navigation or inferred object truth. Do not present
them as an autonomous improvement. No independent ground-truth segmentation or
held-out quality test was introduced; higher estimates alone are not an accuracy
pass. In particular, threshold changes did not update the quality head's scores.

![Offline actual SAM alternatives](research/2026-11-05-segmentation-refinement/sam-alternatives.png)

## Lasso, brush and photo-editor magic are different mechanisms

A tightly traced closed polygon can be rasterized and filled exactly as a human
selection. A loose circle includes background too; native SAM 2.1 has no lasso or
scribble argument. Sampling contour points or assigning arbitrary ±logit values
from a polygon would introduce a custom prompt-conversion method, not a released
SAM lasso pipeline.

| Tool | Actual method and interaction | Important boundary |
| --- | --- | --- |
| Polygon/freehand lasso | Human contour → filled manual mask | Exact human region, not AI-inferred object boundary |
| Brush Add / Erase | Human pixel edits to the proposal | Keep original model output and edit lineage; edited result cannot inherit its quality score |
| Color wand | Seed + contiguous color similarity; original `cv2.floodFill` | Tolerance/contiguity are genuine controls; color can leak across different objects |
| Magnetic lasso | Original `cv2.segmentation.IntelligentScissorsMB` shortest edge path between anchors | Canny thresholds/gradient limits/edge-cost weights are controls for this method, not SAM point weights |
| GrabCut touch-up | Original `cv2.grabCut`: color GMM + graph cuts, definite/probable FG/BG brush labels | Classical segmentation, with hard user labels; not a trained semantic detector or SAM |

[Photoshop's documented Magic Wand](https://helpx.adobe.com/photoshop/mobile/edit-images/make-selections/enhance-selections-with-the-magic-wand.html)
uses tolerance, contiguity and sample-size controls. Its lasso, color wand and
object-selection tools should not be treated as a single magic AI algorithm.
[OpenCV's original scissors API](https://docs.opencv.org/4.13.0/df/d6b/classcv_1_1segmentation_1_1IntelligentScissorsMB.html)
and [GrabCut tutorial](https://docs.opencv.org/4.13.0/d8/d83/tutorial_py_grabcut.html)
provide concrete reusable implementations; GrabCut's
[original SIGGRAPH 2004 paper](https://www.microsoft.com/en-us/research/publication/grabcut-interactive-foreground-extraction-using-iterated-graph-cuts/)
explains its interactive foreground/background method.

### Actual OpenCV diagnostics, not application features

The installed original OpenCV 4.13 functions ran against the copied RGB. The
scissors documentation's applyImage/buildMap/getContour sequence ran before the
anchored-contour experiment. GrabCut ran its rectangle example and the original
sample's corrective brush labels/radius; no algorithm was independently rewritten.

- Fixed-range wand, two human seeds, RGB tolerance 40: about 14,320 selected pixels
  in roughly 2 ms. With tolerance 70, it expands to about 108,044 pixels and leaks.
- Magnetic lasso with six human corner anchors: about 24,223 pixels in roughly
  1.99 s; the displayed result takes an incorrect path through the table opening.
- GrabCut with the current loose rectangle: about 39,220 pixels in 1.63 s. With
  original corrective brush labels: about 23,135 pixels in 3.24 s, still includes
  unwanted chair/background.
- Manual six-vertex polygon: about 14,530 pixels. This is a human-authored mask,
  not an independently evaluated model result or segmentation ground truth.

These runs demonstrate real functions and concrete failures, not that switching to
classical tools solves every object. Inference/algorithm service times exclude
phone transport, UI, storage and user effort.

![Actual separate editing-method diagnostics](research/2026-11-05-segmentation-refinement/editing-alternatives.png)

## Paper/repository alternatives inspected before recommending them

Actual source acquisition/inspection is recorded in
[the execution manifest](research/2026-11-05-segmentation-refinement/execution.json).
Original checkouts and fetched papers/materials are in ignored `.upstream/` and
`runs/2026-11-05-segmentation-refinement/`.

- **SegNext, CVPR 2024** — [paper/project](https://uncbiag.github.io/SegNext/),
  [actual author repository](https://github.com/uncbiag/SegNext), MIT, revision
  `4c45ce8bfa8d3121d36d71f0ff263555805dad89`. The paper describes clicks, boxes,
  polygons, scribbles and masks. However, the inspected released demo/controller,
  `BasePredictor.predict` and `get_prompt_feats` consume clicks plus a previous
  mask. A complete direct lasso/scribble entry path was not established. The demo
  has an explicit `--cpu` flag, but its checkpoints/dependency stack were not run
  here. **Not a qualified drop-in lasso backend.** Do not invent its missing API
  or claim paper-level breadth was integrated.
- **HQ-SAM 2** — [original repository](https://github.com/SysCV/sam-hq/tree/main/sam-hq2),
  Apache-2.0, revision `e696978d60352dc9a26b12631cd91781502c6546`. The released
  HQ-SAM 2 example/config/checkpoint path uses Hiera large and introduces HQ output
  controls. This is a different trained model, not a quality switch in our tiny
  checkpoint. Source was inspected; weights/inference/phone latency were not run.
- **DIG, WACV 2024** — [paper/project](https://joshmyersdean.github.io/dig/index.html),
  [repository](https://github.com/joshmyersdean/dig), revision
  `1635e3c051356db30e307786dbe748324ff01de2`. The inspected release provides dataset
  loading and the RICE metric. It is research/evaluation material, not a ready
  universal gesture segmentation model to attach to the app.

Some direct documentation downloads returned HTTP 403; those failures remain in
the material manifest. The web-reader records, actual versioned OpenCV header/
implementation/examples and successfully fetched PDFs remain available. Do not
claim every page was downloaded as HTML.

## Concrete proposed application revision — not yet approved or implemented

### First: repair candidate choice and genuine SAM refinement

1. Display candidate thumbnails and the original quality estimates. Recommend the
   highest-estimated original candidate using the author's demonstrated argmax,
   while preserving raw indices, alternatives and explicit human approval. Never
   call the recommendation confirmed identity or accuracy.
2. Separate **New selection / Show alternatives** from **Refine this mask**.
   Fresh selection requests three original branches. Refinement sends the full
   current point/box prompt plus the explicitly selected parent's original
   low-resolution logits, and requests the original single-mask branch. Keep
   stability-based automatic branch substitution disabled; no model/device fallback.
3. Add schema/profile v2 rather than reinterpreting old jobs. Store the parent job,
   raw candidate index, logits hash, source/pixel hash, full prompt, threshold,
   output mode and resulting raw arrays/provenance. Reject a wrong owner/image,
   missing logits, stale selection/generation or changed checkpoint explicitly.
4. Preserve one native computation plus one replaceable complete pending request.
   A pending refinement carries its explicit immutable parent; never use whichever
   mask happens to remain in a global worker cache. Undo restores explicit prior
   state; a superseded/failed parent must not become an implicit fresh request.
5. Retain exact frozen pixels, shared viewport transforms and decode/approval
   readiness. Opening the editor still requires Stop; no motion authority changes
   are introduced by mask handling.

### Next: a separate, honest mask editor

Add **Edit mask** with polygon/freehand lasso and brush Add/Erase, per-operation
Undo, preview and explicit Apply/Approve. Store the original model mask separately
from the human-modified mask. Save source coordinates/radius/vertices, parent,
actor/time and operation order. Label the final method `SAM proposal + operator
edits` or `operator polygon`, and do not reuse a raw model score for edited pixels.

A later **Color wand — OpenCV** can expose tolerance, contiguity and Add/Subtract
as an explicitly selected editing operation. Magnetic lasso/GrabCut remain lower
priority because their observed failures/latency do not support calling them
better defaults. None is an automatic substitute for failed SAM inference.

A learned loose-lasso/scribble backend requires another reviewed source/checkpoint/
input-path execution and quality experiment before integration. Do not label a
handful of sampled clicks as execution of SegNext's full method.

### Acceptance before promotion

- Retain this exact failed case and a separate, independently annotated held-out
  set of clutter, touching objects, low contrast and similar colors. Specify
  semantic/boundary quality targets before evaluation; this one case has no IoU pass.
- Compare original upstream and adapter calls on paired pixels/prompts/logits.
  Demonstrate that the next job really uses the selected parent and fails when
  its required source/logits are removed. Measure prompt consistency separately
  from identity/segmentation accuracy.
- Test candidate alternatives, rapid edits, Undo, cancellation, ownership changes,
  restart and readiness on all supported viewports; exercise phone gestures and
  include end-to-end p50/P95 timings. CPU decoder timings do not qualify that gate.
- Validate manual edits as manual operations and keep lineage/method disclosure
  through Library export. They do not qualify recognition/search or close the
  existing critical review.

The existing app remains v1 during this research. No new UI buttons, weights,
postprocessing, selection policy or refinement semantics were published.

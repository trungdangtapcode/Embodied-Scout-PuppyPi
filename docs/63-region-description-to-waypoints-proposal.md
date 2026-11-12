# Region description to language-conditioned waypoints

Date: **2026-11-07**. User-proposed method revision for investigation:
**selected mask/box → VLM description → language query → waypoint policy**.
Status: **RESEARCH / CONCRETE COMPONENT CANDIDATES; NOT IMPLEMENTED OR EXECUTED**.
The user proposed this bridge; no specific caption model, GPU run or autonomous
deployment was authorized by this investigation. No prior feature gate is closed.

## 1. Answer and scope

**The interfaces can be composed this way.** An external region-captioning model
can produce language that the genuine MiniCPM, VLX-Go, LightNav or ReferTrack
policy consumes through its original text interface. Their lack of native mask
input does not prevent this separately designed bridge.

However, converting a selected region into text is a **lossy target-description
stage**, not an identity-preserving guarantee. The combination must be named and
evaluated as a project composition. No individual cited paper establishes that
this complete composition follows the exact instance selected in our app.

## 2. Concrete research components

| Stage / candidate | Genuine research/source capability | Fit and evidence limit |
| --- | --- | --- |
| **Describe Anything (DAM), ICCV 2025** | Original model takes image + localized region/mask and produces detailed text | Direct candidate for the user's first stage; actual source cloned/read and checkpoint manifest verified; no model loaded |
| **MiniCPM-RobotTrack** | Original RGB/history + text → eight robot waypoints; original controller has forward/yaw option | First smaller deployment-oriented shadow comparison; no direct mask input or exposed grounded target selection |
| **VLX-Go** | Original RGB/history + instruction → eight waypoints | Also fits the text bridge; checkpoint-to-DAgger mapping, terms and lateral-motion adaptation remain unresolved |
| **ReferTrack** | Original text + visual history/person box catalog → selected catalog slot and trajectory | More observable language-to-target-to-waypoint path; heavier and person-specific; selected slot is model output, not verified identity |
| **LightNav** | Original RGB/history + instruction → decoded SE(2) trajectory | Also accepts the query; heavier resource footprint and original odometry/MPC execution dependencies remain |
| **USS** | Paper's native spatial prompting → waypoints | Does not need the text bridge for box/mask prompting, but original policy/checkpoint release still unverified |
| **FAn** | Original visual/click/image/text reference → tracking and robot following | Different alternative preserving visual reference; original drone controller and incomplete DeAOT acquisition remain gaps; not this learned-waypoint composition |

Sources: [Describe Anything paper](https://arxiv.org/abs/2504.16072),
[official DAM source](https://github.com/NVlabs/describe-anything),
[MiniCPM source](https://github.com/OpenBMB/MiniCPM-Robot),
[VLX-Go paper](https://arxiv.org/abs/2610.19361),
[ReferTrack paper](https://arxiv.org/html/2607.20061v1),
[LightNav paper](https://arxiv.org/html/2608.30935v2),
[USS paper](https://arxiv.org/html/2606.25880v2),
[FAn source](https://github.com/alaamaalouf/FollowAnything).

## 3. Why DAM is a real mask-to-text candidate

New original checkout: `.upstream/follow-describe-anything/`, pin
`153ad3d33c29324e9197f565547c6bc8500da02d`. Acquired paper/materials and
[inspection report](research/2026-11-07-region-to-query/report.md) retain hashes,
license and original component identities.

`dam/describe_anything_model.py` defines the actual interface:

```text
DescribeAnythingModel.get_description(image_pil, mask_pil, query, ...)
```

The original implementation processes a binary mask aligned with the image,
constructs a full/focal region representation and generates text. This is
genuine spatial conditioning, unlike the attention/history/loss masks in
[MiniCPM/VLX](62-target-prompts-and-history-audit.md).

The author example converts points/boxes to a mask with SAM, then passes that
mask to DAM. For our already approved SAM registration region, the candidate
integration would pass the exact saved image/mask pair through DAM's original
mask interface. It must not select a newer frame, infer a new region or pretend
an operator-edited mask was solely SAM output.

The [actual DAM-3B checkpoint](https://huggingface.co/nvidia/DAM-3B) manifest is
public/ungated at the checked revision and lists language, vision, projector
and context-provider weights. Only metadata/config/license were acquired;
large weights and original inference remain untested. Code declares Apache-2.0;
weights declare NVIDIA Noncommercial License. Its original generation path
includes `.cuda()`; no CPU compatibility or runtime memory/FPS is qualified.

DAM's detailed caption is not automatically a **discriminative referring
expression among all visible candidates**. Its actual regional-description
capability does not certify a unique target name, person identity or calibrated
absence decision.

## 4. Proposed bridge and honest ownership

```text
Operator-approved frozen RGB frame + selected mask/box
    -> original DAM regional captioning
    -> recorded target description and explicit language instruction
    -> original MiniCPM / VLX-Go / ReferTrack / LightNav policy
       plus actual current RGB and that policy's own history
    -> original model's waypoint trajectory
    -> separate approved controller/admission/robot execution
```

This is a proposed authored architecture, not an execution trace.
The papers supply original learned components. The project must own and disclose
query construction, approval/versioning, target binding, timing, admission and
evaluation. Do not call a templated instruction a learned identity verifier.

Illustrative instruction, **not a generated model result**:

> Follow the person wearing a red jacket and carrying a black backpack.

Record the raw DAM caption, the exact submitted instruction and its tokenization,
including any user correction or project transformation. Do not silently replace
a model failure with a manual caption and report automatic region understanding.

MiniCPM and VLX inspected text paths truncate to 128 tokens; ReferTrack's original
instruction embedding uses a 512-token maximum. A long DAM paragraph can lose
the distinguishing attribute when passed through a shorter tokenizer budget.
The query-length/description-selection rule therefore needs an explicit design
and held-out evaluation; do not claim every full caption is consumed unchanged.

## 5. Why ReferTrack is relevant to validating the bridge

Its original model `inference_refer_navigation` takes current candidate boxes,
text and visual/bbox history. Pass one predicts a catalog slot; pass two predicts
the trajectory conditioned on that predicted slot. The actual return includes
`trajectory`, `pred_slot` and `sub_logits`. The original wrapper maps `pred_slot`
back to a candidate box/history. The inspected catalog uses YOLO11x/ByteTrack
person proposals, not arbitrary operator masks.

This allows a **visible grounding check**: on the same frozen source image,
compare the person selected from the generated query with the operator-selected
region. That is a same-frame association check, not proof of long-term identity.
Never force the desired catalog slot or insert simulator identity to make it pass.
Any new threshold or verdict rule must be disclosed/agreed rather than inheriting
the paper's validity from its model outputs.

`NO_EXIST` is also an original possible output. The inspected upstream still
produces a trajectory when the catalog is empty/missing; do not claim that this
automatically gives our app a Stop guarantee. A receiver/authority interpretation
and independent target-loss gate need a reviewed design. Logits are not calibrated
identity probabilities without evaluation.

## 6. Preserved counterexample: text can erase the user's choice

An authored requirement example, not a model execution:

- Operator selects person A. Person B wears the same red shirt/black trousers.
- Region captions for both could yield the same phrase, such as “person in red.”
- The current scene and downstream text query can then be identical whether the
  operator originally selected A or B. The waypoint policy no longer receives
  the distinction encoded by the two original masks.

More detailed captions may help when genuinely distinguishing features exist;
they cannot guarantee uniqueness when appearance descriptions collide. “On the
left” is also tied to a capture/camera state that can change. Generated attributes
may be wrong, hidden in later views or shared by distractors.

The approved source mask/reference lineage must remain available independently
of the text. A separate visual binding/re-identification method could address
the gap, but is another explicit researched component/design, not a few hidden
matching rules or an assumed feature of a language waypoint policy.

## 7. Timing and lifecycle proposal

- Run region captioning during explicit target setup or an explicit refresh,
  not on every stream frame. This is a proposed scheduling choice, not a proven
  latency result or automatic recovery algorithm.
- Keep exact source ID/pixels/mask, query/model revisions and approving actor.
  Caption delay or human confirmation can make the original anchor old.
- Before any future motion, re-establish target binding on a fresh source through
  an agreed method. Do not project an old region onto a new frame, process a
  growing historical backlog or declare an old caption current visual evidence.
- Preserve each policy's original history/reset semantics. New target/query or
  camera ownership must not silently reuse an unrelated episode history.
- Leave Stop and manual authority outside the VLM/model jobs. Bound setup work,
  replacement, cancellation and resource usage; late results cannot rearm motion.
- Caption/model resource residency and setup delay require measurements. DAM
  adds another learned model; a text bridge is not free compute. No GPU job or
  paid inference was started for this research.

## 8. Proposed evaluation before claiming selected-instance Follow

1. Full asset/license/dependency closure and genuine upstream DAM/follower examples.
2. Exact source-mask-to-description lineage, factual visible attributes and text
   token-budget checks. Preserve hallucinated/ambiguous captions as failures.
3. Same-frame query-to-target grounding against the approved region, with raw
   selected boxes/slots and misses visible. No imposed ground-truth selection.
4. Held-out same-clothes distractors, crossings, camera turns, partial/full
   occlusion, exits/re-entry and newly visible contradictory attributes.
5. Per-stage quality and end-to-end exact-target success, identity switches,
   wrong-person-follow, collisions, target-loss stopping and sustained source-age
   measurements. Keep synthetic/simulator/phone/physical gates separate.

Suggested comparisons: the actual emitted query versus a clearly labeled
operator-written reference query, MiniCPM versus VLX/ReferTrack on the same
agreed cases, and raw caption versus a separately reviewed concise-query method.
An operator reference is evaluation evidence, never a runtime model-failure
fallback. No acceptance threshold has been weakened or retrospectively set.

## 9. Disposition

**DAM → text → MiniCPM** is a concrete candidate for a smaller deployment-oriented
shadow experiment. **DAM → text → ReferTrack** is a concrete candidate when
observing the grounded target choice is a priority. VLX-Go also accepts the text
bridge. These recommendations are source-based design inferences, not executed
pipeline results or a claim that one composition is scientifically validated.

The user's original selected-instance requirement stays OPEN/FAIL until the
complete bridge preserves the intended target and passes its real acceptance
criteria. Research and source acquisition do not authorize a specific deployment
or resolve missing task identity/loss/control gates.

## 10. 2026-11-11 requested GPU trial

The user subsequently authorized a GPU trial on this machine. The
[actual admission experiment](research/2026-11-11-region-waypoint-gpu/report.md)
establishes working CUDA math and current authenticated DINOv3 URL access, but
**FAILS model admission**: original DAM language weights alone are 5.03 GiB at
FP16 against 2.77 GiB actual free device memory. No complete checkpoint/model,
caption, waypoint, composition or app-follow execution occurred. The proposal
and its exact-instance/quality/control gates are unchanged; historical source-only
statements above describe the original 2026-11-07 investigation.

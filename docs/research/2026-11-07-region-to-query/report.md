# Region-to-query bridge: original component investigation

Date: **2026-11-07**. The user proposed VLM description of an approved mask/box,
then a language query driving a waypoint policy. The
[concrete proposal](../../63-region-description-to-waypoints-proposal.md)
compares applicable components and preserves the exact-instance acceptance gap.
**Source/material research only, not a pipeline execution.**

## Actual acquisition and inspection

Original [NVlabs/describe-anything](https://github.com/NVlabs/describe-anything)
was cloned sparsely under `.upstream/follow-describe-anything/`, pin
`153ad3d33c29324e9197f565547c6bc8500da02d` (2025-06-25). Original README,
license, dependency config, caption API, focal/mask processing, builder, mask-aware
vision implementation, SAM example and interactive mask demo were inspected.
No source patch or guessed API implementation was written.

The paper [Describe Anything: Detailed Localized Image and Video Captioning](https://arxiv.org/abs/2504.16072),
ICCV 2025, was acquired as v1 HTML. The official
[DAM-3B manifest](https://huggingface.co/nvidia/DAM-3B) was fetched at revision
`0797bedd98d645cd021379a4661ee233da279bba`, public/ungated at check time.
Original pinned config, card and weight license were also fetched successfully.
The [inventory](source-inventory.json) preserves URLs, timestamps, source/response
hashes and upstream-reported tensor digests.

The manifest lists **7,119,837,996 bytes (~7.12 GB)** across language shards,
vision tower, projector and context-provider tensors. This is download metadata,
not actual local tensor acquisition, parameter counting or runtime VRAM. No
large tensor was downloaded. Code is Apache-2.0; model weights declare NVIDIA
Noncommercial License. Complete dependency and load qualification remain open.

## Relevant concrete source findings

- Actual original caption API is
  `DescribeAnythingModel.get_description(image_pil, mask_pil, query, ...)`.
  It processes aligned binary mask/image tensors and full/focal context. This
  is native region conditioning, unlike MiniCPM/VLX history/loss masks.
- Original author SAM example converts points/boxes into a mask before calling
  DAM; the caption API can receive an already available mask. Our proposed
  source is the exact immutable approved registration pair, not a newer image.
- Original generation includes `.cuda()` and FP16 image tensors. CPU execution,
  memory, throughput and latency were not established or tested.
- Original model generation can return a long caption, while inspected MiniCPM
  and VLX text paths cap at 128 tokens. ReferTrack's instruction embedding caps
  at 512. Query construction/token preservation therefore needs evaluation.
- Previously cloned original ReferTrack inference was traced again: text and
  a person catalog produce `pred_slot`, then a trajectory. Its wrapper maps
  selected slots to box history. No operator mask is forced into that slot.
- ReferTrack's `NO_EXIST` case still generates waypoints in the inspected path.
  It is not an automatic application Stop or an independently verified identity.

## Requirement trace and verdict

| Link | Actual state |
| --- | --- |
| User method idea | Selected region → VLM description → text query → waypoints |
| Genuine first-stage candidate | DAM paper, original source and checkpoint metadata acquired/inspected |
| Genuine downstream candidates | Original MiniCPM/VLX/ReferTrack/LightNav text interfaces inspected previously; ReferTrack selection path re-read |
| Processing executed | Fetch, sparse checkout, source/config inspection and file hashing |
| Data sent to learned model | None |
| Example/adapter/app execution | Not run / not implemented |
| User-visible result | Concrete proposal, original-component trace and preserved ambiguity counterexample |
| Identity quality / robot safety | No joint validation; same-description collisions can erase region choice |

This is a **new project composition**, not a reproduction of one paper's complete
method. Native MiniCPM/VLX spatial-prompt verdicts remain unchanged: the proposed
bridge supplies text through their existing interfaces. The original exact-target,
target-loss, temporal/control and physical gates remain OPEN/FAIL.

No paid inference, GPU allocation, original model example, environment change,
worker/server/container start, app build/restart, robot motion or training.
User images and ignore rule remain untouched; no cleanup was performed. Source
and raw materials are preserved under ignored workspace artifacts. No commit or
remote publication in this turn. Required validation: `make check` and direct
source/acquisition-hash checks; those do not establish model execution.

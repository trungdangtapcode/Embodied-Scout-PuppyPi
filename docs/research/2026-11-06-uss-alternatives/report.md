# USS alternatives: material and source collection

Date: **2026-11-06**. The user requested collecting alternatives and comparing
them with LightNav. The [comparison](../../60-following-candidate-comparison.md)
covers nine main candidates plus controllers and a release watchlist.
**Source/material collection only; no model execution or app integration.**
USS policy/checkpoint acquisition remains FAIL. No replacement method was
selected or implemented; the active phone deployment is preserved.

## Actual source acquisition

Five additional original repositories were cloned with blob filtering and sparse
checkouts under ignored `.upstream/`. Selected configuration/inference/controller
files were materialized and inspected. No upstream source was edited. These are
not complete installed runtimes.

| Source | Local checkout | Pinned revision |
| --- | --- | --- |
| [MiniCPM-Robot](https://github.com/OpenBMB/MiniCPM-Robot) | `.upstream/follow-minicpm-robot/` | `f666593066641d2c0cef06bc17bfb1e954547674` |
| [VLX-Go](https://github.com/om-ai-lab/VLX-Go) | `.upstream/follow-vlx-go/` | `1818ba22e2c8e472653b60fa57eaea9bd14743c5` |
| [OmTrackVLA](https://github.com/om-ai-lab/OmTrackVLA) | `.upstream/follow-omtrackvla/` | `e9cb1fbd57f8dbcf98c460914251cbcbe20f2f57` |
| [Offline EVT](https://github.com/wukui-muc/Offline_RL_Active_Tracking) | `.upstream/follow-offline-evt/` | `00639410e39e4756f59882cfdeef8eda0b43be5b` |
| [OA-VAT](https://github.com/SHWplus/OA-VAT) | `.upstream/follow-oa-vat/` | `93745e31b4e678475b665f97d73c24441208114d` |

The [inventory](source-inventory.json) records commit dates, source file hashes,
license findings, model revisions, tensor metadata and fetched-material receipts.
Earlier LightNav/ReferTrack/FAn/ViSP/Nav2/TrackVLA/USS acquisitions are referenced;
they are not counted as newly executed integrations.

## Relevant original code paths inspected

| Candidate | Original path | Material finding / unresolved dependency |
| --- | --- | --- |
| MiniCPM | `MiniCPM-RobotTrack/realworld/sample/http_minicpm_robot_track_server.py`, `waypoint_controller.py`, model config | DINOv3/SigLIP → history → eight `(x,y,yaw)` waypoints; original controller defaults to no lateral motion, direct index 1 / 0.1 s and clipping. Runtime accepts image/instruction/reset, not operator box/mask. Go2 speed claims use Orin NX 16 GB; no Pi-only evidence |
| VLX | `vlxgo/agent.py`, `runtime.py`, vision, `deployment/engine_server.py`, model config | Both encoders required; history 31, eight waypoints. Request has ID/image/instruction, no mask or source timestamp. Service timing excludes decode. Released checkpoint-to-final-paper-stage mapping not established |
| OmTrackVLA | Root model, `trained_agent.py`, HF wrappers, README | Released predecessor; Habitat evaluator also reads simulator state for metrics. Legacy `GTBBoxAgent` name alone cannot establish inference inputs; paired-path audit remains needed |
| Offline EVT | `agent_CNN_LSTM.py`, modified DEVA evaluation/text processor, recurrent networks | Grounded-SAM/DEVA colored target/obstacle scene → recurrent CQL-SAC → two denormalized actions. Binary Cutie mask is not the original representation. Original evaluation explicitly uses CUDA; paper robot host uses RTX A3000 |
| OA-VAT | `dp/dp_inference.py`, `dp/dp_rescue.py`, README/card/paper | Diffusion recovery takes RGB/current-or-predicted box, predicts 3D chunks converted to Tello control. Missing box can become a centered box; errors can return `None`; device selection can choose CPU. None of these defaults was run/adopted |

MiniCPM code/model declare Apache-2.0 with separate third-party terms. VLX source
is Apache-2.0 but fetched model license metadata is absent. OmTrackVLA HF metadata
declares MIT while root README mentions Apache-2.0 and no root LICENSE was found.
Offline EVT's nested DEVA is CC-BY-NC-SA-4.0; root policy/checkpoint terms were not
found. OA-VAT's card explicitly leaves weight terms undecided; nested DP MIT
does not license the whole release. These gaps need resolution before reuse.

## Checkpoint and material state

Original Offline EVT policy actually acquired from the pinned Git checkout:

- Path: `.upstream/follow-offline-evt/trained_models/CQL-SAC-FlexibleRoom_cnn_lstm_deva_42kstepCQL-SAC-2stCQL-SAC600.pth`.
- Size: **2,731,251 bytes**.
- Independently computed SHA-256: `3670b6b492946e109773185613056d89d1c1f45ae0bfa00311d3ade2d8082b1e`.
- Not deserialized/imported/executed; perception weights/dependencies not prepared.

Ignored `runs/2026-11-06-uss-alternatives/` retains four official HF manifests,
pinned MiniCPM/VLX cards/configs and OA-VAT card, official MiniCPM guides, paper
HTML for Offline EVT v2/VLX-Go v2/OA-VAT v1, and raw fetch receipts/hashes.
Large HF tensors were **not downloaded**. Their upstream LFS digest metadata
is not a locally recomputed tensor hash. Only the small Offline EVT policy was
downloaded; no model was loaded.

## Requirement trace and evidence verdict

| Link | Actual state |
| --- | --- |
| Requirement | Collect alternatives against LightNav, preserving exact-object and realtime requirements |
| Method | Fetch materials; clone/pin/inspect original code; compare actual interfaces/releases |
| Entry points | Original source files above, hashed in inventory |
| Inputs | Author source/papers/cards/configs/manifests; no new camera-model input |
| Processing executed | Network fetching, sparse checkout, text/config inspection and hashing |
| User-visible result | Document 60 and provenance artifacts; no app change |
| Software/model execution | Not attempted; no new candidate adapter |
| Quality/performance | Author claims, with hardware/protocol limits; no reproduced benchmark |
| Environment | Host material acquisition; no phone/robot/GPU/new simulator experiment |
| USS gate | Policy/checkpoint acquisition FAIL; USS-first choice unchanged |

No dependency installation, paid calls, GPU/containers/servers, robot commands
or app/APK rebuild occurred. Source/evidence remains; no trial runtime needed
cleanup. No author messages sent. User requested leaving documentation unstaged
and uncommitted for a later batch. Required verification: `make check`.

Verification completed: `make check` passed Ruff, documentation links, commit
history validation and tracked/staged whitespace checks. New JSON inventories
and acquired artifact hashes were also checked directly. These checks establish
documentation/provenance consistency, not model execution or following quality.

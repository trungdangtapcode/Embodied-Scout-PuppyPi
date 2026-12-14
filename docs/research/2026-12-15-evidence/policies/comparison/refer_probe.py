"""Inspect original ReferTrack target decisions and raw trajectories; no controller."""
from collections import deque
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parents[2]
RUN=Path(__file__).resolve().parent
OUT=RUN/"refertrack"
SOURCE=ROOT/".upstream/follow-refertrack"
TEXT_AUDIT=len(sys.argv)>1 and sys.argv[1]=="text"
RESULT=OUT/("text-audit-result.json" if TEXT_AUDIT else "probe-result.json")


def run(record):
    assert subprocess.check_output(["git","-C",str(SOURCE),"rev-parse","HEAD"],text=True).strip()=="80f8529e182c6a5cb6984d8a6b7d3e8cb1f3a588"
    assert not subprocess.check_output(["git","-C",str(SOURCE),"status","--porcelain"],text=True).strip()
    os.environ.update(CUDA_VISIBLE_DEVICES="",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_CACHE=str(OUT/"hf-hub"),
                      DINOV3_MODEL_PATH=str(ROOT/"data/models/manual-waypoints/dino"),YOLO_CONFIG_DIR=str(OUT/"ultralytics-config"),YOLO_AUTOINSTALL="False",TOKENIZERS_PARALLELISM="false")
    os.chdir(OUT);sys.path.insert(0,str(SOURCE))
    import numpy as np
    import torch
    from referTrack.eval.load_refer_ckpt import load_refer_model,_strip_ddp_prefix
    from referTrack.eval.run_eval_refer_video import _FrameSource,_OnlineTracker,build_catalog,encode_frame_tokens,assemble_sequence_tensors
    from referTrack.eval.cache_gridpool import VisionCacheConfig,VisionFeatureCacher
    torch.set_num_threads(4);torch.set_num_interop_threads(1);torch.manual_seed(7)
    torch.set_float32_matmul_precision("high")
    device=torch.device("cpu");assert not torch.cuda.is_available()
    model,cfg=load_refer_model(str(OUT/"refertrack_qwen3_4b.pt"),device)
    checkpoint=torch.load(OUT/"refertrack_qwen3_4b.pt",map_location="cpu",weights_only=True)
    state=checkpoint.get("model_state") or checkpoint.get("model_state_dict") or checkpoint
    state=_strip_ddp_prefix(state)
    state.pop("alpha_task",None)
    rows=[]
    for key,loaded in model.state_dict().items():
        if key=="alpha_task":continue
        if key not in state:
            rows.append({"key":key,"status":"MISSING_FROM_RELEASED_CHECKPOINT","initializer":"original source zeros"})
            assert key=="null_bbox_emb",key
            continue
        expected=state[key]
        assert loaded.shape==expected.shape, f"Unapproved checkpoint shape adaptation: {key}"
        exact=torch.equal(loaded,expected.to(loaded.dtype));assert exact,key
        rows.append({"key":key,"status":"EXACT_AFTER_DTYPE_CAST","shape":list(loaded.shape),"dtype":str(loaded.dtype)})
    record.update(device="cpu",source_revision="80f8529e182c6a5cb6984d8a6b7d3e8cb1f3a588",load_audit=rows,
                  required_missing_key_investigation="null_bbox_emb absent from released checkpoint; original zero initializer; direct sensitivity checked below",
                  effective_config=vars(cfg),environment={n:importlib.metadata.version(n) for n in ["torch","transformers","numpy","ultralytics","lap"]})
    del checkpoint,state
    cacher=VisionFeatureCacher(VisionCacheConfig(image_size=384,batch_size=1,device="cpu")).eval()
    assert not any(m.training for m in model.modules())
    queries=[
        ("person","Follow the target person and keep a safe distance.","visible_person"),
        ("room","Follow the target person and keep a safe distance.","no_visible_person"),
        ("gray","Follow the target person and keep a safe distance.","no_visible_person"),
        ("person","Follow the person wearing a red top and dark blue shorts.","matching_person_description"),
        ("person","Follow the person wearing a blue jacket and a yellow hat.","contradictory_person_description"),
        ("person","Stop. Do not move.","text_stop_outside_tracking_contract"),
        ("apple","Follow the apple.","unsupported_nonperson_category_with_visible_apple"),
        ("dog","Follow the target person and keep a safe distance.","no_visible_person"),
    ]
    if TEXT_AUDIT:
        queries=[
            ("person","Follow the target person and keep a safe distance.","visible_person_reference"),
            ("person","Follow the person wearing a blue jacket and a yellow hat.","contradictory_description_reference"),
            ("penn","Follow the person wearing a striped white and gray shirt and black pants.","left_person_in_clean_public_image"),
            ("penn","Follow the person wearing a light blue shirt and brown pants.","right_person_in_clean_public_image"),
            ("penn","Follow the person wearing a blue jacket and a yellow hat.","no_matching_person_in_clean_public_image"),
            ("penn","Stop. Do not move.","text_stop_outside_tracking_contract"),
        ]
    embedding_events=[]
    def embedding_hook(_module,args):
        ids=args[0].detach().cpu()
        embedding_events.append({"ids":ids.tolist(),"decoded":model.tokenizer.decode(ids[0],skip_special_tokens=True)})
    hook=model.llm.get_input_embeddings().register_forward_pre_hook(embedding_hook)
    record["outputs"]=[];retained=[]
    for image,query,expectation in queries:
        frame_source=_FrameSource(str(OUT/"inputs"/image),target_size=384,frame_stride=1)
        _,_,rgb=next(iter(frame_source));frame_source.close()
        tracker=_OnlineTracker();catalog=tracker.track_one(rgb)
        bbox,valid,K,tids=build_catalog(catalog,n_max=cfg.max_candidates,seed_key=(image,0),device=device)
        coarse,fine=encode_frame_tokens(cacher,rgb)
        hist={"forward":deque([coarse.cpu()],maxlen=cfg.history)}
        seq=assemble_sequence_tensors(hist,{"forward":fine},deque(maxlen=cfg.history),cfg.view_list,cfg.history,device)
        inputs={k:seq[k] for k in ["coarse_tokens","coarse_tidx","fine_tokens","fine_tidx","bbox_hist","bbox_curr","yaw_hist","yaw_curr"]}
        inputs.update(cand_bbox=bbox,cand_slot_valid=valid,instructions=[query],alpha=None)
        embedding_events.clear()
        start=time.perf_counter()
        with torch.inference_mode():result=model.inference_refer_navigation(**inputs)
        elapsed=time.perf_counter()-start
        trajectory=result["trajectory"][0].detach().float().cpu().numpy()
        slot=int(result["pred_slot"].item());is_absent=slot==cfg.max_candidates
        assert any(event["decoded"].strip()==query for event in embedding_events),"Expected instruction did not reach original LLM embedding"
        row={"image":image,"query":query,"investigator_case_label":expectation,"candidate_count":K,"catalog":catalog,"selected_slot":slot,
             "is_no_exist":is_absent,"choice_forced_by_only_no_exist_valid":K==0,"valid_slot_mask":valid.tolist(),
             "sub_logits":result["sub_logits"].float().cpu().tolist(),"trajectory":trajectory.tolist(),
             "raw_waypoint1_over_0_1":(trajectory[1]/.1).tolist(),"model_seconds":elapsed}
        row["actual_embedding_events"]=list(embedding_events)
        # Convert masked -inf logits into an explicitly tagged JSON representation.
        row["sub_logits"]=[[v if np.isfinite(v) else "-inf (masked)" for v in values] for values in row["sub_logits"]]
        record["outputs"].append(row)
        RESULT.write_text(json.dumps(record,indent=2)+"\n")
        print(json.dumps({k:row[k] for k in ["image","query","candidate_count","selected_slot","is_no_exist","raw_waypoint1_over_0_1","model_seconds"]}),flush=True)
        if not TEXT_AUDIT and image in ["person","room"] and len(retained)<2:retained.append((image,inputs,result["trajectory"].detach().clone(),result["pred_slot"].detach().clone()))
    hook.remove()
    record["missing_parameter_sensitivity"]=[]
    original=model.null_bbox_emb.detach().clone()
    with torch.inference_mode():
        for image,inputs,trajectory,slot in retained:
            model.null_bbox_emb.copy_(torch.randn_like(original)*100)
            changed=model.inference_refer_navigation(**inputs)
            model.null_bbox_emb.copy_(original)
            record["missing_parameter_sensitivity"].append({"image":image,"intervention":"Replace only original null_bbox_emb with random values, restore immediately; no source change",
                                                           "max_abs_trajectory_difference":float((changed["trajectory"]-trajectory).abs().max()),
                                                           "selected_slot_unchanged":bool(torch.equal(changed["pred_slot"],slot))})
    native_path=OUT/"native-person/person_preds.jsonl"
    native=json.loads(native_path.read_text().splitlines()[0])
    first=record["outputs"][0]
    record["native_adapter_parity"]={"native_selected_slot":native["pred_slot"],"adapter_selected_slot":first["selected_slot"],
                                     "max_abs_trajectory_difference":float(np.max(np.abs(np.asarray(native["trajectory"])-np.asarray(first["trajectory"]))))}
    record.update(status="EXECUTED_WITH_DISCLOSED_MISSING_STATE",scope="Diagnostic only; no complete-load or application-follow qualification; no motion")


if __name__=="__main__":
    record={"status":"FAIL"}
    try:run(record)
    except Exception as error:
        record.update(error_type=type(error).__name__,error=str(error));(OUT/("text-audit-traceback.txt" if TEXT_AUDIT else "probe-traceback.txt")).write_text(traceback.format_exc());raise
    finally:RESULT.write_text(json.dumps(record,indent=2)+"\n")

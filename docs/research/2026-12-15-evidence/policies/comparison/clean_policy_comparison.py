"""Run genuine small policies on a clean two-person frame and changed instructions."""
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
MODE=sys.argv[1]
assert MODE in {"minicpm","vlx"}
os.environ.update(CUDA_VISIBLE_DEVICES="",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_LOCAL_FILES_ONLY="1",
                  DINOV3_MODEL_PATH=str(ROOT/"data/models/manual-waypoints/dino"),SIGLIP_MODEL_PATH=str(ROOT/"data/models/manual-waypoints/siglip"),
                  VLXGO_DEVICE="cpu",VLXGO_ATTN_IMPL="sdpa",VLXGO_ATTN_STRICT="1")


def run(record):
    import numpy as np
    from PIL import Image
    import torch
    torch.set_num_threads(2);torch.set_num_interop_threads(1);torch.manual_seed(7)
    assert not torch.cuda.is_available()
    observed={}
    if MODE=="minicpm":
        source=ROOT/".upstream/follow-minicpm-robot/MiniCPM-RobotTrack/realworld/sample/http_minicpm_robot_track_server.py"
        sys.path.insert(0,str(source.parent))
        spec=importlib.util.spec_from_file_location("original_clean_minicpm",source);module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
        args=module.build_parser().parse_args(["--device","cpu","--model_dir",str(ROOT/"data/models/manual-waypoints/task"),"--overlay-mode","off"])
        agent=module.MiniCPMRobotTrackRealworldAgent(args)
        def pre(_m,_args,kwargs):observed["decoded"]=agent.tokenizer.decode(kwargs["input_ids"][0],skip_special_tokens=True)
        handle=agent.model.register_forward_pre_hook(pre,with_kwargs=True)
        def infer(rgb,query):
            agent.reset();agent._prompt_token_cache.clear();return agent.step(rgb,query)
    else:
        source=ROOT/".upstream/follow-vlx-go/vlxgo/runtime.py";sys.path.insert(0,str(source.parents[1]))
        from vlxgo.runtime import EngineRuntime
        runtime=EngineRuntime(str(ROOT/"data/models/vlx-go-1.0"));model=runtime._agent.planner_model
        def pre(_m,args):
            if args[0].numel()>3:observed.setdefault("events",[]).append(model.tokenizer.decode(args[0][0],skip_special_tokens=True))
        handle=model.llm.get_input_embeddings().register_forward_pre_hook(pre)
        def infer(rgb,query):
            runtime.clear_cache("clean");return runtime.infer("clean",rgb,query)
    path=OUT/"penn-fudan/FudanPed00001.png";rgb=np.asarray(Image.open(path).convert("RGB"))
    queries=["Follow the person wearing a striped white and gray shirt and black pants.","Follow the person wearing a light blue shirt and brown pants.","Follow the person wearing a blue jacket and a yellow hat.","Stop. Do not move."]
    record.update(model=MODE,device="cpu",scope="Original reset snapshots on one clean two-person image; not benchmark or robot action",input_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),entrypoint=str(source.relative_to(ROOT)),entrypoint_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),outputs=[])
    for query in queries:
        observed.clear();start=time.perf_counter();prediction=infer(rgb,query);elapsed=time.perf_counter()-start
        if MODE=="minicpm":assert observed["decoded"].strip()==query
        else:assert query in [event.strip() for event in observed.get("events",[])]
        assert np.asarray(prediction["waypoints"]).shape==(8,3) and np.isfinite(prediction["waypoints"]).all()
        row={"query":query,"actual_text":dict(observed),"prediction":prediction,"wall_seconds":elapsed};record["outputs"].append(row)
        (OUT/f"clean-{MODE}.json").write_text(json.dumps(record,indent=2)+"\n")
        print(json.dumps({"model":MODE,"query":query,"action":prediction.get("base_velocity",prediction.get("action")),"seconds":elapsed}),flush=True)
    handle.remove();record["status"]="PASS for original execution; quality remains separately evaluated"


if __name__=="__main__":
    record={"status":"FAIL"}
    try:run(record)
    except Exception as error:
        record.update(error_type=type(error).__name__,error=str(error));(OUT/f"clean-{MODE}-traceback.txt").write_text(traceback.format_exc());raise
    finally:(OUT/f"clean-{MODE}.json").write_text(json.dumps(record,indent=2)+"\n")

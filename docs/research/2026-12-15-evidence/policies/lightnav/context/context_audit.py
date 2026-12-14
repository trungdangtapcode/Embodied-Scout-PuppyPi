"""Paired context trials through the original LightNav-0.5 API."""
import functools
import gc
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
import torch
from lightnav.agent import build_agent
from lightnav.cli._frames import _load_video
from lightnav.serving.protocol import prediction_payload

from query_audit import write

CASES = {
    "tracking": [
        ("room-no-person-stop","gazebo","If there is no person in the image, stop. Otherwise follow the person."),
        ("person-follow","person","Follow the person wearing a green hoodie and an orange beanie."),
        ("person-absent","person","If there is no person wearing a purple coat and a white helmet, stop and stay still."),
    ],
    "vlnce": [
        ("room-backward","gazebo","Move straight backward. Do not turn."),
        ("room-stop","gazebo","Stop immediately. Stay still. Do not move or turn."),
    ],
}


def file_bytes(path, digest):
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=digest:
        raise ValueError(f"Source checksum mismatch: {path}")
    return data


def load_frames(root, receipt):
    frames=[]
    for entry in receipt["gazebo"]["frames"]:
        path=root/"gazebo-frames"/entry["file"]
        file_bytes(path,entry["sha256"])
        with Image.open(path) as raster:
            frames.append(np.asarray(raster.convert("RGB"),dtype=np.uint8).copy())
    clip=root/receipt["person_video"]["filename"]
    file_bytes(clip,receipt["person_video"]["sha256"])
    video=_load_video(str(clip),10)[:64]
    if len(frames)!=64 or len(video)!=64:
        raise ValueError("Both input paths must contain 64 captured frames")
    return {"gazebo":frames,"person":video}


def track_generation(bundle, trace):
    original=bundle.model.generate
    @functools.wraps(original)
    def traced(*args,**kwargs):
        ids=kwargs["input_ids"][0].detach().cpu().tolist()
        trace["prompt_count"]=len(ids)
        trace["prompt_text"]=bundle.tokenizer.decode(ids,skip_special_tokens=True)
        grid=kwargs.get("video_grid_thw")
        trace["video_grid_thw"]=grid.detach().cpu().tolist() if grid is not None else None
        result=original(*args,**kwargs)
        trace["generated_tokens"]=result[0][len(ids):].detach().cpu().tolist()
        return result
    bundle.model.generate=traced
    return original


def run_task(task, frame_sources):
    agent=build_agent("/model",task=task,backend="hf",attn_implementation="sdpa")
    bundle=agent.engine.bundle
    assert next(bundle.model.parameters()).device.type=="cuda"
    trace={}
    original=track_generation(bundle,trace)
    try:
        for name,source,query in CASES[task]:
            history=frame_sources[source]
            for series in (history[-1:],history):
                trace.clear()
                agent.reset(query,camera="pinhole")
                for frame in series: agent.observe(frame)
                output=agent.predict()
                assert query in trace["prompt_text"]
                frame=series[-1]
                result=prediction_payload(output,seq=1,step=agent._buffer_len,
                    frame_size=(frame.shape[1],frame.shape[0]),waypoint_dt_s=agent.rvq.prior["dt_s"],
                    axis_bins=bundle.posxy_axis_bins)
                write("CONTEXT_CASE",{"id":name,"task":task,"source":source,"query":query,
                     "frames":agent._buffer_len,"final_frame_rgb_sha256":hashlib.sha256(frame.tobytes()).hexdigest(),
                     "input_shape":list(frame.shape),"prior":agent.prior,"trace":trace.copy(),"output":result})
    finally:
        bundle.model.generate=original


def main():
    root=Path(sys.argv[1])
    sources=load_frames(root,json.loads((root/"context-inputs.json").read_text()))
    for task in ("tracking","vlnce"):
        run_task(task,sources)
        gc.collect()
        torch.cuda.empty_cache()
    write("CONTEXT_DONE",{"paired_cases":sum(map(len,CASES.values()))})


if __name__=="__main__":
    main()

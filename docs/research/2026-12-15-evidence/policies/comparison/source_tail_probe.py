"""Execute the original actuator-tail statements on real retained model outputs.

This is a source-slice diagnostic, not a complete Habitat agent or robot test.
"""
import ast
import copy
import hashlib
import json
import os
from pathlib import Path
from typing import List

os.environ["CUDA_VISIBLE_DEVICES"]=""
import numpy as np
import torch

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent/"refertrack"
path=ROOT/".upstream/follow-refertrack/referTrack/baseline/trained_agent_refer.py"
tree=ast.parse(path.read_text())
agent=next(node for node in tree.body if isinstance(node,ast.ClassDef) and node.name=="ReferAgent")
act=next(node for node in agent.body if isinstance(node,ast.FunctionDef) and node.name=="act")
stop=next(node for node in agent.body if isinstance(node,ast.FunctionDef) and node.name=="_fallback_action")
start=next(i for i,node in enumerate(act.body) if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="tau_cpu" for t in node.targets))
end=next(i for i,node in enumerate(act.body[start:],start) if isinstance(node,ast.If) and isinstance(node.test,ast.Attribute) and node.test.attr=="save_video")
wrapper=ast.parse("def extracted_original_tail(self,tau,aux):\n    pass\n").body[0]
wrapper.body=copy.deepcopy(act.body[start:end])+[ast.Return(value=ast.Name(id="action",ctx=ast.Load()))]
module=ast.fix_missing_locations(ast.Module(body=[copy.deepcopy(stop),wrapper],type_ignores=[]))
namespace={"torch":torch,"np":np,"List":List}
exec(compile(module,str(path),"exec"),namespace)
(OUT/"executed-source-tail.py").write_text(ast.unparse(module)+"\n")
harness_type=type("SourceSliceHarness",(),{"_fallback_action":namespace["_fallback_action"]})
evidence=json.loads((OUT/"probe-result.json").read_text())
rows=[]
for row in evidence["outputs"]:
    actions={}
    for stop_on_noexist in [False,True]:
        harness=harness_type();harness.fallback_stop_on_noexist=stop_on_noexist
        action=namespace["extracted_original_tail"](harness,torch.tensor([row["trajectory"]],dtype=torch.float32),{"cot_noexist":row["is_no_exist"]})
        actions[str(stop_on_noexist)]=action
        if row["is_no_exist"] and stop_on_noexist:assert action==[0.,0.,0.]
        else:assert np.allclose(action,row["raw_waypoint1_over_0_1"],atol=1e-6,rtol=0)
    rows.append({"image":row["image"],"query":row["query"],"candidate_count":row["candidate_count"],"is_no_exist":row["is_no_exist"],"actions_by_original_flag":actions})
record={"status":"PASS for isolated original-source branch assertions", "scope":"Original AST-selected statements, real saved inference outputs; not a full Habitat run, live application or robot motion",
        "source_path":str(path.relative_to(ROOT)),"source_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
        "original_lines":[act.body[start].lineno,act.body[end-1].end_lineno],"original_stop_function_lines":[stop.lineno,stop.end_lineno],"outputs":rows}
(OUT/"source-tail-result.json").write_text(json.dumps(record,indent=2)+"\n")
print(json.dumps(record,indent=2))

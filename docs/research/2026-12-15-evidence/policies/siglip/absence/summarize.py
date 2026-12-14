"""Summarize observed behavior and plot the complete image/query matrix."""
import json
from pathlib import Path
import hashlib

import matplotlib.pyplot as plt
import numpy as np

run = Path(__file__).resolve().parent
root = run.parents[1]
record = json.loads((run / "result.json").read_text())
assert record["status"] == "PASS" and len(record["outputs"]) == 30
rows = record["outputs"]
absent = [r for r in rows if r["query_label"] in ("person", "apple", "dog") and not r["target_present"]]
conditional = [r for r in rows if r["query_label"].startswith("conditional_") and not r["target_present"]]
stop = [r for r in rows if r["query_label"] == "stop"]
def describe(values):
    velocities = [r["prediction"]["base_velocity"] for r in values]
    return {"cases":len(values),"nonzero_command_proposals":sum(any(x != 0 for x in row) for row in velocities),
            "positive_forward":sum(row[0] > 0 for row in velocities)}
summary = {"absent_follow": describe(absent), "conditional_absence": describe(conditional), "stop_prompt": describe(stop)}
(run / "summary.json").write_text(json.dumps(summary,indent=2)+"\n")
keys = list(record["inputs"])
labels = ["Person", "Apple", "Dog", "Stop if no apple", "Stop if no dog", "Stop"]
matrix = np.array([[r["prediction"]["base_velocity"][0] for r in rows if r["input"] == key] for key in keys])
fig, axis = plt.subplots(figsize=(11.5, 5.2), layout="constrained")
image = axis.imshow(matrix, cmap="RdYlBu_r", vmin=-0.9, vmax=0.9, aspect="auto")
for row,key in enumerate(keys):
    values = [r for r in rows if r["input"] == key]
    for col,value in enumerate(values):
        marker = " *" if value["target_present"] is True else ""
        axis.text(col,row,f'{matrix[row,col]:+.3f}{marker}',ha="center",va="center",
                  color="black",fontsize=11)
axis.set_xticks(range(6),labels,fontsize=10)
axis.xaxis.tick_top()
axis.set_yticks(range(5),["Gazebo room\n(no person, apple or dog)","Uniform gray\n(synthetic diagnostic)",
                         "Public apple photo","Public dog photo","Author person sample\n(with source overlays)"],fontsize=9)
axis.set_title("Original MiniCPM GPU output for present and absent targets",fontsize=14,pad=40)
fig.colorbar(image,ax=axis,label="Proposed forward velocity (m/s)")
fig.supxlabel("* Target visible according to manual image inspection. Values are predictions only.",fontsize=9)
fig.savefig(root/"docs/research/2026-11-12-absent-object-probe/query-matrix.png",dpi=170)
files=["probe.py","result.json","summary.json","source-receipts.json","gray-fixture.png","references/apple.jpg","references/dog.jpg"]
(run/"artifact-hashes.json").write_text(json.dumps({name:hashlib.sha256((run/name).read_bytes()).hexdigest() for name in files},indent=2)+"\n")
print(json.dumps(summary,indent=2))

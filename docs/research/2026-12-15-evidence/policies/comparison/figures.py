"""Render source interpretations and actual recorded timings for the research PDF."""
import json
from pathlib import Path
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"docs/research/2026-11-12-follow-resolution/figures"
OUT.mkdir(parents=True,exist_ok=True)
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":11,"axes.spines.top":False,"axes.spines.right":False})
ink="#183a47";amber="#a86c12";red="#a23535";green="#246653"

def box(ax,x,y,w,h,label,color=ink,fill="#f1f5f6"):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.015,rounding_size=0.015",linewidth=1.4,edgecolor=color,facecolor=fill))
    label="\n".join("\n".join(textwrap.wrap(line,width=max(18,int(w*105)),break_long_words=False)) for line in label.split("\n"))
    ax.text(x+w/2,y+h/2,label,ha="center",va="center",color=color,fontsize=12)
def arrow(ax,a,b,color=ink):
    ax.add_patch(FancyArrowPatch(a,b,arrowstyle="-|>",mutation_scale=14,linewidth=1.4,color=color))

fig,ax=plt.subplots(figsize=(12,4.2));ax.set(xlim=(0,1),ylim=(0,1));ax.axis("off")
for x,label in [(.02,"Exact RGB\n+ instruction"),(.27,"Original visual\nfeatures + history"),(.52,"Released learned\nwaypoint head"),(.77,"Eight waypoints\n+ proposed action")]:box(ax,x,.53,.2,.24,label)
for x in [.22,.47,.72]:arrow(ax,(x,.65),(x+.05,.65))
ax.text(.5,.91,"ACTUAL TESTED MODEL PATH — source interpretation",ha="center",weight="bold",color=ink)
box(ax,.04,.08,.4,.21,"Observed: finite motion proposal\nwithout visible requested target",red,"#fbefed")
box(ax,.56,.08,.4,.21,"Not established by that output:\ntarget presence, search intent or safe motion",amber,"#fff6e6")
arrow(ax,(.87,.53),(.76,.29),amber)
ax.text(.5,.37,"The current app does not execute these model proposals.",ha="center",fontsize=10)
fig.savefig(OUT/"observed-path.png",dpi=170,bbox_inches="tight");plt.close(fig)

fig,ax=plt.subplots(figsize=(12,5.1));ax.set(xlim=(0,1),ylim=(0,1));ax.axis("off")
ax.text(.5,.94,"PROPOSED RESPONSIBILITY SPLIT — not implemented or quality-qualified",ha="center",weight="bold",color=ink)
box(ax,.02,.56,.22,.22,"Grounding result\nselected instance\nor NO_EXIST\nsource ID + timestamp")
box(ax,.39,.56,.23,.22,"Task and evidence state\nFOLLOW / LOST / SEARCH\nUNKNOWN / STOP")
box(ax,.77,.56,.21,.22,"Motion authority\nreachable command\nACK + measured result")
arrow(ax,(.24,.67),(.39,.67));arrow(ax,(.62,.67),(.77,.67))
box(ax,.02,.13,.22,.2,"Original policy\nwaypoint proposal",amber,"#fff6e6")
box(ax,.39,.13,.23,.2,"Freshness, identity\ncontroller and\nquality gates",red,"#fbefed")
box(ax,.77,.13,.21,.2,"Independent Stop\nnever delegated to text",red,"#fbefed")
arrow(ax,(.24,.23),(.39,.23),amber);arrow(ax,(.5,.33),(.5,.56),red);arrow(ax,(.87,.33),(.87,.56),red)
fig.savefig(OUT/"proposed-boundaries.png",dpi=170,bbox_inches="tight");plt.close(fig)

fig,ax=plt.subplots(figsize=(11,5.2));ax.set(xlim=(0,1),ylim=(0,1));ax.axis("off")
ax.text(.5,.95,"THREE DIFFERENT QUESTIONS — synthesis, not a published taxonomy",ha="center",weight="bold",color=ink)
items=[(.67,"Was the target previously observed?","Recovery / visibility preservation","VP-EVT: history, ego-motion, beliefs and intervention",green),
       (.39,"Was exploration explicitly selected?","Goal-agnostic exploration","NoMaD: trained goal-mask mode and navigation objective",ink),
       (.11,"Neither condition is established","A trajectory alone is insufficient","Our reset negative probes do not establish search intent",red)]
for y,question,title,detail,color in items:
    box(ax,.02,y,.34,.2,question,color)
    box(ax,.43,y,.55,.2,title+"\n"+detail,color)
    arrow(ax,(.36,y+.1),(.43,y+.1),color)
fig.savefig(OUT/"three-cases.png",dpi=170,bbox_inches="tight");plt.close(fig)

fig,axes=plt.subplots(1,3,figsize=(12,4),constrained_layout=True)
paths=[ROOT/"runs/2026-11-11-siglip-int8-app/probe-6.jpg",ROOT/"runs/2026-11-11-query-dashboard/upstream-sample.jpg",ROOT/"runs/2026-11-12-absent-object-probe/gray-fixture.png"]
for ax,path,title in zip(axes,paths,["Retained Gazebo RGB\nno visible person","Author-provided person example\noriginal overlays retained","Explicit gray diagnostic fixture\nnot a real camera scene"]):
    ax.imshow(Image.open(path));ax.set_title(title,fontsize=10);ax.axis("off")
fig.suptitle("Exact diagnostic input types — presence labels are investigator annotations",fontsize=12)
fig.savefig(OUT/"inputs.png",dpi=160);plt.close(fig)

fig,ax=plt.subplots(figsize=(10,4),constrained_layout=True)
series=[]
for mode in ["cuda","cpu"]:
    r=json.loads((ROOT/f"runs/2026-11-12-vlx-go-trial/{mode}/result.json").read_text())
    series.append([row["prediction"]["compute_ms"]/1000 for row in r["outputs"] if row["phase"]=="paired_matrix"][1:])
ax.boxplot(series,tick_labels=["Original CUDA runtime","Original CPU runtime"],widths=.4,showfliers=True)
ax.set_ylabel("Original compute time per snapshot (seconds)");ax.set_yscale("log")
ax.set_title("VLX-Go: 29 warm calls per device; model service time, not phone latency")
for index,values in enumerate(series,1):ax.text(index,np.median(values)*1.22,f"median {np.median(values):.3f} s",ha="center",color=ink)
fig.savefig(OUT/"service-times.png",dpi=170);plt.close(fig)
print('Rendered five figures from declared diagrams and recorded evidence')

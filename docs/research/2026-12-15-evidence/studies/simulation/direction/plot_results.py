"""Render measured diagnostic figures from preserved ROS data; CPU only."""
from pathlib import Path
import json,sys,math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[2];R=Path(__file__).resolve().parent;D=ROOT/'docs/research/2026-11-13-sdk-direction'
D.mkdir(exist_ok=True)
cases=[]
for p in R.glob('*/analysis.json'):
 d=json.loads(p.read_text());cases.append((p.parent,d))
colors={'baseline':'#a33c37','velocity20':'#ac7b29','original100hz':'#6d618a','original-slow':'#2f7861','original-autogait':'#28759e'}
def kind(name):return next(k for k in sorted(colors,key=len,reverse=True) if name.startswith(k+'-'))
order=['baseline-b8259bcb','velocity20-d672f6d3','original100hz-41111172','original-autogait-ad5c4739','original-slow-9b3f3626','original-slow-8f5e0a6e','original-slow-1454858b']
cases.sort(key=lambda item:order.index(item[0].name))
labels=['Fast\n50 Hz','Fast\n20 rad/s','Fast\n100 Hz','Original\nauto-gait','Slow #1','Slow #2','Slow fresh\n+ turns']
fig,axes=plt.subplots(1,2,figsize=(11,5),sharey=True)
for ax,phase,title in zip(axes,['forward-long-before','forward-five-before'],['Forward +2.16 cm/s for 5 seconds','Forward +5 cm/s for 5 seconds']):
 for i,(p,d) in enumerate(cases):
  seg=next((s for s in d['segments'] if s['phase']==phase),None)
  if not seg:
   ax.text(i,.7,'Not run',ha='center',fontsize=8,rotation=90,color='#6f7378');continue
  v=seg['held_motion']['forward_cm'];ax.bar(i,v,color=colors[kind(p.name)],width=.65);ax.text(i,v+(0.6 if v>=0 else -.6),f'{v:+.2f}',ha='center',va='bottom' if v>=0 else 'top',fontsize=9)
 ax.set_xlim(-.6,len(cases)-.4);ax.axhline(0,color='#243d4b',linewidth=1);ax.set_xticks(range(len(cases)),labels,rotation=25,ha='right',fontsize=9);ax.set_title(title,fontsize=11);ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True);ax.set_ylabel('Measured forward displacement while held (cm)')
fig.suptitle('Original SDK / Gazebo: diagnostic variants\nNegative values mean backward travel; these are individual runs, not hardware acceptance.',fontsize=12);fig.tight_layout();fig.savefig(D/'direction-comparison.png',dpi=180);plt.close(fig)
chosen=[]
for k in ['baseline','original-slow']:
 pick=next(((p,d) for p,d in cases if kind(p.name)==k),None)
 if pick:chosen.append(pick)
fig,axes=plt.subplots(2,1,figsize=(10,7),sharex=True)
for ax,(p,d) in zip(axes,chosen):
 ev=json.loads((p/'events.json').read_text());a=next(x for x in ev if x['phase']=='forward-long-before');end=a['monotonic']+2
 rows=[json.loads(x) for x in (p/'ros.jsonl').read_text().splitlines()];seq=[x for x in rows if a['monotonic']<=x['monotonic']<=end and 'controller5' in x['streams']]
 t=np.array([x['monotonic']-a['monotonic'] for x in seq]);target=np.array([x['streams']['controller5']['target'] for x in seq]);q=np.array([x['streams']['controller5']['q'] for x in seq]);ax.plot(t,target,label='Original SDK target delivered to knee controller',linewidth=1.6,color='#314f6b');ax.plot(t,q,label='Measured Gazebo knee position',color=colors[kind(p.name)],linewidth=1.6);ax.set_title(p.name,fontsize=11);ax.set_ylabel('rf_joint2 (rad)');ax.grid(alpha=.2);ax.legend(fontsize=8)
axes[-1].set_xlabel('Seconds after Forward phase begins')
fig.suptitle('Target versus measured joint motion\nSame SDK, vendor geometry, PID and actuator limits; different original gait profiles.',fontsize=12);fig.tight_layout();fig.savefig(D/'joint-following.png',dpi=180);plt.close(fig)
print('Rendered figures from',len(cases),'completed diagnostic captures')

from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
r=Path(__file__).resolve().parent;root=r.parents[1];d=json.loads((r/'app-result.json').read_text());a=json.loads((r/'app-acceptance.json').read_text());trials=d['trials'][:5];review=a['trials'][:5]
x=np.arange(5);held=[v['held_motion']['forward_cm'] for v in trials];net=[v['net_after_release_cm'] for v in review];nominal=[v['requested']['vx_cm_s']*v['seconds'] for v in trials]
fig,ax=plt.subplots(figsize=(10,4.7));ax.bar(x-.18,held,.35,label='Measured while held',color='#537a98');ax.bar(x+.18,net,.35,label='Measured after release + Stop',color=['#b7433a' if n<0 else '#368265' for n in net]);ax.plot(x,nominal,'o--',label='Requested speed × hold duration (not a measurement)',color='#6e7379',linewidth=1.2)
for i,n in enumerate(net):ax.text(i+.18,n+(.15 if n>=0 else -.15),f'{n:+.2f}',ha='center',va='bottom' if n>=0 else 'top',fontsize=9)
ax.axhline(0,color='#243d4b',linewidth=.8);ax.set_xticks(x,[f'{int(v["cap"]*100)}%\n{v["requested"]["vx_cm_s"]:.2f} cm/s' for v in trials]);ax.set_ylabel('Signed initial-body-forward displacement (cm)');ax.set_xlabel('App speed cap; each hold lasts 5 seconds');ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True);ax.legend(fontsize=8,loc='upper left');ax.set_title('Original SDK Slow / original VelocityFun / adapted vendor launch\n20% complete Forward gesture remains FAIL; no physical robot qualification',fontsize=12);fig.tight_layout();fig.savefig(root/'docs/research/2026-11-13-vendor-alignment/complete-cycle.png',dpi=180)

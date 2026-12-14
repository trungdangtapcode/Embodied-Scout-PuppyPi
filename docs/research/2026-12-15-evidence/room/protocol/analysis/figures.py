"""Static scientific figures from the observation records, no image manipulation."""
from evidence import *
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import MultipleLocator
import numpy as np
d=rd(dest/'evidence.json')
src=rd(r/'room-grid.json')
ink='#112c3e'; sub='#445f70'; teal='#027769'; coral='#bd431d';mint='#76cab9';gold='#e1a350';blue='#31569b';faded='#edf3f6';pale='#d7e4ec'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'text.color':ink,'axes.edgecolor':pale,'axes.labelcolor':sub,'xtick.color':sub,'ytick.color':sub,'axes.spines.right':False,'axes.spines.top':False,'axes.titlesize':12,'axes.titlecolor':ink,'axes.titleweight':'bold','axes.titlepad':12,'xtick.major.size':0,'ytick.major.size':0,'axes.labelpad':7})
def save(fig,key):
    fig.savefig(dest/(key+'.png'),dpi=165,facecolor='white')
    plt.close(fig)
def basic(ax):
    ax.grid(color=faded,lw=1.1);ax.set_axisbelow(True);ax.axhline(0,color='#9caebc',lw=1);ax.axvline(0,color='#9caebc',lw=1)
def coords():
    f=plt.figure(figsize=(11.3,4.65))
    ax=f.add_axes([.085,.18,.37,.67])
    q=d['model']['negative_examples'][1];assert q['case']==58
    a=np.array([[0,0,0]]+q['points']);x,y,theta=a[:,0]*100,a[:,1]*100,a[:,2]
    ax.set_title('Forecast in the starting frame',loc='left')
    basic(ax)
    ax.plot(-y,x,'o-',lw=2,ms=5,color=teal,zorder=3)
    for i in [0,3,6,7,9]:
        ax.arrow(-y[i],x[i],-7*math.sin(theta[i]),7*math.cos(theta[i]),color=teal if i else ink,head_width=1.65,head_length=2.5,width=.25,length_includes_head=True,zorder=3)
    ax.text(5.5,5.7,'Start · forward ↑',va='center',fontsize=10)
    ax.scatter([-y[-1]],[x[-1]],s=62,c=coral,zorder=4)
    ax.annotate('End · 18.2 cm behind',xy=(-y[-1],x[-1]),xytext=(56,-28),ha='right',fontsize=10,arrowprops={'color':coral,'arrowstyle':'-','shrinkB':6})
    ax.set(aspect='equal',xlim=(-7,62),ylim=(-33,18.63),xlabel='Right from start (cm)',ylabel='Forward from start (cm)')
    ax.yaxis.set_major_locator(MultipleLocator(10))
    b=f.add_axes([.55,.18,.42,.67])
    basic(b);b.set_title('Travel along the changing heading',loc='left')
    inn=100*np.array(q['increments_m'])[:,1]
    b.bar(np.arange(1,11),inn,width=.64,color=teal)
    b.set(xticks=range(1,11),xlim=(.35,10.65),ylim=(0,17),yticks=[0,4,8,12,16],xlabel='Consecutive pose interval (0.1 s)',ylabel='Forward component (cm)')
    for j,n in enumerate(inn,1):
        b.text(j,n+.32,format(n,'.1f'),ha='center',va='bottom',fontsize=9.2,color=ink)
    b.text(.06,.84,'Right turn',transform=b.transAxes,color=sub,fontsize=11)
    b.text(.06,.74,'Heading changes by 105°\nin the first 0.6 s.',transform=b.transAxes,color=sub,fontsize=10,va='top')
    save(f,'turn-geometry')
def maps():
    f=plt.figure(figsize=(11.4,5.58))
    cmap=ListedColormap(['#f2f5f8','#52697b','#c3d2de',mint,'#f2dbb6'])
    for idx,a in enumerate(src):
        ax=f.add_axes([.015+idx*.493,.216,.467,.693])
        pix=np.repeat([q[0] for q in a['rle']],[q[1] for q in a['rle']]).reshape(a['height'],a['width'])
        ax.imshow(pix,cmap=cmap,vmin=0,vmax=4,origin='lower',interpolation='nearest')
        route=np.array(a['path'])
        ax.plot(*route.T,color=blue,lw=2,zorder=3)
        ax.scatter(*a['target'],marker='D',s=64,c=coral,edgecolor='white',lw=1,zorder=4)
        ax.scatter(*route[0],marker='o',s=78,c=ink,edgecolor='white',lw=1.3,zorder=5)
        ax.set(xlim=(8,211),ylim=(5,185))
        ax.set_axis_off()
        ax.set_title(['1.5 Hz · every fifth frame dropped','10 Hz · no injected drops'][idx],loc='left')
        ax.text(0,-.095,f"{a['connected']:,} of {a['free']:,} free cells connected to camera",transform=ax.transAxes,color=ink,fontweight='bold',fontsize=10.9)
        ax.plot([162,192],[16,16],color=ink,lw=2.3)
        ax.text(177,19,'30 cells',color=ink,ha='center',va='bottom',fontsize=9)
        if idx==1:
            ax.annotate('13 cells',xy=route[0],xytext=(123,29),arrowprops={'arrowstyle':'-','color':ink,'shrinkB':6},color=ink,fontsize=10.25,weight='bold')
    legend=[Line2D([],[],color=ink,ls='None',marker='o',label='Camera'), Line2D([],[],color=coral,ls='None',marker='D',label='Scout goal'),Line2D([],[],color=blue,lw=2.3,label='Offline A*'),Patch(color=mint,label='Connected'),Patch(color='#c3d2de',label='Other free'),Patch(color='#52697b',label='Occupied'),Patch(color='#f2dbb6',label='Buffer'),Patch(color='#f2f5f8',label='Unknown')]
    f.legend(handles=legend,fontsize=9.5,loc='lower center',ncol=8,frameon=False,handlelength=1.22,handletextpad=.45,columnspacing=1.35,bbox_to_anchor=(.5,.008))
    save(f,'grid-audit')
def travel():
    f=plt.figure(figsize=(11.35,4.52))
    a=f.add_axes([.076,.175,.515,.685])
    a.set_title('Measured forward displacement in Gazebo',loc='left')
    basic(a)
    a.set(xlim=(-.22,3.05),ylim=(-2,36),ylabel='Forward from start (cm)',xlabel='Time since first observed motion command (s)')
    a.axvspan(1.459,1.474,color=coral,alpha=.25)
    a.axvline(1.465,lw=1.4,ls='--',color=coral)
    a.text(1.39,33,'STOP',fontsize=9.5,color=coral,weight='bold',ha='right')
    for i in [4,5,6,7]:
        run=d['runs'][i];n=run['case'];m=rd(r/n/'result.json')
        obs=rows(r/n/'poses.jsonl')
        before=m['motion']['start']['pose']
        data=np.array([[(x['body_at']-m['mobileAt'])/1000,100*((x['pose']['x_m']-before['x_m'])*math.cos(before['yaw_rad'])+(x['pose']['y_m']-before['y_m'])*math.sin(before['yaw_rad']))] for x in obs])
        color=teal if run['role']=='digital' else blue
        a.plot(data[:,0],data[:,1],ls={4:'-',5:'-',6:'--',7:'--'}[i],lw=1.9,color=color)
    a.text(2.035,33.8,'Yaw only · 21 cm/s',color=blue,fontsize=10,weight='bold')
    a.text(2.035,18.2,'Both axes · 15 cm/s',color=teal,fontsize=10,weight='bold')
    p=f.add_axes([.703,.175,.267,.685])
    p.set_title('Image age at acceptance',loc='left')
    p.set(xlim=(0,2.0),ylim=(-.9,5.9),xticks=[0,.5,1,1.5,2],xlabel='Seconds since capture',yticks=[5,4,3,2,1,0],yticklabels=[trial['case'] for trial in d['runs'][2:]])
    p.axvspan(0,1,color=faded)
    p.axvline(1,lw=1.35,ls='--',color=coral)
    p.grid(axis='y',color='#dde7ed',lw=.8)
    p.set_axisbelow(True)
    for idx,row in enumerate(d['runs'][2:]):
        y=5-idx
        obs=sorted([j['accepted_after_capture_ms']/1000 for j in row['jobs'] if j['accepted_epoch_s']])
        p.scatter(obs,[y+t for t in np.linspace(-.15,.15,len(obs))],s=40,marker='o' if idx in (0,3,4) else '^',c=teal if idx in (0,3,4) else blue,lw=.5,edgecolors='white',zorder=3)
    p.text(.93,5.49,'1 s plan',fontsize=9.3,color=coral,weight='bold',ha='right')
    save(f,'motion-and-age')
coords();maps();travel()

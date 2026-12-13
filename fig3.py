import sys; sys.path.insert(0,'.')
from grade_model import run
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11})
BLUE,RUST,GREY='#1f4e66','#a0461c','#333333'
def curve(rk,scheds):
    ts=sorted(t for s in scheds for v in range(20) for t in [run(s,rk,v)['recovery_s']] if t is not None)
    return ts
groups={'A':[(['R'],'R   Repeated delivery','-',BLUE),(['O','C1'],'O, C1   Score before the copies','--',RUST),(['D','C2'],'D, C2   Score after the final copy',':',GREY)],
        'B':[(['D','R','C2'],'D, R, C2   Score after or none','-',BLUE),(['O','C1'],'O, C1   Score before the copies','--',RUST)]}
fig,axes=plt.subplots(1,2,figsize=(9.0,4.4),sharey=True)
for ax,(rk,title) in zip(axes,[('A','A   Arrival-order rule'),('B','B   Candidate protocol')]):
    for scheds,lab,ls,col in groups[rk]:
        ts=curve(rk,scheds); n=len(scheds)
        xs=[0]; ys=[0]
        for i,t in enumerate(ts,1): xs+= [t,t]; ys+=[ys[-1],i/n]
        xs.append(3.0); ys.append(ys[-1])
        ax.plot(xs,ys,ls=ls,color=col,lw=2.2,label=lab)
    ax.set_xlim(0,3); ax.set_ylim(-0.5,20.8); ax.set_yticks([0,10,20]); ax.set_xticks([0,1,2,3])
    ax.grid(axis='y',color='#d0d7dc',lw=0.8); ax.set_title(title,loc='left',fontweight='bold',fontsize=13)
    for s in ['top','right']: ax.spines[s].set_visible(False)
    ax.legend(loc='upper center',bbox_to_anchor=(0.5,-0.24),frameon=False,fontsize=10)
axes[0].set_ylabel('Runs in stable agreement (of 20)')
fig.text(0.5,0.315,'Elapsed time (model seconds); counts stay fixed from 3 to 120 s',ha='center')
fig.subplots_adjust(bottom=0.44,wspace=0.12,left=0.08,right=0.98,top=0.9)
fig.savefig('fig3_stable_agreement.png',dpi=530)
fig.savefig('fig3_stable_agreement.svg')

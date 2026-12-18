"""Physical coupling schematic adapted from the project working specification."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch,PathPatch
from matplotlib.path import Path as MPath

ROOT=Path(__file__).resolve().parent
fig,ax=plt.subplots(figsize=(3.35,2.15));fig.subplots_adjust(0,0,1,1)
ax.set(xlim=(0,1),ylim=(0,1));ax.axis('off')
ink='#203b50';edge='#71899a'
def box(x,y,w,h,text,color='#f1f5f8',size=7.1):
 ax.add_patch(FancyBboxPatch((x-w/2,y-h/2),w,h,boxstyle='round,pad=0.008,rounding_size=0.012',facecolor=color,edgecolor=edge,lw=.7))
 ax.text(x,y,text,ha='center',va='center',fontsize=size,color=ink,linespacing=1.25)
def arrow(a,b):ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=7,lw=.85,color=ink))
box(.5,.91,.93,.11,'Fault geometry, clearance, support, or unbalance','#fff3e8',7.05)
ax.add_patch(FancyBboxPatch((.025,.32),.95,.445,boxstyle='round,pad=0.005,rounding_size=0.012',facecolor='white',edgecolor=edge,lw=.65,linestyle='--'))
arrow((.5,.848),(.5,.775))
box(.18,.61,.25,.23,'Motor +\nhydraulics\n'+r'$\omega$, $Q$, $H$, power')
box(.50,.61,.25,.23,'Rotor / bearing\ncontact dynamics\nloads, motion')
box(.82,.61,.25,.23,'Thermal / oil\nheat balance\n$T$, viscosity')
arrow((.31,.61),(.367,.61));arrow((.63,.61),(.687,.61))
points=[(.82,.488),(.82,.382),(.18,.382),(.18,.488)]
ax.add_patch(PathPatch(MPath(points,[MPath.MOVETO,*([MPath.LINETO]*3)]),facecolor='none',edgecolor=ink,lw=.85))
arrow((.18,.445),(.18,.49))
ax.text(.5,.43,'Load torque / friction / viscosity feedback',ha='center',va='center',fontsize=6.8,color=ink)
arrow((.5,.314),(.5,.218))
box(.5,.135,.93,.15,'Virtual measurements and derived features\npressure, power, temperature, vibration','#edf6f1',7.1)
out=ROOT/'figures/pump-physical-coupling.pdf';fig.savefig(out);plt.close(fig)
print(out)

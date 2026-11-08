"""Final contact-event helpers; historical one-off diagnostic entry removed."""
import numpy as np

def events(t,g):
    active=g>0;idx=np.flatnonzero(active[1:]!=active[:-1]);a=g[idx];b=g[idx+1]
    crossing=t[idx]+(t[idx+1]-t[idx])*(-a/(b-a))
    change=np.where(active[idx+1],1,-1)
    boundaries=np.r_[t[0],crossing,t[-1]]
    states=np.r_[active[0],active[idx+1]].astype(bool)
    lengths=np.diff(boundaries);duration=t[-1]-t[0]
    return {'on':int(np.sum(change==1)),'off':int(np.sum(change==-1)),
            'contact_fraction':float(lengths[states].sum()/duration),
            'detached_fraction':float(lengths[~states].sum()/duration),
            'contact_at_start':bool(active[0]),'contact_at_end':bool(active[-1]),
            'longest_contact_s':float(np.max(lengths[states],initial=0)),
            'longest_detached_s':float(np.max(lengths[~states],initial=0))},crossing,change

def distribution(t,g):
    times=[];deltas=[];balls=[]
    for j in range(g.shape[1]):
        row,x,dx=events(t,g[:,j]);row['ball']=j+1;balls.append(row);times.extend(x);deltas.extend(dx)
    ix=np.argsort(times);times=np.array(times)[ix];deltas=np.array(deltas)[ix]
    counts=np.r_[np.sum(g[0]>0),np.sum(g[0]>0)+np.cumsum(deltas)].astype(int)
    durations=np.diff(np.r_[t[0],times,t[-1]])
    weights=np.bincount(counts,weights=durations,minlength=g.shape[1]+1)/(t[-1]-t[0])
    return {'balls':balls,'active_count_time_fraction':weights.tolist(),
            'zero_contact_fraction':float(weights[0]),'all_balls_contact_fraction':float(weights[-1])}


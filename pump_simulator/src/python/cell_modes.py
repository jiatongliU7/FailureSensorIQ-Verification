"""Contact-switch-aware quadrature of the SAME continuous mean Jacobian.

No ODE integration, changes to forces, regularization or singularity clipping.
Gaps and their physical rates are interpolated linearly within each saved cell;
positive-gap and compression branches are split at their respective zeroes.
The sqrt(gap) and rate/sqrt(gap) factors are integrated analytically. Directions
are evaluated at each active subcell midpoint. Refinement tests this quadrature.
"""
import numpy as np
from scipy.linalg import block_diag, eig


def point(s):
    return np.array([[1.,0,0,s],[0,1,-s,0]])


def positive_interval(a,b,lo,hi):
    """Intersect fractional cells with the positive branch of a linear field."""
    change=b-a
    cross=np.divide(-a,change,out=np.zeros_like(a),where=change!=0)
    lo=np.where((a<=0)&(b>0),np.maximum(lo,cross),lo)
    hi=np.where((a>0)&(b<=0),np.minimum(hi,cross),hi)
    hi=np.where((a<=0)&(b<=0),lo,hi)
    return lo,np.maximum(lo,hi)


def moments(a,b,ra,rb):
    """Unit-cell integrals of sqrt(linear gap) and linear rate/sqrt(gap).

    Algebraically stable divided differences; both-zero gap has zero measure
    on an active contact cell and returns zero, NOT a regularized force.
    """
    s=np.sqrt(np.maximum(a,0));t=np.sqrt(np.maximum(b,0));den=s+t
    root=np.divide((2/3)*(a+s*t+b),den,out=np.zeros_like(den),where=den>0)
    inv=np.divide(2*(ra*(s+2*t)+rb*(t+2*s)),3*den**2,
                  out=np.zeros_like(den),where=den>0)
    return root,inv


def matrix_poles(c,time,state):
    st=c['structure'];w=c['operating']['speed_rad_s']
    masses=np.repeat([st['rotorMass_kg'],st['rotorTransverseInertia_kg_m2'],
                      st['housingMass_kg'],st['housingTransverseInertia_kg_m2']],2)
    M=np.diag(masses);K=np.zeros((8,8));C=K.copy()
    # Match p83_matrices.m: reduce stiffness per station and axis, never damping.
    stations=st['supportStations_m']
    reduction=np.zeros((len(stations),2))
    if 'mount' in c:
        reduction=np.asarray(c['mount'].get('stiffnessReduction'),dtype=float)
        if (reduction.shape!=(len(stations),2) or not np.isfinite(reduction).all()
                or np.any(reduction<0) or np.any(reduction>1)):
            raise ValueError('Expected one X/Y stiffnessReduction pair in [0, 1] per support')
    for j,station in enumerate(stations):
        B=np.c_[np.zeros((2,4)),point(station)]
        R=np.diag(np.sqrt(1-reduction[j]))
        K+=B.T@(R@(st['supportStiffnessTotal_N_m']/2)@R)@B
        C+=B.T@st['supportDampingTotal_Ns_m']@B/2
    C[2,3]+=st['rotorPolarInertia_kg_m2']*w
    C[3,2]-=st['rotorPolarInertia_kg_m2']*w
    dt=np.diff(time);duration=time[-1]-time[0]
    mid=(time[:-1]+time[1:])/2
    cc=c['coupling']
    L=np.block([[point(cc['station_m']),np.zeros((2,4))],
                [np.zeros((2,2)),np.eye(2),np.zeros((2,4))]])
    if cc['enabled']:
        C+=L.T@cc['damping']@L
        # Smooth part: exact average of rotated 2x2 blocks over the interval.
        a=w*time[0]+cc['phase_rad'];b=w*time[-1]+cc['phase_rad']
        ca=(np.sin(2*b)-np.sin(2*a))/(2*(b-a)) if b!=a else np.cos(2*a)
        sa=(np.cos(2*a)-np.cos(2*b))/(2*(b-a)) if b!=a else np.sin(2*a)
        I=np.eye(2);J=np.array([[0.,-1.],[1.,0.]])
        av=np.zeros((4,4))
        for i in range(2):
            for j in range(2):
                D=cc['rotatingStiffness'][2*i:2*i+2,2*j:2*j+2]
                av[2*i:2*i+2,2*j:2*j+2]=(.5*(1+ca)*D+.5*(1-ca)*(J@D@J.T)
                                                        +.5*sa*(J@D+D@J.T))
        K+=L.T@av@L
    imp=c['impeller'];H=point(imp['station_m']);B=np.c_[H,-H]
    if imp['hydraulicEnabled']:
        K+=B.T@imp['fluidStiffness_N_m']@B
        C+=B.T@imp['fluidDamping_Ns_m']@B
    for j,station in enumerate(st['bearingStations_m']):
        p=c['bearing'][j];H=point(station);B=np.c_[H,-H]
        wc=.5*w*(1-p['ballDiameter_m']/p['pitchDiameter_m']*np.cos(p['contactAngle_rad']))
        u=state[:,:8]@B.T;v=state[:,8:]@B.T
        kj=np.zeros((2,2));cj=kj.copy()
        for ball in range(int(p['ballCount'])):
            phase=p['cagePhase_rad'][j]+ball*2*np.pi/p['ballCount']
            angle=wc*time+phase;n=np.c_[np.cos(angle),np.sin(angle)]
            nd=wc*np.c_[-np.sin(angle),np.cos(angle)]
            gap=np.sum(n*u,axis=1)-p['diametralClearance_m'][j]/2
            rate=np.sum(n*v+nd*u,axis=1)
            a,b=gap[:-1],gap[1:];ra,rb=rate[:-1],rate[1:]
            lo,hi=positive_interval(a,b,np.zeros_like(a),np.ones_like(a))
            for damping in [False,True]:
                if damping:lo,hi=positive_interval(ra,rb,lo,hi)
                length=hi-lo;valid=length>0
                if not np.any(valid):continue
                l,h=lo[valid],hi[valid];dg=(b-a)[valid];dr=(rb-ra)[valid]
                ga=np.maximum(a[valid]+l*dg,0);gb=np.maximum(a[valid]+h*dg,0)
                r0=ra[valid]+l*dr;r1=ra[valid]+h*dr
                root,inv=moments(ga,gb,r0,r1)
                tt=time[:-1][valid]+.5*(l+h)*dt[valid]
                theta=wc*tt+phase;normal=np.c_[np.cos(theta),np.sin(theta)]
                normal_dot=wc*np.c_[-np.sin(theta),np.cos(theta)]
                weight=dt[valid]*length[valid]/duration
                if not damping:
                    elastic=1.5*p['hertz_N_m_1p5']*root*weight
                    kj+=np.einsum('ti,t,tj->ij',normal,elastic,normal)
                else:
                    e=.5*p['compressionDamping_Ns_m_1p5']*inv*weight
                    d=p['compressionDamping_Ns_m_1p5']*root*weight
                    kj+=np.einsum('ti,t,tj->ij',normal,e,normal)
                    kj+=np.einsum('ti,t,tj->ij',normal,d,normal_dot)
                    cj+=np.einsum('ti,t,tj->ij',normal,d,normal)
        K+=B.T@kj@B;C+=B.T@cj@B
    A=np.block([[np.zeros((8,8)),np.eye(8)],[-np.linalg.solve(M,K),-np.linalg.solve(M,C)]])
    poles,vectors=eig(A);ix=sorted(np.flatnonzero(poles.imag>0),key=lambda i:abs(poles[i]))
    f=np.abs(poles[ix])/(2*np.pi);z=-poles[ix].real/np.abs(poles[ix])
    guards=[]
    for freq,damping in zip(f,z):
        for order in [1,2]:
            fe=order*w/(2*np.pi)
            guards.append(bool((freq<=.85*fe or freq>=1.20*fe) and abs(fe-freq)>damping*freq))
    return {'fn_Hz':f.tolist(),'zeta':z.tolist(),'mean_K':K.tolist(),
            'mean_C_with_gyro':C.tolist(),'stable':bool(np.all(poles.real<0)),
            'pass':bool(np.all(poles.real<0) and all(guards))}

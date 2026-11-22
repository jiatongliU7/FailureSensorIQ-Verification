"""Independent Step3 force/guard reconstruction; no detector thresholds."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import sys,json,hashlib,time,importlib.util
from pathlib import Path
import numpy as np
from scipy.io import loadmat,savemat
from scipy.linalg import eig
ROOT=Path(__file__).resolve().parents[2];REG=ROOT/'config'
spec=importlib.util.spec_from_file_location('oldcells',ROOT/'src/python/cell_modes.py')
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
spec2=importlib.util.spec_from_file_location('events',ROOT/'src/python/contact_audit.py')
event=importlib.util.module_from_spec(spec2);spec2.loader.exec_module(event)
def defect_profile(c,j,angle,wc):
    h=np.zeros_like(angle);hd=h.copy();d=c['damage'];p=c['bearing'][j]
    if j+1!=d['bearingIndex'] or d['width_m']==0 or d['depth_m']==0:return h,hd
    radius=(p['pitchDiameter_m']+p['ballDiameter_m'])/2
    width=2*np.arcsin(d['width_m']/(2*radius));rb=p['ballDiameter_m']/2
    depth=min(d['depth_m'],rb-np.sqrt(rb*rb-(d['width_m']/2)**2))
    a=np.arctan2(np.sin(angle-d['centerAngle_rad']),np.cos(angle-d['centerAngle_rad']));inside=abs(a)<width/2
    h[inside]=depth/2*(1+np.cos(2*np.pi*a[inside]/width))
    hd[inside]=-depth*np.pi/width*np.sin(2*np.pi*a[inside]/width)*wc
    return h,hd
def bearing_fields(c,t,z,j,ball,derivatives=False):
    p=c['bearing'][j];N=len(t);B=np.c_[old.point(c['structure']['bearingStations_m'][j]),-old.point(c['structure']['bearingStations_m'][j]),np.zeros((2,2))]
    wc=.5*c['operating']['speed_rad_s']*(1-p['ballDiameter_m']/p['pitchDiameter_m']*np.cos(p['contactAngle_rad']))
    angle=wc*t+p['cagePhase_rad'][j]+ball*2*np.pi/p['ballCount'];n=np.c_[np.cos(angle),np.sin(angle)];nd=wc*np.c_[-np.sin(angle),np.cos(angle)]
    Dr=n@B;Drt=nd@B;q=z[:,:10];v=z[:,10:];Da=np.zeros((N,10));Dat=Da.copy()
    if j in [0,1]:
        A=(c['axial']['fi']+c['axial']['fo']-1)*p['ballDiameter_m'];Rp=p['pitchDiameter_m']/2
        Da[:,2]=Rp*np.sin(angle);Da[:,3]=-Rp*np.cos(angle);Da[:,6:8]=-Da[:,2:4];Da[:,8]=1
        if j==1:Da[:,9]=-1
        Dat[:,2]=Rp*wc*np.cos(angle);Dat[:,3]=Rp*wc*np.sin(angle);Dat[:,6:8]=-Dat[:,2:4]
        h,hd=defect_profile(c,j,angle,wc)
        r=A-p['diametralClearance_m'][j]/2-c['wear']['radialIncrease_m'][j]+np.sum(Dr*q,axis=1)-h;a=np.sum(Da*q,axis=1);L=np.hypot(r,a)
        gap=L-A;g=(r[:,None]*Dr+a[:,None]*Da)/L[:,None]
        rd=np.sum(Dr*v+Drt*q,axis=1)-hd;ad=np.sum(Da*v+Dat*q,axis=1);rate=(r*rd+a*ad)/L
        gd=(rd[:,None]*Dr+ad[:,None]*Da+r[:,None]*Drt+a[:,None]*Dat)/L[:,None]-g*(rate/L)[:,None]
        alpha=np.arctan2(a,r)
    else:
        gap=np.sum(Dr*q,axis=1)-p['diametralClearance_m'][j]/2;rate=np.sum(Dr*v+Drt*q,axis=1)
        g=Dr;gd=Drt;L=np.ones(N);alpha=np.zeros(N)
    if derivatives:return gap,rate,alpha,g,gd,Dr,Da,L
    return gap,rate,alpha
def smooth_matrices(c,t):
    # Reuse the unchanged exact mean of all eight-DOF noncontact paths.
    import copy
    cc=copy.deepcopy(c)
    for p in cc['bearing']:p['ballCount']=0
    o=old.matrix_poles(cc,np.array([t[0],t[-1]]),np.zeros((2,16)))
    K=np.zeros((10,10));C=K.copy();K[:8,:8]=o['mean_K'];C[:8,:8]=o['mean_C_with_gyro']
    st=c['structure'];mass=np.r_[np.repeat([st['rotorMass_kg'],st['rotorTransverseInertia_kg_m2'],st['housingMass_kg'],st['housingTransverseInertia_kg_m2']],2),st['rotorMass_kg'],0]
    if 's3' in c:mass[2:4]=c['s3']['transverse_inertias_kg_m2']
    return mass,K,C
def modes(c,t,z):
    mass,K,C=smooth_matrices(c,t);dt=np.diff(t);duration=t[-1]-t[0]
    for j,p in enumerate(c['bearing']):
        for ball in range(int(p['ballCount'])):
            gap,rate,_=bearing_fields(c,t,z,j,ball);a,b=gap[:-1],gap[1:];ra,rb=rate[:-1],rate[1:]
            lo,hi=old.positive_interval(a,b,np.zeros_like(a),np.ones_like(a))
            for damping in [False,True]:
                l,h=lo.copy(),hi.copy()
                if damping:l,h=old.positive_interval(ra,rb,l,h)
                ids=np.flatnonzero(h>l)
                # Bound memory without changing the quadrature cells.
                for chunk in range(0,len(ids),16384):
                    ix=ids[chunk:chunk+16384];ll,hh=l[ix],h[ix];mid=.5*(ll+hh)
                    dg=b[ix]-a[ix];dr=rb[ix]-ra[ix]
                    ga=np.maximum(a[ix]+ll*dg,0);gb=np.maximum(a[ix]+hh*dg,0)
                    root,inv=old.moments(ga,gb,ra[ix]+ll*dr,ra[ix]+hh*dr)
                    tm=t[ix]+mid*dt[ix];zm=z[ix]+mid[:,None]*(z[ix+1]-z[ix]);weight=dt[ix]*(hh-ll)/duration
                    gm,rm,_,g,gd,Dr,Da,L=bearing_fields(c,tm,zm,j,ball,True)
                    if damping:
                        cv=p['compressionDamping_Ns_m_1p5']*root*weight
                        ke=.5*p['compressionDamping_Ns_m_1p5']*inv*weight
                        K+=g.T@(ke[:,None]*g+cv[:,None]*gd);C+=g.T@(cv[:,None]*g)
                        normal=p['compressionDamping_Ns_m_1p5']*np.sqrt(np.maximum(gm,0))*np.maximum(rm,0)
                    else:
                        ke=1.5*p['hertz_N_m_1p5']*root*weight;K+=g.T@(ke[:,None]*g)
                        normal=p['hertz_N_m_1p5']*np.maximum(gm,0)**1.5
                    if j in [0,1]:
                        hweight=normal/L*weight
                        K+=Dr.T@(hweight[:,None]*Dr)+Da.T@(hweight[:,None]*Da)-g.T@(hweight[:,None]*g)
    A=np.block([[np.zeros((10,10)),np.eye(10)],[-K,-C]])
    E=np.block([[np.eye(10),np.zeros((10,10))],[np.zeros((10,10)),np.diag(mass)]])
    poles,vec=eig(A,E);finite=np.isfinite(poles);ix=sorted(np.flatnonzero(finite & (poles.imag>1e-6)),key=lambda i:abs(poles[i]))
    freq=np.abs(poles[ix])/(2*np.pi);zeta=-poles[ix].real/np.abs(poles[ix]);pairs=[]
    for m,(fn,zv) in enumerate(zip(freq,zeta)):
        for order in [1,2]:
            fe=order*c['operating']['speed_rad_s']/(2*np.pi);sep=fn/fe-1-.2 if fn>=fe else 1-fn/fe-.15
            pairs.append({'mode':m+1,'order':order,'fn_Hz':float(fn),'fe_Hz':float(fe),'separation_spare':float(sep),'pass':bool(sep>=0 and abs(fe-fn)>zv*fn)})
    participation=mass[:,None]*abs(vec[:10,ix])**2;participation/=participation.sum(axis=0)
    stable=bool(np.all(poles[finite].real<0))
    return {'fn_Hz':freq.tolist(),'zeta':zeta.tolist(),'axial_mass_fraction':participation[8].tolist(),'X_translation_fraction':participation[[0,4]].sum(axis=0).tolist(),'mean_K':K.tolist(),'mean_C_with_gyro':C.tolist(),'stable':stable,'pairs':pairs,'mode_count':len(ix),'finite_real_poles_per_s':poles[finite & (abs(poles.imag)<=1e-6)].real.tolist(),'infinite_algebraic_poles':int(sum(~finite)),'pass':bool(len(ix)==9 and stable and all(x['pass'] for x in pairs))}

def contact_statistics(c,t,z):
    out=[]
    for j,p in enumerate(c['bearing']):
        gaps=[];balls=[]
        for k in range(int(p['ballCount'])):
            gap,rate,alpha=bearing_fields(c,t,z,j,k);gaps.append(gap);s,_,_=event.events(t,gap);active=gap>0
            s.update({'ball':k+1,'loaded_angle_min_deg':float(np.rad2deg(alpha[active]).min()) if active.any() else None,
                'loaded_angle_max_deg':float(np.rad2deg(alpha[active]).max()) if active.any() else None,
                'peak_indentation_m':float(np.maximum(gap,0).max()),'mean_indentation_m':float(np.trapezoid(np.maximum(gap,0),t)/(t[-1]-t[0]))})
            balls.append(s)
        gap=np.array(gaps).T;s=event.distribution(t,gap);s['balls']=balls;s['bearing']=[6308,6208][j]
        s['all_balls_continuous_contact']=bool(np.all(gap>0));s['minimum_gap_m']=float(gap.min());out.append(s)
    return out
def resultants(c,t,z):
    forces=np.zeros((len(t),2,3))
    for j,p in enumerate(c['bearing']):
        for ball in range(int(p['ballCount'])):
            for lo in range(0,len(t),32768):
                sl=slice(lo,lo+32768);gap,rate,_,g,*_=bearing_fields(c,t[sl],z[sl],j,ball,True)
                d=np.maximum(gap,0);normal=p['hertz_N_m_1p5']*d**1.5+p['compressionDamping_Ns_m_1p5']*np.sqrt(d)*np.maximum(rate,0)
                forces[sl,j,:]+=normal[:,None]*g[:,[0,1,8]]
    return forces
def analyze(path,all_quad=False):
    d=loadmat(path,simplify_cells=True,variable_names=['c','t','state','rawt','rawstate','probe']);c=d['c'];t=d['t'];z=d['state'];rt=d['rawt'];rz=d['rawstate'];p=json.loads((REG/'protocol.json').read_text())
    # Saved arrays include t=1 exactly in this version; raw grid includes warmup.
    contact=contact_statistics(c,t,z);peak={}
    for name,cols in [('rotor_peak_m',[0,1,8]),('floating_outer_peak_m',[9]),('housing_peak_m',[4,5]),('tilt_peak_rad',[2,3,6,7])]:peak[name]=float(max(abs(z[:,cols]).max(),abs(rz[:,cols]).max()))
    peak['station_contact_indent_m']=[];peak['relative_peak_m']=0
    for j,b in enumerate(c['bearing']):
        B=np.c_[old.point(c['structure']['bearingStations_m'][j]),-old.point(c['structure']['bearingStations_m'][j]),np.zeros((2,2))]
        peak['relative_peak_m']=max(peak['relative_peak_m'],float(abs(rz[:,:10]@B.T).max()),float(abs(z[:,:10]@B.T).max()))
        maximum=max(x['peak_indentation_m'] for x in contact[j]['balls'])
        for ball in range(int(b['ballCount'])):
            for k in range(0,len(rt),32768):maximum=max(maximum,float(bearing_fields(c,rt[k:k+32768],rz[k:k+32768],j,ball)[0].max()))
        peak['station_contact_indent_m'].append(maximum)
    lim=p['geometry_limits'];geom=max(peak['rotor_peak_m'],peak['floating_outer_peak_m'])<lim['displacement_m'] and peak['housing_peak_m']<lim['displacement_m'] and peak['relative_peak_m']<lim['displacement_m'] and peak['tilt_peak_rad']<lim['tilt_rad'] and max(peak['station_contact_indent_m'])<lim['contact_indentation_m']
    ring_ratio=None
    if c.get('s3',{}).get('explicit_ring',False):
        B=np.c_[old.point(c['impeller']['station_m']),-old.point(c['impeller']['station_m']),np.zeros((2,2))]
        ring_ratio=float(max(np.linalg.norm(z[:,:10]@B.T,axis=1).max(),np.linalg.norm(rz[:,:10]@B.T,axis=1).max())/c['s3']['ring_gap_m'])
        geom=geom and ring_ratio<=.1
    results=[]
    for cells in (p['quadrature_cells'] if all_quad else [p['quadrature_cells'][-1]]):
        stride=int(p['save_Hz']//cells);tt=t[::stride];zz=z[::stride];half=(len(tt)-1)//2
        for name,sl in [('full',slice(None)),('first',slice(0,half+1)),('second',slice(half,None))]:
            result=modes(c,tt[sl],zz[sl]);results.append({'cells':cells,'section':name,**result})
    force=resultants(c,t,z);rawforce=resultants(c,rt,rz)
    residual=max(abs(force[:,1,2]+c['preload']['N']).max(),abs(rawforce[:,1,2]+c['preload']['N']).max())
    internal_residual=None
    if 'probe' in d:
        zz=rz.copy();zz[:,19]=d['probe']['node_derivative'];rr=np.zeros(len(rt));bp=c['bearing'][1]
        for lo in range(0,len(rt),32768):
            sl=slice(lo,lo+32768)
            for ball in range(int(bp['ballCount'])):
                gap,rate,alpha=bearing_fields(c,rt[sl],zz[sl],1,ball);delta=np.maximum(gap,0)
                n=bp['hertz_N_m_1p5']*delta**1.5+bp['compressionDamping_Ns_m_1p5']*np.sqrt(delta)*np.maximum(rate,0)
                rr[sl]+=n*np.sin(alpha)
        internal_residual=float(abs(rr+c['preload']['N']).max());del zz
    internal_pass=internal_residual is None or internal_residual<=p['force_residual_budget_N']
    loads={'t':t,'Fr':np.linalg.norm(force[:,:,:2],axis=2),'Fa':abs(force[:,:,2]),'signed_force':force}
    target=path.with_suffix('.loads.mat')
    if target.exists():
        previous=loadmat(target,simplify_cells=True)
        assert all(np.array_equal(previous[k],v) for k,v in loads.items())
    else:savemat(target,loads,do_compression=True)
    return {'source':str(path.relative_to(ROOT)),'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'contact':contact,'peaks':peak,'accepted_Newton_force_balance_max_N':internal_residual,'accepted_Newton_force_balance_pass':internal_pass,'outer_force_balance_max_N':float(residual),'force_balance_pass':bool(residual<=p['force_residual_budget_N']),'mean_signed_forces_N':(np.trapezoid(force,t,axis=0)/(t[-1]-t[0])).tolist(),'geometry_pass':bool(geom),'ring_relative_offset_ratio':ring_ratio,'modal':results,'modal_pass':all(x['pass'] for x in results),'physical_guard_pass':bool(geom and all(x['pass'] for x in results) and residual<=p['force_residual_budget_N'] and internal_pass),'raw_mesh_includes_warmup':True,'param_source':'demo','realPumpValidated':False,'numerical_convergence':'NOT_EVALUATED_BY_SINGLE_WINDOW','axial_shoulder_verified':False,'housing_Z_acceleration':None}
if __name__=='__main__':
    path=Path(sys.argv[1]).resolve();target=path.with_suffix('.quadrature.json' if '--all-quad' in sys.argv else '.analysis.json');assert not target.exists()
    start=time.time();r=analyze(path,'--all-quad' in sys.argv);r['postprocess_s']=time.time()-start
    target.write_text(json.dumps(r,indent=2,allow_nan=False)+'\n');print('S3 analysis',path.name,'guard',r['physical_guard_pass'],'seconds',r['postprocess_s'])
    sys.exit(0 if r['physical_guard_pass'] else 2)

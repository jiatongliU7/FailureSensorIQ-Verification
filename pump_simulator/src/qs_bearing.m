function a=qs_bearing(b,T,w,Fr,Fa_station)
% SKF open radial ball bearings. Parent: Fa=0; revision: locating-side thrust.
% SI inputs. SKF tabulated terms use N, mm, rpm, cSt and yield N mm.
n=abs(w)*60/(2*pi);
nu=exp(interp1(b.oil.temperature_C,log(b.oil.viscosity_cSt),T,'linear',NaN));
items=b.bearings;rev=isfield(b,'revision');
assert(numel(Fr)==2&&numel(Fa_station)==2&&all(Fr>=0)&&all(Fa_station>=0),'QS:Loads','Two nonnegative load magnitudes required');
for j=1:numel(items)
    F=Fr(j);x=items(j); dm=(x.D_mm+x.d_mm)/2;
    H=b.oil_surface_mm+(x.D_mm+x.D1_proxy_mm)/4;
    nu1=45000*n^(-.83)/sqrt(dm);
    if n>=1000,nu1=4500/sqrt(n*dm);end
    kappa=nu/nu1;
    minimum=1000*x.kr*(nu*n/1000)^(2/3)*(dm/100)^2;
    vmax=500;if H>x.D_mm/2,vmax=250;end
    guards=struct('oil_table',isfinite(nu),'speed',n>0 && n<x.speed_ceiling_rpm, ...
        'min_load',F>=minimum,'viscosity',nu>=2 && nu<=vmax,'kappa',kappa>=b.kappa_floor, ...
        'oil_level_chart',H/dm>=b.drag_H_dm(1) && H/dm<=b.drag_H_dm(end));
    if rev
        Fa=Fa_station(j);loads=p821_combined(b,j,F,Fa);
        guards.axial=loads.axial_limit_ok;
        % Equivalent-load table applicability is reported separately; not a friction-fit input.
    end
    failed=fieldnames(guards);failed=failed(~structfun(@logical,guards));
    warn_policy=isfield(b,'low_load');
    qualified=isempty(failed);
    extended=isfield(b,'extension');
    if warn_policy,failed(strcmp(failed,'min_load'))=[];end
    if extended,failed(strcmp(failed,'kappa'))=[];end
    terms=nan(1,4);
    if isempty(failed)
        fish=1/(1+1.84e-9*(n*dm)^1.28*nu^.64);
        frs=1;
        if b.oil_surface_mm < -dm/2
            frs=exp(-3e-8*nu*n*(x.d_mm+x.D_mm)*sqrt(3.1/(2*(x.D_mm-x.d_mm))));
        end
        rolling=fish*frs*x.R1*dm^1.96*F^.54*(nu*n)^.6;
        boundary=exp(-2.6e-8*(nu*n)^1.4*dm);
        sliding=x.S1*dm^(-.26)*F^(5/3)*(.12*boundary+.05*(1-boundary));
        geom=3.1*(x.D_mm+x.d_mm)/(x.D_mm-x.d_mm);
        angle=2*acos((.6*dm-H)/(.6*dm));ft=sin(min(angle,pi)/2);
        Rs=.36*dm^2*(angle-sin(angle))*.05*geom;
        vm=interp1(b.drag_H_dm,b.drag_VM,H/dm);
        drag=.4*vm*geom*1e-12*dm^5*n^2 + 1.093e-7*n^2*dm^3*(n*dm^2*ft/nu)^(-1.379)*Rs;
        if rev
            rolling=fish*frs*loads.Grr*(nu*n)^.6;
            sliding=loads.Gsl*(.12*boundary+.05*(1-boundary));drag=p821_drag(b,x,n,nu,H);
        end
        terms=1e-3*[rolling,sliding,0,drag];
    end
    below=isfinite(minimum) && F<minimum;
    if warn_policy && (below || extended),terms=terms*b.factors(j);end
    one=struct('size',x.size,'Fr_N',F,'Frmin_N',minimum,'rpm',n,'nu_cSt',nu,'nu1_cSt',nu1, ...
        'kappa',kappa,'H_mm',H,'guards',guards,'failed',{failed},'valid',isempty(failed), ...
        'rolling_sliding_seal_drag_Nm',terms,'resisting_torque_Nm',sign(w)*sum(terms));
    if rev
        one.combined=loads;
        one.drag_component_W=w*sign(w)*1e-3*p821_drag(b,x,n,nu,H);
    end
    if warn_policy
        one.below_SKF_min_load=below;
        one.radial_reference_satisfied=guards.min_load;
        one.skf_reference_qualified=qualified;
        one.preload_verified=false;
        one.friction_multiplier=1;
        one.warning='';
        if below
            one.warning='below_SKF_min_load';one.friction_multiplier=b.factors(j);
        end
        if extended
            one.friction_multiplier=b.factors(j);
            one.below_SKF_kappa=~guards.kappa;
            if ~guards.kappa
                one.warning=strjoin([string(one.warning),"below_SKF_kappa"],';');
            end
        end
        one.drag_component_W=one.friction_multiplier*one.drag_component_W;
    end
    station(j)=one; %#ok<AGROW>
end
a=struct('stations',station,'valid',all([station.valid]), ...
    'bearing_W',w*sum([station.resisting_torque_Nm]),'torque_Nm',sum([station.resisting_torque_Nm]));
end

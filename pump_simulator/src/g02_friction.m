function a=g02_friction(b,T,w,loads,multiplier)
% Domain is checked on ALL samples before calling the accepted SKF evaluator.
if nargin<5,multiplier=1;end
t=loads.t;Fr=loads.Fr;Fa=loads.Fa;duration=t(end)-t(1);
n=abs(w)*60/(2*pi);nu=exp(interp1(b.oil.temperature_C,log(b.oil.viscosity_cSt),T,'linear',NaN));
valid=false(size(Fr));reasons=cell(1,2);
for j=1:2
 x=b.bearings(j);dm=(x.D_mm+x.d_mm)/2;H=b.oil_surface_mm+(x.D_mm+x.D1_proxy_mm)/4;
 vmax=500;if H>x.D_mm/2,vmax=250;end
 globalOK=isfinite(nu)&&n>0&&n<x.speed_ceiling_rpm&&nu>=2&&nu<=vmax&&H/dm>=b.drag_H_dm(1)&&H/dm<=b.drag_H_dm(end);
 valid(:,j)=globalOK & isfinite(Fr(:,j)) & isfinite(Fa(:,j)) & Fr(:,j)>=0 & Fa(:,j)>=0 & Fa(:,j)<=.5*b.revision.skf.C0_N(j);
 reasons{j}=struct('invalid_indices',find(~valid(:,j)), ...
  'global_nu_speed_oil_level_valid',globalOK,'sample_count',size(Fr,1), ...
  'sample_fraction',mean(valid(:,j)),'time_fraction',trapz(t,double(valid(:,j)))/duration);
end
if all(valid,'all')
 a=gp_skf(b,T,w,t,Fr,Fa,multiplier);
else
 a=struct('valid',false,'mean_bearing_W',NaN,'mean_torque_Nm',NaN, ...
  'reason','Some mandatory samples outside SKF hard domain; no valid-subset averaging', ...
  'param_source','demo','realPumpValidated',false);
end
a.sample_validity=valid;a.applicability=reasons;a.sample_count_fraction=mean(valid,1);
a.time_applicable_fraction=trapz(t,double(valid),1)/duration;
a.branch='instantaneous_SKF_axial_Hertz_massless_6208';
end

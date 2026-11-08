function a=gp_skf(b,T,w,t,Fr,Fa,multiplier)
% Instantaneous steady SKF approximation (demo), then time-average EACH term.
% Fr/Fa N: n-by-2 magnitudes of contact resultant; NEVER append hydraulic Fa/Fp.
if nargin<7,multiplier=1;end
assert(isscalar(multiplier)&&any(multiplier==[.5 1 1.5]));
assert(isequal(size(Fr),size(Fa))&&size(Fr,2)==2&&length(t)==size(Fr,1));
assert(all(isfinite([Fr(:);Fa(:)]))&&all([Fr(:);Fa(:)]>=0));
n=abs(w)*60/(2*pi);nu=exp(interp1(b.oil.temperature_C,log(b.oil.viscosity_cSt),T,'linear',NaN));
duration=t(end)-t(1);assert(duration>0);meanfun=@(x)trapz(t,x)/duration;
for j=1:2
 x=b.bearings(j);dm=(x.D_mm+x.d_mm)/2;H=b.oil_surface_mm+(x.D_mm+x.D1_proxy_mm)/4;
 nu1=45000*n^(-.83)/sqrt(dm);if n>=1000,nu1=4500/sqrt(n*dm);end
 minimum=1000*x.kr*(nu*n/1000)^(2/3)*(dm/100)^2;vmax=500;if H>x.D_mm/2,vmax=250;end
 good=isfinite(nu)&&n>0&&n<x.speed_ceiling_rpm&&nu>=2&&nu<=vmax&&H/dm>=b.drag_H_dm(1)&&H/dm<=b.drag_H_dm(end);
 C0=b.revision.skf.C0_N(j);valid=good & Fa(:,j)<=.5*C0;terms=nan(length(t),4);
 if all(valid)
  f=Fr(:,j);a=Fa(:,j);alpha=24.6*(a/C0).^.24;loaded=a>0;
  rr=x.R1*dm^1.96*f.^.54;sl=x.S1*dm^(-.26)*f.^(5/3);
  rr(loaded)=x.R1*dm^1.96*(f(loaded)+b.revision.skf.R2(j)*a(loaded)./sind(alpha(loaded))).^.54;
  sl(loaded)=x.S1*dm^(-.145)*(f(loaded).^5+b.revision.skf.S2(j)*dm^1.5*a(loaded).^4./sind(alpha(loaded))).^(1/3);
  fish=1/(1+1.84e-9*(n*dm)^1.28*nu^.64);frs=1;
  if b.oil_surface_mm < -dm/2,frs=exp(-3e-8*nu*n*(x.d_mm+x.D_mm)*sqrt(3.1/(2*(x.D_mm-x.d_mm))));end
  boundary=exp(-2.6e-8*(nu*n)^1.4*dm);drag=p821_drag(b,x,n,nu,H);
  terms=multiplier*1e-3*[fish*frs*rr*(nu*n)^.6,sl*(.12*boundary+.05*(1-boundary)),zeros(size(f)),ones(size(f))*drag];
 end
 below=Fr(:,j)<minimum;avg=meanfun(terms);
 one=struct('size',x.size,'param_source','demo','valid',all(valid),'applicable_fraction',meanfun(double(valid)), ...
  'below_SKF_min_load_fraction',meanfun(double(below)),'below_SKF_min_load',any(below),'Frmin_N',minimum,'kappa',nu/nu1,'below_SKF_kappa',nu/nu1<b.kappa_floor, ...
  'Fr_mean_N',meanfun(Fr(:,j)),'Fa_mean_N',meanfun(Fa(:,j)), ...
  'Fr_range_N',[min(Fr(:,j)) max(Fr(:,j))],'Fa_range_N',[min(Fa(:,j)) max(Fa(:,j))], ...
  'mean_rolling_sliding_seal_drag_Nm',avg,'mean_torque_Nm',sum(avg),'friction_multiplier',multiplier);
 % Fatigue cube mean is only a labeled contrast, not the friction input.
 cubeFr=meanfun(Fr(:,j).^3)^(1/3);cubeFa=meanfun(Fa(:,j).^3)^(1/3);
 loads=p821_combined(b,j,cubeFr,cubeFa);
 if all(valid)
  cube=multiplier*1e-3*[fish*frs*loads.Grr*(nu*n)^.6,loads.Gsl*(.12*boundary+.05*(1-boundary)),0,drag];
 else,cube=nan(1,4);end
 one.cube_mean_load_contrast=struct('method','fatigue comparison only, not main SKF input','Fr_N',cubeFr,'Fa_N',cubeFa,'terms_Nm',cube,'difference_from_main_Nm',cube-avg);
 stations(j)=one; %#ok<AGROW>
end
a=struct('stations',stations,'valid',all([stations.valid]),'mean_bearing_W',abs(w)*sum([stations.mean_torque_Nm]), ...
 'mean_torque_Nm',sum([stations.mean_torque_Nm]),'temperature_C',T,'instantaneous_steady_approximation','demo','realPumpValidated',false);
end

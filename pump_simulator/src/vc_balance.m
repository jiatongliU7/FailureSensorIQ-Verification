function r=vc_balance(parent,loads,f,multiplier)
% Joint steady motor/network/thermal solution for the current mechanism.
if nargin<4,multiplier=1;end
c=parent.resolved_config;b=c.step2;s=parent.scenario;s.experiment='coupled';b.factors=[1 1];
d=gp_coefficients(b,loads.t,loads.Fr,loads.Fa);
grid=linspace(.95*s.sync_rad_s,.999999*s.sync_rad_s,33);values=nan(size(grid));invalid=cell(size(grid));
for k=1:numel(grid),try,values(k)=torque(grid(k));catch e,invalid{k}=e.message;end,end
br=find(isfinite(values(1:end-1))&isfinite(values(2:end))&values(1:end-1).*values(2:end)<=0);
assert(isscalar(br),'S3:Drive','No unique contiguous in-domain power bracket. Grid failures: %s',strjoin(unique(invalid(~cellfun(@isempty,invalid))),' | '));
w=fzero(@torque,grid(br:br+1));[err,r]=torque(w);assert(abs(err)<1e-5,'S3:Balance','Motor power residual');
r.window_load_coefficients=d;r.param_source='demo';r.realPumpValidated=false;r.s3_mass_accounted=true;
r.bracket_diagnostic=struct('w_grid',grid,'residual_W',values,'invalid_reasons',{invalid},'valid_fraction',mean(isfinite(values)));
 function [error,a]=torque(w)
  ratio=w/c.curve.reference_speed_rad_s;x=c.curve.flow_m3_s(:);guard=32*eps(max(abs(x)));
  domain=c.protocol.modules.hydraulic.radial_force.research_q_domain;
  axial=b.revision.axial.q_ratio;qb=c.curve.nominal_BEP_m3_h/3600;
  bounds=[max([x(1)+.2/3600,domain(1)*qb,axial(1)*qb])+guard, ...
   min([x(end)-.2/3600,domain(2)*qb,axial(2)*qb])-guard]*ratio;
  q=fzero(@coordinate,bounds);[~,h,T,B,ref]=coordinate(q);
  assert(h.radial_valid,'S3:Radial','Outside radial law domain');
  assert(h.npsh_margin>=b.npsh_reserve_m,'S3:NPSH','Conservative NPSH margin below registered limit');
  assert(h.seal.radialReynolds<b.V3.seal.maximumRadialReynolds&&h.seal.gapRatio<b.V3.seal.maximumGapRatio,'S3:Seal','Film domain');
  if f.explicit_ring,assert(h.ring.domain_pass&&h.reference_ring.domain_pass,'S3:Ring','Re < 4000');end
  lim=c.protocol.simulation.legacy_domain_guards;assert(min(T)>lim.minTemperature_C&&all(T<[lim.maxBearing_C;lim.maxOil_C;lim.maxFluid_C]),'S3:Thermal','Temperature domain');
  load=h.core_power_W+h.hydraulic_loss_W+B+h.seal.filmHeat_W;m=p8_motor(c.motor,s.sync_rad_s,w);error=m.netTorque_Nm*w-load;
  fluidLoss=h.hydraulic_loss_W+h.external_throttle_W+h.ring_throttle_W;
  [dT,heat]=p3_thermal(T,h.Qs_m3_s,s.inlet_C,s.ambient_C,B,fluidLoss,h.seal.filmHeat_W,b.V3);
  a=struct('w_rad_s',w,'Q_m3_s',h.Qd_m3_s,'T_C',T,'oil_rise_K',T(2)-s.ambient_C,'bearing_W',B,'seal_W',h.seal.filmHeat_W, ...
   'hydraulic_loss_W',h.hydraulic_loss_W,'shaft_load_W',load,'motor',m,'hydraulics',h,'reference_C',ref.T_C, ...
   'reference_bearing_W',ref.bearing_W,'electrical_balance_W',m.input_W-m.loss_W-load, ...
   'pump_balance_W',load-h.core_power_W-h.hydraulic_loss_W-B-h.seal.filmHeat_W,'thermal_derivative_K_s',dT,'heat',heat, ...
   'friction_multiplier',multiplier,'s3_mass_accounted',true);
  a.ledger=s3_loss_ledger(a);
  function [res,h,T,B,ref]=coordinate(q)
   ref=s3_reference(c,b,s,w,q);lim=c.protocol.simulation.legacy_domain_guards;
   lo=max(s.ambient_C,min(b.oil.temperature_C));hi=min(lim.maxOil_C,max(b.oil.temperature_C))-1e-6;
   To=fzero(@oil,[lo hi]);[er,T,B,h]=oil(To);assert(abs(er)<1e-7);res=h.network_residual_m;
   function [er,T,B,h]=oil(To)
    B=gp_mean_skf(b,d,To,w,multiplier);assert(isfinite(B),'S3:SKF','Mean SKF hard domain');
    Tf=fzero(@fluid,[s.inlet_C min(lim.maxFluid_C,s.inlet_C+10)]);[~,T,h]=fluid(Tf);er=T(2)-To;
    function [er,T,h]=fluid(tf)
     h=vc_base_hydraulic(c,b,s,w,q,tf,f,ref);p=b.V3.thermal;A=b.V3.fluid.rho_kg_m3*b.V3.fluid.cp_J_kgK*h.Qs_m3_s;
     G=[p.G_bo_W_K+p.G_bf_W_K+p.G_ba_W_K,-p.G_bo_W_K,-p.G_bf_W_K; ...
      -p.G_bo_W_K,p.G_bo_W_K+p.G_of_W_K+p.G_oa_W_K,-p.G_of_W_K; ...
      -p.G_bf_W_K,-p.G_of_W_K,p.G_bf_W_K+p.G_of_W_K+p.G_fa_W_K+A];
     heat=h.hydraulic_loss_W+h.external_throttle_W+h.ring_throttle_W+h.seal.filmHeat_W;
     T=G\([p.G_ba_W_K;p.G_oa_W_K;p.G_fa_W_K]*s.ambient_C+[B;0;A*s.inlet_C+heat]);er=T(3)-tf;
    end
   end
  end
 end
end

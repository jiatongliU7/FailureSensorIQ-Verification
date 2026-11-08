function initial=vc_time_initial(x)
% New preloaded QS healthy equilibrium, before any fault is activated.
c=x.c;b=x.b;s=x.s;s.experiment='coupled';y=x;y.s=s;
grid=linspace(.95*s.sync_rad_s,.999999*s.sync_rad_s,33);v=nan(size(grid));why=cell(size(grid));
for k=1:numel(grid),try,v(k)=balance(grid(k));catch e,why{k}=e.message;end,end
ix=find(isfinite(v(1:end-1))&isfinite(v(2:end))&v(1:end-1).*v(2:end)<=0);
assert(isscalar(ix),'QS:Initial','No unique healthy QS drive bracket: %s',strjoin(unique(why(~cellfun(@isempty,why))),' | '));
w=fzero(@balance,grid(ix:ix+1));[error,initial]=balance(w);assert(abs(error)<1e-5,'QS:Initial','Drive residual');
initial.quasistatic_approximation=true;initial.preload_N=x.preload_N;
 function [error,a]=balance(w)
  r=w/c.curve.reference_speed_rad_s;xx=c.curve.flow_m3_s(:);qb=c.curve.nominal_BEP_m3_h/3600;
  bounds=[max(xx(1)+.2/3600,.7*qb),min(xx(end)-.2/3600,1.2*qb)]*r;
  q=fzero(@(q)head(q)-c.protocol.operating.static_head-s.K_total*q*q,bounds);
  bref=b;bref.factors=[1 1];ref=s3_reference(c,bref,s,w,q);h=qs_hydraulic(y,w,q,s.inlet_C,false,true);
  assert(h.radial_valid&&h.axial.valid&&h.npsh_margin>=1,'QS:InitialDomain','Healthy initial hydraulic guard');
  hyd=h.P-h.water-ref.bearing_W-ref.seal_W;assert(hyd>=0,'QS:Reference','Negative reference loss');
  To=fzero(@oil,[max(s.ambient_C,min(b.oil.temperature_C)),min(120,max(b.oil.temperature_C))-1e-6]);
  [~,T,B,seal]=oil(To);loadW=h.water+hyd+B.bearing_W+seal.filmHeat_W;m=p8_motor(c.motor,s.sync_rad_s,w);
  lim=c.protocol.simulation.legacy_domain_guards;
  assert(min(T)>lim.minTemperature_C&&all(T<[lim.maxBearing_C;lim.maxOil_C;lim.maxFluid_C]),'QS:InitialDomain','Initial temperature guard');
  error=m.netTorque_Nm*w-loadW;[dt,heat]=p3_thermal(T,q,s.inlet_C,s.ambient_C,B.bearing_W,hyd,seal.filmHeat_W,b.V3);
  assert(max(abs(dt))<1e-8,'QS:Thermal','Initial thermal residual');
  a=struct('state',[w;q;T],'reference_C',ref.T_C,'reference',ref,'hydraulics',h,'bearing',B,'seal',seal, ...
   'hydraulic_loss_W',hyd,'load_W',loadW,'motor',m,'power_residual_W',error,'thermal_derivative_K_s',dt,'heat',heat);
  function H=head(q),p=p8_pump(c.curve,w,q,true);H=p.head;end
  function [err,T,B,seal]=oil(To)
   B=qs_bearing(b,To,w,h.Fr_N,h.Fa_N);assert(B.valid,'QS:SKF','Healthy QS SKF hard domain');
   Tf=fzero(@fluid,[s.inlet_C,min(s.inlet_C+10,120)]);[~,T,seal]=fluid(Tf);err=T(2)-To;
   function [er,T,seal]=fluid(Tf)
    seal=p3_seal(h.pout-b.V3.seal.backPressure_Pa,Tf,w,x.gap_m,b.V3);p=b.V3.thermal;
    A=b.V3.fluid.rho_kg_m3*b.V3.fluid.cp_J_kgK*q;
    G=[p.G_bo_W_K+p.G_bf_W_K+p.G_ba_W_K,-p.G_bo_W_K,-p.G_bf_W_K; ...
      -p.G_bo_W_K,p.G_bo_W_K+p.G_of_W_K+p.G_oa_W_K,-p.G_of_W_K; ...
      -p.G_bf_W_K,-p.G_of_W_K,p.G_bf_W_K+p.G_of_W_K+p.G_fa_W_K+A];
    T=G\([p.G_ba_W_K;p.G_oa_W_K;p.G_fa_W_K]*s.ambient_C+[B.bearing_W;0;A*s.inlet_C+hyd+seal.filmHeat_W]);er=T(3)-Tf;
   end
  end
 end
end

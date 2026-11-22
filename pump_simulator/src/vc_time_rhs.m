function [dz,d]=vc_time_rhs(x,z,initial,closed)
% Per-step QS reactions -> separate SKF terms -> rotation and three-node heat.
w=z(1);Q=z(2);T=z(3:5);c=x.c;b=x.b;s=x.s;dz=nan(5,1);
h=qs_hydraulic(x,w,Q,T(3),closed,false);d=struct('valid',false,'reason','','h',h);
if ~h.radial_valid,d.reason='RADIAL_THRUST_DOMAIN';return;end
if ~h.axial.valid,d.reason='AXIAL_THRUST_DOMAIN';return;end
if ~(h.npsh_margin>=1),d.reason=h.npsh_status;return;end
lim=c.protocol.simulation.legacy_domain_guards;
if min(T)<=lim.minTemperature_C||any(T>=[lim.maxBearing_C;lim.maxOil_C;lim.maxFluid_C]),d.reason='THERMAL_DOMAIN';return;end
B=qs_bearing(b,T(2),w,h.Fr_N,h.Fa_N);d.bearing=B;if ~B.valid,d.reason='SKF_DOMAIN';return;end
scale=w/initial.state(1);base=x;base.lambda=1;base.removed_mass_kg=0;base.preload_N=0;base.family='healthy';base.gap_m=.5e-6;
ref=qs_hydraulic(base,initial.state(1),Q/(scale*x.lambda),initial.reference_C(3),closed,true);
if ~(ref.radial_valid&&ref.axial.valid),d.reason='REFERENCE_THRUST_DOMAIN';return;end
bref=b;bref.factors=[1 1];B0=p82_station(bref,initial.reference_C(2),initial.state(1),ref);
if ~B0.valid,d.reason='REFERENCE_SKF_DOMAIN';return;end
seal=p3_seal(h.pout-b.V3.seal.backPressure_Pa,T(3),w,x.gap_m,b.V3);
seal0=p3_seal(ref.pout-b.V3.seal.backPressure_Pa,initial.reference_C(3),initial.state(1),.5e-6,b.V3);
if any([seal.radialReynolds,seal0.radialReynolds]>=b.V3.seal.maximumRadialReynolds)||seal.gapRatio>=b.V3.seal.maximumGapRatio,d.reason='SEAL_FILM_DOMAIN';return;end
[res,interval,status]=p82_budget(ref.P,ref.water,B0.bearing_W+seal0.filmHeat_W,ref.r,ref.u,ref.H,b.V3.fluid.rho_kg_m3,9.81);
d.reference_residual_W=res;d.reference_interval_W=interval;
if ~strcmp(status,'NOMINAL_CLOSED'),d.reason=status;return;end
hyd=res*scale^3*x.lambda^3;loadW=h.water+hyd+B.bearing_W+seal.filmHeat_W;
J=c.motor.J_motor_kg_m2+c.motor.J_pump_kg_m2+c.motor.J_coupling_kg_m2-x.removed_J_kg_m2;
motorLoss=c.motor.viscous_Nms*w^2;dw=-(loadW+motorLoss)/(J*w);
[dT,heat]=p3_thermal(T,Q,s.inlet_C,s.ambient_C,B.bearing_W,hyd,seal.filmHeat_W,b.V3);
C=[b.V3.thermal.bearingCapacity_J_K;b.V3.thermal.oilCapacity_J_K;heat.fluidCapacity];
d.ledger=struct('bearing_W',B.bearing_W,'seal_W',seal.filmHeat_W,'hydraulic_loss_W',hyd,'water_W',h.water, ...
 'load_W',loadW,'motor_loss_W',motorLoss,'motor_heat_to_pump_W',0,'inertia_kg_m2',J,'rotational_storage_W',J*w*dw, ...
 'rotation_balance_W',J*w*dw+loadW+motorLoss, ...
 'heat_balance_W',dot(C,dT)+heat.advection+heat.ba+heat.oa+heat.fa-B.bearing_W-hyd-seal.filmHeat_W);
d.dynamic_loads_modeled=false;d.energy_source_of_impact_modeled=false;d.valid=true;d.reason='DEMO_QS_IN_DOMAIN';
dz=[dw;h.dQ;dT];
end

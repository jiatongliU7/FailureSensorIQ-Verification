function h=qs_hydraulic(x,w,Q,Tf,closed,stationary)
% Existing catalogue/Suter physics; recompute actual QS forces and inertia.
if nargin<6,stationary=false;end
c=x.c;b=x.b;s=x.s;rho=b.V3.fluid.rho_kg_m3;net=c.protocol.modules.hydraulic.network;g=net.g_m_s2;
h=p82_hydraulic(c,b,s,w,Q/x.lambda,closed);
h.H=x.lambda^2*h.H;h.P=x.lambda^3*h.P;
h.free_dQ=(h.H-c.protocol.operating.static_head-s.K_total*Q^2)*g*net.area_m2/net.equivalentInertanceLength_m;
h.dQ=h.free_dQ;if closed||stationary,h.dQ=0;end
suction=c.taps.suction_K_s2_m5*Q^2+c.taps.suctionInertanceFraction*net.equivalentInertanceLength_m/(g*net.area_m2)*h.dQ;
h.pin=net.suctionPressure_Pa+rho*g*(net.suctionElevation_m-c.taps.zin_m-suction)-rho/2*(Q/c.taps.Ain_m2)^2;
h.pout=h.pin+rho*g*(h.H+c.taps.zin_m-c.taps.zout_m)+rho/2*Q^2*(c.taps.Ain_m2^-2-c.taps.Aout_m2^-2);
h.npsha=(h.pin-p3_vapor_pressure(s.inlet_C))/(rho*g)+(Q/c.taps.Ain_m2)^2/(2*g);
if strcmp(s.experiment,'coast')
 a=qs_npshr(b.npshr,Q/x.lambda,w,x.alpha,x.p,h.npsha);h.npshr_upper=a.upper_m;h.npsh_margin=a.margin_m;h.npsh_status=a.reason;h.npshr_scenario=a;
else
 h.npshr_upper=interp1(b.npshr(:,1),b.npshr(:,2),3600*h.u+.2,'linear',NaN)+.2;h.npsh_margin=h.npsha-h.npshr_upper;
end
rr=c.protocol.modules.hydraulic.radial_force;
Ry=rr.K_coefficient*(h.qOverBEP^2-1)*rho*g*h.H*double(c.curve.diameter_mm)/1000*rr.exit_width;
if isfield(h,'radial_factor'),Ry=Ry*h.radial_factor;end
weight=(c.protocol.modules.rotor.structure.rotorMass_kg-x.removed_mass_kg)*g;
h.hydraulic_radial_N=Ry;h.gravity_N=weight;h.signed_reaction=(Ry-weight)/2;
h.Fr_N=repmat(abs(h.signed_reaction),1,2);
if strcmp(s.experiment,'coast'),h.axial=p823_axial(b,h);else,h.axial=p821_axial(b,h);end
h.Fa_N=[h.axial.toward_suction_N+x.preload_N,x.preload_N];
h.radial_balance_N=2*h.signed_reaction+weight-Ry;
h.axial_balance_N=h.Fa_N(1)-h.Fa_N(2)-h.axial.toward_suction_N;
h.water=rho*g*Q*h.H;h.Q_m3_s=Q;h.fluid_temperature_C=Tf;
h.mass_residual_m3_s=0;h.mass_scope='same main-flow inlet/outlet; external seal drain is not a transient network port in this QS branch';
end

function h=p82_hydraulic(c,b,s,w,Q,closed)
% Separate homologous coast branch below the lower catalogue flow node.
assert(w>0 && isfinite(w) && isfinite(Q) && Q>=0,'P8:Range','Reverse flow/speed unsupported');
r=w/c.curve.reference_speed_rad_s; u=Q/r; x=c.curve.flow_m3_s(:);net=c.protocol.modules.hydraulic.network;
coast=strcmp(s.experiment,'coast');
useSuter=coast && isfield(b,'suter');
if useSuter
    assert(r<=1,'P8:Range','Reference speed exceeded');
    p=p824_curve(c,b,w,Q);h.H=p.head;h.P=p.shaft_W;h.branch=p.branch;h.suter=p;
else
assert(r<=1 && u<=x(end)-.2/3600,'P8:Range','Upper catalogue flow/speed exceeded');
if u>=x(1)+.2/3600
    p=p8_pump(c.curve,w,Q,true);h.H=p.head;h.P=p.shaft_W;h.branch='catalogue';
else
    assert(coast,'P8:Range','Below powered catalogue flow');
    if isfield(b,'extension')
        [h.H,h.P,h.branch]=p823_low_curve(c,b,w,Q);
    else
    % Join continuously at the first point. Shutoff P2 is not a measured datum.
    P0=c.curve.pump_total_shaft_power_W(1)-x(1)*diff(c.curve.pump_total_shaft_power_W(1:2))/diff(x(1:2));
    h.H=r^2*interp1([0;x(1:2)],[b.shutoff_head_ref_m;c.curve.head_m(1:2)],u);
    h.P=r^3*interp1([0;x(1:2)],[P0;c.curve.pump_total_shaft_power_W(1:2)],u);
    h.branch='coast_low_flow_affinity_demo';
    end
end
end
h.qOverBEP=3600*u/c.curve.nominal_BEP_m3_h;rho=b.V3.fluid.rho_kg_m3;g=net.g_m_s2;
h.free_dQ=(h.H-c.protocol.operating.static_head-s.K_total*Q^2)*g*net.area_m2/net.equivalentInertanceLength_m;
h.dQ=h.free_dQ;
if closed,h.dQ=0;end
ks=c.taps.suction_K_s2_m5;
suction=ks*Q^2+c.taps.suctionInertanceFraction*net.equivalentInertanceLength_m/(g*net.area_m2)*h.dQ;
h.pin=net.suctionPressure_Pa+rho*g*(net.suctionElevation_m-c.taps.zin_m-suction)-rho/2*(Q/c.taps.Ain_m2)^2;
h.pout=h.pin+rho*g*(h.H+c.taps.zin_m-c.taps.zout_m)+rho/2*Q^2*(c.taps.Ain_m2^-2-c.taps.Aout_m2^-2);
h.npsha=(h.pin-p3_vapor_pressure(s.inlet_C))/(rho*g)+(Q/c.taps.Ain_m2)^2/(2*g);
h.npshr_upper=interp1(b.npshr(:,1),b.npshr(:,2),3600*u+.2,'linear',NaN)+.2;
h.npshr_lower=r^2*(interp1(b.npshr(:,1),b.npshr(:,2),3600*u-.2,'linear',NaN)-.2);
h.npsh_margin=h.npsha-h.npshr_upper;
if ~isfinite(h.npsh_margin),h.npsh_status='NO_REFERENCE';
elseif h.npsh_margin>=b.npsh_reserve_m,h.npsh_status='PASS';
elseif h.npsha<h.npshr_lower,h.npsh_status='FAIL_EVEN_OPTIMISTIC';
else,h.npsh_status='MARGIN_NOT_ESTABLISHED';end
rr=c.protocol.modules.hydraulic.radial_force;
h.radial_valid=h.qOverBEP>=rr.research_q_domain(1) && h.qOverBEP<=rr.research_q_domain(2);
Ry=rr.K_coefficient*(h.qOverBEP^2-1)*rho*g*h.H*double(c.curve.diameter_mm)/1000*rr.exit_width;
if useSuter
    h.radial_valid=h.qOverBEP>=0 && h.qOverBEP<=rr.research_q_domain(2) && h.H>=0;
    t=max(0,min(1,(.7-h.qOverBEP)/.1));
    h.radial_factor=1+(b.suter.radial_factor-1)*t^2*(3-2*t);
    Ry=Ry*h.radial_factor;
    h.radial_low_extension=h.qOverBEP<.7;
end
h.signed_reaction=(Ry-c.protocol.modules.rotor.structure.rotorMass_kg*g)/2;
if isfield(b,'revision'),h.axial=p821_axial(b,h);end
if isfield(b,'extension') && coast
    h.axial=p823_axial(b,h);
    h.low_flow_extrapolated=u<x(1)+.2/3600;
end
h.water=rho*g*Q*h.H;h.r=r;h.u=u;
end

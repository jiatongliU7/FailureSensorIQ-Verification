function h=vc_base_hydraulic(c,b,s,w,q,Tf,f,ref)
% q = undamaged catalogue flow coordinate; Qs,Qd,Qe and optional Qr are
% simultaneously constrained flows, not a correction after a healthy solve.
rho=b.V3.fluid.rho_kg_m3;net=c.protocol.modules.hydraulic.network;g=net.g_m_s2;
ks=c.taps.suction_K_s2_m5;kd=s.K_total-ks;assert(kd>=0);
p=p8_pump(c.curve,w,q,true);H0=p.head;Pcat=p.shaft_W;
Pi0=net.suctionPressure_Pa+rho*g*net.suctionElevation_m;
Pie=b.V3.seal.backPressure_Pa+rho*g*c.taps.zout_m;
% Healthy external leakage is de-embedded once, including its own inlet loss.
ce0=pi*b.V3.seal.healthyGap_m^3/(6*(b.V3.fluid.viscosityScale*p3_water_mu(ref.T_C(3)+273.15,rho))*log(b.V3.seal.outerRadius_m/b.V3.seal.innerRadius_m));
qs0=fzero(@(x)x-q-ce0*(Pi0-rho*g*ks*x*x+rho*g*H0-Pie),[q q+.01]);
qe0=qs0-q;qr0=0;ring0=[];
if f.explicit_ring,ring0=vc_ring(rho*g*H0,ref.T_C(3),w,150e-6,rho,f.ring_loss_factor);qr0=ring0.Q_m3_s;end
core0=qs0+qr0;Rref=Pcat-rho*g*H0*core0-ref.bearing_W-ref.seal_W;
assert(Rref>=0,'S3:Reference','Negative de-embedded catalogue loss');
H=f.lambda^2*H0;core=f.lambda*core0;R=f.lambda^3*Rref;
qr=0;ring=[];if f.explicit_ring,ring=vc_ring(rho*g*H,Tf,w,f.ring_gap_m,rho,f.ring_loss_factor);qr=ring.Q_m3_s;end
qs=core-qr;assert(qs>=0,'S3:Flow','Negative suction flow');
Pis=Pi0-rho*g*ks*qs^2;Pid=Pis+rho*g*H;dp=Pid-Pie;
seal=p3_seal(dp,Tf,w,f.face_gap_m,b.V3);qe=seal.flow_m3_s;qd=qs-qe;
assert(dp>=0&&qd>=0,'S3:Flow','Reverse leakage/delivery not registered');
pin=Pis-rho*g*c.taps.zin_m-rho/2*(qs/c.taps.Ain_m2)^2;
pout=Pid-rho*g*c.taps.zout_m-rho/2*(qd/c.taps.Aout_m2)^2;
rr=c.protocol.modules.hydraulic.radial_force;r=w/c.curve.reference_speed_rad_s;u=q/r;
ratio=3600*u/c.curve.nominal_BEP_m3_h;
Ry=rr.K_coefficient*(ratio^2-1)*rho*g*H*double(c.curve.diameter_mm)/1000*rr.exit_width;
h=struct('H',H,'P',Pcat,'r',r,'u',u,'qOverBEP',ratio,'branch','catalogue_with_registered_fault_topology', ...
 'Q_catalogue_m3_s',q,'Qcore_m3_s',core,'Qs_m3_s',qs,'Qd_m3_s',qd,'Qe_m3_s',qe,'Qr_internal_m3_s',qr, ...
 'explicit_ring',f.explicit_ring,'ring',ring,'reference_ring',ring0,'pin',pin,'pout',pout,'seal_dp_Pa',dp,'seal',seal, ...
 'reference_core_m3_s',core0,'reference_external_m3_s',qe0,'reference_recirculation_m3_s',qr0, ...
 'reference_loss_W',Rref,'hydraulic_loss_W',R,'mass_residual_m3_s',qs-qd-qe, ...
 'internal_mass_residual_m3_s',core-qs-qr,'network_residual_m',H-c.protocol.operating.static_head-ks*qs^2-kd*qd^2, ...
 'radial_valid',ratio>=rr.research_q_domain(1)&&ratio<=rr.research_q_domain(2), ...
 'signed_reaction',(Ry-(c.protocol.modules.rotor.structure.rotorMass_kg-f.removed_mass_kg)*g)/2);
h.axial=p821_axial(b,h);h.water=rho*g*H*qd;
h.core_power_W=rho*g*H*core;h.external_throttle_W=qe*dp;h.ring_throttle_W=qr*rho*g*H;
% External port power includes liquid delivered to the seal drain elevation.
h.ports_W=qd*(Pid-Pis)+qe*(Pie-Pis);
h.port_total_pressure_Pa=[Pis Pid Pie];
h.npsha=(pin-p3_vapor_pressure(s.inlet_C))/(rho*g)+(qs/c.taps.Ain_m2)^2/(2*g);
h.npshr_upper=interp1(b.npshr(:,1),b.npshr(:,2),3600*u+.2,'linear',NaN)+.2;
h.npsh_margin=h.npsha-h.npshr_upper;h.npsh_status='PASS';
if ~isfinite(h.npsh_margin),h.npsh_status='NO_REFERENCE';elseif h.npsh_margin<b.npsh_reserve_m,h.npsh_status='MARGIN_NOT_ESTABLISHED';end
h.public_Qr_m3_s=NaN;if f.explicit_ring,h.public_Qr_m3_s=qr;end
end

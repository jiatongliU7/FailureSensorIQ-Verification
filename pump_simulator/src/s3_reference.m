function a=s3_reference(c,b,s,w,q)
% Fixed S2-v1.4 no-preload reference at a healthy catalogue coordinate.
% Quasi-steady reference: do not introduce fictitious pipe acceleration when
% this coordinate is not the old network root. No fault fields enter here.
h=p82_hydraulic(c,b,s,w,q,false);net=c.protocol.modules.hydraulic.network;
rho=b.V3.fluid.rho_kg_m3;g=net.g_m_s2;ks=c.taps.suction_K_s2_m5;
h.dQ=0;h.free_dQ=0;
h.pin=net.suctionPressure_Pa+rho*g*(net.suctionElevation_m-c.taps.zin_m-ks*q^2)-rho/2*(q/c.taps.Ain_m2)^2;
h.pout=h.pin+rho*g*(h.H+c.taps.zin_m-c.taps.zout_m)+rho/2*q^2*(c.taps.Ain_m2^-2-c.taps.Aout_m2^-2);
p=b.V3.thermal;A=rho*b.V3.fluid.cp_J_kgK*q;loss=h.P-h.water;
G=[p.G_bo_W_K+p.G_bf_W_K+p.G_ba_W_K,-p.G_bo_W_K,-p.G_bf_W_K; ...
 -p.G_bo_W_K,p.G_bo_W_K+p.G_of_W_K+p.G_oa_W_K,-p.G_of_W_K; ...
 -p.G_bf_W_K,-p.G_of_W_K,p.G_bf_W_K+p.G_of_W_K+p.G_fa_W_K+A];
base=G\([p.G_ba_W_K;p.G_oa_W_K;p.G_fa_W_K]*s.ambient_C+[0;0;A*s.inlet_C+loss]);
slope=G\[1;0;-1];
[T,diag]=p822_steady(b,[w;q],h,base,slope,loss,c.protocol.simulation.legacy_domain_guards);
assert(~isempty(T),'S3:Reference','Invalid fixed no-preload reference: %s',diag.reason);
B=p82_station(b,T(2),w,h);
seal=p3_seal(h.pout-b.V3.seal.backPressure_Pa,T(3),w,b.V3.seal.healthyGap_m,b.V3);
a=struct('T_C',T,'bearing_W',B.bearing_W,'seal_W',seal.filmHeat_W,'hydraulics',h, ...
 'source','S2-v1.4 no-preload, stationary healthy catalogue coordinate','param_source','demo');
end

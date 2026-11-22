function [dT,h] = p3_thermal(T,Q,Tin,Tamb,Pbearing,Pinternal,Pseal,c)
%P3_THERMAL Three thermal masses and reciprocal conductance paths.
% All bearing heat enters the bearing node. Pump and film losses enter fluid.
% Pipe/pressure-drop dissipation occurs outside these three control volumes.
b=T(1);o=T(2);f=T(3);p=c.thermal;
h.bo=p.G_bo_W_K*(b-o);h.bf=p.G_bf_W_K*(b-f);h.of=p.G_of_W_K*(o-f);
h.ba=p.G_ba_W_K*(b-Tamb);h.oa=p.G_oa_W_K*(o-Tamb);h.fa=p.G_fa_W_K*(f-Tamb);
h.advection=c.fluid.rho_kg_m3*c.fluid.cp_J_kgK*Q*(f-Tin);
h.fluidCapacity=c.fluid.rho_kg_m3*c.fluid.cp_J_kgK*p.fluidVolume_m3;
dT=[(Pbearing-h.bo-h.bf-h.ba)/p.bearingCapacity_J_K; ...
 (h.bo-h.of-h.oa)/p.oilCapacity_J_K; ...
 (Pinternal+Pseal+h.bf+h.of-h.fa-h.advection)/h.fluidCapacity];
end

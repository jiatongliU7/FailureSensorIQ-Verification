function g=vs_steady_gate(c,r,last)
e=[abs(r.w_rad_s-c.operating.speed_rad_s),abs(r.Q_m3_s-c.operating.flow_m3_s),max(abs(r.T_C(:)-c.operating.temperatures_C(:)))];p=[Inf Inf];
if ~isempty(last),p=abs([r.bearing_W-last.bearing_W,r.shaft_load_W-last.shaft_load_W]);end
mg=1e-12+1e-8*max([61.5/3600,r.Q_m3_s,r.hydraulics.Qcore_m3_s]);
energy=max(abs([r.ledger.shaft_identity_W,r.ledger.core_identity_W,r.electrical_balance_W]));mass=max(abs([r.hydraulics.mass_residual_m3_s,r.hydraulics.internal_mass_residual_m3_s]));
g=struct('omega_Q_T_error',e,'omega_Q_T_budget',[1e-5 1e-8 1e-4],'bearing_shaft_power_change_W',p,'power_budget_W',1e-3,'energy_residual_W',energy,'mass_residual_m3_s',mass,'mass_budget_m3_s',mg,'passed',all(e<=[1e-5 1e-8 1e-4])&&all(p<=1e-3)&&energy<=1e-3&&mass<=mg);
end

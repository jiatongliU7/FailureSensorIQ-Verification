function a=p821_axial(b,h)
% Positive resultant toward suction; front seal and effective rear sleeve proxy.
v=b.revision.axial;
A=pi/4*(b.front_ring_d_m^2-b.shaft_d_m^2);
factor=b.V3.fluid.rho_kg_m3*9.81*h.H;
a=struct('valid',isfinite(factor)&&factor>=0 && h.qOverBEP>=v.q_ratio(1) && h.qOverBEP<=v.q_ratio(2), ...
    'toward_suction_N',NaN,'beta_only_interval_N',[NaN NaN],'alternate_sleeve_N',NaN);
if a.valid
    a.toward_suction_N=v.beta*factor*A;a.beta_only_interval_N=factor*A*v.beta_bounds(:)';
    a.alternate_sleeve_N=v.beta*factor*pi/4*(b.front_ring_d_m^2-v.sleeve_diameter_sensitivity_m^2);
end
end

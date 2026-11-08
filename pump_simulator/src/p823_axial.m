function a=p823_axial(b,h)
% Carry the previous pressure-area proxy to shutoff at a declared demo beta0.
a=p821_axial(b,h);q=h.qOverBEP;limit=b.revision.axial.q_ratio(1);
beta=b.revision.axial.beta;
if q<limit,beta=b.extension.beta0+(beta-b.extension.beta0)*q/limit;end
a.beta=beta;a.low_flow_extrapolated=q<limit;
if q>=0 && q<limit && isfinite(h.H) && h.H>=0
    A=pi/4*(b.front_ring_d_m^2-b.shaft_d_m^2);
    a.valid=true;a.toward_suction_N=beta*b.V3.fluid.rho_kg_m3*9.81*h.H*A;
    betas=b.extension.axial_beta0_interval(:)'*(1-q/limit)+b.revision.axial.beta*q/limit;
    a.beta_only_interval_N=betas*b.V3.fluid.rho_kg_m3*9.81*h.H*A;
    a.alternate_sleeve_N=beta*b.V3.fluid.rho_kg_m3*9.81*h.H*pi/4* ...
        (b.front_ring_d_m^2-b.revision.axial.sleeve_diameter_sensitivity_m^2);
end
end

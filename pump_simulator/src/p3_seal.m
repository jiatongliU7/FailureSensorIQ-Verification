function s = p3_seal(dp_Pa,T_C,w,gap,c)
%P3_SEAL Parallel annular liquid film, radial pressure flow + Couette drag.
% Q=pi*h^3*dp/(6*mu*log(ro/ri)). HI worked example is tested separately.
% One narrow failure mode: prescribed uniform face opening. No evaporation,
% roughness/contact, coning, shaft deflection or dynamically solved gap.
mu = c.fluid.viscosityScale*p3_water_mu(T_C+273.15,c.fluid.rho_kg_m3);
ri = c.seal.innerRadius_m; ro = c.seal.outerRadius_m;
conductance = pi*gap^3/(6*mu*log(ro/ri));
filmTorque = pi*mu*w*(ro^4-ri^4)/(2*gap);
if ~c.seal.filmFrictionEnabled, filmTorque = 0; end
if ~c.seal.enabled, conductance = 0; filmTorque = 0; end
q = conductance*dp_Pa;
s = struct('flow_m3_s',q,'conductance_m3_sPa',conductance, ...
    'filmTorque_Nm',filmTorque,'filmHeat_W',filmTorque*w, ...
    'restrictionDissipation_W',dp_Pa*q,'waterViscosity_Pas',mu, ...
    'radialReynolds',c.fluid.rho_kg_m3*abs(q)/(pi*ri*mu), ...
    'gapRatio',gap/(ro-ri));
end

function mu = p3_water_mu(T_K,rho)
%P3_WATER_MU IAPWS R12-08 Eqs. 10-12, mu2=1 (not near-critical).
% Input density is explicit. Pump solver uses a constant-density approximation.
T = T_K/647.096; r = rho/322;
H0 = [1.67752 2.20462 0.6366564 -0.241605];
mu0 = 100*sqrt(T)/sum(H0./T.^(0:3));
ijh = [0 0 .520094;1 0 .0850895;2 0 -1.08374;3 0 -.289555; ...
 0 1 .222531;1 1 .999115;2 1 1.88797;3 1 1.26613;5 1 .120573; ...
 0 2 -.281378;1 2 -.906851;2 2 -.772479;3 2 -.489837;4 2 -.257040; ...
 0 3 .161913;1 3 .257399;0 4 -.0325372;3 4 .0698452; ...
 4 5 .00872102;3 6 -.00435673;5 6 -.000593264];
exponent = sum(ijh(:,3).*(1/T-1).^ijh(:,1).*(r-1).^ijh(:,2));
mu = 1e-6*mu0*exp(r*exponent);
end

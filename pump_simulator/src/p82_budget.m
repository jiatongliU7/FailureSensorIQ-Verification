function [residual,interval,status]=p82_budget(P2,water,mechanical,r,u,H,rho,g)
% Reading error in P2 (+/-100 W), Q (+/-0.2 m3/h) and H (+/-0.2 m), reference coordinates.
du=.2/3600; dh=.2*r^2;
low=P2-100*r^3-rho*g*(u+du)*r*(H+dh)-mechanical;
high=P2+100*r^3-rho*g*max(u-du,0)*r*max(H-dh,0)-mechanical;
interval=[low high];residual=P2-water-mechanical;
if high<0,status='MECHANICAL_EXCEEDS_BUDGET';
elseif residual<0,status='READING_AMBIGUITY';
else,status='NOMINAL_CLOSED';end
end

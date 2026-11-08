function [H,P,branch]=p823_low_curve(c,b,w,Q)
% Demo continuation only for low equivalent flow; never alter catalogue nodes.
r=w/c.curve.reference_speed_rad_s;u=Q/r;
join=c.curve.flow_m3_s(1)+.2/3600;
assert(u>=0 && u<=join*(1+1e-12),'P8:Range','Not a low-flow extension point');
Hj=interp1(c.curve.flow_m3_s,c.curve.head_m,join);
Pj=interp1(c.curve.flow_m3_s,c.curve.pump_total_shaft_power_W,join);
H0=b.shutoff_head_ref_m;P0=b.extension.P0_nominal_W*b.extension.power_factor;
% The linear alternative changes both the intercept and the low-flow shape.
exponent=2;if strcmp(b.extension.head_method,'linear'),exponent=1;end
H=r^2*(H0+(Hj-H0)*(u/join)^exponent);
P=r^3*(P0+(Pj-P0)*u/join);
branch='coast_shutoff_extension_demo';
end

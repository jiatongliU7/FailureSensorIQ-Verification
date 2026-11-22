function p=p8_pump(curve,w,q,guardReading)
% Reference-equivalent flow in m3/h. Never extrapolate the three curves.
assert(isscalar(w)&&isfinite(w)&&w>0&&isscalar(q)&&isfinite(q),'P8:Range','Invalid speed or flow');
r=w/curve.reference_speed_rad_s;
u=q/r; x=curve.flow_m3_s(:); allowance=0;
if guardReading,allowance=.2/3600;end
assert(u>=x(1)+allowance && u<=x(end)-allowance,'P8:Range','Equivalent flow %.9g m3/h outside curve domain',3600*u);
p.head=r^2*interp1(x,curve.head_m,u,'linear');
p.shaft_W=r^3*interp1(x,curve.pump_total_shaft_power_W,u,'linear');
p.eta=interp1(x,curve.efficiency_curve_fraction,u,'linear');
p.qOverBEP=3600*u/curve.nominal_BEP_m3_h;
% Independent reading intervals from curve_provenance.json, at catalogue water density.
H=p.head/r^2;P=p.shaft_W/r^3;du=.2/3600;
etaMin=1000*9.81*(u-du)*(H-.2)/(P+100);
etaMax=1000*9.81*(u+du)*(H+.2)/(P-100);
assert(etaMin<=p.eta+.003&&etaMax>=p.eta-.003,'P8:Range','H-Q, P2-Q and eta-Q readings are inconsistent');
end

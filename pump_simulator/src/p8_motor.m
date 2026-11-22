function m=p8_motor(d,ws,w)
% Equivalent-Y terminal circuit. Core loss from shunt Rc, no inverter loss here.
f=ws*d.pole_pairs/(2*pi); ratio=f/d.base_Hz;s=(ws-w)/ws;
assert(f>0&&f<=d.base_Hz&&isfinite(s)&&s>=0&&s<1,'P8:Range','Outside positive-motoring V/f branch');
V=d.rated_line_V*ratio/sqrt(3);
z1=d.Rs_ohm+1i*d.Xs_base_ohm*ratio;
den=d.Rr_ohm+1i*s*d.Xr_base_ohm*ratio;
y2=s/den; y=1/d.Rc_ohm+1/(1i*d.Xm_base_ohm*ratio)+y2;
E=V/(1+z1*y);i1=E*y;i2=E*y2;
m.slip=s;m.current_A=abs(i1);m.input_W=3*real(V*conj(i1));
m.statorCu_W=3*abs(i1)^2*d.Rs_ohm;m.core_W=3*abs(E)^2/d.Rc_ohm;
m.rotorCu_W=3*abs(i2)^2*d.Rr_ohm;m.mechLoss_W=d.viscous_Nms*w^2;
m.Te_Nm=3*abs(E)^2*d.Rr_ohm*s/(abs(den)^2*ws);
m.netTorque_Nm=m.Te_Nm-d.viscous_Nms*w;
m.loss_W=m.statorCu_W+m.core_W+m.rotorCu_W+m.mechLoss_W;
end

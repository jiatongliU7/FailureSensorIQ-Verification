function p=p824_curve(c,b,w,Q)
% Signed four-quadrant map. Positive torque is pump resisting torque.
% Generic curve != a validated EBARA four-quadrant measurement.
assert(all(isfinite([w Q])),'P8:Range','Nonfinite Suter state');
a=w/c.curve.reference_speed_rad_s;v=Q/(c.curve.nominal_BEP_m3_h/3600);
theta=mod(atan2(a,v),2*pi)*180/pi;d=b.suter.data;
WH=interp1(d(:,1),d(:,2),theta,'pchip')+b.suter.WH_delta;
WM=interp1(d(:,1),d(:,3),theta,'pchip')+b.suter.WM_delta;
Href=interp1(c.curve.flow_m3_s,c.curve.head_m,c.curve.nominal_BEP_m3_h/3600);
Pref=interp1(c.curve.flow_m3_s,c.curve.pump_total_shaft_power_W,c.curve.nominal_BEP_m3_h/3600);
H=Href*(a*a+v*v)*WH;M=Pref/c.curve.reference_speed_rad_s*(a*a+v*v)*WM;
weight=0;u=NaN;lowWeight=0;
if a>0 && v>=0
    u=3600*Q/a;edges=b.suter.blend_m3_h;
    lowWeight=smooth(1-u/edges(1));
    M=M*(1+(b.extension.power_factor-1)*lowWeight);
    if u>=edges(1) && u<=edges(4)
        weight=smooth((u-edges(1))/(edges(2)-edges(1)))*smooth((edges(4)-u)/(edges(4)-edges(3)));
        cat=p8_pump(c.curve,w,Q,true);
        H=weight*cat.head+(1-weight)*H;
        M=weight*cat.shaft_W/w+(1-weight)*M;
    end
end
branch='suter_generic_demo';
if weight==1,branch='catalogue';elseif weight>0,branch='catalogue_suter_blend_demo';end
p=struct('head',H,'torque_Nm',M,'shaft_W',M*w,'theta_deg',theta, ...
    'WH',WH,'WM',WM,'catalogue_weight',weight,'qeq_m3_h',u,'branch',branch, ...
    'shutoff_sensitivity_weight',lowWeight,'param_source','demo','realPumpValidated',false);
end
function y=smooth(x)
x=max(0,min(1,x));y=x*x*(3-2*x);
end

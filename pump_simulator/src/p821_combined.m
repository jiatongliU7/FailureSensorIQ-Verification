function p=p821_combined(b,j,Fr,Fa)
% SKF friction tables 1a/2a; SKF equivalent dynamic/static load, open CN.
x=b.bearings(j);v=b.revision.skf;dm=(x.D_mm+x.d_mm)/2;C0=v.C0_N(j);
p=struct('Fa_N',Fa,'Pdyn_N',NaN,'Pstatic_N',max(Fr,.6*Fr+.5*Fa),'argument',v.f0(j)*Fa/C0, ...
    'dynamic_table_in_range',true,'axial_limit_ok',Fa>=0 && Fa<=.5*C0,'alpha_deg',0);
if Fa==0
    p.Grr=x.R1*dm^1.96*Fr^.54;p.Gsl=x.S1*dm^(-.26)*Fr^(5/3);p.Pdyn_N=Fr;
    return
end
p.alpha_deg=24.6*(Fa/C0)^.24;
p.Grr=x.R1*dm^1.96*(Fr+v.R2(j)*Fa/sind(p.alpha_deg))^.54;
p.Gsl=x.S1*dm^(-.145)*(Fr^5+v.S2(j)*dm^1.5*Fa^4/sind(p.alpha_deg))^(1/3);
p.dynamic_table_in_range=p.argument>=v.a(1) && p.argument<=v.a(end);
if p.dynamic_table_in_range
    e=interp1(v.a,v.e,p.argument);Y=interp1(v.a,v.Y,p.argument);
    if Fa<=e*Fr,p.Pdyn_N=Fr;else,p.Pdyn_N=.56*Fr+Y*Fa;end
end
end

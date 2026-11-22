function d=gp_coefficients(b,t,Fr,Fa)
% Exact separation at frozen speed/T: average nonlinear LOAD coefficients,
% not the loads. The full instantaneous implementation gp_skf is the audit.
assert(all(Fa>=0,'all')&&all(Fr>=0,'all'));d.Grr=zeros(1,2);d.Gsl=d.Grr;
for j=1:2
 x=b.bearings(j);dm=(x.D_mm+x.d_mm)/2;C0=b.revision.skf.C0_N(j);
 assert(all(Fa(:,j)<=.5*C0),'GP:SKF','Some axial samples out of SKF domain');
 f=Fr(:,j);a=Fa(:,j);alpha=24.6*(a/C0).^.24;k=a>0;
 rr=x.R1*dm^1.96*f.^.54;sl=x.S1*dm^(-.26)*f.^(5/3);
 rr(k)=x.R1*dm^1.96*(f(k)+b.revision.skf.R2(j)*a(k)./sind(alpha(k))).^.54;
 sl(k)=x.S1*dm^(-.145)*(f(k).^5+b.revision.skf.S2(j)*dm^1.5*a(k).^4./sind(alpha(k))).^(1/3);
 d.Grr(j)=trapz(t,rr)/(t(end)-t(1));d.Gsl(j)=trapz(t,sl)/(t(end)-t(1));
end
end

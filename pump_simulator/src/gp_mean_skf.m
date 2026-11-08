function [power,terms]=gp_mean_skf(b,d,T,w,multiplier)
% Separable evaluation of the exact time mean, at frozen window speed/oil T.
n=abs(w)*60/(2*pi);nu=exp(interp1(b.oil.temperature_C,log(b.oil.viscosity_cSt),T,'linear',NaN));terms=nan(2,4);
for j=1:2
 x=b.bearings(j);dm=(x.D_mm+x.d_mm)/2;H=b.oil_surface_mm+(x.D_mm+x.D1_proxy_mm)/4;vmax=500;if H>x.D_mm/2,vmax=250;end
 if ~(isfinite(nu)&&nu>=2&&nu<=vmax&&n>0&&n<x.speed_ceiling_rpm&&H/dm>=b.drag_H_dm(1)&&H/dm<=b.drag_H_dm(end)),continue;end
 fish=1/(1+1.84e-9*(n*dm)^1.28*nu^.64);frs=1;
 if b.oil_surface_mm < -dm/2,frs=exp(-3e-8*nu*n*(x.d_mm+x.D_mm)*sqrt(3.1/(2*(x.D_mm-x.d_mm))));end
 boundary=exp(-2.6e-8*(nu*n)^1.4*dm);
 terms(j,:)=multiplier*1e-3*[fish*frs*d.Grr(j)*(nu*n)^.6,d.Gsl(j)*(.12*boundary+.05*(1-boundary)),0,p821_drag(b,x,n,nu,H)];
end
power=abs(w)*sum(terms,'all');
end

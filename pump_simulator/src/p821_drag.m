function drag=p821_drag(b,x,n,nu,H)
% N mm: oil level H measured from the lower contact; independent component.
dm=(x.D_mm+x.d_mm)/2;
if ~(n>0 && nu>=2 && nu<=500 && H/dm>=b.drag_H_dm(1) && H/dm<=b.drag_H_dm(end))
    drag=NaN;return
end
geom=3.1*(x.D_mm+x.d_mm)/(x.D_mm-x.d_mm);
theta=2*acos(1-H/(.6*dm));ft=sin(min(theta,pi)/2);
Rs=.36*dm^2*(theta-sin(theta))*.05*geom;
vm=interp1(b.drag_H_dm,b.drag_VM,H/dm);
drag=.4*vm*geom*1e-12*dm^5*n^2+1.093e-7*n^2*dm^3*(n*dm^2*ft/nu)^(-1.379)*Rs;
end

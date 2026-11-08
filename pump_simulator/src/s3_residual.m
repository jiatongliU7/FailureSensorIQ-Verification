function R=s3_residual(t,y,yp,c,s)
q=[y(1:9);y(19)];v=[y(10:18);yp(19)];o=s3_loads(t,q,v,c,s);
force=o.F_N-s.K*q-(s.C+s.G)*v;
R=[yp(1:9)-y(10:18);yp(10:18)-s.M9\force(1:9);-force(10)];
end

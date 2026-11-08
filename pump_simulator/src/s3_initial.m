function [y,yp,info]=s3_initial(c,s)
t=-c.sim.warmup_s;q=zeros(10,1);Fa=c.operating.axialLoad_N(1);Fp=c.preload.N;
aa=zeros(2,1);
for j=1:2
 p=c.bearing(j);A=(c.axial.fi+c.axial.fo-1)*p.ballDiameter_m;B=A-p.diametralClearance_m(j)/2-c.wear.radialIncrease_m(j);
 target=Fp;if j==1,target=Fa+Fp;end
 f=@(a)p.ballCount*p.hertz_N_m_1p5*max(hypot(B,a)-A,0)^1.5*a/hypot(B,a)-target;
 aa(j)=fzero(f,[sqrt(A*A-B*B),.001]);
end
q(9)=aa(1);q(10)=aa(1)+aa(2);scale=[1 1 .3 .3 1 1 .3 .3 1 1]';
for iter=1:100
 o=s3_loads(t,q,zeros(10,1),c,s);R=o.F_N-s.K*q;
 if norm(R./scale)<1e-8,break;end
 K=s3_tangent(t,q,zeros(10,1),c,s);dq=K\R;lambda=1;accepted=false;
 for back=1:30
  qn=q+lambda*dq;on=s3_loads(t,qn,zeros(10,1),c,s);rn=on.F_N-s.K*qn;
  if norm(rn./scale)<norm(R./scale),accepted=true;break;end
  lambda=lambda/2;
 end
 assert(accepted,'GP:Init','Force balance line search failed');q=qn;
end
y=[q(1:9);zeros(9,1);q(10)];yp=zeros(19,1);res=s3_residual(t,y,yp,c,s);
assert(norm(res)<1e-5,'GP:Init','Inconsistent DAE initial state');
info=struct('method','frozen_time_force_balance_with_prescribed_cage_damping','residual',norm(res), ...
 'iterations',iter,'rotor_axial_m',q(9),'outer6208_axial_m',q(10),'target_static_axial_N',[Fa+Fp,-Fp]);
end

function [K,C]=s3_tangent(t,q,v,c,s)
K=s.K;C=s.C+s.G;w=c.operating.speed_rad_s;
if c.coupling.enabled
 a=w*t+c.coupling.phase_rad;R=[cos(a) -sin(a);sin(a) cos(a)];T=blkdiag(R,R);
 B=[s.legacy.Cmap zeros(4,2)];K=K+B'*T*c.coupling.rotatingStiffness*T'*B;C=C+B'*c.coupling.damping*B;
end
if c.impeller.hydraulicEnabled
 B=[s.legacy.Imap zeros(2,2)];K=K+B'*c.impeller.fluidStiffness_N_m*B;C=C+B'*c.impeller.fluidDamping_Ns_m*B;
end
for j=1:2
 p=c.bearing(j);b=s3_contact(t,q,v,c,s,j);root=sqrt(b.delta_m);active=b.active&b.rate>0;
 ke=1.5*p.hertz_N_m_1p5*root;cv=p.compressionDamping_Ns_m_1p5*root.*active;
 ke(active)=ke(active)+.5*p.compressionDamping_Ns_m_1p5*b.rate(active)./root(active);
 g=b.gradient;K=K+g'*(ke.*g+cv.*b.gradient_dot);C=C+g'*(cv.*g);
 weight=b.normal_N./b.L;K=K+b.Dr'*(weight.*b.Dr)+b.Da'*(weight.*b.Da)-g'*(weight.*g);
end
end

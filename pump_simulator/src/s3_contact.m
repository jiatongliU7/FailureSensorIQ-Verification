function b=s3_contact(t,q,v,c,s,j)
p=c.bearing(j);B=s.B{j};w=c.operating.speed_rad_s;
wc=.5*w*(1-p.ballDiameter_m/p.pitchDiameter_m*cos(p.contactAngle_rad));
ang=(0:p.ballCount-1)'*2*pi/p.ballCount+wc*t+p.cagePhase_rad(j);
n=[cos(ang) sin(ang)];nd=wc*[-sin(ang) cos(ang)];Dr=n*B;Drt=nd*B;
A=(c.axial.fi+c.axial.fo-1)*p.ballDiameter_m;B0=A-p.diametralClearance_m(j)/2-c.wear.radialIncrease_m(j);
Rp=p.pitchDiameter_m/2;Da=zeros(p.ballCount,10);Dat=Da;
Da(:,3)=Rp*sin(ang);Da(:,4)=-Rp*cos(ang);Da(:,7:8)=-Da(:,3:4);Da(:,9)=1;
if j==2,Da(:,10)=-1;end
Dat(:,3)=Rp*wc*cos(ang);Dat(:,4)=Rp*wc*sin(ang);Dat(:,7:8)=-Dat(:,3:4);
[h,hdot,effectiveDepth]=s3_defect_profile(ang,wc,c,j);
r=B0+Dr*q-h;a=Da*q;L=hypot(r,a);assert(all(L>0),'GP:Geometry','Coincident groove centers');
gap=L-A;g=(r.*Dr+a.*Da)./L;rt=Drt*q-hdot;at=Dat*q;
georate=(r.*rt+a.*at)./L;rd=Dr*v+rt;ad=Da*v+at;rate=(r.*rd+a.*ad)./L;
gd=(rd.*Dr+ad.*Da+r.*Drt+a.*Dat)./L-g.*(rate./L);
delta=max(gap,0);elastic=p.hertz_N_m_1p5*delta.^1.5;
damper=p.compressionDamping_Ns_m_1p5*sqrt(delta).*max(rate,0);N=elastic+damper;
direction=[n.*(r./L),a./L];
b=struct('gap_m',gap,'delta_m',delta,'active',gap>0,'alpha_rad',atan2(a,r), ...
 'normal_N',N,'force_xyz_N',direction'*N,'generalized_N',g'*N,'gradient',g, ...
 'gradient_dot',gd,'Dr',Dr,'Da',Da,'L',L,'rate',rate,'geometric_rate',georate, ...
 'effectiveDepth_m',effectiveDepth,'profileDepth_m',h,'profileRate_m_s',hdot, ...
 'potential_J',sum(.4*p.hertz_N_m_1p5*delta.^2.5),'dissipation_W',sum(damper.*rate), ...
 'prescribedMotionPower_W',sum(N.*georate));
end

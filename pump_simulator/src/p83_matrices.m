function s=p83_matrices(c)
%P83_MATRICES Two bearing stations and two foundation stations; virtual work.
p=c.structure;s.M=diag([p.rotorMass_kg p.rotorMass_kg repmat(p.rotorTransverseInertia_kg_m2,1,2) ...
 p.housingMass_kg p.housingMass_kg repmat(p.housingTransverseInertia_kg_m2,1,2)]);
s.K=zeros(8);s.C=zeros(8);s.B=cell(1,2);s.H=cell(1,2);s.foundationK=cell(1,2);
for j=1:2
 H=p6_point(p.bearingStations_m(j));s.B{j}=[H -H];
 if strcmp(c.bearingModel,'linear')
  s.K=s.K+s.B{j}'*(p.bearingStiffnessTotal_N_m/2)*s.B{j};
  s.C=s.C+s.B{j}'*(p.bearingDampingTotal_Ns_m/2)*s.B{j};
 end
 H=[zeros(2,4) p6_point(p.supportStations_m(j))];s.H{j}=H;
 R=diag(sqrt(1-c.mount.stiffnessReduction(j,:)));
 k=R*(p.supportStiffnessTotal_N_m/2)*R;s.foundationK{j}=k;
 s.K=s.K+H'*k*H;s.C=s.C+H'*(p.supportDampingTotal_Ns_m/2)*H;
end
s.G=zeros(8);s.G(3,4)=p.rotorPolarInertia_kg_m2*c.operating.speed_rad_s;s.G(4,3)=-s.G(3,4);
H=p6_point(c.coupling.station_m);s.Cmap=[H zeros(2,4);zeros(2,2) eye(2) zeros(2,4)];
H=p6_point(c.impeller.station_m);s.Imap=[H -H];s.Irotor=[H zeros(2,4)];
s.Umap=[p6_point(c.unbalance.station_m) zeros(2,4)];
s.Smap=[zeros(2,4) p6_point(c.sensor.station_m)];
s.meanK=s.K;s.meanC=s.C;
if c.coupling.enabled
 k=c.coupling.rotatingStiffness;
 s.meanK=s.meanK+s.Cmap'*diag([repmat(mean(diag(k(1:2,1:2))),1,2) repmat(mean(diag(k(3:4,3:4))),1,2)])*s.Cmap;
 s.meanC=s.meanC+s.Cmap'*c.coupling.damping*s.Cmap;
end
if c.impeller.hydraulicEnabled
 s.meanK=s.meanK+s.Imap'*c.impeller.fluidStiffness_N_m*s.Imap;
 s.meanC=s.meanC+s.Imap'*c.impeller.fluidDamping_Ns_m*s.Imap;
end
if strcmp(c.bearingModel,'rolling_contact')
 % A declared tangent bound is enforced after integration, not guessed from linear K.
 for j=1:2
  bj=c.bearing(j);kb=bj.ballCount*1.5*bj.hertz_N_m_1p5*sqrt(p.contactIndentationLimit_m);
  s.meanK=s.meanK+s.B{j}'*(eye(2)*kb)*s.B{j};
 end
end
s.frequencyBound_Hz=sqrt(max(real(eig(s.meanK,s.M))))/(2*pi);
end

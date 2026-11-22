function o=p83_loads(t,q,v,c,s)
%P83_LOADS Separate force paths; housing forces are equal/opposite where local.
w=c.operating.speed_rad_s;th=w*t+c.unbalance.phase_rad;
F=s.Umap'*(c.unbalance.kg_m*w^2*[cos(th);sin(th)]);
Fu=F;
F(1:2)=F(1:2)+c.operating.radialLoad_N(:);
o=struct('unbalanceForce_N',Fu,'couplingForceMoment',zeros(4,1), ...
 'impellerMechanicalForce_N',zeros(2,1),'impellerHydraulicForce_N',zeros(2,1), ...
 'potential_J',0,'dissipation_W',0,'prescribedMotionPower_W',0, ...
 'bearingForce_N',zeros(2,2),'contactCount',nan(1,2),'contactIndentation_m',nan(1,2), ...
 'defectPassCount',zeros(1,2),'radialClearance_m',nan(1,2), ...
 'radialGapMinimum_m',nan(1,2),'bearingElasticPotential_J',0);
o.externalPower_W=dot(F,v);
if c.coupling.enabled
 theta=w*t+c.coupling.phase_rad;R=[cos(theta) -sin(theta);sin(theta) cos(theta)];
 T=blkdiag(R,R);J=blkdiag([0 -1;1 0],[0 -1;1 0]);
 K=T*c.coupling.rotatingStiffness*T';Kdot=w*(J*K-K*J);
 e=s.Cmap*q-[c.coupling.parallelOffset_m(:);c.coupling.angularOffset_rad(:)];u=s.Cmap*v;
 fc=-K*e-c.coupling.damping*u;F=F+s.Cmap'*fc;o.couplingForceMoment=fc;
 o.potential_J=o.potential_J+.5*e'*K*e;
 o.dissipation_W=o.dissipation_W+u'*c.coupling.damping*u;
 o.prescribedMotionPower_W=o.prescribedMotionPower_W+.5*e'*Kdot*e;
end
theta=w*t+c.impeller.phase_rad;R=[cos(theta) -sin(theta);sin(theta) cos(theta)];J=[0 -1;1 0];
geo=R*c.impeller.geometricOffsetBody_m(:);geoV=w*J*geo;
fm=c.impeller.mass_kg*c.impeller.massCenterFraction*w^2*geo;
F=F+s.Irotor'*fm;o.impellerMechanicalForce_N=fm;o.externalPower_W=o.externalPower_W+dot(s.Irotor*v,fm);
if c.impeller.hydraulicEnabled
 d=s.Imap*q+geo;dv=s.Imap*v+geoV;
 fh=-c.impeller.fluidStiffness_N_m*d-c.impeller.fluidDamping_Ns_m*dv;
 F=F+s.Imap'*fh;o.impellerHydraulicForce_N=fh;
 o.potential_J=o.potential_J+.5*d'*c.impeller.fluidStiffness_N_m*d;
 o.dissipation_W=o.dissipation_W+dv'*c.impeller.fluidDamping_Ns_m*dv;
 o.prescribedMotionPower_W=o.prescribedMotionPower_W-dot(fh,geoV);
end
o.relative_m=zeros(2,2);
for j=1:2
 rel=s.B{j}*q;rv=s.B{j}*v;o.relative_m(:,j)=rel;
 if strcmp(c.bearingModel,'rolling_contact')
  b=p83_bearing(t,rel,rv,c,j);F=F-s.B{j}'*b.force_N;
  o.bearingForce_N(:,j)=b.force_N;o.contactCount(j)=sum(b.contactActive);
  o.contactIndentation_m(j)=max(b.deflection_m);o.defectPassCount(j)=sum(b.defectPass);
  o.radialClearance_m(j)=b.radialClearance_m;o.radialGapMinimum_m(j)=min(-b.gap_m);
  o.potential_J=o.potential_J+b.potential_J;o.bearingElasticPotential_J=o.bearingElasticPotential_J+b.potential_J;
  o.dissipation_W=o.dissipation_W+b.dissipation_W;
  o.prescribedMotionPower_W=o.prescribedMotionPower_W+b.prescribedMotionPower_W;
 else
  o.bearingForce_N(:,j)=c.structure.bearingStiffnessTotal_N_m/2*rel+c.structure.bearingDampingTotal_Ns_m/2*rv;
 end
end
o.F_N=F;
end

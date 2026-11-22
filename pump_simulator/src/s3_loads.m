function o=s3_loads(t,q,v,c,s)
% Fault contacts are explicit in s3_contact; healthy parent remains immutable.
o=p83_loads(t,q(1:8),v(1:8),s.noncontact_config,s.legacy);
F=[o.F_N;c.operating.axialLoad_N(1);c.preload.N];
o.hydraulicAxialPower_W=F(9)*v(9);o.springPower_W=F(10)*v(10);
o.externalPower_W=o.externalPower_W+o.hydraulicAxialPower_W+o.springPower_W;
o.bearingForce_xyz_N=zeros(3,2);o.bearing=cell(1,2);
for j=1:2
 b=s3_contact(t,q,v,c,s,j);o.bearing{j}=b;F=F-b.generalized_N;
 o.bearingForce_xyz_N(:,j)=b.force_xyz_N;o.bearingForce_N(:,j)=b.force_xyz_N(1:2);
 o.contactCount(j)=sum(b.active);o.contactIndentation_m(j)=max(b.delta_m);
 o.potential_J=o.potential_J+b.potential_J;o.dissipation_W=o.dissipation_W+b.dissipation_W;
 o.prescribedMotionPower_W=o.prescribedMotionPower_W+b.prescribedMotionPower_W;
end
o.F_N=F;o.outer_balance_N=F(10);
end

function s=ga_matrices(c)
% Approved nine DOFs: old XY/tilts plus rotor axial translation, housing z=0.
assert(strcmp(c.bearingModel,'rolling_contact'),'GA:Branch','Contact branch only');
s.legacy=p83_matrices(c);s.M=blkdiag(s.legacy.M,c.structure.rotorMass_kg);
s.K=blkdiag(s.legacy.K,0);s.C=blkdiag(s.legacy.C,0);s.G=blkdiag(s.legacy.G,0);
for j=1:2,s.B{j}=[s.legacy.B{j} zeros(2,1)];end
% Skip only old rolling contacts in the noncontact adapter. The matrices
% remain the ROLLING branch, so no old linear bearing stiffness is added.
s.noncontact_config=c;s.noncontact_config.bearingModel='linear';
end

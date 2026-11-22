function s=s3_matrices(c)
s=gp_matrices(c);
% One removed rectangular blade segment gives distinct transverse inertias.
if isfield(c.s3,'transverse_inertias_kg_m2')
 s.M(3,3)=c.s3.transverse_inertias_kg_m2(1);s.M(4,4)=c.s3.transverse_inertias_kg_m2(2);
 s.M9=s.M(1:9,1:9);
end
end

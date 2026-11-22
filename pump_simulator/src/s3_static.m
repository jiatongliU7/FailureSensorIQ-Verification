function a=s3_static(c)
% Frozen PA013 measurement operator: elastic static equilibrium, cage phase0.
% This is a separately identified static diagnostic, not a modified run state.
cc=c;cc.sim.warmup_s=0;cc.unbalance.kg_m=0;
for j=1:2,cc.bearing(j).compressionDamping_Ns_m_1p5=0;cc.bearing(j).cagePhase_rad(:)=0;end
s=s3_matrices(cc);[y,~,info]=s3_initial(cc,s);q=[y(1:9);y(19)];
for j=1:2
 b=s3_contact(0,q,zeros(10,1),cc,s,j);
 st(j)=struct('relative_xy_m',s.B{j}*q,'force_xyz_N',b.force_xyz_N,'alpha_rad',b.alpha_rad,'delta_m',b.delta_m); %#ok<AGROW>
end
a=struct('state_q',q,'stations',st,'force_balance',info,'definition','pure elastic, cage phase0, zero rotating unbalance in static diagnostic only', ...
 'reference_operating',c.operating,'bearing_axial_loads_N',[c.operating.axialLoad_N(1)+c.preload.N,c.preload.N]);
end

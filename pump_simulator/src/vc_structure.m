function c=vc_structure(root,parent,t,op,family,level,operating)
% Apply full scenario BEFORE the independent geometric fault. Nominal recovers S3.
c=s3_config(root,op,family,0,operating);c.version='V8-CASE-v2.0';c.preload.N=t.preload_N;
c.structure.rotorMass_kg=12*t.rotor_mass_factor;c.structure.housingMass_kg=35*t.housing_mass_factor;
c.structure.rotorTransverseInertia_kg_m2=.08*t.transverse_inertia_factor;c.structure.housingTransverseInertia_kg_m2=.6*t.transverse_inertia_factor;
c.structure.rotorPolarInertia_kg_m2=t.pump_polar_J_kg_m2;
c.structure.supportStiffnessTotal_N_m=diag([1e8*t.support_Kx_factor,1.25e8*t.support_Ky_factor]);
c.structure.supportDampingTotal_Ns_m=diag([2750,3100]*t.support_C_factor);
c.coupling.rotatingStiffness=c.coupling.rotatingStiffness*t.coupling_KC_factor;c.coupling.damping=c.coupling.damping*t.coupling_KC_factor;
c.impeller.fluidStiffness_N_m=c.impeller.fluidStiffness_N_m*t.eccentric_KhCh_factor;c.impeller.fluidDamping_Ns_m=c.impeller.fluidDamping_Ns_m*t.eccentric_KhCh_factor;
c.axial.fi=t.groove_fi;c.axial.fo=t.groove_fo;
for j=1:2
 p=c.bearing(j);k=p83_hertz(p.ballDiameter_m,p.pitchDiameter_m,t.groove_fi,t.groove_fo,t.steel_E_GPa*1e9,.3);
 c.bearing(j).hertz_N_m_1p5=k.combined_N_m_1p5;c.bearing(j).compressionDamping_Ns_m_1p5=4e4*t.contact_damping_factor;
 c.bearing(j).diametralClearance_m=[t.clearance_6308_um,t.clearance_6208_um]/10*1e-5;
end
p=jsondecode(fileread(fullfile(root,'config','fault_registration.json')));i=find(strcmp({p.families.id},family));value=0;if level>0,value=p.families(i).levels(level);end
c.s3.level=level;c.s3.input=value;c.s3.ring_loss_factor=t.ring_loss_factor;
c.s3.transverse_inertias_kg_m2=repmat(c.structure.rotorTransverseInertia_kg_m2,1,2);
if level>0
 switch family
 case 'unbalance',c.unbalance.kg_m=value;
 case 'mounting',c.mount.stiffnessReduction(:,1)=value;
 case 'parallel',c.coupling.parallelOffset_m=[value;0];
 case 'angular',c.coupling.angularOffset_rad=[0;value];
 case 'outer_defect',c.damage.width_m=value;c.damage.depth_m=.0002794;
 case 'bearing_wear',c.wear.radialIncrease_m(1)=value;
 case 'eccentric',c.impeller.geometricOffsetBody_m=[value;0];
 case 'face',c.s3.face_gap_m=value;
 case 'ring',c.s3.ring_gap_m=value;
 case 'blade'
  ell=value;R=.1;b=.02;th=.003*t.blade_thickness_factor;dm=7800*b*th*ell;rc=R-ell/2;
  lambda=sqrt((5*R^2+(R-ell)^2)/(6*R^2));c.s3.lambda=1+t.blade_hydraulic_equivalence_factor*(lambda-1);
  c.s3.removed_mass_kg=dm;c.s3.removed_J_kg_m2=dm*(rc^2+(ell^2+th^2)/12);
  U=c.unbalance.kg_m-dm*rc;c.unbalance.kg_m=abs(U);c.unbalance.phase_rad=atan2(0,U);
  c.structure.rotorMass_kg=c.structure.rotorMass_kg-dm;c.impeller.mass_kg=c.impeller.mass_kg-dm;
  c.structure.rotorPolarInertia_kg_m2=c.structure.rotorPolarInertia_kg_m2-c.s3.removed_J_kg_m2;
  c.s3.transverse_inertias_kg_m2=c.s3.transverse_inertias_kg_m2-dm*[(th^2+b^2)/12,rc^2+(ell^2+b^2)/12];
 end
end
if ~isfield(c.s3,'removed_J_kg_m2'),c.s3.removed_J_kg_m2=0;end
% Operating hydraulics already used the perturbed rotor mass and fault mass.
c.operating.radialLoad_N=[0;2*operating.hydraulics.signed_reaction];
c.operating.axialLoad_N=[operating.hydraulics.axial.toward_suction_N;0];
c.case_scenario=t;c.case_parent_revision=parent.version;
end

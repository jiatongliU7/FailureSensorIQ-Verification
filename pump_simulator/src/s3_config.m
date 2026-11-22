function c=s3_config(root,op,family,level,operating)
% Independent fault mechanisms; old healthy factories are never edited.
if nargin<5,operating=[];end
c=gp_config(root,op,300);c.version='V8-S3-G02-INTEGRATION-v1.0';
p=jsondecode(fileread(fullfile(root,'config','fault_registration.json')));
ix=find(strcmp({p.families.id},family));assert(isscalar(ix)&&ismember(level,0:3));
value=0;if level>0,value=p.families(ix).levels(level);end
c.sim.maxStep_s=1/524288;
c.s3=struct('family',family,'level',level,'input',value,'lambda',1,'removed_mass_kg',0, ...
 'face_gap_m',.5e-6,'ring_gap_m',150e-6,'explicit_ring',strcmp(family,'ring'), ...
 'transverse_inertias_kg_m2',repmat(c.structure.rotorTransverseInertia_kg_m2,1,2), ...
 'threshold_comparison_executed',false,'param_source','demo','realPumpValidated',false);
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
  ell=value;R=.1;b=.02;th=.003;dm=7800*b*th*ell;rc=R-ell/2;
  assert(ell/R<=.04+eps,'S3:Blade','Outside registered mild notch');
  c.s3.lambda=sqrt((5*R^2+(R-ell)^2)/(6*R^2));c.s3.removed_mass_kg=dm;
  U=c.unbalance.kg_m-dm*rc;c.unbalance.kg_m=abs(U);c.unbalance.phase_rad=atan2(0,U);
  c.structure.rotorMass_kg=c.structure.rotorMass_kg-dm;c.impeller.mass_kg=c.impeller.mass_kg-dm;
  c.structure.rotorPolarInertia_kg_m2=c.structure.rotorPolarInertia_kg_m2-dm*(rc^2+(ell^2+th^2)/12);
  c.s3.transverse_inertias_kg_m2=c.s3.transverse_inertias_kg_m2-dm*[(th^2+b^2)/12,rc^2+(ell^2+b^2)/12];
 otherwise,error('S3:Family','Unknown mechanism');
 end
end
if isempty(operating)
 file=fullfile(root,'config','healthy_operating.json');
 a=jsondecode(fileread(file));operating=a.(sprintf('OP%02d',op));
end
c.operating.speed_rad_s=operating.w_rad_s;c.operating.flow_m3_s=operating.Q_m3_s;
c.operating.temperatures_C=operating.T_C;c.operating.head_m=operating.hydraulics.H;
c.operating.radialLoad_N=[0;2*operating.hydraulics.signed_reaction];
c.operating.axialLoad_N=[operating.hydraulics.axial.toward_suction_N;0];
if ~isfield(operating,'s3_mass_accounted') && c.s3.removed_mass_kg>0
 c.operating.radialLoad_N(2)=c.operating.radialLoad_N(2)+c.s3.removed_mass_kg*9.81;
end
end

function rows=vc_relation_features(root,q,o)
% Causal relationship scope is separate from a physically present baseline sensor.
a=jsondecode(fileread(fullfile(root,'config','case_path_map80.json')));time=jsondecode(fileread(fullfile(root,'protocol','V8-S1-v1.4-TIME','TIME_CELLS.json')));
% Apply display text only. All status, coverage and decision fields come from the registered map.
descriptions=jsondecode(fileread(fullfile(root,'config','case_path_descriptions.en.json')));
families={'bearing_damage','bearing_wear','damaged_impeller','damaged_seals','eccentric_impeller','misalignment','mounting_fault','unbalance'};
lengths={'relative_y_ac_rms','static_relative_y','relative_y_1x_peak','rotor_axial_mean','relative_y_1x_peak','relative_x_mean','relative_x_ac_rms','relative_y_1x_peak'};
vibs={'housing_y_bpfo1_env_peak','housing_y_ac_rms','housing_y_ac_rms','housing_y_ac_rms','housing_y_1x_peak','housing_y_2x_peak','housing_x_ac_rms','housing_y_1x_peak'};
rows=struct();
for k=1:numel(a)
 group=ceil(k/10);col=mod(k-1,10)+1;if ~strcmp(q.fault_type,'healthy')&&~strcmp(q.fault_type,families{group}),continue;end
 switch col
 case 1,feature=o.coast_down_time.t5_s;
 case 2,feature=o.fluid_leakage.mean_mL_min;
 case 3,feature=o.length_measurement.(lengths{group});
 case 4,feature=o.oil_debris.ferromagnetic_concentration_mg_L;
 case 5,feature=o.oil_leakage.mean_mL_min;
 case 6,feature=o.power.shaft_mean_W;
 case 7,feature=o.pressure.flange_difference_mean_Pa;
 case 8,feature=o.speed.mean_rpm;
 case 9,feature=o.temperature.bearing_mean_C;
 case 10,feature=o.vibration.(vibs{group});
 end
 text=descriptions.(a(k).claim_id);
 relation=a(k);
 relation.fault=text.fault;
 relation.output=text.output;
 if isfield(text,'path'),relation.path=text.path;end
 if isfield(text,'reason'),relation.reason=text.reason;end
 relation.observation.location=text.location;
 relation.observation.feature=text.feature;
 relation.observation.method=text.method;
 if isfield(text,'measurement_band'),relation.observation.measurement_band=text.measurement_band;end
 if isfield(text,'unit'),relation.observation.unit=text.unit;end
 relation.feature=feature;relation.formal_feature_ready=feature.formal_relation_feature_ready;
 relation.scientific_verdict='INCONCLUSIVE';relation.physical_result='NOT_EVALUATED';relation.trusted_coverage=false;
 if col==1
  tc=time(group);relation.coverage_class=tc.coverage_class;relation.reason=tc.reason;relation.path_status='接通';
  if strcmp(tc.physical_result,'NO_MODELED_PATH'),relation.path_status='未实现';end
 end
 if strcmp(q.variant,'wear_ring')&&group==4
  if ismember(col,[2 6 7 8 9]),relation.path_status='接通';relation.coverage_class='可推导输出';relation.reason='Registered ring-recirculation variant; reported separately, never replaces primary seal';
  elseif col==10,relation.path_status='NOT_READY';relation.reason='Lomakin force/stiffness/damping path remains unimplemented';relation.coverage_class='未覆盖';end
 end
 if ~strcmp(relation.path_status,'接通')||strcmp(relation.coverage_class,'机制代理')
  relation.feature.value=NaN;relation.feature.in_valid_range=false;relation.feature.range_reason=relation.reason;relation.formal_feature_ready=false;
  if ~strcmp(relation.path_status,'接通'),relation.feature.path_implemented=false;relation.physical_result='INCONCLUSIVE';end
  if strcmp(relation.path_status,'未实现'),relation.physical_result='NO_MODELED_PATH';end
 end
 if col==3,relation.definition_dependent=true;relation.include_in_general_dataset_label_statistics=false;end
 if col==9,relation.fluid_temperature_aux=o.temperature.fluid_mean_C;end
 if col==10&&group==1
  relation.harmonic2=o.vibration.housing_y_bpfo2_env_peak;relation.harmonic3=o.vibration.housing_y_bpfo3_env_peak;
 end
 relation.variant=q.variant;relation.is_primary_variant=~ismember(q.variant,{'wear_ring','angular_only'});
 relation.relation_variant_id=[a(k).claim_id '__' q.variant];
 relation.observation.frozen_definition=relation.observation; % English rendering of the registered definition
 relation.observation.active_revision='V8-CASE-v2.0';
 if ismember(col,[2 6 7 8 9])
  relation.observation.method='Single-case converged joint steady reading; future paired difference evaluated separately. No 1500–1800 s integration.';
  relation.observation.time_policy='steady';
  labels={'','External leakage rate at coupled steady state','','','','Mechanical shaft power at coupled steady state','Flange pressure difference at coupled steady state','Actual shaft speed at coupled steady state','Bearing temperature at coupled steady state. Fluid temperature is reported separately.'};
  relation.observation.feature=labels{col};
 elseif ismember(col,[3 10])
  relation.observation.time_policy='steady operating point, complete-turn formal window; PA013 uses separate pure-elastic static equilibrium';
  relation.observation.method=[feature.value_kind ': shared registered steady formal-window operator; actual sampling and numerical gates retained in response'];
 end
 relation.observation.frozen_field=relation.observation.field;relation.observation.field=['relation_features.' a(k).claim_id '.feature'];
 relation.observation.field_status='implemented_case_adapter_with_explicit_path_and_numerical_gates';
 rows.(a(k).claim_id)=relation;
end
end

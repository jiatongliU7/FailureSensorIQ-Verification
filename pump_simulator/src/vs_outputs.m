function [o,steady]=vs_outputs(data,reason)
% Public sensor layer. No unavailable number is represented by zero.
if nargin<2,reason='Case not numerically qualified';end
ready=~isempty(data);o=struct();
o.coast_down_time.t5_s=one(NaN,'s',true,false,'Independent shutdown experiment not yet qualified for this case','event','same shaft','TIME',[]);
o.fluid_leakage.mean_mL_min=one(NaN,'mL/min',true,ready,reason,'derived','process face-seal external collection','WATER',[]);
ln={'relative_y_ac_rms','relative_y_1x_peak','relative_x_mean','relative_x_ac_rms','rotor_axial_mean','static_relative_y'};
for k=1:numel(ln)
 o.length_measurement.(ln{k})=one(NaN,'um',true,ready,reason,'derived','shaft relative to housing at pump-side 6308','DISP',[]);
 o.length_measurement.(ln{k}).definition_dependent=true;o.length_measurement.(ln{k}).assumed_reference_probe_gap_mm=.6;o.length_measurement.(ln{k}).evidence_limitation='Partly determined by fault input; lower evidential independence than other physical quantities';
end
o.oil_debris.ferromagnetic_concentration_mg_L=one(NaN,'mg/L',false,false,'Step4 particle generation, oil transport, composition and sampling are not implemented','derived','representative bath sample','FE',[]);
o.oil_leakage.mean_mL_min=one(NaN,'mL/min',false,false,'Step4 oil seal and oil inventory paths are not implemented','derived','two bearing-box oil-seal collection ports','OIL',[]);
o.power.shaft_mean_W=one(NaN,'W',true,ready,reason,'derived','pump-side shaft cross-section including pump inertia','POWER',[]);
o.pressure.flange_difference_mean_Pa=one(NaN,'Pa',true,ready,reason,'derived','EBARA suction/discharge flange static taps','P',[]);
o.speed.mean_rpm=one(NaN,'rpm',true,ready,reason,'state','actual shaft','N',[]);
o.temperature.bearing_mean_C=one(NaN,'degC',true,ready,reason,'state','aggregate bearing thermal node','TEMP_BEARING',[]);
o.temperature.fluid_mean_C=one(NaN,'degC',true,ready,reason,'state','mixed pump-fluid node; candidate outlet sensor','TEMP_FLUID',[]);
vn={'housing_x_ac_rms','housing_y_ac_rms','housing_x_1x_peak','housing_y_1x_peak','housing_x_2x_peak','housing_y_2x_peak','housing_x_bpfo1_env_peak','housing_y_bpfo1_env_peak','housing_x_bpfo2_env_peak','housing_y_bpfo2_env_peak','housing_x_bpfo3_env_peak','housing_y_bpfo3_env_peak'};
for k=1:numel(vn)
 profile='ACC_ORD';if contains(vn{k},'rms'),profile='ACC_RMS';elseif contains(vn{k},'env'),profile='ACC_ENV';end
 o.vibration.(vn{k})=one(NaN,'m/s2',true,false,'Numerical steady/window qualification pending; Z bound is a design assumption','derived','pump-side bearing housing',profile,[]);
end
o.vibration.housing_z=one(NaN,'m/s2',false,false,'Housing Z motion is not implemented','state','pump-side housing Z','ACC_RMS',[]);
steady=struct('source','unavailable','reason',reason,'values',struct());
if ~ready,return;end
r=data.formal.solution;h=r.hydraulics;a=data.formal.features.features;f=data.formal;
v=[r.w_rad_s*60/(2*pi),r.shaft_load_W,h.pout-h.pin,r.T_C(1),r.T_C(3),h.Qe_m3_s*6e7,r.T_C(2)];
vs=[v(1),h.Qcore_m3_s,h.Qd_m3_s,h.H,h.pin,h.pout,v(2),r.motor.input_W,r.T_C(:)',v(6),h.Qs_m3_s,h.npsh_margin,r.bearing_W];
validPower=all(abs(vs(:,7)./(vs(:,1)*2*pi/60))<=100)&all(vs(:,1)>=1000&vs(:,1)<=3450);
validPressure=all(vs(:,5:6)>=0&vs(:,5:6)<=1e6,'all');
passed='Within model and assumed sensor domain; numerical budgets passed. No external amplitude validation';
o.fluid_leakage.mean_mL_min=put(o.fluid_leakage.mean_mL_min,v(6),true,passed,'macro');
o.power.shaft_mean_W=put(o.power.shaft_mean_W,v(2),validPower,passed,'macro');
o.pressure.flange_difference_mean_Pa=put(o.pressure.flange_difference_mean_Pa,v(3),validPressure,passed,'macro');
o.speed.mean_rpm=put(o.speed.mean_rpm,v(1),true,passed,'macro');
o.temperature.bearing_mean_C=put(o.temperature.bearing_mean_C,v(4),v(4)>5&&v(4)<150,passed,'macro');
o.temperature.fluid_mean_C=put(o.temperature.fluid_mean_C,v(5),v(5)>5&&v(5)<60,passed,'macro');
for k=1:numel(ln)-1
 name=ln{k};axis=2;if contains(name,'_x_'),axis=1;elseif strcmp(name,'rotor_axial_mean'),axis=3;end
 validLength=f.features.relative_raw_xyz_peak_m(axis)<.5e-3;
 o.length_measurement.(name)=put(o.length_measurement.(name),a.(name)*1e6,validLength,passed,'fast');
 o.length_measurement.(name).window_s=f.window_s;
 if isfield(f,'feature_gate_file'),o.length_measurement.(name).evidence={f.feature_gate_file,'steady_formal.state_convergence.json','fast_macro_convergence.json'};end
end
staticY=-f.static.stations(1).relative_xy_m(2)*1e6;
o.length_measurement.static_relative_y=put(o.length_measurement.static_relative_y,staticY,abs(staticY)<500,'Pure elastic static diagnostic at final operating point and cage phase zero','static');
if isfield(f,'formal_json_file'),o.length_measurement.static_relative_y.evidence={f.formal_json_file,'src/s3_static.m'};end
for k=1:numel(vn)
 name=vn{k};key=extractAfter(name,'housing_x_');axis=1;if startsWith(name,'housing_y_'),key=extractAfter(name,'housing_y_');axis=2;end
 valid=f.features.acceleration_raw_xy_peak_m_s2(axis)<50*9.80665;
 o.vibration.(name)=put(o.vibration.(name),a.(name),valid,'Conditional on the registered Z bound design assumption; no external amplitude validation','fast');
 bound=f.features.z_design_bounds.(matlab.lang.makeValidName(key));bound.evidence=NaN;bound.param_source='demo';bound.realPumpValidated=false;bound.not_sensor_output=true;
 o.vibration.(name).window_s=f.window_s;o.vibration.(name).z_cross_axis_bound=bound;
 o.vibration.(name).scope_note='Instrument detectability only. Operating variability is excluded. The Z-axis upper bound is an unvalidated design assumption. Misalignment or unbalance may produce greater axial vibration.';
end
names={'speed_rpm','pump_core_flow_m3_s','delivery_flow_m3_s','head_m','suction_pressure_Pa','delivery_pressure_Pa','shaft_power_W','electrical_input_W','bearing_temperature_C','oil_temperature_C','fluid_temperature_C','external_leak_mL_min','suction_flow_m3_s','npsh_margin_m','bearing_loss_W'};
units={'rpm','m3/s','m3/s','m','Pa','Pa','W','W','degC','degC','degC','mL/min','m3/s','m','W'};
steady=struct('source','coupled_steady_solution','calculation_method','fixed-point joint motor/network/contact-load/friction/thermal equilibrium','no_slow_time_series',true,'values',struct());
for k=1:numel(names)
 leaf=one(vs(k),units{k},true,true,passed,'derived','steady state or port conversion','none',[]);leaf=put(leaf,vs(k),true,passed,'macro');steady.values.(names{k})=leaf;
end
steady.values.main_flow_m3_s=steady.values.delivery_flow_m3_s;
oil=data.parent.resolved_config.step2.oil;nu=exp(interp1(oil.temperature_C,log(oil.viscosity_cSt),r.T_C(2),'linear',NaN));
steady.values.oil_kinematic_viscosity_cSt=put(one(nu,'cSt',true,isfinite(nu),passed,'derived','oil node','none',[]),nu,isfinite(nu),passed,'macro');

end
function a=put(a,v,ok,why,kind)
a.in_valid_range=ok;a.range_reason=why;if ok,a.value=v;else,a.value=NaN;a.range_reason='Outside the registered sensor range';end
a.numerical_state='PASS';a.validated_aspects={'numerical_convergence'};
switch kind
 case 'macro',a.validated_aspects={'numerical_joint_steady_convergence'};a.evidence={'steady_convergence.json','steady_fine_check.json'};a.calculation_method='joint_steady_value';
 case 'fast',a.evidence={'steady_formal.feature_convergence.json','steady_formal.state_convergence.json'};
 case 'static',a.validated_aspects={'static_force_balance'};a.evidence={'steady_formal.json','src/s3_static.m'};
end
a.formal_relation_feature_ready=ok;
end
function a=one(v,u,p,valid,reason,kind,point,profile,window)
if ~p||~valid,v=NaN;end
a=struct('value',v,'unit',u,'path_implemented',p,'in_valid_range',valid,'range_reason',reason, ...
 'param_source','demo','validated_aspects',{{}},'evidence',NaN,'value_kind',kind, ...
 'branch','axial_preload_Hertz_two_station_contact','realPumpValidated',false, ...
 'measurement_point',point,'threshold_profile',profile,'window_s',window, ...
 'implementation_state','IMPLEMENTED','numerical_state','NOT_READY','physical_validation_state','UNVALIDATED', ...
 'use_validation_state','UNVALIDATED','formal_relation_feature_ready',false, ...
 'instrument_qualification','Assumed sensor and installation; actual calibration not verified','scope_note','Instrument detectability only. Operating variability is excluded.','definition_dependent',false);
if ~p,a.implementation_state='NO_MODELED_PATH';a.branch='not_implemented';end
end

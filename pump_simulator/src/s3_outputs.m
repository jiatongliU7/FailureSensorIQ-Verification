function o=s3_outputs(c,solved,valid,reason,source)
% Trust layer for implementation diagnostics only. No evidence promotion.
% Formal 1500--1800 s sensor features are not replaced by this steady fixture.
if nargin<5,source='';end
o=struct();o.speed_rpm=one(solved.w_rad_s*60/(2*pi),'rpm',true,'derived');
o.shaft_power_W=one(solved.shaft_load_W,'W',true,'derived');
o.suction_pressure_Pa=one(solved.hydraulics.pin,'Pa',true,'derived');
o.delivery_pressure_Pa=one(solved.hydraulics.pout,'Pa',true,'derived');
o.bearing_temperature_C=one(solved.T_C(1),'degC',true,'state');
o.oil_temperature_C=one(solved.T_C(2),'degC',true,'state');
o.liquid_temperature_C=one(solved.T_C(3),'degC',true,'state');
o.external_leak_m3_s=one(solved.hydraulics.Qe_m3_s,'m3/s',true,'derived');
o.ring_recirculation_m3_s=one(solved.hydraulics.public_Qr_m3_s,'m3/s',c.s3.explicit_ring,'derived');
o.housing_acceleration_Z=one(NaN,'m/s2',false,'state');
o.coast_t5_s=one(NaN,'s',false,'event');o.oil_leak=one(NaN,'m3/s',false,'derived');o.oil_debris=one(NaN,'mg/L',false,'derived');
o.fault_input=one(c.s3.input,'registered SI parameter',true,'input_echo');
names=fieldnames(o);for k=1:numel(names),o.(names{k}).formal_relation_feature_ready=false;o.(names{k}).scope='Step3 implementation fixture; no scientific threshold comparison';end
 function a=one(v,u,implemented,kind)
  why=reason;if ~implemented,why='Physical path not implemented or not run in Step3';end
  good=implemented&&valid&&all(isfinite(v(:)));if ~good,v=NaN;end
  a=struct('value',v,'unit',u,'path_implemented',implemented,'in_valid_range',good,'range_reason',why, ...
   'param_source','demo','validated_aspects',{{}},'evidence',NaN,'value_kind',kind,'branch','axial_preload_contact', ...
   'raw_source',source,'realPumpValidated',false,'external_amplitude_validated',false);
 end
end

function r=vc_sampling(root,c)
p=jsondecode(fileread(fullfile(root,'protocol','V8-S1-v1.0','config_candidate.json')));a=p.simulation.vibration_analysis;
f=c.operating.speed_rad_s/(2*pi);T=c.window.duration_s;fs=c.window.sampleRate_Hz;step=1/524288;
r=struct('revolutions',f*T,'bin_spacing_Hz',1/T,'sample_rate_Hz',fs,'fine_max_step_s',step, ...
 'defect_sample_count',NaN,'defect_integration_steps',NaN,'defect_duration_s',NaN,'defect_gate_applicable',false, ...
 'source','protocol/V8-S1-v1.0/config_candidate.json simulation.vibration_analysis');
passed=f*T>=a.minimumRevolutions&&1/T<=a.maximumBinSpacing_Hz&&fs>2*10000;
if c.damage.width_m>0&&c.damage.depth_m>0
 b=c.bearing(c.damage.bearingIndex);Ro=(b.pitchDiameter_m+b.ballDiameter_m)/2;
 width=2*asin(c.damage.width_m/(2*Ro));wc=.5*c.operating.speed_rad_s*(1-b.ballDiameter_m/b.pitchDiameter_m*cos(b.contactAngle_rad));
 r.defect_duration_s=width/abs(wc);r.defect_sample_count=r.defect_duration_s*fs;r.defect_integration_steps=r.defect_duration_s/step;r.defect_gate_applicable=true;
 passed=passed&&r.defect_sample_count>=a.minimumDefectSamples&&r.defect_integration_steps>=a.minimumDefectIntegrationSteps;
end
r.passed=passed;assert(passed,'VC:Sampling','Frozen sample/window/defect-resolution gate failed');
end

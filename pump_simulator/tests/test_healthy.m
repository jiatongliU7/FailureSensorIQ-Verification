function result=test_healthy()
% Portable regression uses accepted nominal values, not an external validation claim.
root=fileparts(fileparts(mfilename('fullpath')));addpath(root,fullfile(root,'src'));clock=tic;
r=quickstart();expected=jsondecode(fileread(fullfile(root,'tests','expected_healthy.json')));
assert(abs(r.outputs.t5_s.value-expected.t5_s)<1e-9,'V8:Regression','Nominal t5 changed');
d=load(fullfile(r.artifact_directory,'initial.mat'),'initial');
assert(max(abs(d.initial.state(:)-expected.initial_state(:)))<1e-10,'V8:Regression','Healthy release changed');
assert(r.numerical_gate.passed&&~r.realPumpValidated,'V8:Trust','Numerical/trust gate');
assert(isnan(r.outputs.housing_acceleration_Z.value)&&~r.outputs.housing_acceleration_Z.path_implemented,'V8:Trust','Missing Z must be null');
assert(isempty(r.outputs.t5_s.validated_aspects)&&isnan(r.outputs.t5_s.evidence),'V8:Trust','No new validation evidence');
assert(~r.threshold_comparison_executed&&~r.numerical_gate.formal_slope_and_sensitivity_qualification_complete,'V8:Trust','No Step5 promotion');
result=struct('tests',6,'passed',6,'elapsed_s',toc(clock),'t5_s',r.outputs.t5_s.value, ...
 'run_directory',r.artifact_directory,'physical_cases','one healthy nominal plus two numerical refinements', ...
 'fault_cases_run',0,'step5_run',false,'realPumpValidated',false);
end

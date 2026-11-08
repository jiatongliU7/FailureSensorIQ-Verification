function r=quickstart()
% One current healthy OP06 coast. MATLAB only; no Python or external data.
root=fileparts(mfilename('fullpath'));addpath(fullfile(root,'src'));
[~,token]=fileparts(tempname);id=['healthy_' token];
q=struct('schema_version','2.0','operation','coast','run_id',id,'op',6,'family','healthy','level',0);
request=fullfile(root,'results',[id '_input.json']);
if ~isfolder(fullfile(root,'results')),mkdir(fullfile(root,'results'));end
v8_json_write(request,q);r=v8_run(request);
assert(strcmp(r.execution_status,'FINISHED')&&strcmp(r.run_status,'SUCCESS'),'V8:Quickstart','%s',r.reason);
assert(r.outputs.t5_s.in_valid_range&&r.numerical_gate.passed,'V8:Quickstart','Coast or numerical gate failed');
fprintf('Healthy OP06: t5 = %.9f s; oil = %.3f C; wall = %.3f s\n',r.outputs.t5_s.value,r.outputs.oil_temperature_C.value,r.wall_s);
fprintf('JSON response: %s\n',fullfile(r.artifact_directory,'response.json'));
end

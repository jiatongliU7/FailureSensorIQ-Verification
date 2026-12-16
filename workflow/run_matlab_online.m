function receipt=run_matlab_online()
% Run a new healthy/fault OP05 pair in MATLAB Online and export verifiable JSON.
root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'pump_simulator','src'));
folder=fullfile(root,'local_runs',['online_' char(java.util.UUID.randomUUID)]);mkdir(folder);
receipt=struct('schema_version','1.0','producer','workflow.run_matlab_online', ...
 'execution_mode','new_native_pair','matlab_version',version,'platform',computer, ...
 'started_utc',char(datetime('now','TimeZone','UTC')),'status','RUNNING','reports',struct());
[status,py]=system('command -v python3');assert(status==0,'Workflow:Python','Python3 unavailable');
setenv('V8_PYTHON',strtrim(py));
for name={'healthy','fault'}
 label=name{1};q=struct('schema_version','3.0','operation','case','run_id',['online_' label '_' char(java.util.UUID.randomUUID)], ...
  'fault_type','healthy','severity',0,'variant','primary','op',5,'ambient_C',25,'scenario_id','NOM');
 if strcmp(label,'fault'),q.fault_type='unbalance';q.severity=1;end
 request=fullfile(folder,[label '_request.json']);response=fullfile(folder,[label '.json']);
 v8_json_write(request,q);fprintf('WORKFLOW_CASE_START %s %s\n',label,q.run_id);
 r=v8_run(request,response);
 receipt.reports.(label)=struct('file',[label '.json'],'sha256',p6_file_sha256(response),'run_id',q.run_id);
 fprintf('WORKFLOW_CASE_RESULT %s %s %s\n',label,r.execution_status,r.run_status);
 if ~strcmp(r.execution_status,'FINISHED')||~strcmp(r.run_status,'SUCCESS')
  receipt.status='FAILED';receipt.reason=r.reason;break
 end
end
if strcmp(receipt.status,'RUNNING'),receipt.status='COMPLETED';end
receipt.finished_utc=char(datetime('now','TimeZone','UTC'));
v8_json_write(fullfile(folder,'native_receipt.json'),receipt);
zip([folder '.zip'],{'*.json'},folder);
fprintf('WORKFLOW_EXPORT %s.zip\n',folder);disp(receipt);
end

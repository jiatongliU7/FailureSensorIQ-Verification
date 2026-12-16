function result=test_coast_failure_status()
% Exercise the real API/JSON failure boundary with deterministic QS stand-ins.
root=fileparts(fileparts(mfilename('fullpath')));sandbox=tempname;mkdir(sandbox);
src=fullfile(sandbox,'src');mkdir(src);old=path;
cleanup=onCleanup(@()restore(old,sandbox));
for name={'v8_run','v8_root','v8_request','v8_json_write','v8_normalize_outputs'}
 copyfile(fullfile(root,'src',[name{1} '.m']),src);
end
write('qs_config',sprintf('function x=qs_config(varargin)\nx=struct();\nend\n'));
write('qs_initial',sprintf(['function initial=qs_initial(varargin)\n' ...
 'initial=struct(''state'',[200;.01;60;50;25],''load_W'',1000);\nend\n']));
write('qs_case',sprintf(['function r=qs_case(~,~,name,varargin)\n' ...
 'ctx=getappdata(0,''V8_API_CONTEXT'');\n' ...
 'if endsWith(ctx.out,''refinement'') && strcmp(name,''step_refined''),error(''QS:Integration'',''Injected refinement failure'');end\n' ...
 'tr=struct(''mesh_s'',[0;1;2]);raw=fullfile(ctx.out,[name ''.mat'']);save(raw,''tr'');\n' ...
 'r=struct(''run_status'',''SUCCESS'',''reason'','''',''reached_t5'',true,''t5_s'',15,''raw_file'',raw);\nend\n']));
write('qs_numeric',sprintf(['function g=qs_numeric(out,varargin)\n' ...
 'if endsWith(out,''numeric''),error(''QS:Numeric'',''Injected numerical budget failure'');end\n' ...
 'g=struct(''passed'',true);\nend\n']));
addpath(src,'-begin');clear v8_run v8_root v8_request v8_json_write v8_normalize_outputs qs_config qs_initial qs_case qs_numeric;
passed=0;
for mode={'refinement','numeric','success'}
 id=mode{1};q=struct('schema_version','2.0','operation','coast','run_id',id,'op',6,'family','healthy','level',0);
 input=fullfile(sandbox,[id '.request.json']);output=fullfile(sandbox,[id '.response.json']);
 v8_json_write(input,q);a=v8_run(input,output);b=jsondecode(fileread(output));
 if strcmp(id,'success')
  assert(strcmp(a.execution_status,'FINISHED')&&strcmp(a.run_status,'SUCCESS'));
  assert(b.outputs.t5_s.value==15&&b.numerical_gate.passed);
 else
  assert(strcmp(a.execution_status,'FAILED')&&strcmp(a.run_status,'SOLVER_FAILED'));
  assert(strcmp(b.execution_status,'FAILED')&&strcmp(b.run_status,'SOLVER_FAILED'));
  assert(isnan(a.outputs.unavailable.value)&&~a.outputs.unavailable.in_valid_range);
  assert(contains(fileread(output),'"value": null'));
  if strcmp(id,'numeric'),assert(strcmp(a.error_id,'QS:Numeric'));else,assert(strcmp(a.error_id,'QS:Integration'));end
 end
 passed=passed+1;
end
result=struct('tests',passed,'passed',passed,'scope','API failure handling with QS test doubles; no physical simulation');
 function write(name,source)
  file=fullfile(src,[name '.m']);fid=fopen(file,'w');assert(fid>=0);fwrite(fid,source,'char');fclose(fid);
 end
end
function restore(old,sandbox)
path(old);clear v8_run v8_root v8_request v8_json_write v8_normalize_outputs qs_config qs_initial qs_case qs_numeric;
if isappdata(0,'V8_API_CONTEXT'),rmappdata(0,'V8_API_CONTEXT');end
if isfolder(sandbox),rmdir(sandbox,'s');end
end

function result=test_contract()
root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));folder=tempname;mkdir(folder);
clean=onCleanup(@()rmdir(folder,'s'));passed=0;request_file='';
base=struct('schema_version','2.0','operation','coast','run_id','check','op',6,'family','healthy','level',0);
q=base;write(q);r=v8_request(request_file);check(isequaln(q,r));
for f={'healthy','unbalance','mounting','parallel','angular','outer_defect','bearing_wear','eccentric','blade','face','ring'}
 q=base;q.operation='step3_fixture';q.family=f{1};q.level=3;if strcmp(q.family,'healthy'),q.level=0;end
 write(q);check(strcmp(v8_request(request_file).family,f{1}));
end
invalid={setfield(base,'op',0),setfield(base,'op',10),setfield(base,'op',6.5), ...
 setfield(base,'run_id','../escape'),setfield(base,'run_id',''),setfield(base,'run_id',sprintf('a\n')), ...
 setfield(base,'schema_version','1.0'),setfield(base,'family','unknown'),setfield(base,'operation','replay'), ...
 setfield(base,'level',1),setfield(base,'level',NaN),setfield(base,'unexpected_parameter',1)}; %#ok<SFLD>
for k=1:numel(invalid),write(invalid{k});throws(@()v8_request(request_file));end
q=base;q.family='blade';q.level=1;write(q);throws(@()v8_request(request_file));
q=struct('schema_version','2.0','operation','capabilities');write(q);response=fullfile(folder,'response.json');
a=v8_run(request_file,response);check(~a.capabilities.step5_run);check(~a.realPumpValidated);
throws(@()v8_run(request_file,response));
o=struct('value',0,'unit','s','path_implemented',false,'in_valid_range',true,'evidence',[]);
a=v8_normalize_outputs(struct('a',o));check(isnan(a.a.value));check(isnan(a.a.evidence));
o.path_implemented=true;o.in_valid_range=false;a=v8_normalize_outputs(struct('a',o));check(isnan(a.a.value));
o.in_valid_range=true;o.value_kind='input_echo';a=v8_normalize_outputs(struct('a',o));check(strcmp(a.a.value_kind,'input_echo'));
result=struct('tests',passed,'passed',passed,'fault_simulations',0,'scope','JSON validation and output contract');
 function write(x),request_file=[tempname(folder) '.json'];v8_json_write(request_file,x);end
 function check(value),assert(value,'V8:Test','Contract assertion');passed=passed+1;end
 function throws(fn),caught=false;try,fn();catch,caught=true;end;check(caught);end
end

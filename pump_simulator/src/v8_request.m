function q=v8_request(file)
q=jsondecode(fileread(file));assert(isstruct(q)&&isscalar(q),'V8:Request','JSON object required');
assert(all(isfield(q,{'schema_version','operation'})),'V8:Request','Missing schema_version/operation');
if strcmp(q.operation,'case'),q=vc_request(q,v8_root());return;end
assert(ischar(q.schema_version)&&strcmp(q.schema_version,'2.0'),'V8:Request','Final package uses schema 2.0');
assert(ischar(q.operation)&&ismember(q.operation,{'capabilities','healthy','coast','step3_fixture'}),'V8:Request','Unknown operation');
allowed={'schema_version','operation'};
if ~strcmp(q.operation,'capabilities')
 allowed=[allowed {'run_id','op','family','level'}];
 assert(all(isfield(q,allowed)),'V8:Request','Missing case fields');
 assert(ischar(q.run_id)&&~isempty(regexp(q.run_id,'^[A-Za-z][A-Za-z0-9_-]{0,63}$','once'))&&all(ismember(q.run_id,['A':'Z' 'a':'z' '0':'9' '_-'])),'V8:Request','Unsafe run_id');
 assert(isnumeric(q.op)&&isscalar(q.op)&&ismember(q.op,1:9),'V8:Request','op must be 1..9');
 assert(isnumeric(q.level)&&isscalar(q.level)&&ismember(q.level,0:3),'V8:Request','level must be 0..3');
 assert(ischar(q.family)&&ismember(q.family,{'healthy','unbalance','mounting','parallel','angular','outer_defect','bearing_wear','eccentric','blade','face','ring'}),'V8:Request','Unknown family');
 assert(~strcmp(q.family,'healthy')||q.level==0,'V8:Request','Healthy requires level 0');
 if strcmp(q.operation,'healthy'),assert(strcmp(q.family,'healthy')&&q.level==0,'V8:Request','Healthy operation requires healthy/0');end
 if strcmp(q.operation,'coast'),assert(strcmp(q.family,'healthy')||q.level==3,'V8:Request','Coast fault adapter implements only registered L3; L1/L2 await Step5');end
end
assert(all(ismember(fieldnames(q),allowed)),'V8:Request','Unknown field or unregistered parameter override');
end

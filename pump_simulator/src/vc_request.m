function q=vc_request(q,root)
% Strict case contract; parameter rows are identifiers, never arbitrary overrides.
required={'schema_version','operation','run_id','fault_type','severity','variant','op','ambient_C'};
assert(isstruct(q)&&isscalar(q)&&all(isfield(q,required)),'VC:Request','Missing case fields');
assert(all(ismember(fieldnames(q),[required {'scenario_id'}])),'VC:Request','Unknown case field');
assert(strcmp(q.schema_version,'3.0')&&strcmp(q.operation,'case'),'VC:Request','case requires schema 3.0');
assert(ischar(q.run_id)&&~isempty(regexp(q.run_id,'^[A-Za-z][A-Za-z0-9_-]{0,63}$','once'))&&~any(isspace(q.run_id)),'VC:Request','Unsafe run_id');
types={'healthy','bearing_damage','bearing_wear','damaged_impeller','damaged_seals','eccentric_impeller','misalignment','mounting_fault','unbalance'};
assert(ischar(q.fault_type)&&ismember(q.fault_type,types),'VC:Request','Unknown fault_type');
assert(isnumeric(q.severity)&&isscalar(q.severity)&&ismember(q.severity,0:3),'VC:Request','severity must be 0..3');
assert(~strcmp(q.fault_type,'healthy')||q.severity==0,'VC:Request','healthy severity must be 0');
assert(isnumeric(q.op)&&isscalar(q.op)&&ismember(q.op,1:9),'VC:Request','op must be 1..9');
assert(isnumeric(q.ambient_C)&&isscalar(q.ambient_C)&&ismember(q.ambient_C,[15 25 35]),'VC:Request','Only frozen environment levels');
variants={'primary'};
if strcmp(q.fault_type,'damaged_seals'),variants=[variants {'face_opening','wear_ring'}];end
if strcmp(q.fault_type,'misalignment'),variants=[variants {'parallel_only','angular_only'}];end
assert(ischar(q.variant)&&ismember(q.variant,variants),'VC:Request','Variant incompatible with fault_type');
if ~isfield(q,'scenario_id'),q.scenario_id='NOM';end
a=jsondecode(fileread(fullfile(root,'protocol','V8-S1-v1.3','parameter_scenarios_45.json')));
assert(ischar(q.scenario_id)&&ismember(q.scenario_id,{a.scenarios.id}),'VC:Request','Unregistered scenario; OA selection not yet locked');
end

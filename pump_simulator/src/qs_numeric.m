function a=qs_numeric(out,nominal,step,savegrid)
names={nominal,step,savegrid};r=cell(1,3);
for k=1:3,r{k}=jsondecode(fileread(fullfile(out,[names{k} '.json'])));end
okay=all(cellfun(@(x)x.reached_t5,r));diffs=[NaN NaN];
if okay,diffs=[abs(r{2}.t5_s-r{1}.t5_s),abs(r{3}.t5_s-r{1}.t5_s)];end
% A pair's sum of errors is then <=0.1*0.162002 s <=0.1*T_main.
limit=.1*.162002/2;passed=okay&&sum(diffs)<=limit;
a=struct('cases',{names},'endpoint_differences_s',diffs,'per_run_sum_budget_s',limit, ...
 'passed',passed,'basis','Half of the pair budget based on the positive constant floor of frozen TIME; no threshold adjustment', ...
 'formal_slope_and_sensitivity_qualification_complete',false);
v8_json_write(fullfile(out,[nominal '.numeric.json']),a);
assert(passed,'QS:Numeric','Independent step/save event budget failed');
end

function result=v8_fixture(root,api,out,q,result)
% Current steady joint model, independently routed; not a transient model.
reg=fullfile(root,'config');
f=q.family;if strcmp(f,'healthy'),f='unbalance';end
stem=['api_' q.run_id];r=s3_coupled(root,q.op,f,q.level,stem);
file=fullfile(out,[r.final_window '.mat']);d=load(file,'c');c=d.c;
proto=jsondecode(fileread(fullfile(reg,'protocol.json')));
for lev=1:2,s3_window(c,sprintf('%s_refine%d',stem,lev),proto.max_step_s(lev),file);end
[st,msg]=system(v8_python_command('analysis.py',{file,'--all-quad'}));
assert(ismember(st,[0 2]),'V8:Analysis','%s',msg);
a=jsondecode(fileread(fullfile(out,[r.final_window '.quadrature.json'])));g=s312_guard(a);
assert(g.accepted,'V8:Guard','%s',g.reason);
[st,msg]=system(v8_python_command('convergence.py',{fullfile(out,[stem '_refine1.mat']),fullfile(out,[stem '_refine2.mat']),file,fullfile(out,'convergence.json')}));
assert(st==0,'V8:Convergence','%s',msg);
result.outputs=s3_outputs(c,r.solution,true,'Implementation fixture only; no formal sensor comparison',file);
result.numerical_guard=g;result.run_status='SUCCESS';result.model_revision='V8-S3-G02-INTEGRATION-v1.2';
result.numerical_guard.scope='Final-window quadrature; per-window guards remain in raw artifacts';
files=dir(fullfile(out,'*.gate.json'));known=g.known_exception;receipts=cell(numel(files),1);
for k=1:numel(files)
 receipts{k}=fullfile(out,files(k).name);gg=jsondecode(fileread(receipts{k}));known=known||gg.known_exception;
end
result.has_known_constraint_exception=known;result.window_guard_receipts=receipts;
result.scope='Current 300 N preloaded steady/window joint model; formal relation features remain not ready';
result.reason=result.scope;result.raw_record=r;result.raw_source=file;
m=s3_measurements(file);v8_json_write(fullfile(out,'measurements.json'),m);
keys={'housing_xy_AC_rms_m_s2','housing_xy_order1to4_peak_m_s2','relative_xy_mean_m','rotor_axial_mean_m'};
units={'m/s2','m/s2','m','m'};
for j=1:numel(keys)
 o=result.outputs.speed_rpm;o.value=m.(keys{j});o.unit=units{j};o.value_kind='derived';
 o.scope=m.reason;o.definition_dependent=contains(keys{j},'relative')||contains(keys{j},'axial');
 o.branch='axial_preload_contact';result.outputs.(keys{j})=o;
end
for names=fieldnames(result.outputs)'
 result.outputs.(names{1}).known_constraint_exception=known;
 result.outputs.(names{1}).original_constraint_budget_pass=~known;
 result.outputs.(names{1}).numerical_acceptance_scope='Original state/modal gates; sensor feature convergence not verified';
end
% Do not imply that the complete sensor feature chain passed the state budgets.
result.feature_convergence_verified=false;result.mechanism_scale_check_executed=false;
result.raw_fields_unfiltered=true;
end

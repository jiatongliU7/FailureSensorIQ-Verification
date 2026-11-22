function a=vs_equilibrate(root,q,parent,t,family)
[~,~,out]=s3_paths();clock=tic;phase=struct('initialization_s',0,'integration_s',0,'balance_s',0,'postprocess_s',0,'storage_s',0);
v=jsondecode(fileread(fullfile(root,'config','healthy_operating.json')));operating=v.(sprintf('OP%02d',q.op));last=[];history={};done=false;
for k=1:12
 ti=tic;c=vc_structure(root,parent,t,q.op,family,q.severity,operating);fr=c.operating.speed_rad_s/(2*pi);c.window.duration_s=ceil(5*fr)/fr;c.window.sampleRate_Hz=262144;vc_sampling(root,c);phase.initialization_s=phase.initialization_s+toc(ti);
 stem=sprintf('steady_iter%02d',k);r=vc_window(c,stem,1/131072);phase=vs_phase_add(phase,r.timing);loads=load(fullfile(out,[stem '.loads.mat']));ti=tic;
 sol=vc_balance(parent,loads,c.s3,t.skf_common);g=vs_steady_gate(c,sol,last);phase.balance_s=phase.balance_s+toc(ti);
 history{end+1}=struct('iteration',k,'gate',g,'window',stem,'solution',sol); %#ok<AGROW>
 vc_json(fullfile(out,[stem '.steady.json']),history{end});
 if g.passed,done=true;break;end
 last=sol;operating=sol;
end
assert(done,'VS:Steady','Twelve full-window equilibrium iterations exhausted');
full=g02_friction(parent.resolved_config.step2,sol.T_C(2),sol.w_rad_s,loads,t.skf_common);assert(full.valid&&abs(full.mean_bearing_W-sol.bearing_W)<1e-8,'VS:SKF','Time-mean inconsistency');
a=struct('config',c,'solution',sol,'gate',g,'history',{history},'first_mesh_file',fullfile(out,[stem '.mat']),'friction',rmfield(full,'sample_validity'),'timing',phase,'wall_s',toc(clock));vc_json(fullfile(out,'steady_convergence.json'),a);
end

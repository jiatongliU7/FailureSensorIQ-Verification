function a=vs_formal(root,e,parent,t)
[~,~,out]=s3_paths();c=e.config;files={e.first_mesh_file,'',''};timing=struct('initialization_s',0,'integration_s',0,'balance_s',0,'postprocess_s',0,'storage_s',0);features=cell(1,3);
for k=1:3
 if k>1,r=vc_window(c,sprintf('steady_formal_mesh%d',k),1/(131072*2^(k-1)),files{1});timing=vs_phase_add(timing,r.timing);files{k}=fullfile(out,sprintf('steady_formal_mesh%d.mat',k));end
 ti=tic;target=strrep(files{k},'.mat','.features.json');[st,msg]=system(v8_python_command('case_features.py',{files{k},target}));assert(st==0,'VS:Features','%s',msg);features{k}=jsondecode(fileread(target));gain=features{k}.length_fit_gain_upper;assert(all([gain.DC;gain.orders(:)]<=1.42),'VS:Conversion','Length fit gain');timing.postprocess_s=timing.postprocess_s+toc(ti);
end
ti=tic;[st,msg]=system(v8_python_command('case_analysis.py',{files{3},'--all-quad'}));assert(ismember(st,[0 2]),'VS:Analysis','%s',msg);gg=s312_guard(jsondecode(fileread(strrep(files{3},'.mat','.quadrature.json'))));assert(gg.accepted,'VS:Guard','%s',gg.reason);
conv=fullfile(out,'steady_formal.state_convergence.json');[st,msg]=system(v8_python_command('convergence.py',[files {conv}]));assert(st==0,'VS:Numerical','%s',msg);
fg=fullfile(out,'steady_formal.feature_convergence.json');[st,msg]=system(v8_python_command('case_feature_gate.py',[files {fg}]));assert(st==0,'VS:Numerical','%s',msg);timing.postprocess_s=timing.postprocess_s+toc(ti);
ti=tic;loads=load(strrep(files{3},'.mat','.loads.mat'));sol=vc_balance(parent,loads,c.s3,t.skf_common);g=vs_steady_gate(c,sol,e.solution);static=s3_static(c);timing.balance_s=timing.balance_s+toc(ti);vc_json(fullfile(out,'steady_fine_check.json'),g);assert(g.passed,'VS:Steady','Finest formal window not consistent with registered joint steady tolerance; no extra mesh loop');
ti=tic;full=g02_friction(parent.resolved_config.step2,sol.T_C(2),sol.w_rad_s,loads,t.skf_common);assert(full.valid&&abs(full.mean_bearing_W-sol.bearing_W)<1e-8,'VS:SKF','Fine average consistency');
wavefile=fullfile(out,'steady_formal.waveforms.json');[st,msg]=system(v8_python_command('case_waveforms.py',{files{3},wavefile}));assert(st==0,'VS:Waveform','%s',msg);timing.postprocess_s=timing.postprocess_s+toc(ti);
a=struct('features',features{3},'static',static,'config',c,'raw_source',files{3},'window_s',[0,c.window.duration_s],'numerical_gate',jsondecode(fileread(fg)),'fine_steady_gate',g,'solution',sol,'friction',rmfield(full,'sample_validity'),'sampling',vc_sampling(root,c),'waveform_file',wavefile,'timing',timing);vc_json(fullfile(out,'steady_formal.json'),a);
end

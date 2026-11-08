function r=vc_window(c,stem,step,anchor)
% One frozen-speed structural window. All phase times are exclusive.
if nargin<3,step=c.sim.maxStep_s;end
if nargin<4,anchor=[];end
[~,reg,out,old]=s3_paths();cl=onCleanup(@()path(old));file=fullfile(out,[stem '.mat']);assert(~isfile(file),'S3:Immutable','Existing window');
wall=tic;times=struct('initialization_s',NaN,'integration_s',NaN,'balance_s',NaN,'postprocess_s',NaN,'storage_s',NaN);
try
 ti=tic;numeric=jsondecode(fileread(fullfile(reg,'numerics.json')));
 c.sim.maxStep_s=step;c.sim.relTol=numeric.RelTol;c.sim.absTol=numeric.AbsTol(:);s=s3_matrices(c);
 if isempty(anchor),[y0,yp0,initial_info]=s3_initial(c,s);
 else,a=load(anchor,'y0','yp0','initial_info');y0=a.y0;yp0=a.yp0;initial_info=a.initial_info;end
 assert(norm(s3_residual(-c.sim.warmup_s,y0,yp0,c,s))<1e-5,'S3:Initial','Initial residual');
 opts=odeset('RelTol',c.sim.relTol,'AbsTol',c.sim.absTol,'MaxStep',step,'InitialStep',step/16, ...
  'Jacobian',@(tt,yy,pp)s3_jacobian(tt,yy,pp,c,s),'MaxOrder',5,'Stats','off');
 times.initialization_s=toc(ti);started=char(datetime('now','TimeZone','UTC'));ti=tic;
 [sol,probe]=s311_probe(@(tt,yy,pp)s3_residual(tt,yy,pp,c,s),[-c.sim.warmup_s,c.window.duration_s],y0,yp0,opts);
 times.integration_s=toc(ti);assert(sol.x(end)==c.window.duration_s,'S3:Incomplete','Incomplete integration');
 ti=tic;fs=c.window.sampleRate_Hz;N=ceil(c.window.duration_s*fs);t=(0:N)'*(c.window.duration_s/N);[state,acceleration]=pack(sol,t);rawt=sol.x';rawstate=pack(sol,rawt);
 alltime=[linspace(-c.sim.warmup_s,0,ceil(c.sim.warmup_s*fs)+1)';t(2:end)];allstate=pack(sol,alltime);
 assert(all(isfinite([state(:);rawstate(:);acceleration(:)])),'S3:Finite','Nonfinite trajectory');
 times.postprocess_s=toc(ti);ti=tic;
 sol.extdata=struct('ypfinal',sol.extdata.ypfinal);
 save(file,'c','t','state','acceleration','rawt','rawstate','alltime','allstate','y0','yp0','initial_info','started','sol','probe','numeric','-v7');
 times.storage_s=toc(ti);ti=tic;
 cmd=v8_python_command('case_analysis.py',{file});
 [status,msg]=system(cmd);fprintf('%s\n',msg);times.postprocess_s=times.postprocess_s+toc(ti);
 r=struct('stem',stem,'run_status','SUCCESS','timing',times,'total_wall_s',toc(wall),'engine',version, ...
  'raw_sha256',p6_file_sha256(file),'initial_info',initial_info,'balance_phase','not performed in structural subwindow', ...
  'numerical_round','round2_unchanged','family',c.s3.family,'severity',c.s3.level,'max_step_s',step,'param_source','demo','realPumpValidated',false);
 assert(ismember(status,[0 2])&&isfile(fullfile(out,[stem '.analysis.json'])),'S312:Analysis','Analysis process failed: %s',msg);
 a=jsondecode(fileread(fullfile(out,[stem '.analysis.json'])));gate=s312_guard(a);
 gate.analysis_source=fullfile(out,[stem '.analysis.json']);s3_write(fullfile(out,[stem '.gate.json']),gate);
 r.numerical_acceptance=gate;r.original_budget_pass=gate.original_budget_pass;
 if gate.known_exception,r.run_status='SUCCESS_WITH_KNOWN_CONSTRAINT_EXCEPTION';end
 if ~gate.accepted,r.run_status='GUARD_FAILED';r.reason=gate.reason;end
 s3_write(fullfile(out,[stem '.json']),r);assert(gate.accepted,'S312:Guard','%s',gate.reason);
catch e
 failure=struct('stem',stem,'run_status','FAILED','reason',getReport(e,'extended','hyperlinks','off'),'timing',times,'total_wall_s',toc(wall));
 s3_write(fullfile(out,[stem '.failure.json']),failure);rethrow(e)
end
end
function [z,a]=pack(sol,t)
[y,yp]=gp_sample(sol,t);z=[y(1:9,:);y(19,:);y(10:18,:);yp(19,:)]';a=yp(10:18,:)';
end

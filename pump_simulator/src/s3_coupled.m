function r=s3_coupled(root,op,family,level,stem)
% Fixed-point macro state <-> actual contact-load window. No detector calls.
[~,~,out,old]=s3_paths();cl=onCleanup(@()path(old));wall=tic;
par=load(fullfile(root,'config','healthy_seeds',sprintf('R2-OP%02d_steady_1.0.mat',op)),'r');parent=par.r;
c=s3_config(root,op,family,level);last=[];history={};converged=false;balance_s=0;
for k=1:12
 name=sprintf('%s_iter%02d',stem,k);s3_window(c,name);loads=load(fullfile(out,[name '.loads.mat']));
 ti=tic;solved=s3_balance(parent,loads,c.s3,1);this_balance=toc(ti);balance_s=balance_s+this_balance;
 s3_write(fullfile(out,[name '.balance.json']),struct('phase_s',this_balance,'solution',solved,'numerical_round','round2_unchanged'));
 residual=[abs(solved.w_rad_s-c.operating.speed_rad_s),abs(solved.Q_m3_s-c.operating.flow_m3_s),max(abs(solved.T_C(:)-c.operating.temperatures_C(:)))];
 power=Inf;if ~isempty(last),power=abs(solved.bearing_W-last.bearing_W);end
 history{end+1}=struct('iteration',k,'window',name,'residual_w_Q_T',residual,'bearing_change_W',power,'solved',solved); %#ok<AGROW>
 if all(residual<=[1e-5 1e-8 1e-4])&&power<=1e-3,converged=true;break;end
 last=solved;c=s3_config(root,op,family,level,solved);
end
assert(converged,'S3:Balance','Twelve registered macro/window iterations exhausted');
full=g02_friction(parent.resolved_config.step2,solved.T_C(2),solved.w_rad_s,loads,1);
assert(full.valid&&abs(full.mean_bearing_W-solved.bearing_W)<1e-8,'S3:G02','Instantaneous/cached average mismatch');
assert(max(abs([solved.ledger.shaft_identity_W solved.ledger.core_identity_W solved.electrical_balance_W]))<=1e-3,'S3:Energy','Joint power closure');
mg=1e-12+1e-8*max([61.5/3600,solved.Q_m3_s,solved.hydraulics.Qcore_m3_s]);
assert(max(abs([solved.hydraulics.mass_residual_m3_s solved.hydraulics.internal_mass_residual_m3_s]))<=mg,'S3:Mass','Flow closure');
% All geometry/guard checks refer to the actual final window, not a healthy one.
r=struct('stem',stem,'op',op,'family',family,'level',level,'run_status','SUCCESS','implementation_status','COUPLED_NUMERICAL_CHECKS_PENDING', ...
 'history',{history},'solution',solved,'instantaneous_SKF',rmfield(full,'sample_validity'),'final_window',name, ...
 'balance_s',balance_s,'total_wall_s',toc(wall),'threshold_comparison_executed',false,'param_source','demo','realPumpValidated',false);
s3_write(fullfile(out,[stem '.coupled.json']),r);
end

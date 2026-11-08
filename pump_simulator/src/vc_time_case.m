function r=vc_time_case(x,initial,name,maxStep,saveStep)
if nargin<4,maxStep=2;end
if nargin<5,saveStep=1;end
[~,~,out,old]=qs_paths();cl=onCleanup(@()path(old));file=fullfile(out,[name '.mat']);assert(~isfile(file),'QS:Immutable','Existing case');
clock=tic;init=tic;absTol=[1e-7;1e-11;1e-6;1e-6;1e-6];initial_s=toc(init);ti=tic;
tr=qs_integrate(@(z,latch)vc_time_rhs(x,z,initial,latch),initial.state,600,saveStep,maxStep,absTol,true,.05,1e-9);
integration_s=toc(ti);ti=tic;
pass=strcmp(tr.status,'SUCCESS')&&isfinite(tr.t5_s);n=numel(tr.details);margins=nan(n,1);closure=zeros(n,4);warning=zeros(n,2,2);
for k=1:n
 d=tr.details{k};margins(k)=d.h.npsh_margin;
 closure(k,:)=[d.h.radial_balance_N,d.h.axial_balance_N,d.ledger.rotation_balance_W,d.ledger.heat_balance_W];
 for j=1:2,warning(k,j,:)=[d.bearing.stations(j).below_SKF_min_load,d.bearing.stations(j).below_SKF_kappa];end
end
if ~isempty(closure),assert(max(abs(closure),[],'all')<=1e-6,'QS:Ledger','Force or energy identity failure');end
minw=NaN;if ~isempty(tr.states),minw=min(tr.states(:,1));end
r=struct('case_id',name,'op',x.op,'family',x.family,'level',x.level,'alpha',x.alpha,'p',x.p,'inertia',x.inertia, ...
 'run_status',tr.status,'reason',tr.reason,'reached_t5',pass,'t5_s',tr.t5_s,'minimum_speed_rad_s',minw, ...
 'valve_closed_s',tr.valve_s,'reverse_flow_accepted',~isempty(tr.states)&&any(tr.states(:,2)<0), ...
 'reverse_rotation_accepted',~isempty(tr.states)&&any(tr.states(:,1)<0),'min_npsh_margin_m',min(margins), ...
 'max_force_energy_residuals',max(abs(closure),[],1),'initialization_s',initial_s,'integration_s',integration_s, ...
 'postprocess_s',toc(ti),'storage_s',NaN,'wall_s',NaN,'scientific_verdict','INCONCLUSIVE','param_source','demo','realPumpValidated',false, ...
 'dynamic_loads_modeled',false,'numerical_qualified',false,'raw_file',file);
if ~pass,r.t5_s=NaN;end
if n>1
 den=tr.time_s(end)-tr.time_s(1);fractions=zeros(2,2);
 for j=1:2,for v=1:2,fractions(j,v)=trapz(tr.time_s,warning(:,j,v))/den;end,end
 r.warning_time_fractions=fractions;r.warning_fraction_denominator='qualified prefix only, plus terminal status separately; not whole rejected run';
end
ti=tic;save(file,'x','initial','tr','r','-v7');r.storage_s=toc(ti);r.wall_s=toc(clock);
v8_json_write(fullfile(out,[name '.json']),r);
end

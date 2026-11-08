function a=vc_coast(root,q,parent,theta,f)
a=struct('value',NaN,'implemented',false,'valid',false,'reason','','coverage_class','未覆盖','phase_timings',struct(),'formal_relation_feature_ready',false);
if ~ismember(q.op,[3 6 9]),a.implemented=true;a.reason='Outside TIME experiment qualification: only OP03/06/09; powered run is not a shutdown';return;end
if ~ismember(q.fault_type,{'healthy','damaged_impeller','damaged_seals'})||strcmp(q.variant,'wear_ring')
 a.reason='NO_MODELED_PATH: approved QS coast omits dynamic load/clearance fault contributions';return
end
a.implemented=true;a.coverage_class='可推导输出';if strcmp(q.fault_type,'damaged_seals'),a.coverage_class='机制代理';end
x=qs_config(root,q.op);x.c=parent.resolved_config;x.b=x.c.step2;x.s=parent.scenario;x.s.experiment='coast';x.s.diagnostic_instantaneous=true;
x.b.factors=theta.skf_common*[1 1];x.b.suter.radial_factor=1;x.preload_N=theta.preload_N;
% The Stepanoff coefficient already carries the registered multiplier once.
ti=tic;initial=vc_time_initial(x);a.phase_timings.balance_s=toc(ti);
x.family=f.family;x.level=q.severity;x.lambda=f.lambda;x.removed_mass_kg=f.removed_mass_kg;x.removed_J_kg_m2=f.removed_J_kg_m2;x.gap_m=f.face_gap_m;
a.dynamic_loads_modeled=false;[~,~,out]=s3_paths();a.nominal=vc_time_case(x,initial,'case_coast');
if ~a.nominal.reached_t5,a.reason=a.nominal.reason;return;end
d=load(a.nominal.raw_file,'tr');step=max(diff(d.tr.mesh_s))/2;assert(isfinite(step)&&step>0,'VC:TIME','Invalid independent refinement step');
a.step=vc_time_case(x,initial,'case_coast_step',step,1);a.save=vc_time_case(x,initial,'case_coast_save',2,.5);
a.gate=qs_numeric(out,'case_coast','case_coast_step','case_coast_save');a.valid=a.gate.passed;a.value=a.nominal.t5_s;
a.reason='Numerically qualified QS event; full event-band deceleration lower bound and measurement conversion remain NOT_READY for Step5 ratios';
if strcmp(a.coverage_class,'机制代理'),a.reason=[a.reason '; face film-friction only, transient external-leak port omitted'];end
vc_json(fullfile(out,'case_coast_summary.json'),a);
end

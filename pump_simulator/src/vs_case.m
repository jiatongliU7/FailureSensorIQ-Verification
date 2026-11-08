function result=vs_case(root,q,result)
result.schema_version='3.0';result.interface_version='V8-JSON-STEADY-3.1';result.model_revision='V8-CASE-v2.0';result.run_status='IN_PROGRESS';[result.outputs,result.steady_state]=vs_outputs([]);result.slow_variables=vs_empty_slow();result.waveforms=struct();[~,~,out]=s3_paths();clock=tic;
try
 ti=tic;[parent,t,family]=vc_parameters(root,q);setup=toc(ti);e=vs_equilibrate(root,q,parent,t,family);f=vs_formal(root,e,parent,t);
 data=struct('parent',parent,'theta',t,'request',q,'family',family,'equilibrium',e,'formal',f);ti=tic;save(fullfile(out,'steady_complete.mat'),'data','-v7');saveTime=toc(ti);
 result.phase_timings=vs_phase_add(e.timing,f.timing);result.phase_timings.initialization_s=result.phase_timings.initialization_s+setup;result.phase_timings.storage_s=result.phase_timings.storage_s+saveTime;
 ti=tic;[result.outputs,result.steady_state]=vs_outputs(data);result.waveforms=vs_read_waveforms(f.waveform_file);result.friction_applicability=f.friction;result.window_context=struct('operating',f.config.operating,'preload',f.config.preload,'fault_registration',f.config.s3,'raw_sample_rate_Hz',f.features.sample_rate_Hz,'duration_s',f.config.window.duration_s,'config_raw_file','steady_complete.mat','kind','configuration_audit_not_validation_evidence');
 result.numerical_gates=struct('steady',e.gate,'fine_steady',f.fine_steady_gate,'window',f.numerical_gate);
 result.coast=vc_coast(root,q,parent,t,f.config.s3);a=result.outputs.coast_down_time.t5_s;a.path_implemented=result.coast.implemented;a.in_valid_range=result.coast.valid;a.range_reason=result.coast.reason;a.value=result.coast.value;a.branch='quasistatic_instantaneous_preload';a.coverage_class=result.coast.coverage_class;
 if result.coast.valid,a.validated_aspects={'numerical_event_step_and_save_convergence'};a.evidence={'case_coast.numeric.json'};a.numerical_state='PASS';end
 result.outputs.coast_down_time.t5_s=a;result.relation_features=vc_relation_features(root,q,result.outputs);
 result.scenario=struct('id',q.scenario_id,'values',t,'source','protocol/V8-S1-v1.3/parameter_scenarios_45.json');result.run_status='SUCCESS';result.reason='Joint steady values and actual formal-window waveforms; unmodeled outputs remain null; no relation verdict';
 result.observation_protocol='V8-CASE-v2.0 steady revision';result.raw_diagnostics_unfiltered=struct('formal_features',f.features,'static',f.static);
 result.phase_timings.postprocess_s=result.phase_timings.postprocess_s+toc(ti);result.phase_timings.unattributed_overhead_s=max(0,toc(clock)-sum(cell2mat(struct2cell(result.phase_timings))));
catch e
 result.execution_status='FAILED';result.error_id=e.identifier;result.reason=e.message;result.error_stack=getReport(e,'extended','hyperlinks','off');
 if any(startsWith(e.identifier,{'S3:NPSH','S3:Radial','S3:Seal','S3:Thermal','S3:Reference','S3:Ring','S3:Drive','S3:SKF'})),result.run_status='PARAMETER_OUT_OF_RANGE';
 elseif any(startsWith(e.identifier,{'VS:Steady','VS:Numerical','VS:Guard','S312:Guard','VS:SKF','VS:Conversion'})),result.run_status='NUMERICAL_NOT_QUALIFIED';else,result.run_status='SOLVER_FAILED';end
 [result.outputs,result.steady_state]=vs_outputs([],e.message);result.slow_variables=vs_empty_slow();result.waveforms=struct();result.partial_artifacts_unfiltered=out;
end
result.provenance=vc_provenance(root,out);result.has_known_constraint_exception=result.provenance.has_known_constraint_exception;result.case_wall_s=toc(clock);result.formal_relation_feature_ready=false;result.threshold_comparison_executed=false;result.scientific_verdict='INCONCLUSIVE';
end

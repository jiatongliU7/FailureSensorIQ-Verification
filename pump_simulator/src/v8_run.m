function result=v8_run(input_file,output_file)
% Versioned JSON routes: legacy 2.0 unchanged; case 3.0 has its own DAE layer.
root=v8_root();q=v8_request(input_file);
if nargin<2
 assert(~strcmp(q.operation,'capabilities'),'V8:Request','Supply response path for capabilities');
 output_file=fullfile(root,'results',q.run_id,'response.json');
end
assert(~isfile(output_file)&&~isfolder(output_file),'V8:Exists','Choose a new response path');
assert(~isappdata(0,'V8_API_CONTEXT'),'V8:Reentrant','Use independent MATLAB workers');
old=path;clean=onCleanup(@()restore(old));wall=tic;
result=struct('schema_version','2.0','interface_version','V8-JSON-FINAL-2.0','request',q, ...
 'execution_status','FINISHED','run_status',NaN,'scientific_verdict','INCONCLUSIVE', ...
 'param_source','demo','realPumpValidated',false,'outputs',struct(),'raw_fields_unfiltered',true, ...
 'threshold_comparison_executed',false,'formal_relation_feature_ready',false,'reason','');
try
 if strcmp(q.operation,'capabilities')
  result.capabilities=struct('healthy','Current QS preloaded healthy equilibrium; no structural vibration', ...
   'coast','Current QS coast, original step/save error gate; only modeled paths', ...
   'step3_fixture','Current preloaded contact-window coupled model; original convergence/guard checks', ...
   'case','Schema 3.0: coupled steady readings and actual complete-turn waveforms with explicit unavailable paths', ...
   'screening_implemented',false,'step5_run',false);
 else
  out=fullfile(root,'results',q.run_id);assert(~isfolder(out),'V8:Exists','Run ID already exists');mkdir(out);
  result.artifact_directory=out;v8_json_write(fullfile(out,'request.json'),q);
  setappdata(0,'V8_API_CONTEXT',struct('root',root,'reg',fullfile(root,'config'),'out',out));
  if strcmp(q.operation,'case')
   result=vs_case(root,q,result);
  elseif strcmp(q.operation,'step3_fixture')
   result.run_status='IN_PROGRESS';result=v8_fixture(root,root,out,q,result);
  else
   x=qs_config(root,q.op);route=struct('implemented',true,'coverage','可推导输出','reason','Healthy QS equilibrium/coast');
   if strcmp(q.operation,'coast')&&~strcmp(q.family,'healthy')
    [fault,route]=qs_fault(x,q.family);
   else,fault=x;end
   if ~route.implemented
    result.run_status='STRUCTURE_NOT_APPLICABLE';result.physical_result='NO_MODELED_PATH';result.reason=route.reason;
    result.outputs.t5_s=one(NaN,'s',false,false,route.reason,'event');
   else
    result.run_status='IN_PROGRESS';ti=tic;initial=qs_initial(x);result.initial_balance_wall_s=toc(ti);
    result.run_status='SUCCESS';result.scope='Quasistatic instantaneous bearing reactions; demo engineering approximation';
    result.outputs.speed_rpm=one(initial.state(1)*60/(2*pi),'rpm',true,true,result.scope,'state');
    result.outputs.flow_m3_s=one(initial.state(2),'m3/s',true,true,result.scope,'state');
    result.outputs.oil_temperature_C=one(initial.state(4),'degC',true,true,result.scope,'state');
    result.outputs.bearing_temperature_C=one(initial.state(3),'degC',true,true,result.scope,'state');
    result.outputs.fluid_temperature_C=one(initial.state(5),'degC',true,true,result.scope,'state');
    result.outputs.shaft_power_W=one(initial.load_W,'W',true,true,result.scope,'derived');
    result.outputs.t5_s=one(NaN,'s',true,false,'Coast not requested','event');
    result.outputs.housing_acceleration_Z=one(NaN,'m/s2',false,false,'Z direction not implemented','state');
    save(fullfile(out,'initial.mat'),'x','initial','-v7');
    result.coverage_class=route.coverage;
    if strcmp(q.operation,'coast')
     raw=qs_case(fault,initial,'nominal');result.run_status=raw.run_status;result.reason=raw.reason;
     if raw.reached_t5
      d=load(raw.raw_file,'tr');step=max(diff(d.tr.mesh_s))/2;
      assert(isfinite(step)&&step>0,'V8:Numeric','Cannot determine independent refined step');
      qs_case(fault,initial,'step_refined',step,1);qs_case(fault,initial,'save_refined',2,.5);
      result.numerical_gate=qs_numeric(out,'nominal','step_refined','save_refined');
     end
     result.outputs.t5_s=one(raw.t5_s,'s',true,raw.reached_t5,raw.reason,'event');
     result.outputs.t5_s.coverage_class=route.coverage;
     result.raw_record=raw;result.raw_source=raw.raw_file;result.dynamic_loads_modeled=false;
    end
   end
  end
 end
catch e
 result.execution_status='FAILED';result.error_id=e.identifier;result.reason=e.message;
 result.error_stack=getReport(e,'extended','hyperlinks','off');
 if any(strcmp(result.run_status,{'IN_PROGRESS','SUCCESS'}))
  if any(startsWith(e.identifier,{'QS:InitialDomain','QS:SKF','QS:Thermal','QS:Reference','QS:Initial'}))
   result.run_status='PARAMETER_OUT_OF_RANGE';
  else,result.run_status='SOLVER_FAILED';end
 end
 % An unqualified current result must never leak as a trusted numerical value.
 if strcmp(q.operation,'case')
  result.schema_version='3.0';result.interface_version='V8-JSON-CASE-3.0';
  [result.outputs,result.steady_state]=vs_outputs([],e.message); result.slow_variables=vs_empty_slow();
 else
  result.outputs=struct('unavailable',one(NaN,'not_applicable',false,false,e.message,'unavailable'));
 end
end
result.outputs=v8_normalize_outputs(result.outputs);result.wall_s=toc(wall);
parent=fileparts(output_file);if ~isempty(parent)&&~isfolder(parent),mkdir(parent);end
v8_json_write(output_file,result);
end
function a=one(v,u,implemented,valid,reason,kind)
if ~implemented||~valid,v=NaN;end
a=struct('value',v,'unit',u,'path_implemented',implemented,'in_valid_range',valid, ...
 'range_reason',reason,'param_source','demo','validated_aspects',{{}},'evidence',NaN, ...
 'value_kind',kind,'branch','quasistatic_preload','realPumpValidated',false, ...
 'formal_relation_feature_ready',false);
end
function restore(old)
if isappdata(0,'V8_API_CONTEXT'),rmappdata(0,'V8_API_CONTEXT');end
path(old);
end

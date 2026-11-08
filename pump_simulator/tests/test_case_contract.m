function result=test_case_contract()
root=fileparts(fileparts(mfilename('fullpath')));if isfolder(fullfile(root,'src'))&&~isfolder(fullfile(root,'config','healthy_seeds')),root=fullfile(fileparts(fileparts(root)),'deliverables','PumpSimulator_V8_Steady_Candidate');end
addpath(fullfile(root,'src'));passed=0;
q=struct('schema_version','3.0','operation','case','run_id','unit_case','fault_type','healthy','severity',0,'variant','primary','op',5,'ambient_C',25);
r=vc_request(q,root);check(strcmp(r.scenario_id,'NOM'));
for pair={{'op',0},{'op',10},{'op',1.5},{'severity',1},{'ambient_C',20},{'run_id','../x'},{'scenario_id','OA01'},{'variant','wear_ring'},{'arbitrary_K',2},{'schema_version','2.0'}}
 p=pair{1};bad=q;bad.(p{1})=p{2};throws(@()vc_request(bad,root));
end
for row={'NOM','PB01','PB44'}
 good=q;good.scenario_id=row{1};a=vc_request(good,root);[parent,theta,family]=vc_parameters(root,a);
 check(strcmp(family,'unbalance'));check(parent.scenario.ambient_C==25&&parent.scenario.inlet_C==25);check(numel(fieldnames(theta))==40);
 check(parent.resolved_config.step2.factors(1)==1); % no multiplier cancellation in healthy loss calibration
end
[o,s]=vs_outputs([],'test failure');check(numel(fieldnames(o))==10);check(strcmp(s.source,'unavailable'));slow=vs_empty_slow();check(isempty(slow.time_s)&&isempty(fieldnames(slow.values)));
for name=fieldnames(o)'
 for item=fieldnames(o.(name{1}))'
  a=o.(name{1}).(item{1});check(isnan(a.value));check(isempty(a.validated_aspects));check(~a.realPumpValidated);check(strcmp(a.param_source,'demo'));
 end
end
check(~o.oil_debris.ferromagnetic_concentration_mg_L.path_implemented);check(~o.vibration.housing_z.path_implemented);
check(o.vibration.housing_y_ac_rms.path_implemented&&~o.vibration.housing_y_ac_rms.in_valid_range);
for key=fieldnames(o.length_measurement)',check(o.length_measurement.(key{1}).definition_dependent);end
z=o;z.vibration.housing_z.value=0;z=v8_normalize_outputs(z);check(isnan(z.vibration.housing_z.value));
% Both null and retained input echo behavior remain explicit, without evidence promotion.
z=struct('a',struct('b',struct('value',3,'path_implemented',true,'in_valid_range',true,'evidence',[],'value_kind','input_echo')));
z=v8_normalize_outputs(z);check(z.a.b.value==3&&strcmp(z.a.b.value_kind,'input_echo')&&isnan(z.a.b.evidence));
[par,t]=vc_parameters(root,r);ref=jsondecode(fileread(fullfile(root,'config','healthy_operating.json')));
c=vc_structure(root,par,t,5,'unbalance',0,ref.OP05);old=s3_config(root,5,'unbalance',0,ref.OP05);
check(isequaln(c.structure,old.structure));check(isequaln(c.bearing,old.bearing));
encoded=jsondecode('{"1x_peak":{"Z_upper":4},"2x_peak":{"Z_upper":7}}');check(encoded.(matlab.lang.makeValidName('1x_peak')).Z_upper==4&&encoded.(matlab.lang.makeValidName('2x_peak')).Z_upper==7);
leaf=struct('value',NaN,'unit','m/s2','path_implemented',false,'in_valid_range',false,'evidence',NaN);wv=struct('acceleration',struct('x',leaf,'y',leaf,'z',leaf),'displacement',struct('relative_x',leaf,'relative_y',leaf,'rotor_axial',leaf));tmp=[tempname '.json'];cleanup=onCleanup(@()delete(tmp));v8_json_write(tmp,wv);wv=vs_read_waveforms(tmp);check(isnan(wv.acceleration.z.value));check(isnan(wv.displacement.relative_y.value));check(contains(jsonencode(wv),'"value":null'));
pr=tempname;mkdir(pr);mkdir(fullfile(pr,'src'));mkdir(fullfile(pr,'src','python'));mkdir(fullfile(pr,'out'));pc=onCleanup(@()rmdir(pr,'s'));fid=fopen(fullfile(pr,'src','tiny.m'),'w');fprintf(fid,'function y=tiny(),y=1;end');fclose(fid);v8_json_write(fullfile(pr,'out','request.json'),q);pv=vc_provenance(pr,fullfile(pr,'out'));check(numel(pv.files)==2);check(all(cellfun(@numel,{pv.files.sha256})==64));check(~pv.realPumpValidated);
result=struct('tests',passed,'passed',passed,'nonzero_fault_simulations',0);
 function check(v),assert(v,'VC:Test','Case contract assertion');passed=passed+1;end
 function throws(fn),ok=false;try,fn();catch,ok=true;end;check(ok);end
end

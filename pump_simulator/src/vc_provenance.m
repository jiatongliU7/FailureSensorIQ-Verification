function a=vc_provenance(root,out)
% Only exact artifacts that exist in this run can be cited as evidence.
a=struct('param_source','demo','realPumpValidated',false,'external_validation_added',false, ...
 'has_known_constraint_exception',false,'guard_receipts',{{}},'files',struct('path',{},'sha256',{}));
files=dir(fullfile(out,'*.gate.json'));
for k=1:numel(files)
 p=fullfile(out,files(k).name);g=jsondecode(fileread(p));a.has_known_constraint_exception=a.has_known_constraint_exception||g.known_exception;
 a.guard_receipts{end+1}=files(k).name;
end
paths=[dir(fullfile(root,'src','*.m'));dir(fullfile(root,'src','python','*.py'))];
extra={fullfile(out,'request.json'),fullfile(out,'resolved_case.json'),fullfile(out,'healthy_initial.mat')};
for k=1:numel(paths),extra{end+1}=fullfile(paths(k).folder,paths(k).name);end
for k=1:numel(extra)
 if ~isfile(extra{k}),continue;end
 a.files(end+1)=struct('path',strrep(extra{k},[root filesep],''),'sha256',p6_file_sha256(extra{k}));
end
end

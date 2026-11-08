function w=vs_read_waveforms(file)
% jsondecode maps scalar null to []; restore trusted null semantics before re-encoding.
w=jsondecode(fileread(file));groups={'acceleration','displacement'};names={{'x','y','z'},{'relative_x','relative_y','rotor_axial'}};
for j=1:2
 for k=1:numel(names{j})
  n=names{j}{k};a=w.(groups{j}).(n);if ~a.path_implemented||~a.in_valid_range,a.value=NaN;end
  if isempty(a.evidence),a.evidence=NaN;end;w.(groups{j}).(n)=a;
 end
end
end

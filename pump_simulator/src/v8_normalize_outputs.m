function outputs=v8_normalize_outputs(outputs)
% Public metadata adapter only. Original model structs/raw files are untouched.
for names=fieldnames(outputs)'
 name=names{1};a=outputs.(name);
 if ~isfield(a,'value'),outputs.(name)=v8_normalize_outputs(a);continue;end
 if ~isfield(a,'range_reason')
  if isfield(a,'reason'),a.range_reason=a.reason;else,a.range_reason='No range explanation supplied by backend';end
 end
 if isempty(a.evidence),a.evidence=NaN;end
 if ~a.path_implemented||~a.in_valid_range,a.value=NaN;end
 outputs.(name)=a;
end
end

function g=s312_guard(a)
% User-approved exception classification. Original analysis is never edited.
budget=1e-5;cap=2*budget;
g=struct('accepted',false,'known_exception',false,'original_budget_pass',false, ...
 'original_budget_N',budget,'exception_ceiling_N',cap,'peak_N',NaN, ...
 'budget_ratio',NaN,'label','STOP','reason','Missing or malformed analysis');
needed={'geometry_pass','modal_pass','outer_force_balance_max_N','accepted_Newton_force_balance_max_N', ...
 'force_balance_pass','accepted_Newton_force_balance_pass','physical_guard_pass'};
if ~all(isfield(a,needed)),return;end
f=[a.outer_force_balance_max_N,a.accepted_Newton_force_balance_max_N];
if numel(f)~=2||any(~isfinite(f))||any(f<0),return;end
g.peak_N=max(f);g.budget_ratio=g.peak_N/budget;
if ~isequal(a.geometry_pass,true)||~isequal(a.modal_pass,true)
 g.reason='Non-constraint geometry/modal guard failed; exception forbidden';return
end
original=all(f<=budget);
if ~isequal(a.force_balance_pass,f(1)<=budget)||~isequal(a.accepted_Newton_force_balance_pass,f(2)<=budget)||~isequal(a.physical_guard_pass,original)
 g.reason='Analysis flags inconsistent; exception cannot hide an unknown failure';return
end
g.original_budget_pass=original;
if original
 g.accepted=true;g.label='ORIGINAL_BUDGET_PASS';g.reason='Original constraint budget satisfied';
elseif g.peak_N<=cap
 g.accepted=true;g.known_exception=true;g.label='轻微超限、已知例外';
 g.reason='Explicit user authorization: constraint residual >1e-5 and <=2e-5 N; original numerical check remains failed';
else
 g.reason='Constraint residual exceeds 2 times the original budget';
end
end

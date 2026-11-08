function a=vs_phase_add(a,b)
for n=fieldnames(a)',if isfield(b,n{1})&&isfinite(b.(n{1})),a.(n{1})=a.(n{1})+b.(n{1});end,end
end

function c=gp_config(root,op,Fp)
if nargin<3,Fp=300;end
assert(any(Fp==[200 300 400]),'GP:Preregistered','Only registered nonzero preloads');
c=ga_config(root,op);c.version='V8-S3-G01-PRELOAD-v1.0';
c.preload=struct('N',Fp,'direction','toward_suction','param_source','demo','outer_mass_kg',0,'assembly_verified',false);
c.sim.solver='ode15i';c.sim.absTol=[repmat(1e-14,9,1);repmat(1e-11,9,1);1e-14];
end

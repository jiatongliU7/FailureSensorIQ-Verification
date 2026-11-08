function x=qs_config(root,op)
f=fullfile(root,'config/healthy_seeds',sprintf('R2-OP%02d_steady_1.0.mat',op));d=load(f,'r');
x=struct('c',d.r.resolved_config,'b',d.r.resolved_config.step2,'s',d.r.scenario,'op',op, ...
 'preload_N',300,'lambda',1,'removed_mass_kg',0,'removed_J_kg_m2',0,'gap_m',.5e-6,'family','healthy','level',0,'alpha',0,'p',2,'inertia','nominal');
x.s.experiment='coast';x.s.diagnostic_instantaneous=true;
x.b.factors=[1 1];x.b.suter.radial_factor=1;x.b.suter.WH_delta=0;x.b.suter.WM_delta=0;x.b.extension.power_factor=1;x.b.extension.beta0=.8;
end

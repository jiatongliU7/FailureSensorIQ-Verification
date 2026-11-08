function [x,path]=qs_fault(x,family)
x.family=family;x.level=3;path=struct('implemented',false,'coverage','未覆盖','reason','Dynamic-load contribution not modeled by approved QS reaction balance');
switch family
 case 'blade'
  ell=.004;R=.1;x.lambda=sqrt((5*R^2+(R-ell)^2)/(6*R^2));
  x.removed_mass_kg=7800*.02*.003*ell;rc=R-ell/2;
  x.removed_J_kg_m2=x.removed_mass_kg*(rc^2+(ell^2+.003^2)/12);
  path=struct('implemented',true,'coverage','可推导输出','reason','QS hydraulic trimming, mass and inertia; unbalance contribution absent');
 case 'face'
  x.gap_m=6e-6;path=struct('implemented',true,'coverage','机制代理','reason','Film friction only; transient external leakage network port absent');
 case 'bearing_wear',path.reason='No clearance-to-friction law under prescribed QS forces; contact redistribution not modeled';
end
end

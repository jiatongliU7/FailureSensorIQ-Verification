function [T,d]=p822_steady(b,z,h,base,slope,loss,lim)
% B is the bearing heat extracted from the catalogue residual. The
% three-node thermal balance gives all temperatures as base+slope*B.
% Isolate discontinuities where an individual multiplier switches to one.
T=[];F=abs(h.signed_reaction);w=z(1);n=w*60/(2*pi);
bounds=[0 loss];cuts=[];nodes=b.oil.temperature_C(:);vis=b.oil.viscosity_cSt(:);
inv=@(nu)interp1(log(flip(vis)),flip(nodes),log(nu),'linear',NaN);
for j=1:2
    x=b.bearings(j);dm=(x.d_mm+x.D_mm)/2;
    nu1=45000*n^(-.83)/sqrt(dm);if n>=1000,nu1=4500/sqrt(n*dm);end
    upperT=inv(max(min(vis),max(2,b.kappa_floor*nu1)));
    if isfield(b,'extension'),upperT=inv(max(min(vis),2));end
    lowerT=inv(min(500,max(vis)));
    bounds=[max(bounds(1),(lowerT-base(2))/slope(2)),min(bounds(2),(upperT-base(2))/slope(2))];
    switchNu=(F/(1000*x.kr*(dm/100)^2))^1.5*1000/n;
    cuts(end+1)=(inv(switchNu)-base(2))/slope(2); %#ok<AGROW>
end
if isfield(b,'extension'),cuts=[];end % warning boundaries do not change friction
for j=1:3
    limits=[lim.minTemperature_C, maxTemp(j)];u=sort((limits-base(j))/slope(j));
    bounds=[max(bounds(1),u(1)),min(bounds(2),u(2))];
end
d=struct('reason','NO_MATCHED_ROOT_WITHIN_OTHER_GUARDS','roots_W',[],'heat_domain_W',bounds,'valid_trials',0,'total_trials',0);
d.envelope=p822_envelope(b,z,h,base,slope,bounds,cuts);
if ~all(isfinite(bounds)) || bounds(2)<=bounds(1),return;end
cuts=unique([bounds,cuts(cuts>bounds(1) & cuts<bounds(2))]);
% Include exact switches, and never solve across a jump.
roots=[];
for q=cuts
    v=balance(q);if isfinite(v) && abs(v)<1e-9,roots(end+1)=q;end %#ok<AGROW>
end
for k=1:numel(cuts)-1
    inset=min(1e-7,(cuts(k+1)-cuts(k))/4);
    grid=linspace(cuts(k)+inset,cuts(k+1)-inset,9);
    vals=arrayfun(@balance,grid);
    for i=1:numel(grid)-1
        if isfinite(vals(i)) && isfinite(vals(i+1)) && vals(i)*vals(i+1)<=0
            q=fzero(@balance,grid(i:i+1));
            if abs(balance(q))<1e-7,roots(end+1)=q;end %#ok<AGROW>
        end
    end
end
roots=sort(roots);if ~isempty(roots),roots=roots([true,diff(roots)>1e-6]);end
d.roots_W=roots;
if isscalar(roots),T=base+slope*roots;d.reason='MATCHED_ENGINEERING_ESTIMATE';
elseif numel(roots)>1,d.reason='MULTIPLE_MATCHED_STEADY_ROOTS';end
    function err=balance(B)
        d.total_trials=d.total_trials+1;temps=base+slope*B;
        if min(temps)<=lim.minTemperature_C || any(temps>=[lim.maxBearing_C;lim.maxOil_C;lim.maxFluid_C])
            err=NaN;return
        end
        a=p82_station(b,temps(2),w,h);err=B-a.bearing_W;
        d.valid_trials=d.valid_trials+double(isfinite(err));
    end
    function val=maxTemp(idx)
        vals=[lim.maxBearing_C,lim.maxOil_C,lim.maxFluid_C];val=vals(idx);
    end
end

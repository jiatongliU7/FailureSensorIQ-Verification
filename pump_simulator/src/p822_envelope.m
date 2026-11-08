function env=p822_envelope(b,z,h,base,slope,bounds,cuts)
% Enclose all steady roots for two independently uncertain station losses.
% For each temperature cell use monotone factor bounds on SKF component
% powers; never infer a continuum bound from a handful of simulated corners.
env=struct('oil_outer_C',[NaN NaN],'whole_factor_rectangle_bracketed',false, ...
    'cell_width_K',NaN,'budget_lower_W',NaN,'method','interval enclosure of admissible steady roots');
if ~all(isfinite(bounds)) || bounds(2)<=bounds(1),return;end
w=z(1);n=w*60/(2*pi);F=abs(h.signed_reaction);
edges=base(2)+slope(2)*bounds;
switches=base(2)+slope(2)*cuts(isfinite(cuts));
switches=switches(switches>edges(1) & switches<edges(2));
N=ceil(diff(edges)/b.low_load.bound_width_K);
nodes=unique([linspace(edges(1),edges(2),N+1),switches]);
v=exp(interp1(b.oil.temperature_C,log(b.oil.viscosity_cSt),nodes));
lo=v(2:end);hi=v(1:end-1);minW=zeros(size(lo));maxW=minW;
positive_slope_bound=0;rolling_decreases_with_T=true;
for j=1:2
    x=b.bearings(j);dm=(x.d_mm+x.D_mm)/2;
    a=p821_combined(b,j,F,(j==1)*h.axial.toward_suction_N);
    if isfield(b,'extension')
        logSlope=max(abs(diff(log(b.oil.viscosity_cSt(:)))./diff(b.oil.temperature_C(:))));
        % z*exp(-z)<=1/e bounds sliding dP/dT globally. Rolling has
        % dlog(Mrr)/dlog(nu)=.6-.64*A/(1+A)>0 when A<15.
        positive_slope_bound=positive_slope_bound+1.5*.001*w*a.Gsl*.07*1.4/exp(1)*logSlope;
        rolling_decreases_with_T=rolling_decreases_with_T && ...
            1.84e-9*(n*dm)^1.28*max(v)^.64<15 && b.oil_surface_mm>=-dm/2;
    end
    oilH=b.oil_surface_mm+(x.D_mm+x.D1_proxy_mm)/4;
    fish=@(nu)1./(1+1.84e-9*(n*dm)^1.28.*nu.^.64);
    lossOfSupply=0;
    if b.oil_surface_mm < -dm/2
        lossOfSupply=3e-8*n*(x.d_mm+x.D_mm)*sqrt(3.1/(2*(x.D_mm-x.d_mm)));
    end
    reduce=@(nu)fish(nu).*exp(-lossOfSupply*nu);
    mu=@(nu).05+.07*exp(-2.6e-8*(nu*n).^1.4*dm);
    % At fixed immersion Mdrag = constant + viscosity coefficient * nu^1.379.
    v0=min(lo);v1=max(hi);
    m0=p821_drag(b,x,n,v0,oilH);m1=p821_drag(b,x,n,v1,oilH);
    drag=@(nu)m0+(m1-m0)*(nu.^1.379-v0^1.379)/(v1^1.379-v0^1.379);
    pair=@(vPower,vReduction).001*w*(a.Grr*(n*vPower).^.6.*reduce(vReduction)+a.Gsl*mu(vReduction)+drag(vPower));
    mayWarn=1000*x.kr*(hi*n/1000).^(2/3)*(dm/100)^2>=F*(1-1e-12);
    if isfield(b,'extension'),mayWarn=true(size(mayWarn));end
    minW=minW+(1-.5*mayWarn).*pair(lo,hi);
    maxW=maxW+(1+.5*mayWarn).*pair(hi,lo);
end
q=(nodes-base(2))/slope(2);
keep=q(1:end-1)<=maxW+1e-9 & q(2:end)>=minW-1e-9;
if ~any(keep),return;end
i=find(keep,1);j=find(keep,1,'last');
env.oil_outer_C=nodes([i j+1]);env.cell_width_K=max(diff(nodes));
% A common continuous bracket guarantees existence for every pair when
% both sides exclude roots with opposite residual signs. Crossings are not
% promoted to full coverage solely because all four corners have a root.
separated=~any(switches>=nodes(i) & switches<=nodes(j+1));
straddles=i>1 && j<numel(keep) && q(i)<minW(i-1) && q(j+1)>maxW(j+1);
B=q([i j+1]);Tf=base(3)+slope(3)*B;
seals=arrayfun(@(t)p3_seal(h.pout-b.V3.seal.backPressure_Pa,t,w,b.V3.seal.healthyGap_m,b.V3),Tf);
env.budget_lower_W=h.P-h.water-max(B)-max([seals.filmHeat_W]);
env.whole_factor_rectangle_bracketed=separated && straddles && env.budget_lower_W>0 && ...
    all([seals.radialReynolds]<b.V3.seal.maximumRadialReynolds) && all([seals.gapRatio]<b.V3.seal.maximumGapRatio);
if isfield(b,'extension')
    env.residual_slope_lower_W_K=1/slope(2)-positive_slope_bound;
    env.unique_root_all_factors=rolling_decreases_with_T && env.residual_slope_lower_W_K>0;
    env.whole_factor_rectangle_bracketed=env.whole_factor_rectangle_bracketed && env.unique_root_all_factors;
    env.factor_scope='shared all-friction multiplier in [0.5,1.5]';
end
end

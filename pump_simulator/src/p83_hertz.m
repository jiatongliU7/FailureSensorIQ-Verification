function a=p83_hertz(Dw,Dp,fi,fo,E,nu)
%P83_HERTZ Elliptical Hertz contacts, SI; no fitted stiffness multiplier.
% NASA TM81691 pp7-8 Eqs3.8-3.16 (Harris formulation), p12 Eq3.32.
% Eprime=2*Ered. Exact elliptic integrals, not the approximate curve fits.
% alpha0=0, outer race fixed; fi/fo are groove radius / ball diameter.
assert(all(isfinite([Dw Dp fi fo E nu])) && Dw>0 && Dp>Dw && ...
    fi>.5 && fo>.5 && E>0 && nu>=0 && nu<.5,'P83:Geometry','Invalid Hertz geometry/material');
a=struct('Dw_m',Dw,'Dp_m',Dp,'fi',fi,'fo',fo,'E_Pa',E,'nu',nu, ...
    'Ered_Pa',E/(2*(1-nu^2)),'Eprime_Pa',E/(1-nu^2));
a.inner=contact(2/Dw+2/(Dp-Dw),2/Dw-1/(fi*Dw),a.Eprime_Pa);
a.outer=contact(2/Dw-2/(Dp+Dw),2/Dw-1/(fo*Dw),a.Eprime_Pa);
a.inner.groove_radius_m=fi*Dw;a.outer.groove_radius_m=fo*Dw;
a.inner.rolling_radius_m=(Dp-Dw)/2;a.outer.rolling_radius_m=-(Dp+Dw)/2;
a.combined_N_m_1p5=(a.inner.K_N_m_1p5^(-2/3)+a.outer.K_N_m_1p5^(-2/3))^(-3/2);
a.ratio_to_legacy=a.combined_N_m_1p5/1e9;
a.value_kind='derived_from_input';a.param_source='demo';
end

function o=contact(cx,cy,Ep)
rho=cx+cy;F=abs(cx-cy)/rho;
assert(min(cx,cy)>0 && F<1,'P83:Geometry','Non-elliptical Hertz contact');
if F<1e-12,k=1;K=pi/2;EE=pi/2;
else
    k=fzero(@(x)residual(x,F),[1.00001 1000],optimset('TolX',1e-12));
    [K,EE]=ellipke(1-1/k^2);
end
kh=pi*k*Ep*sqrt(EE/(4.5*rho*K^3));
ds=2*K/pi*(pi/(2*k^2*EE))^(1/3);
o=struct('curvature_roll_1_m',cx,'curvature_groove_1_m',cy,'sum_curvature_1_m',rho, ...
    'curvature_difference',F,'ellipticity',k,'elliptic_K',K,'elliptic_E',EE, ...
    'dimensionless_approach',ds,'K_N_m_1p5',kh, ...
    'delta_at_1N_m',kh^(-2/3),'a_at_1N_m',(6*k^2*EE/(pi*Ep*rho))^(1/3), ...
    'b_at_1N_m',(6*EE/(pi*k*Ep*rho))^(1/3));
end

function y=residual(k,F)
[K,EE]=ellipke(1-1/k^2);
y=((k^2+1)*EE-2*K)/((k^2-1)*EE)-F;
end

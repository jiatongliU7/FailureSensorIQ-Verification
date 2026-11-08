function r=vc_ring(dp,T,w,gap,rho,factor)
% Same Gulich branch; fixed scenario multiplier applies to TOTAL loss coefficient.
if factor==1,r=s3_ring(dp,T,w,gap,rho);return;end
mu=p3_water_mu(T+273.15,rho);D=.05;L=.005;epsr=1e-6;zeta=1.1;
assert(dp>0&&gap>0,'VC:Ring','Invalid pressure/clearance');
fr=@(u).31/log10(.135*epsr/gap+6.5/(2*gap*u*rho/mu))^2*(1+.19*(abs(w)*D/(2*u))^2)^.375;
v=fzero(@(u)factor*(zeta+fr(u)*L/(2*gap))*u*u/2-dp/rho,[1e-8 sqrt(2*dp/rho/(factor*zeta))]);
Re=2*gap*v*rho/mu;r=struct('Q_m3_s',pi*D*gap*v,'velocity_m_s',v,'Re',Re,'Reu',abs(w)*D*gap*rho/mu, ...
 'lambda',fr(v),'loss_W',pi*D*gap*v*dp,'domain_pass',Re>=4000,'minimum_Re',4000,'gap_m',gap,'dp_Pa',dp,'param_source','demo','loss_factor',factor);
end

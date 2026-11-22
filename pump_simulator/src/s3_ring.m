function r=s3_ring(dp,T,w,gap,rho)
% Registered Gulich turbulent annular-clearance branch. No fitted discharge coefficient.
if nargin<5,rho=998;end
mu=p3_water_mu(T+273.15,rho);D=.05;L=.005;epsr=1e-6;zeta=1.1;
assert(dp>0&&gap>0,'S3:Ring','Reverse/zero pressure or nonpositive clearance');
v=fzero(@residual,[1e-8 sqrt(2*dp/rho/zeta)]);
Re=2*gap*v*rho/mu;Reu=abs(w)*D/2*2*gap*rho/mu;lambda=friction(v);
r=struct('Q_m3_s',pi*D*gap*v,'velocity_m_s',v,'Re',Re,'Reu',Reu,'lambda',lambda, ...
 'loss_W',pi*D*gap*v*dp,'domain_pass',Re>=4000,'minimum_Re',4000,'gap_m',gap,'dp_Pa',dp,'param_source','demo');
 function f=friction(u)
  re=2*gap*u*rho/mu;reu=abs(w)*D/2*2*gap*rho/mu;
  f=.31/log10(.135*epsr/gap+6.5/re)^2*(1+.19*(reu/re)^2)^.375;
 end
 function e=residual(u),e=(zeta+friction(u)*L/(2*gap))*u*u/2-dp/rho;end
end

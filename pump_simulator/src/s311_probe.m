function [sol,probe]=s311_probe(fun,tspan,y0,yp0,opts)
% Nonintrusive ode15i Newton-derivative audit, MATLAB R2026b.
% OutputFcn sees accepted y AFTER the last Newton correction. Record the last
% residual input; reconstruct that correction using ode15i's lcf(k)/h.
% No projection, additional residual evaluation, or changes to solver steps.
n=0;capacity=1048576;last=zeros(3,1);logdata=zeros(3,capacity);
opts=odeset(opts,'OutputFcn',@capture,'Refine',1);
sol=ode15i(@observed,tspan,y0,yp0,opts);
assert(n==numel(sol.x)-1,'S311:Probe','Output callback/node mismatch');
assert(isequal(logdata(1,1:n),sol.x(2:end)),'S311:Probe','Residual time mismatch');
coef=[1 3/2 11/6 25/12 137/60];alpha=coef(double(sol.idata.kvec(2:end)))./diff(sol.x);
v=[yp0(end),logdata(3,1:n)+alpha.*(sol.y(end,2:end)-logdata(2,1:n))];
probe=struct('node_derivative',v,'last_residual_coordinate',logdata(2,1:n), ...
 'last_residual_derivative',logdata(3,1:n),'method','last Newton input plus lcf(k)/h times accepted correction', ...
 'final_derivative_difference',v(end-1)-sol.extdata.ypfinal(end));
assert(abs(probe.final_derivative_difference)<=1e-10,'S311:Probe','Penultimate internal derivative reconstruction mismatch');
 function r=observed(t,y,yp)
  last=[t;y(end);yp(end)];r=fun(t,y,yp);
 end
 function stop=capture(t,~,flag)
  stop=false;if ~isempty(flag),return;end
  assert(isscalar(t)&&last(1)==t,'S311:Probe','Expected one accepted node');
  n=n+1;if n>capacity,capacity=capacity+1048576;logdata(:,capacity)=0;end
  logdata(:,n)=last;
 end
end

function [Y,D]=gp_sample(sol,tq)
% Vectorized evaluation of the SAME ode15i local Lagrange polynomial.
% Does not re-integrate or filter. Audited against MATLAB deval separately.
assert(strcmp(sol.solver,'ode15i'));tq=tq(:)';assert(all(tq>=sol.x(1)&tq<=sol.x(end)));
Y=zeros(size(sol.y,1),numel(tq));D=Y;
for start=1:8192:numel(tq)
 ids=start:min(start+8191,numel(tq));tt=tq(ids);bottom=discretize(tt,sol.x);order=sol.idata.kvec(bottom+1);
 for ordervalue=unique(order)
  k=double(ordervalue);
  ix=find(order==k);globalix=ids(ix);lo=bottom(ix);q=tt(ix)';
  nodes=lo(:)+(1:-1:1-k);times=sol.x(nodes);m=k+1;
  L=ones(length(ix),m);dL=zeros(length(ix),m);
  for j=1:m
   for i=1:m
    if i==j,continue;end
    divisor=times(:,j)-times(:,i);a=(q-times(:,i))./divisor;
    dL(:,j)=dL(:,j).*a+L(:,j)./divisor;L(:,j)=L(:,j).*a;
   end
  end
  for j=1:m
   yy=sol.y(:,nodes(:,j));Y(:,globalix)=Y(:,globalix)+yy.*L(:,j)';D(:,globalix)=D(:,globalix)+yy.*dL(:,j)';
  end
  exact=q==sol.x(lo)';Y(:,globalix(exact))=sol.y(:,lo(exact));
  atEnd=q==sol.x(end);if any(atEnd),Y(:,globalix(atEnd))=repmat(sol.y(:,end),1,sum(atEnd));end
 end
end
end

function a=qs_npshr(table,Q,w,alpha,p,Ha)
r=w/(2900*2*pi/60);q=3600*Q/r;lo=max(0,q-.2);hi=q+.2;
a=struct('upper_m',NaN,'margin_m',NaN,'available',false,'reason','NPSHR_REFERENCE_UNAVAILABLE','qeq_m3_h',q,'alpha',alpha,'p',p);
if hi>72,return;end
x=unique([lo;hi;table(table(:,1)>=lo&table(:,1)<=hi,1)]);low=x<30;y=zeros(size(x));
y(low)=1.8*(1+alpha*(1-x(low)/30).^2);y(~low)=interp1(table(:,1),table(:,2),x(~low),'linear');
a.upper_m=r^p*max(y)+.2;a.margin_m=Ha-a.upper_m;a.available=true;
if a.margin_m>=1,a.reason='PASS';else,a.reason='NPSH_MARGIN_BELOW_1M';end
end

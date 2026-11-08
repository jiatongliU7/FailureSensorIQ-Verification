function [Jy,Jyp]=s3_jacobian(t,y,yp,c,s)
[K,C]=s3_tangent(t,[y(1:9);y(19)],[y(10:18);yp(19)],c,s);
Jy=zeros(19);Jyp=zeros(19);Jy(1:9,10:18)=-eye(9);Jyp(1:18,1:18)=eye(18);
Jy(10:18,[1:9 19])=s.M9\K(1:9,:);Jy(10:18,10:18)=s.M9\C(1:9,1:9);
Jyp(10:18,19)=s.M9\C(1:9,10);Jy(19,[1:9 19])=K(10,:);
Jy(19,10:18)=C(10,1:9);Jyp(19,19)=C(10,10);
end

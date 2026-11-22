function [h,hdot,effectiveDepth]=s3_defect_profile(angle,wc,c,j)
% Same registered raised-cosine radial depression, sagitta capped.
h=zeros(size(angle));hdot=h;effectiveDepth=0;
if j~=c.damage.bearingIndex || c.damage.depth_m==0 || c.damage.width_m==0,return;end
p=c.bearing(j);raceRadius=(p.pitchDiameter_m+p.ballDiameter_m)/2;
assert(c.damage.width_m<p.ballDiameter_m,'S3:Defect','Sagitta domain');
width=2*asin(c.damage.width_m/(2*raceRadius));rb=p.ballDiameter_m/2;
effectiveDepth=min(c.damage.depth_m,rb-sqrt(rb^2-(c.damage.width_m/2)^2));
a=atan2(sin(angle-c.damage.centerAngle_rad),cos(angle-c.damage.centerAngle_rad));inside=abs(a)<width/2;
h(inside)=effectiveDepth/2*(1+cos(2*pi*a(inside)/width));
hdot(inside)=-effectiveDepth*pi/width*sin(2*pi*a(inside)/width)*wc;
end

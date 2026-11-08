function b=p83_bearing(t,relative,relativeVelocity,c,index)
%P83_BEARING Hertz balls, rotating contact locations, localized outer race gap.
% Positive clearance is radial free travel; diametral clearance is twice this.
p=c.bearing(index);w=c.operating.speed_rad_s;
wc=.5*w*(1-p.ballDiameter_m/p.pitchDiameter_m*cos(p.contactAngle_rad));
angle=(0:p.ballCount-1)'*(2*pi/p.ballCount)+wc*t+p.cagePhase_rad(index);
n=[cos(angle) sin(angle)];ndot=wc*[-sin(angle) cos(angle)];
clearance=p.diametralClearance_m(index)/2+c.wear.radialIncrease_m(index);
h=zeros(p.ballCount,1);hdot=h;inside=false(size(h));effectiveDepth=0;
if index==c.damage.bearingIndex && c.damage.depth_m>0 && c.damage.width_m>0
 raceRadius=(p.pitchDiameter_m+p.ballDiameter_m)/2;
 widthAngle=2*asin(c.damage.width_m/(2*raceRadius));
 a=atan2(sin(angle-c.damage.centerAngle_rad),cos(angle-c.damage.centerAngle_rad));
 inside=abs(a)<widthAngle/2;
 ballRadius=p.ballDiameter_m/2;
 sagitta=ballRadius-sqrt(ballRadius^2-(c.damage.width_m/2)^2);
 effectiveDepth=min(c.damage.depth_m,sagitta);
 h(inside)=effectiveDepth/2*(1+cos(2*pi*a(inside)/widthAngle));
 hdot(inside)=-effectiveDepth*pi/widthAngle*sin(2*pi*a(inside)/widthAngle)*wc;
end
gap=n*relative(:)-clearance-h;delta=max(gap,0);
geometricRate=ndot*relative(:)-hdot;
deltaRate=n*relativeVelocity(:)+geometricRate;
elastic=p.hertz_N_m_1p5*delta.^1.5;
damper=p.compressionDamping_Ns_m_1p5*sqrt(delta).*max(deltaRate,0);
normal=elastic+damper;
b=struct('force_N',n'*normal,'normal_N',normal,'elastic_N',elastic,'deflection_m',delta, ...
 'gap_m',gap,'contactActive',delta>0,'defectPass',inside,'profileDepth_m',h, ...
 'effectiveDepth_m',effectiveDepth,'radialClearance_m',clearance, ...
 'potential_J',sum((2/5)*p.hertz_N_m_1p5*delta.^2.5), ...
 'dissipation_W',sum(damper.*deltaRate),'prescribedMotionPower_W',sum(normal.*geometricRate), ...
 'cageSpeed_rad_s',wc,'BPFO_Hz',p.ballCount*wc/(2*pi));
end

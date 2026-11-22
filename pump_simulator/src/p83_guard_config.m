function [c,parent]=p83_guard_config(root,op,d)
%P83_GUARD_CONFIG New pump contacts; use an accepted healthy parent only.
assert(ismember(op,d.healthy_guard.ops),'P83:GuardOP','Unregistered guard point');
parent=fullfile(root,'config','healthy_seeds',sprintf('R2-OP%02d_steady_1.0.mat',op));
a=load(parent,'r');r=a.r;h=r.release_audit.hydraulics;
c=jsondecode(fileread(fullfile(root,'protocol','V8-S1-v1.0','guard_pass2_input.json')));
c.version=d.version;c.name=sprintf('healthy_G01_OP%02d',op);
c.structure.supportStiffnessTotal_N_m=diag(double(r.resolved_config.installation.support.new_K_N_m));
c.structure.supportDampingTotal_Ns_m=diag(double(r.resolved_config.installation.support.new_C_Ns_m));
c.structure.rotorPolarInertia_kg_m2=r.resolved_config.installation.inertia.pump_polar_kg_m2;
c.operating.speed_rad_s=r.initial_state(1);c.operating.flow_m3_s=r.initial_state(2);
c.operating.temperatures_C=r.initial_state(3:5);c.operating.head_m=h.H;
% Parent signed_reaction already includes the rotor weight. Do not add it again.
c.operating.radialLoad_N=[0;2*h.signed_reaction];
c.operating.axialLoad_N=[h.axial.toward_suction_N;0];
c.operating.sourceVersion=r.version;c.operating.sourceRun=parent;
c.operating.frozen=true;c.operating.angularAcceleration_rad_s2=0;
c.unbalance.kg_m=d.healthy_guard.healthy_U_kg_m;c.unbalance.phase_rad=d.healthy_guard.phase_rad;
c.damage.depth_m=0;c.wear.radialIncrease_m=[0;0];
c.mount.stiffnessReduction=zeros(2);c.coupling.parallelOffset_m=[0;0];
c.coupling.angularOffset_rad=[0;0];c.impeller.geometricOffsetBody_m=[0;0];
template=c.bearing;c.bearing=repmat(template,1,2);
for j=1:2
    p=d.stations(j);kh=p83_hertz(p.ballDiameter_m,p.pitchDiameter_m,p.fi,p.fo,p.E_Pa,p.nu);
    assert(abs(kh.combined_N_m_1p5/p.hertz.combined_N_m_1p5-1)<1e-10,'P83:Hertz','Registered coefficient mismatch');
    b=template;b.ballCount=p.ballCount;b.ballDiameter_m=p.ballDiameter_m;
    b.pitchDiameter_m=p.pitchDiameter_m;b.boreDiameter_m=p.boreDiameter_m;
    b.contactAngle_rad=p.contactAngle_rad;
    b.diametralClearance_m=[d.stations.diametralClearance_m];
    b.hertz_N_m_1p5=kh.combined_N_m_1p5;
    b.compressionDamping_Ns_m_1p5=p.compressionDamping_Ns_m_1p5;
    c.bearing(j)=b;
end
c.sim.warmup_s=d.healthy_guard.warmup_s;c.window.duration_s=d.healthy_guard.window_s;
c.sim.relTol=d.healthy_guard.RelTol;c.sim.absTol=d.healthy_guard.AbsTol;
s=p83_matrices(c);fs=2^nextpow2(max(32768,20*s.frequencyBound_Hz));
c.window.sampleRate_Hz=fs;c.sim.maxStep_s=1/fs;
c.analysis.maximumFrequency_Hz=ceil(s.frequencyBound_Hz);
end

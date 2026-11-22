function [parent,theta,family]=vc_parameters(root,q)
a=jsondecode(fileread(fullfile(root,'protocol','V8-S1-v1.3','parameter_scenarios_45.json')));
row=a.scenarios(strcmp({a.scenarios.id},q.scenario_id));theta=row.values;
d=load(fullfile(root,'config','healthy_seeds',sprintf('R2-OP%02d_steady_1.0.mat',q.op)),'r');parent=d.r;
c=parent.resolved_config;b=c.step2;t=theta;
parent.scenario.ambient_C=q.ambient_C;parent.scenario.inlet_C=25;parent.scenario.experiment='coupled';
c.motor.Rr_ohm=c.motor.Rr_ohm*t.motor_Rr_factor;c.motor.Rs_ohm=c.motor.Rs_ohm*t.motor_Rs_factor;
c.motor.Xr_base_ohm=c.motor.Xr_base_ohm*t.motor_leakage_X_factor;c.motor.Xs_base_ohm=c.motor.Xs_base_ohm*t.motor_leakage_X_factor;
c.motor.viscous_Nms=c.motor.viscous_Nms*t.motor_mechanical_loss_factor;c.motor.J_pump_kg_m2=t.pump_polar_J_kg_m2;
cv=c.curve;oldQ=double(cv.flow_m3_s);oldH=double(cv.head_m);oldP=double(cv.pump_total_shaft_power_W);
cv.flow_m3_s=oldQ+t.curve_Q_offset_m3h/3600;cv.flow_m3_h=cv.flow_m3_s*3600;
cv.head_m=oldH+t.curve_H_offset_m;cv.pump_total_shaft_power_W=oldP+t.curve_P2_offset_W;
cv.efficiency_curve_fraction=cv.efficiency_curve_fraction.*(cv.flow_m3_s./oldQ).*(cv.head_m./oldH).*(oldP./cv.pump_total_shaft_power_W);
cv.nominal_BEP_m3_h=double(cv.nominal_BEP_m3_h)+t.curve_Q_offset_m3h;cv.domain_m3_h=double(cv.domain_m3_h)+t.curve_Q_offset_m3h;c.curve=cv;
c.protocol.modules.rotor.structure.rotorMass_kg=12*t.rotor_mass_factor;
c.protocol.modules.hydraulic.radial_force.K_coefficient=.36*t.radial_force_factor;
b.revision.axial.beta=t.axial_thrust_beta;b.oil.viscosity_cSt=b.oil.viscosity_cSt*t.oil_viscosity_factor;
b.oil_surface_mm=b.oil_surface_mm+50*(t.oil_volume_factor-1);
p=b.V3.thermal;p.G_bo_W_K=p.G_bo_W_K*t.thermal_Gbo_factor;
assert(t.thermal_Ws_W_K<p.G_bo_W_K,'VC:Thermal','Nonpositive composite conductance');
p.G_oa_W_K=1/(1/t.thermal_Ws_W_K-1/p.G_bo_W_K);
p.G_bf_W_K=p.G_bf_W_K*t.shaft_heat_conduction_factor;p.G_fa_W_K=p.G_fa_W_K*t.fluid_environment_G_factor;
p.bearingCapacity_J_K=p.bearingCapacity_J_K*t.thermal_capacity_factor;
p.oilCapacity_J_K=p.oilCapacity_J_K*t.thermal_capacity_factor*t.oil_volume_factor;p.fluidVolume_m3=p.fluidVolume_m3*t.thermal_capacity_factor;b.V3.thermal=p;
b.suter.WH_delta=t.suter_WH_offset;b.suter.WM_delta=t.suter_WM_offset;b.suter.radial_factor=t.radial_force_factor;
b.extension.power_factor=t.shutoff_power_factor;b.extension.beta0=t.shutoff_beta;
b.factors=[1 1];c.step2=b;parent.resolved_config=c;
names={'healthy','bearing_damage','bearing_wear','damaged_impeller','damaged_seals','eccentric_impeller','misalignment','mounting_fault','unbalance'};
backend={'unbalance','outer_defect','bearing_wear','blade','face','eccentric','parallel','mounting','unbalance'};
family=backend{strcmp(names,q.fault_type)};
if strcmp(q.variant,'wear_ring'),family='ring';elseif strcmp(q.variant,'angular_only'),family='angular';end
end

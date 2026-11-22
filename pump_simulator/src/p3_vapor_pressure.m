function p = p3_vapor_pressure(T_C)
%P3_VAPOR_PRESSURE IAPWS saturation-pressure auxiliary equation (1992).
T = T_C+273.15; theta = 1-T/647.096;
a = [-7.85951783 1.84408259 -11.7866497 22.6807411 -15.9618719 1.80122502];
p = 22.064e6*exp(647.096/T*sum(a.*theta.^[1 1.5 3 3.5 4 7.5]));
end

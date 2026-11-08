function a=p82_station(b,T,w,h)
% Explicit dispatch keeps the archived radial-only hydraulic record unchanged.
args={};if isfield(h,'axial'),args={h.axial.toward_suction_N};end
a=p82_bearing(b,T,w,abs(h.signed_reaction),args{:});
end

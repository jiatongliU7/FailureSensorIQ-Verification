function H=p6_point(station)
%P6_POINT Small-angle radial position: x+s*beta, y-s*alpha.
H=[1 0 0 station;0 1 -station 0];
end

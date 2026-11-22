function vc_json(file,x)
assert(~isfile(file),'VC:Immutable','Existing artifact');v8_json_write(file,x);
end

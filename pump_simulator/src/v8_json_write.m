function v8_json_write(file,value)
% Never replace a response or confuse NaN with a numerical zero.
assert(~isfile(file),'V8:Exists','Refusing to overwrite %s',file);
parent=fileparts(file);if isempty(parent),parent=pwd;elseif ~isfolder(parent),mkdir(parent);end
temp=[tempname(parent) '.json'];fid=fopen(temp,'w');assert(fid>=0,'V8:IO','Cannot open temporary file');
try,fwrite(fid,jsonencode(value,'PrettyPrint',true),'char');fwrite(fid,newline,'char');fclose(fid);
catch e,fclose(fid);if isfile(temp),delete(temp);end;rethrow(e);end
assert(~isfile(file),'V8:Exists','Response appeared concurrently');[ok,msg]=movefile(temp,file);assert(ok,'V8:IO','%s',msg);
end

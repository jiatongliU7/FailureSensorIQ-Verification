function h=p6_file_sha256(file)
%P6_FILE_SHA256 Native OS SHA-256 utility; no Java or third-party package.
assert(isfile(file),'PumpV6:CWRUFile','Cannot read %s',file);
assert(isunix,'PumpV6:CWRUHash','This runner uses the macOS/Linux SHA-256 utility.');
q=char(39);quoted=[q strrep(char(file),q,[q '"' q '"' q]) q];
if ismac,command=['/usr/bin/shasum -a 256 ' quoted];else,command=['sha256sum ' quoted];end
[status,result]=system(command);h=regexp(result,'^[0-9a-fA-F]{64}','match','once');
assert(status==0&&~isempty(h),'PumpV6:CWRUHash','Native SHA-256 computation failed.');h=lower(h);
end

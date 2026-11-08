function cmd=v8_python_command(script,args)
% Only the structural branch needs Python; healthy/QS quickstart does not.
executable=getenv('V8_PYTHON');if isempty(executable),executable='python3';end
values=[{executable,fullfile(v8_root(),'src','python',script)},args];
for k=1:numel(values)
 assert(ischar(values{k})&&isempty(regexp(values{k},'["`$\r\n]','once')),'V8:PythonPath','Unsupported shell character in path');
 values{k}=['"' values{k} '"'];
end
cmd=strjoin(values,' ');
if isunix,cmd=['OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 ' cmd];end
end

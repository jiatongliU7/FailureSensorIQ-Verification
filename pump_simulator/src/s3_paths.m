function [root,reg,out,old]=s3_paths()
assert(isappdata(0,'V8_API_CONTEXT'),'V8:Context','Use v8_run');
x=getappdata(0,'V8_API_CONTEXT');root=x.root;reg=fullfile(root,'config');out=x.out;old=path;
end

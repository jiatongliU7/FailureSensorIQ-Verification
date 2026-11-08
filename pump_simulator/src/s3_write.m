function s3_write(file,value)
assert(~isfile(file),'S3:Immutable','Refuse overwriting %s',file);
f=fopen(file,'w');assert(f>=0);c=onCleanup(@()fclose(f));fprintf(f,'%s\n',jsonencode(value,PrettyPrint=true));
end

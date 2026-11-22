function s=gp_matrices(c)
s=ga_matrices(c);s.M9=s.M;
s.M=blkdiag(s.M,0);s.K=blkdiag(s.K,0);s.C=blkdiag(s.C,0);s.G=blkdiag(s.G,0);
for j=1:2,s.B{j}=[s.B{j} zeros(2,1)];end
end

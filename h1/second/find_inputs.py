from pairs import rays, endpoints
from gate import S as s, QS as qs, Q as probe, path
from channels import advance,free,walk, RULE
a,b=qs
Q={probe}
def find():
    for tx in (32,30,28,26,24,22,20,18,16,14):
        for pt in rays():
            x=free({pt},-tx)
            h=path(s|x|Q)
            if endpoints(h[80],qs)!='01' or (-19,-23) not in h[-1]:continue
            for ty in range(48,65,4):
                if ty<tx+16: continue
                Y=free({(-14,15)},-ty)
                h2=path(s|x|Y|Q)
                if not all(h[t]^h2[t]==free(Y,t) for t in range(ty+14)):continue
                if (20,16) not in h2[-1] or endpoints(h2[80],qs)!='00':continue
                t=ty+8
                if (-19,-23) not in advance(h2[t]|a,104-t):continue
                hy=path(s|Y|Q)
                if (-19,-23) not in hy[-1] or endpoints(hy[80],qs)!='11':continue
                if (20,16) not in advance(hy[t]-a,104-t):continue
                print(tx,pt,ty,x,Y);return
if __name__=='__main__':find()

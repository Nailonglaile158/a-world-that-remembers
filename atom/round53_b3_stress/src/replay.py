from build import *
from extension import idx,p_at
from concurrent.futures import ThreadPoolExecutor
import time
pin();tmp.mkdir(exist_ok=True)
subprocess.run(['clang',*flags,'-I'+str(orig),'-x','c','-',str(src/'replay.c'),'-o',str(tmp/'replay')],
   input=(src/"oracle.c").read_bytes().split(b"int test_table")[0],env=dict(os.environ,TMPDIR=str(tmp),CLANG_MODULE_CACHE_PATH=str(tmp/'cache')),check=True)
def one(key):
    g,b=key
    j=list(readpair(root/('extension' if g>=11 else 'data'),g,b,0))[1];ss=j.boards[0].scores[2:]
    ppm=110000 if g<6 else int(j.cond[:-1])*1000
    args=[g,b,ppm,j.seed,max(s.e for s in ss),*[s.e for s in ss]]
    data=subprocess.check_output([str(tmp/'replay')],input=(' '.join(map(str,args))+'\n').encode())
    counts=[0]*4;ends=[]
    while data:
        z,e,a,f,s,h,n=struct.unpack_from('<7i',data);data=data[28:]
        if z<4:
            q=ss[z].events[counts[z]];counts[z]+=1
            assert (e,a,f,s,h,n)==(*q[:4],q[11],q[5]) and data[:2*b]==q[-1][:b*2]
            data=data[b*2:]
        else:
            r=ss[z-4]
            assert (e,a,f,s)==(r.e,r.a,r.f,r.v[2]) and data.startswith(r.raw)
            data=data[len(r.raw):];ends.append(z)
    assert counts==[s.n for s in ss] and sorted(ends)==list(range(4,8))
    return dict(g=g,b=b,seed=j.seed,input='00',E=args[4],edges=counts,board_sha=[sha(s.raw) for s in ss])
t=time.monotonic()
keys=[(0,18),(4,18),(5,18),(10,18),(idx(400),18),(idx(450),18)]
with ThreadPoolExecutor(5) as pool:rows=list(pool.map(one,keys))
out=root/'recount.json'
if out.exists():assert json.loads(out.read_text())['rows']==rows
else:out.write_text(json.dumps(dict(rows=rows,seconds=time.monotonic()-t),indent=1)+'\n')
print('recount',sum(r['E'] for r in rows))

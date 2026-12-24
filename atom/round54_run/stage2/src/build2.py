from base import *
import shutil
assert sys.version_info[:3]==(3,9,6) and not (P/'manifest.json').exists()
check('gate1/seal.sha256');check('stage1/blind.sha256')
assert shutil.disk_usage(ROOT).free>=16*2**30
assets=load('gate1/build.json')
for f,h in assets['binary'].items():assert digest(ROOT/'build'/f)==h
assert sha(Path('build/r.c').read_bytes()[:3797])==load('gate1/dependencies.json')['prefix']
assert len(cases39)==68 and subprocess.check_output([sys.executable,'-B',PLAN,'--cases'])==(H/'index.csv').read_bytes()
seq=list(ledger());keys=[k for _,v in seq for k in v]
assert len(keys)==len(set(keys))==3520 and len(seq)==1556 and len({s+i for s,b,c,k in keys for i in range(6)})==9336
assert set(cases39)<=set(keys)
store(P/'ledger.json',seq)
# Only insert a trace shim around the exact old tick. Original physics and observers are inherited.
s=Path('src/s1_worker.c').read_text()
s=s.replace('static void block(int n){','#include "trace.inc"\nstatic void block(int n){')
s=s.replace('ended[k]=tick(j,z);','ended[k]=audit[k].id&&j->board[audit[k].u].alive?traced_tick(j,z,&audit[k]):tick(j,z);')
s=s[:s.index("        int t=mode=='T'")]+"""        assert(mode=='U'&&g>=0&&g<9&&r>=0&&r<256);
        int n=matrix(2,g,r);assert(n>0&&n<=MAXJ);
        for(int i=0;i<n;i++){
            int c=readi(),a=readi(),id=readi(),u=readi();
            assert(c==jobs[i].cond&&a==jobs[i].arm&&id>=0&&id<=68&&u>=0&&u<4);
            Track *t=audit+i;t->id=id;t->u=u;t->events=t->fill=0;
            if(id)assert(CC_SHA256_Init(&t->sha));
        }
        block(n);complete_traces(n);
    }
    return 0;
}
"""
(src/'worker.c').write_text(s)
shutil.copyfile('build/check.dylib',bin2/'check.dylib')
cmd=['clang',*common.flags,'-include','stddef.h','-I'+str(common.orig),'-Isrc',src/'worker.c',bin2/'check.dylib','-o',bin2/'pool']
subprocess.run(cmd,check=True)
for z in (bin2/'pool',ROOT/'build/pool'):
    assert subprocess.check_output([z],input=b''.join(('Z %d %d 0\n'%(b,i)).encode() for b in (6,10,14,18) for i in (0,1)))==b'OK\n'*8
store(P/'build.json',dict(flags=common.flags,cmd=list(map(str,cmd)),old=assets,trace=idx,oracle='C all 19 tasks, B18 r0 u00; 68 host digests never provided to blind side',timer='cumulative wall clock + prior; pool alarm'))
print('S2 static ledger, case index, build and synthetic qualifications OK')

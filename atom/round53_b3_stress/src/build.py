from common import *
import os,ast,subprocess
def prepare():
    pin();tmp.mkdir(exist_ok=True)
    os.environ.update(TMPDIR=str(tmp),CLANG_MODULE_CACHE_PATH=str(tmp/'cache'))
    kernel=next(ast.literal_eval(n.value) for n in ast.parse(r50.read_bytes()).body if isinstance(n,ast.Assign) and
            getattr(n.targets[0],'id','')=='V2_C').split('typedef struct {int a,f')[0].encode()
    assert len(kernel)==3797 and sha(kernel)=='5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642'
    probe=kernel[kernel.index(b'static inline int change'):]
    assert probe.count(b'if(w[i]==dst)return -1;')==1
    probe=probe.replace(b'int change(',b'int probe(').replace(b'if(w[i]==dst)return -1;',b'if(w[i]==dst)return -2;')
    (tmp/'r.c').write_bytes(kernel+b'\n'+probe+b'\n'+(src/'r.inc').read_bytes())
    tab=[]
    for i in range(4096):
        h=[8*bin(i^x).count('1')+k for k,x in enumerate(L) if bin(i^x).count('1')<=2]
        assert len(h)<=1;tab.append(h[0] if h else 24)
    assert [sum(x//8==d for x in tab) for d in range(4)]==[8,96,528,3464]
    (tmp/'balls.inc').write_text(','.join(map(str,tab))+',\n')
def compile_c(name,parts):
    cmd=['clang',*flags,'-I'+str(tmp),'-I'+str(orig),'-I'+str(src),str(src/'b.c'),*map(str,parts),'-o',str(tmp/name)]
    subprocess.run(cmd,check=True)
if __name__=='__main__':prepare();compile_c('pool',[src/'pool.c',tmp/'r.c'])

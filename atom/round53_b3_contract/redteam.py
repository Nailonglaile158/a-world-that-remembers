"""Deterministic boundary witnesses, production transition and independent C oracle."""
import ctypes as C,os,subprocess,tempfile,itertools
from pathlib import Path
root=Path(__file__).resolve().parent
base=root.parent/'round53_2b_smoke'
I=C.c_int; W=C.c_uint16
class Edge(C.Structure):
    _fields_=[(n,I) for n in 'pos sweep addr watch kind id left right x y'.split()]+[('raw',W*18)]
with tempfile.TemporaryDirectory(dir=root) as t:
    os.environ.update(TMPDIR=t,CLANG_MODULE_CACHE_PATH=t+'/modules')
    exe=t+'/audit.dylib'
    subprocess.run(['clang','-dynamiclib','-O3','-std=c99','-DVERSION=3','-I'+str(base/'build'),*[base/('src/'+p+'.c') for p in ('atom','gate','oracle')],base/'build/r.c','-o',exe],check=True)
    lib=C.CDLL(exe)
    for name,tp in [('words',W),('edges',Edge),('status',I)]:getattr(lib,name).restype=C.POINTER(tp)
    def test(b,holes,defer):
        D=14*b*b
        ban=[int(((i//b)%b==(b-1 if (i//(b*b))%2 else 0)) and i%b in holes) for i in range(D)]
        lib.init_gate(b,0,(W*D)(*[v*0xaaa for v in ban]),(I*D)(*ban),0)
        seq=[i for i in range(D) if i not in defer]+[-1]
        assert lib.play((I*len(seq))(*seq),len(seq),0)==0
        e=lib.edges()[:lib.status()[4]]
        first=[(i.addr//b,i.addr%b,i.id) for i in e if i.kind==2 and i.watch<2]
        a=lib.words()[:b*5]
        return first,[''.join({0:'O',0xef:'N',0xaaa:'E',0xaba:'M'}[j] for j in a[x*b:(x+1)*b]) for x in range(5)]
    for b,h,z in [(14,(0,1,2,3,4,6),(13,)),(18,tuple(range(8)),(17,))]:
        print(b,h,z,test(b,h,z))
    for b in (6,10,14,18):
        h=tuple(range(b//2-2))
        for z in itertools.combinations(range(len(h),b),2):
            a=test(b,h,z)
            if a[0] and a[0][0][0]==7*b:
                print(b,h,z,a);break
    for b in (6,10,14,18):
        for z in itertools.combinations(range(b),b//2):
            a=test(b,(),z)
            if a[0] and a[0][0][0]==7*b:
                print('clean',b,z,a);break

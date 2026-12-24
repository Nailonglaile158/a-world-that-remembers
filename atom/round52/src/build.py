"""Gate-only build. No import of mutable historical drivers."""
import ast,hashlib,subprocess,sys,os,tempfile,ctypes as ct
from pathlib import Path
root=Path(__file__).resolve().parents[1]
os.chdir(root)
os.environ['TMPDIR']=str(root/'gate1')
os.environ['CLANG_MODULE_CACHE_PATH']=str(root/'gate1'/'tmpcache')
src=root/'src'
sha=lambda b:hashlib.sha256(b).hexdigest()
history=root.parent/'round50'
r=(history/'r50_v3.py').read_bytes()
assert sys.version_info[:2]==(3,9) and __debug__
assert sha(r)=='7a4b45ddb4115e42d95ff0d1b790358af5b8fb159f2b2515832b149c2b3460af'
assert sha(Path('DESIGN_AND_PREREG_FINAL.md').read_bytes())=='a96b9dc98dc9463d966af3645e262b43ab702418ce203a87dcbbdd34e73b6ac2'
tree=ast.parse(r)
def literal(name):
    return next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')==name)
kernel=literal('V2_C').split('typedef struct {int a,f')[0].encode()
assert len(kernel)==3797 and sha(kernel)=='5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642'
flags=['-O3','-std=c99','-fno-math-errno','-ffp-contract=off']
L=(0,0x3d2,0xc33,0xfe1,0xcdc,0xf0e,0xef,0x33d)
E,M=0xaaa,0xaba
widths=(6,10,14,18)
def compile_gate(parts):
    with tempfile.TemporaryDirectory(dir=root/'gate1') as td:
        work=Path(td)
        table=[24]*4096
        import itertools
        for i,w in enumerate(L):
            for k in range(3):
                for bits in itertools.combinations(range(12),k):
                    j=w^sum(1<<b for b in bits)
                    assert table[j]==24
                    table[j]=i+k*8
        (work/'balls.inc').write_text(','.join(map(str,table))+',\n')
        (work/'r.c').write_bytes(kernel+b'\n'+(src/'r_append.inc').read_bytes())
        units=[src/(p+'.c') for p in parts]+[work/'r.c']
        obj=[]
        for f in units:
            name=work/(f.stem+'.o')
            subprocess.run(['cc',*flags,'-I',str(work),'-I',str(src),'-c',str(f),'-o',str(name)],check=True)
            obj.append(name)
        target=work/'gate.dylib'
        subprocess.run(['cc',*flags,'-dynamiclib',*map(str,obj),'-o',str(target)],check=True)
        return ct.CDLL(str(target))


import os,sys,hashlib,subprocess,ast,ctypes as ct
from pathlib import Path
root=Path(__file__).resolve().parents[1]
os.chdir(root)
src=root/'src';work=root/'build';work.mkdir(exist_ok=True)
os.environ.update(TMPDIR=str(work),CLANG_MODULE_CACHE_PATH=str(work/'modules'))
flags=['clang','-O3','-std=c99','-fno-math-errno','-ffp-contract=off','-Ibuild','-Isrc']
sha=lambda b:hashlib.sha256(b).hexdigest()
L=(0,0x3d2,0xc33,0xfe1,0xcdc,0xf0e,0xef,0x33d)
E,M=0xaaa,0xaba
widths=(6,10,14,18)
assert __debug__
def build():
    kernel=(src/'R50.inc').read_bytes()
    assert len(kernel)==3797 and sha(kernel)=='5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642'
    (work/'r.c').write_bytes(kernel+b'\n'+(src/'s1_r.inc').read_bytes()+(src/'r_append.inc').read_bytes()+(src/'reject.inc').read_bytes())
    table=[]
    for x in range(4096):
        h=[8*bin(x^z).count('1')+i for i,z in enumerate(L) if bin(x^z).count('1')<=2]
        assert len(h)<=1
        table.append(h[0] if h else 24)
    (work/'balls.inc').write_text(','.join(map(str,table))+',\n')
    subprocess.run(flags+['src/atom.c','src/worker.c','build/r.c','-o','build/smoke'],check=True)
def compile_gate(parts):
    v=int(sys.argv[1])
    dest=work/('gate%d.dylib'%v)
    subprocess.run(flags+['-DVERSION=%d'%v,'-dynamiclib']+['src/'+p+'.c' for p in parts]+['build/r.c','-o',str(dest)],check=True)
    return ct.CDLL(str(dest))
if __name__=='__main__':build()

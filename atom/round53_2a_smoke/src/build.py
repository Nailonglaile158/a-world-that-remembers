from pathlib import Path
import ast,os,hashlib,subprocess,sys
root=Path(__file__).resolve().parents[1]
tmp=root/'build'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
flags='-O3 -std=c99 -fno-math-errno -ffp-contract=off'.split()
def compile_worker():
    assert __debug__ and sys.byteorder=='little'
    tmp.mkdir(exist_ok=True)
    os.chdir(root)
    r=root.parent/'round50/r50_v3.py'
    assert sha(r)=='7a4b45ddb4115e42d95ff0d1b790358af5b8fb159f2b2515832b149c2b3460af'
    kernel=next(ast.literal_eval(n.value) for n in ast.parse(r.read_bytes()).body if isinstance(n,ast.Assign) and
        getattr(n.targets[0],'id','')=='V2_C').split('typedef struct {int a,f')[0].encode()
    assert len(kernel)==3797 and hashlib.sha256(kernel).hexdigest()=='5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642'
    unit=kernel+b'\n'+Path('src/patch.inc').read_bytes()
    subprocess.run(['cc',*flags,'src/worker.c','-x','c','-','-o','build/pool'],input=unit,check=True,
        env=dict(os.environ,TMPDIR=str(tmp),CLANG_MODULE_CACHE_PATH=str(tmp/'modules')))
    return hashlib.sha256(unit).hexdigest()
if __name__=='__main__':print(compile_worker())

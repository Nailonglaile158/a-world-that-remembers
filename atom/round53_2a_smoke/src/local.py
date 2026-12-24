from build import *
import json
os.chdir(root)
r=root.parent/'round50/r50_v3.py'
kernel=next(ast.literal_eval(n.value) for n in ast.parse(r.read_bytes()).body if isinstance(n,ast.Assign)
         and getattr(n.targets[0],'id','')=='V2_C').split('typedef struct {int a,f')[0].encode()
assert len(kernel)==3797 and hashlib.sha256(kernel).hexdigest()=='5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642'
tmp.mkdir(exist_ok=True)
subprocess.run(['cc',*flags,'-x','c','-','-o','build/local'],
    input=kernel+b'\n'+Path('src/patch.inc').read_bytes()+b'\n'+Path('src/local.inc').read_bytes(),
    env=dict(os.environ,TMPDIR=str(tmp),CLANG_MODULE_CACHE_PATH=str(tmp/'modules')),check=True)
result=subprocess.check_output(['build/local'])
if Path('local.json').exists():assert Path('local.json').read_bytes()==result
else:Path('local.json').write_bytes(result)
print(result.decode())

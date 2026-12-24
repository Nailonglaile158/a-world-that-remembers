"""Post hoc check of the single S18 A1-vs-R loss. Only the archived seed and endpoints."""
from verify import *
from build import flags,tmp
import ast,subprocess,os
tmp.mkdir(exist_ok=True)
r=root.parent/'round50/r50_v3.py'
kernel=next(ast.literal_eval(n.value) for n in ast.parse(r.read_bytes()).body if isinstance(n,ast.Assign)
         and getattr(n.targets[0],'id','')=='V2_C').split('typedef struct {int a,f')[0].encode()
unit=kernel+b'\n'+(root/'src/patch.inc').read_bytes()
assert hashlib.sha256(unit).hexdigest()==json.loads((root/'data/lock.json').read_text())['unit']
subprocess.run(['cc',*flags,'-x','c','-','-o',str(tmp/'trace')],input=unit+b'\n'+(root/'src/trace.inc').read_bytes(),
   env=dict(os.environ,TMPDIR=str(tmp),CLANG_MODULE_CACHE_PATH=str(tmp/'modules')),check=True)
q={j.arm:j.boards[0] for j in audit() if j.seed==5310000180030}
out=subprocess.check_output([str(tmp/'trace')])
n=9072
a,b,d=struct.unpack_from('<3i',out,2*n)
z,tail=out[2*n+12:].split(b'\n',1)
assert len(tail)==2*n
data=json.loads(z);data.update(seed=5310000180030,input='00',splits=a,rejoins=b,different_at_A1_P2m=d,checked=[])
for arm,buf in (('A1',out[:2*n]),('R',tail)):
    for i,t in enumerate((4,2)):
        s=q[arm].scores[t]
        assert s.raw==buf[i*n:(i+1)*n]
        data['checked'].append([arm,PORT[t],s.e,s.K,s.why,hashlib.sha256(s.raw).hexdigest()])
path=root/'trace.json'
if path.exists():assert json.loads(path.read_text())==data
else:path.write_text(json.dumps(data,indent=1)+'\n')
print(data['first'],data['last'],(a,b,d))

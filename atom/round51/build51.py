import ast,hashlib,subprocess,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
CONTRACT='4e0bc29ae665514c11ad1ddad56e3dc5d52c71b662b42366793b2e2fc982da64'
KERNEL='5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642'
R50='../round50/r50_v3'
AUD='../audit_r50_v3_torture/torture_r50_v3'
FLAGS='-O3 -std=c99 -fno-math-errno -ffp-contract=off'.split()
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
FILES={'PREREGISTRATION_v1.1.md':CONTRACT,'PREREGISTRATION.md':'7e2ac3d947386b68d2f0198b85d2a3389e808439e628ceb4fe61bf5d69c5743c',
 R50+'.py':'7a4b45ddb4115e42d95ff0d1b790358af5b8fb159f2b2515832b149c2b3460af',
 AUD+'.py':'5e38e78ee2ee20bc5a65e54fbc041689a594c8b1deb8badde3f68e43cc16befd',
 R50+'_results.json':'913e786a5f553e926928317ff1feb34c0f83b15ee168ea0f3f2eb5edbfd1b723',
 AUD+'_results.json':'e411c4b761c816c7b0ba19199eb8ea59e72dad934ea36fd14da2c18a8e4a212a'}
def check():
 if not __debug__ or sys.version_info[:3]!=(3,9,6) or ROOT!=Path.cwd():raise RuntimeError('use /usr/bin/python3 -B from round51')
 for p,h in FILES.items():assert digest(p)==h,p
def literal(f,k):
 return next(ast.literal_eval(n.value) for n in ast.parse(Path(f+'.py').read_bytes()).body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')==k)
def source():
 check()
 pre=literal(R50,'V2_C').split('typedef struct {int a,f')[0].encode()
 assert len(pre)==3797 and sha(pre)==KERNEL and pre==literal(AUD,'KERNEL').encode()
 driver=Path(AUD+'.py').read_text()
 def cut(a,b):return driver[driver.index(a):driver.index(b,driver.index(a))]
 body=Path('engine.c').read_text().replace('/*EMIT*/',cut('static int emit(','static void finish(')).replace('/*ENV*/',cut('static inline int address(','static inline void watch(').rstrip()[:-1]+' J.rng[5]=env;\n}\n')
 data=pre+body.encode()
 assert sha(data[:3797])==KERNEL
 return data
def compile_c(data,name,extra=()):
 folder=ROOT/'work'
 folder.mkdir(exist_ok=True)
 subprocess.run(['cc',*FLAGS,*extra,'-x','c','-','-o',str(folder/name)],check=True,input=data,env=dict(os.environ,TMPDIR=str(folder),CLANG_MODULE_CACHE_PATH=str(folder/'cache')))
if __name__=='__main__':
 data=source()
 compile_c(data,'engine')
 print(sha(data))

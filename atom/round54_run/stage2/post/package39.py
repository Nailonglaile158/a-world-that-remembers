"""Write only an input package. Never read the private host answers or run a case."""
import csv,json,hashlib,subprocess,os
from pathlib import Path
def sha(z):return hashlib.sha256(z).hexdigest()
d=Path('/Users/wang/Documents/agy_blind_sandbox/r54_agy39_blind')
template=d.parent/'r53_agy38_blind'
assert not d.exists()
raw=subprocess.check_output(['/usr/bin/python3','-B','../round54/plan.py','--cases'])
assert sha(raw)=='09ec6478834018bc02053329c2ab58650cac8866afc0def45eb4f28a6a7a2996'
cases=[]
fields='id k task B arm j r input seed KCAP'.split()
for row in csv.reader(raw.decode('ascii').splitlines()):
    cases.append({k:x if k in ('id','arm','input','task') else int(x) for k,x in zip(fields,row)})
assert len(cases)==68 and all(str(z['seed']).startswith('5442') for z in cases)
spec=(template/'SPEC.md').read_text().replace('AGY 38','AGY 39')
spec=spec.replace('每槽是 12 位无符号数。','每槽是 12 位无符号数。位 0 是最低位。逻辑 q、a、c 都取 0 或 1，输入左位为 a、右位为 c。')
spec=spec.replace('仅在全 12 位','仅在全 12 位').replace('六条独立的 64 位无符号流','六条独立的 SplitMix64 无符号流').replace('升序将其物理格','升序用 Walker 别名法，将其物理格')
spec=spec.replace('标号、编号、槽、位、行、层、下标','编号、槽、位、行、层、下标')
spec=spec.replace('其余按各臂纠错译码','其它单父更新按各臂纠错译码')
spec=spec.replace('每个动作的所有沿完成后','六口共享物理板和外生流，各自停口只停止本口的计分，不冻结共享物理板。每个动作的所有沿完成后')
files={'SPEC.md':spec,'FORMAT.md':(template/'FORMAT.md').read_text(),'verify_blind.py':(template/'verify_blind.py').read_text(),
       'cases.json':json.dumps(cases,ensure_ascii=True,indent=1)+'\n'}
assert all(not any(q in s for q in ['5342','38 独立','/Users/','plan.py','stage1','stage2','agy39_host','<!--']) for s in files.values())
files['BLIND_MANIFEST.sha256']=''.join(sha(files[k].encode())+'  '+k+'\n' for k in sorted(files))
d.mkdir(mode=0o700)
for name,text in files.items():
    with (d/name).open('xb') as f:f.write(text.encode('utf-8'))
for p in [*d.iterdir(),d]:
    subprocess.run(['/usr/bin/xattr','-c',str(p)],check=True)
print('Five files written to isolated folder')

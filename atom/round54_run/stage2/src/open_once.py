from clock2 import *
from bijection import validate
alarm();os.umask(0o077)
assert not (P/'opened.json').exists()
for f in ['prelock','build','raw','exceptions','blind']:check(P/(f+'.sha256'))
check(H/'receipt.sha256');check(H/'host.sha256')
assert jread('bijection.json')==validate(jread('anonymous/input.json'),jread('blind.json'))
proof=load('custody/s2.commit')
assert proof['keyCreated']<=proof['created']<jread('dispatch.json')['start']
key=load('custody/s2.key')
assert key['stage']==proof['stage']==2 and len(bytes.fromhex(key['salt']))==32
assert proof['sha256']==sha(canonical(key))==digest('custody/s2.key')
assert proof['tasks']==key['tasks']==digest(P/'tasks.json')
assert proof['programs']==digest(P/'prelock.sha256')
path=ROOT/'tmp/open2.pending'
store(path,dict(stage=2,opened=time.time(),at=used(),commit=proof['sha256'],blind=digest(P/'blind.sha256'),cells=key['cells']))
os.link(path,P/'opened.json');path.unlink()
print('Stage 2 opening receipted')

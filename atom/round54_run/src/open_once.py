from protocol import *
assert not (P/'opened.json').exists() and not list(Path('custody').glob('s2*'))
for path in ('gate1/seal.sha256','stage1/raw.sha256','stage1/exceptions.sha256','stage1/blind.sha256'):check_list(path)
assert review()==jread('id_audit.json')
commit=read('custody/s1.commit')
assert digest('custody/s1.commit')==jread('preflight.json')['commit']
key=read('custody/s1.key')
assert key['stage']==commit['stage']==1 and len(bytes.fromhex(key['salt']))==32
assert sig(key)==commit['sha256']==digest('custody/s1.key')
assert key['tasks']==commit['tasks']==digest('gate1/tasks.json')
assert commit['sealed']==digest('gate1/seal.sha256')
assert groups(key['mapping'],packets())==jread('anonymous.json')['groups']
receipt=dict(sha256=sig(key),stage=1,mapping=key['mapping'],opened=time.time(),blind=digest(P/'blind.sha256'))
path=ROOT/'tmp/open.pending'
emit(path,receipt)
os.link(path,P/'opened.json')
path.unlink()
print('Stage 1 opening recorded')

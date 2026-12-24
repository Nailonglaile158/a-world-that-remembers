"""Restricted local data interface. Never outputs a key to stdout."""
from protocol import *
import secrets,random
def init():
    assert not list(Path('custody').iterdir()) and not list(P.iterdir())
    assert read('gate1/verdict.json')['pass'] and read('gate1/fixtures.json')['passID']
    began=time.time()
    emit('gate1/queue.json',sorted(ledger(),key=lambda z:-z[0][1]**2*len(z[1])))
    # Establish randomized IDs before generating the confidential permutation.
    aliases=sorted(secrets.token_hex(16) for _ in labels())
    assert len(set(aliases))==68
    todo=[(a,b,p) for a in aliases for b in [None,*aliases] if b!=a for p in range(6)]
    random.SystemRandom().shuffle(todo)
    tasks=[dict(id=secrets.token_hex(16),ordinal=i,n=4,type='diff' if b else 'single',
                tail=None,port=p,left=a,right=b) for i,(a,b,p) in enumerate(todo)]
    assert len(set(x['id'] for x in tasks))==len(tasks)==27744
    emit('gate1/tasks.json',tasks)
    lock('gate1/seal.sha256',[p for d in ('src','gate1','build') for p in Path(d).glob('*') if p.is_file()]+['GATE1_REPORT.md'])
    check_list('gate1/seal.sha256')
    random.SystemRandom().shuffle(aliases)
    key=dict(version='R54.1',stage=1,tasks=digest('gate1/tasks.json'),salt=secrets.token_hex(32),mapping=dict(zip(labels(),aliases)))
    created=time.time()
    os.umask(0o077)
    emit('custody/s1.key',key)
    os.chmod('custody/s1.key',0o400)
    emit('custody/s1.commit',dict(created=time.time(),keyCreated=created,started=began,sha256=sig(key),
        queue=digest('gate1/queue.json'),sealed=digest('gate1/seal.sha256'),tasks=key['tasks'],stage=1))
def anonymize():
    assert not (P/'opened.json').exists() and not (P/'anonymous.json').exists()
    check_list('stage1/exceptions.sha256')
    x=groups(read('custody/s1.key')['mapping'],packets())
    req=[]
    for row in read('gate1/tasks.json'):
        p=row['port'];a=row['left'];b=row['right']
        req.append(dict(row,vector=sig([x[a][p],x[b][p] if b else []])))
    emit(P/'anonymous.json',dict(groups=x,input=req))
if __name__=='__main__':
    {'init':init,'anon':anonymize}[sys.argv[1]]()

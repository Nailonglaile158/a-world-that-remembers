"""Local role separation. No stage-2 execution or opening command."""
from s1_format import *
import secrets,time,subprocess
vault=ROOT/'custody'
def place(p,x):
    with p.open('x') as f:
        json.dump(x,f,sort_keys=True,separators=(',',':'));f.write('\n')
        f.flush();os.fsync(f.fileno())
def init():
    assert not (P/'manifest.json').exists()
    vault.mkdir(mode=0o700)
    for t in (1,2):
        rnd=lambda:secrets.token_hex(16)
        cells={f'{c}.{b}' for _,lst in ledger() for _,b,c,k in lst}
        assert len(cells)==40
        data=dict(stage=t,salt=secrets.token_hex(32),cells={g:[rnd(),rnd(),rnd()] for g in sorted(cells)},
                  env={str(g):[rnd() for _ in range(4 if t==1 else 96)] for g in range(9*4)})
        f=vault/f's{t}.key';place(f,data);os.chmod(f,0o400)
        place(vault/f's{t}.commit',dict(stage=t,created=time.time(),sha256=digest(f)))
def key():
    f=vault/'s1.key'
    assert digest(f)==json.loads((vault/'s1.commit').read_text())['sha256']
    return json.loads(f.read_text())
def anon(j):
    return j.seed//10000000%10*4+(j.b-6)//4
def sealed():
    for line in (P/'raw.sha256').read_text().splitlines():
        h,f=line.split('  ',1);assert digest(ROOT/f)==h
def export():
    assert not (P/'opened.json').exists()
    sealed();d=key()
    assert all(jread(f)['pass'] for f in ('structure.json','witness.json'))
    a=[]
    for j in packets():
        cell,*arms=d['cells'][f'{j.c}.{j.b}']
        env=d['env'][str(anon(j))][j.seed%10000//10]
        for u,q in enumerate(j.boards):
            for k,s in enumerate(q.scores):a.append([cell,arms[j.k],env,u,k,s.K,s.why])
    place(P/'anonymous.json',sorted(a))
def unlock():
    sealed()
    for line in (P/'blind.sha256').read_text().splitlines():
        h,f=line.split('  ',1);assert digest(ROOT/f)==h
    assert not (P/'opened.json').exists()
    d=key()
    place(P/'opened.json',dict(sha256=digest(vault/'s1.key'),blind=digest(P/'blind.sha256'),opened=time.time(),
                               cells=d['cells'],stage=1))
if __name__=='__main__':
    os.umask(0o077)
    dict(init=init,export=export,unlock=unlock)[sys.argv[1]]()

import sys
sys.dont_write_bytecode=True
if not __debug__:raise RuntimeError('No -O')
from core48 import *
def guard():
    data=(ROOT/'FREEZE.sha256').read_bytes()
    names=[]
    for line in data.decode().splitlines():
        digest,file=line.split('  ')
        assert digest==hashlib.sha256((ROOT/file).read_bytes()).hexdigest(),file
        names.append(file)
    assert names==['SPEC.md','core48.py','run48.py']
    return hashlib.sha256(data).hexdigest()

def save(path,x):
    path.write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n',encoding='utf8')

def matrix():
    for B in (18,14,10,6):
        yield B,0,64,1300,'spatial'
        yield B,21000,128 if B==18 else 512,16384,'spatial'
        if B<18:
            for p in (19000,17000):yield B,p,256,16384,'spatial'
            yield B,21000,64,16384,'retry'

def collect():
    todo=[(B,p,r,H,mode) for B,p,count,H,mode in matrix() for r in range(count)]
    assert len(todo)==3648
    todo.sort(key=lambda j:(j[2]%64,-j[0],j[1],j[2],j[4]))
    seen=set();rows=[]
    checkpoint=ROOT/'sampling.part'
    # A valid shard is bound to this freeze and can only resume identical jobs.
    fingerprint=guard()
    if checkpoint.exists():
        for line in checkpoint.read_text().splitlines():
            sig,row=json.loads(line)
            assert sig==fingerprint
            key=tuple(row[k] for k in ('B','ppm','rep','H','mode'))
            assert key in todo and key not in seen
            seen.add(key);rows.append(row)
    with checkpoint.open('a') as f, get_context('spawn').Pool(min(10,os.cpu_count() or 1)) as pool:
        for a in pool.imap_unordered(pair,[j for j in todo if j not in seen]):
            rows.append(a)
            f.write(json.dumps([fingerprint,a],separators=(',',':'))+'\n');f.flush()
            if len(rows)%100==0:print('pairs',len(rows),flush=True)
    assert len({a['seed'] for a in rows})==len(todo)
    return sorted(rows,key=lambda x:(x['mode'],x['ppm'],x['B'],x['rep']))

def stats(rows):
    groups=defaultdict(list);table=[];ci=[]
    for a in rows:
        v=a['mirror']
        def raw(r,k):return zlib.decompress(base64.b64decode(r[k]))
        assert raw(a,'state').translate(bytes(i^2 for i in range(256)))==raw(v,'state')
        assert a['outputs']==v['outputs'][::-1]
        assert all(raw(a,k)==raw(v,k) for k in ('tags','stamps'))
        assert all(a[k]==v[k] for k in ('T','Te','K','Ke','reason','position','proof_loss','lineage','first','attempts'))
        groups[a['mode'],a['ppm'],a['B']].append(a)
    for B,p,count,H,mode in matrix():
        g=groups[mode,p,B]
        assert [a['rep'] for a in g]==list(range(count))
        def cause(a):
            f=a['proof_loss']
            return 'tag_'+str(f[2 if mode=='spatial' else 3]) if f else a['reason'] or 'H'
        t=dict(B=B,ppm=p,mode=mode,N=count,H=H,zero=sum(not a['K'] for a in g),zero_e=sum(not a['Ke'] for a in g),
               causes=Counter(a['reason'] or 'H' for a in g),strict=Counter(map(cause,g)),fallback=sum(a.get('recovery_checks',0) for a in g))
        for k in ('T','Te','K','Ke'):
            v=[a[k] for a in g];t[k]=[mean(v),stdev(v)/math.sqrt(count)]
        t['censored']=t['causes']['H'];t['censored_e']=t['strict']['H']
        bits=(42 if mode=='spatial' else 300)*B*B;actions=(14 if mode=='spatial' else 150)*B*B
        windows=sum(a['Te'] for a in g);ke=sum(a['Ke'] for a in g)
        used=sum((a['Te']-1)*actions+a['proof_loss'][1] if a['proof_loss'] else a['attempts'] for a in g)
        t.update(bits=bits,actions=actions,actual=used,throughput=1000*sum(a['K'] for a in g)/sum(a['T'] for a in g),
                 strict_rate=1000*ke/windows,bit_windows=bits*windows/ke if ke else None,
                 action_budget=actions*windows/ke if ke else None,action_cost=used/ke if ke else None)
        table.append(t)
    for L,R,seed in ((6,10,4800610),(10,14,4801014),(14,18,4801418)):
        lo,hi=(312,49687) if R<18 else (1249,48749)
        rnd=Random(seed).random
        samples=[[(a['Te'],a['Ke']) for a in groups['spatial',21000,B]] for B in (L,R)]
        def draw(z):
            n=len(z);s=t=0
            for j in range(n):
                x,y=z[int(rnd()*n)];s+=x;t+=y
            return s/n,t/n
        dif=[[],[]]
        for rep in range(50000):
            a=draw(samples[0]);b=draw(samples[1])
            for j in (0,1):dif[j].append(b[j]-a[j])
        rec=dict(L=L,R=R,seed=seed,indices=[lo,hi],replicates=50000)
        for j,key in enumerate(('Te','Ke')):
            v=sorted(dif[j]);delta=mean(r[j] for r in samples[1])-mean(r[j] for r in samples[0])
            rec[key]=[delta,v[lo],v[hi]]
        ci.append(rec)
    return dict(groups=table,intervals=ci,passed=all(t[k][1]>0 for t in ci[:2] for k in ('Te','Ke')))

def checks():
    a=audit_all()
    a['mixed']=mixed_attacks();a['pressure']=[pressure(B) for B in SIZES]
    assert len(a['holes'])==754 and sum(len(r)>5 for r in a['holes'])==20
    # Cross-check the action loop with the traceable version.
    for B in (6,10,14,18):
        for b in (0,1):
            p=21000;H=40;rep=999
            seed=seed_for(B,p,rep);n=14*B*B;u=Random(seed).random;v=Random(seed+1).random
            tape=[(list(fault_positions(u,math.log1p(-p/1e6),3*n)),[int(n*v()) for i in range(n)]) for t in range(H)]
            job=(B,p,rep,b,H)
            x=trial(job);y=trial(job,script=tape)
            assert all(y[k]==x[k] for k in x if k not in ('anchor','routes','recovery_checks'))
    return a

if __name__=='__main__':
    fp=guard();print('frozen',fp,flush=True)
    if sys.argv[1:]==['audit']:
        data=checks();assert guard()==fp;save(ROOT/'audit.json',data)
    elif sys.argv[1:]==['stats']:
        x=json.loads((ROOT/'results.json').read_text())
        assert x['freeze']==fp and stats(x['rows'])==x['summary'];print('stats OK')
    else:
        assert len(sys.argv)==1
        rows=collect();results=stats(rows);assert guard()==fp
        save(ROOT/'results.json',dict(freeze=fp,summary=results,rows=rows))
        (ROOT/'sampling.part').unlink()
        print(results['intervals'],results['passed'])

"""Fresh 5330 schedules; no trajectory from a prior experiment. G3 plus G4 closure."""
from fixture import *
import ast,random,time,gzip,collections
out=root/('zero_replay' if '--replay' in sys.argv else 'zero')
out.mkdir(exist_ok=True)
scope=dict(random=random,SS=widths,READERS=('P2s','P3s','P2m','P3m'),INPUT=('00','01','10','11'),MASK=2**64-1)
code=r50.read_text().replace('501730000+1000*b+r','5330200000000+100000*b+10*r').replace('501730000+1000*b','5330210000000+100000*b')
exec(compile(ast.Module(body=[v for v in ast.parse(code).body if isinstance(v,ast.FunctionDef) and v.name in
      ('mix','stream','cell','hands','case','scheduled')],type_ignores=[]),'new-seeds-only','exec'),scope)
lib.schedule.argtypes=[I,I,ct.c_uint64,ct.POINTER(I),ct.POINTER(I),ct.POINTER(I)]
def schedule(c,slots):
    b=c['B'];n=b*b*14
    ban=(I*n)();hold=(I*n)()
    for z in slots:ban[z]=1
    for i in c['held']:hold[i]=1
    seq=array.array('i',[0])*(16*(n+1))
    end=lib.schedule(b,c['style'],c['seed'],ban,hold,(I*len(seq)).from_buffer(seq))
    del seq[end:]
    return seq
def specs():
    for ix,(name,c) in enumerate(scope['hands']().items()):
        c['seed']+=ix
        yield 'hands',name,c
    for b in widths:
        for r in range(2048):yield 'skew',f'{b}-{r}',scope['case'](b,r)
    for b in widths:
        for t,mode in enumerate(('normal','local','holes','single','double','IE','delay','iid')):
            if mode=='IE' and b!=18:continue
            for r in range(64):
                seed=5330300000000+t*10000000+b*100000+r*10
                rand=random.Random(seed);d=14*b*b
                c=dict(B=b,s=format(r%4,'02b'),r=r,seed=seed,style=2+r%2,held=[],holes=[])
                if mode=='local':c['erase']=rand.sample(range(d),1+r%3)
                if mode=='holes':c['holes']=rand.sample(range(b*b),b//2-1)
                if mode in ('single','double'):
                    n=1+(mode=='double')
                    ids=rand.sample(range(d),n) if r>=16 else list(range(n))
                    c['slot']={i:L[r%4] if r<16 else rand.choice(L) for i in ids}
                if mode=='IE':
                    g,*c['holes']=rand.sample(range(b*b),4)
                    w=rand.choice([1,3,11,0x3d3,203,1691]);c['lock']={g:w}
                if mode=='delay':c['held']=rand.sample(range(d),2*b)
                yield mode,f'{b}-{r}',c
def reset(c):
    b=c['B'];inp=int(c['s'],2);n=b*b*14
    sl={int(k):v for k,v in c.get('slot',{}).items()}
    locks={int(k):v for k,v in c.get('lock',{}).items()}
    slots=initial(b,inp,c['holes'],locks,sl)
    if 'erase' in c:
        w=(W*n)(*([L[inp]]*n))
        for i in c['erase']:w[i]=E
        lib.init_gate(b,inp,w,(I*n)(),0)
    return slots
def errors(log,inp,clean=True):
    bad={};counts=[[0]*2 for _ in range(3)]
    for pair in range(2):
        streams=[[x for x in log if x[4]==k and x[3]//2==pair] for k in range(3)]
        for k,rows in enumerate(streams):
            word=inp
            for i,x in enumerate(rows):
                if i%2==0:word=4*(word<4)+(2,2,3,1)[word%4]
                why='order' if x[3]%2!=i%2 else 'phase' if x[5]//4!=word//4 else 'data' if x[5]!=word else ''
                if why:bad.setdefault(str(k)+'/'+str(pair),[why,x[0],i%2,word,x])
                counts[k][pair]+=1
        for k in (1,2):
            if k==2 and not clean:continue
            if [x[:4]+x[5:] for x in streams[0]]!=[x[:4]+x[5:] for x in streams[k]]:
                bad['mismatch'+str(pair)+'/'+str(k)]=['missing_or_extra',-1]
    return bad,counts
def run(mode,key,c):
    b=c['B'];inp=int(c['s'],2);slots=reset(c)
    seq=schedule(c,slots)
    if mode=='iid':
        d=14*b*b;rng=random.Random(c['seed']+1)
        seq=array.array('i')
        for sweep in range(8):seq.extend(rng.choices(range(d),k=d));seq.append(-1)
        seq.extend(array.array('i',list(range(d))+[-1])*8)
    if mode=='hands' or (mode=='skew' and c['r']%512==0):
        assert seq==array.array('i',(j for _,j in scope['scheduled'](c)))
    assert not play(seq)
    active=lib.scan();s=status();log=edges();cl=mode!='IE'
    bad,n=errors(log,inp,cl)
    released=[sum(e[1]>=8 and e[4]==t and e[3]//2==pair for e in log) for t in range(3) for pair in (0,1)]
    row=dict(mode=mode,key=key,spec=c,prefix=sha(seq.tobytes()),services=s[2],end=sha(board()),active=active,
        stale=s[9],writes=s[60],release=released,bad=bad,counts=n,edge_sha=sha(json.dumps(log).encode()))
    live=array.array('i',[i for i in range(14*b*b) if i not in slots]+[-1])
    seen={state():(0,s[26:32])}
    for k in range(1,33):
        assert not play(live)
        z=state()
        if z in seen:
            a,v=seen[z];row.update(mu=a,period=k-a,gains=[x-y for x,y in zip(status()[26:32],v)],cycle_sha=sha(z));break
        seen[z]=(k,status()[26:32])
    final=status()
    cyc_bad,_=errors(edges(),inp,cl)
    row.update(total=final[2],cycle_bad=cyc_bad,closed='period' in row,cycle_active=lib.scan())
    return row
if __name__=='__main__':
    start=time.monotonic()
    with gzip.open(out/'cases.jsonl.gz','xt',compresslevel=2) as f:
        for i,(mode,key,c) in enumerate(specs()):
            row=run(mode,key,c)
            f.write(json.dumps(row,separators=(',',':'))+'\n')
            if i%1024==0:print(i,round(time.monotonic()-start,2),flush=True)
    (out/'timing.json').write_text(json.dumps(dict(cases=i+1,seconds=time.monotonic()-start)))


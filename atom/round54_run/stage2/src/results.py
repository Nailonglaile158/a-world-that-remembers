"""Post-opening tables. The sealed raw files, blind tables and adjudication remain unchanged."""
from adjudicate import *
from clock2 import used
def csvload(p):
    with p.open() as f:yield from csv.DictReader(f)
def output(name,cols,rows,verify=False):
    path=P/name
    if verify:
        it=csvload(path)
        for row in rows:
            a=next(it)
            assert tuple(a)==tuple(cols.split()) and list(a.values())==list(map(str,row)),name
        assert next(it,None) is None
    else:
        with path.open('x',newline='') as f:
            w=csv.writer(f);w.writerow(cols.split());w.writerows(rows)
def compare(f):
    def metric(k,p,n,u):
        z=[a[p] for r in f[k][:n] for ix,a in enumerate(r) if u==4 or ix==u]
        return [F(v,len(z)) for v in (sum(x[0] for x in z),sum(x[1]=='KCAP' for x in z),sum(x[0]>0 for x in z))]
    def diff(x,y):return [a-b for a,b in zip(x,y)]
    for c,b,a in sorted(f):
        for u in range(5):
            for p in (0,1):
                k=(c,b,a);n=len(f[k])
                label=format(u,'02b') if u!=4 else 'all'
                yield [c,b,label,2+p,a+'.d-m',n,*diff(metric(k,4+p,n,u),metric(k,2+p,n,u))]
                if a!='C':continue
                if (c,b,'R') in f:
                    r=(c,b,'R');n=min(n,len(f[r]))
                    diffs=[]
                    for t,port in enumerate('smd'):
                        v=diff(metric(k,2*t+p,n,u),metric(r,2*t+p,n,u));diffs.append(v)
                        yield [c,b,label,2+p,'C-R.'+port,n,*v]
                    yield [c,b,label,2+p,'(C-R).d-(C-R).m',n,*diff(diffs[2],diffs[1])]
                if c=='P':
                    r=('PNB',b,'C');n=min(n,len(f[r]))
                    for t,port in enumerate('smd'):
                        yield [c,b,label,2+p,'C-PNB.'+port,n,*diff(metric(k,2*t+p,n,u),metric(r,2*t+p,n,u))]
def combined():
    records=[];z=defaultdict(dict);agg=defaultdict(Counter)
    for t in (1,2):
        for x in csvload(ROOT/('stage'+str(t))/'negative.csv'):
            c=x['condition'];a=x['arm'];b=int(x['B']);seed=int(x['seed']);v=int(x['K'])
            k=t,c,b,a
            strict=c=='NN' or c=='NB' and (a=='R' or b==18)
            new=v==0 if strict else v<25
            assert new==bool(int(x['newPass'])) and (v==0)==bool(int(x['oldPass']))
            records.append([t,*x.values()])
            z[k][seed]=max(v,z[k].get(seed,0))
            w=agg[k];w['n']+=1;w['old']+=v>0;w['new']+=not new;w['cap']+=v==25;w['max']=max(w['max'],v)
        assert sum(x[0]==t for x in records)==(1536 if t==1 else 21760)
    hist=[]
    for k,d in sorted(z.items()):
        for i in range(26):
            hist.append([*k,len(d),i,sum(v==i for v in d.values()),F(sum(v>=i for v in d.values()),len(d))])
    return records,hist,agg
def tables(v,f,verify=False):
    def tab(n,h,x):output(n+'.csv',h,x,verify)
    rec,hist,a=combined()
    hdr='stage condition B arm seed input port K oldPass newPass why edges firstEvent stopEvent'
    tab('all_negative',hdr,rec)
    tab('positive_only',hdr,(x for x in rec if int(x[7])>0))
    tab('Z_distribution','stage condition B arm environments threshold frequency survival',hist)
    tab('differences','condition B input pair comparison paired_n deltaMu deltaQ deltaAny',compare(f))
    tab('sensitivity','family unit port n mean p499 p19499 zeroEnvVariance zeroBootVariance sharedIndex',
          ([x['family'],x['name'],x['port'],x['n'],x['mean'],*x['boot'],x['zero'],x['bootZero'],x['paired']] for x in v['items']))
    tab('negative_summary','stage condition B arm endpoints oldViolations newViolations reachedCap maximum',
         ([*k,d['n'],d['old'],d['new'],d['cap'],d['max']] for k,d in sorted(a.items())))
    tab('test_values','family unit port n x y exactStatistic lowerOrUpper_1e9 statisticalGate pointChecks decision',
         ([r['family'],r['name'],r['port'],r['n'],r.get('x',''),r.get('y',''),r['test'],r['bound'],r['passed'],json.dumps(r['point'],sort_keys=True),r['ok']] for r in v['items']))
    return a
def measure(js):
    for j in js:
        last=[format(i,'02b')+'-'+PORT[k] for i,q in enumerate(j.boards) for k,s in enumerate(q.scores) if s.e==j.sig[0]]
        yield [j.seed,j.cond,j.b,j.arm,max(s.e for q in j.boards for s in q.scores[:4]),*j.sig[:4],j.size,'/'.join(last)]
def outcome():
    v,f,neg,z=decide()
    assert v==jread('verdict.json')
    a=tables(v,f)
    output('work.csv','seed condition B arm E4 E6 A F bursts bytes last',measure(packets()))
    print('tables ready',sum(h['ok'] for h in v['items']),v['passed'],round(used(),1))
if __name__=='__main__':outcome()

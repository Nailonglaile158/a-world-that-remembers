"""Read only round11..13 data. Replay frozen rules only, no alternate dynamics."""
from pathlib import Path
from collections import Counter,defaultdict
from itertools import combinations
import hashlib,json,csv,base64,zlib
HERE=Path(__file__).resolve().parent
sources={}
def read(n,file):
    assert n in (11,12,13)
    data=(HERE.parent/f'round{n}'/file).read_bytes()
    sources[f'round{n}/{file}']=hashlib.sha256(data).hexdigest()
    return data
def get(n,file):return json.loads(read(n,file+'.json'))
def sha(ss):return hashlib.sha256(''.join(s+'\n' for s in ss).encode()).hexdigest()
def parse(s):
    a=iter(s)
    def f():
        if next(a)=='.':return None
        b=int(next(a));l,r=f(),f()
        assert next(a)==')'
        return b,l,r,'init'
    return f()
def string(x):
    return '.' if not x else f'({x[0]}{string(x[1])}{string(x[2])})'
def k(x):return x and not (x[1] or x[2])
def one(x):return bool(x[1])!=bool(x[2])
def sizes(s):return s.count('('),s.count('..')
def fold(x,off=False,path=''):
    if not x:return None
    b,l,r,was=x
    if k(x):return b,None,None,('leaf',path,was)
    side=int(bool(r) and (not b or not l))
    a=fold(l,side==0,path+'0');d=fold(r,side==1,path+'1')
    if off:return b,a,d,('pass',path,was)
    c=(d if side else a)
    v,u,w=c[:3]
    dbl=int(bool(a and d))
    t=b^v^1;i=(b&v)^side^dbl
    alt=(not w and bool(a)!=bool(u)) if side else (not u and bool(w)!=bool(d))
    spec=('R' if side else 'L')+('!' if alt else '-')+str(dbl)
    def made(role,z,left,right):
        return z,left,right,(role+spec,path,str(b)+str(v),was,c[3][-1])
    if side:
        j,m,n=(a,u,w) if alt and not a else (u,w,a) if alt else (a,w,u)
        return made('T',t,made('I',i,j,m),n)
    j,m,n=(d,u,w) if alt else (w,u,d)
    return made('T',t,j,made('I',i,m,n))
def replay(old,rule):
    assert rule in ('S1b','S1f','S1g','S1c','S1h')
    mid=fold(old);op=[];ed=Counter()
    def grow(x,run=0,g=None,path=''):
        if not x:return None
        b,l,r,tag=x
        def expand(z):
            ed['expand']+=1
            return z,(None), (1-z,None,None,'exp'+str(z)), 'stalk'
        if k(x):return expand(b)
        if one(x) and run>=2 and k(l or r):
            h=(l or r)[0]
            if h and b and g:
                ed['bud']+=1
                return b,(h,None,None,'budL'),(1-h,None,None,'budR'),'fork'
            ed['absorb']+=1
            return b^h,None,None,'abs'+str(b)+str(h)
        if l and r:
            if k(l) and k(r):return b,expand(l[0]),(r[0],None,None,'twinR'),'pair'
            if k(r):
                pair=str(r[0])+str(b)
                op.append((pair,tag,r[3],path,string(x)))
                left=grow(l,0,b,path+'0')
                if (rule=='S1f' and pair=='11' or rule=='S1g' and r[0] and one(l) or rule=='S1c' and r[0] or rule=='S1h' and pair=='10'):
                    return b,left,(1,None,None,'immune'),'saved'
                ed['death']+=1
                return b^r[0]^1,left,None,'death'
            if k(l):return b,(l[0],None,None,'holdL'),grow(r,0,b,path+'1'),'other'
        h=run+1 if one(x) else 0
        return b,grow(l,h,b,path+'0'),grow(r,h,b,path+'1'),'other'
    out=grow(mid)
    return out,ed,op,mid
def reconstruct(tr,edits):
    cycles={};rare=[];tables={};compact={};verified=0
    for rule,Q in [('S1b','A'),('S1f','A'),('S1f','B')]:
        freq=defaultdict(Counter);parents=defaultdict(Counter);paths=Counter()
        for item in get(13,'inputs'):
            idx=item['id'];data=item['stateful']
            for h,s in ({'base':data['base']} if Q=='A' else data['histories']).items():
                key=idx+'/'+h
                ref=tr[rule][Q][idx]
                if Q=='B':ref=ref[h]
                end=ref['stop'];rep=ref['repeat'];length=end
                x=parse(s);seq=[s];led=Counter()
                for step in range(1,length+1):
                    y,e,ops,m=replay(x,rule)
                    copies=1
                    for name,val in e.items():led[name]+=val*copies
                    for pair,tag,ktag,path,local in ops:
                        freq[tag[0]][pair]+=copies
                        parents[ktag[0]+'/'+ktag[-1]][pair]+=copies
                        paths[':'.join([tag[0],tag[2],ktag[0],ktag[-1],pair])]+=copies
                        if pair=='11':
                            rare.append(dict(rule=rule,queue=Q,id=key,step=step,multiplicity=copies,
                                 parent=tag,terminal=ktag,path=path,site=local,old=string(x),mid=string(m),new=string(y),
                                 recent=seq[-5:]))
                    x=y;seq.append(string(x))
                assert sha(seq[:rep[1]+1] if rep else seq)==ref['prefix_sha256'],(rule,key,sha(seq),ref)
                assert led==+Counter(edits[rule][Q][key]),(key,led,edits[rule][Q][key])
                verified+=1
                if rule=='S1b' and rep and rep[2] in (69,169):
                    ring=seq[rep[0]:rep[1]]
                    assert len(set(ring))==rep[2] and seq[rep[1]]==ring[0]
                    j=ring.index(min(ring));canon=ring[j:]+ring[:j];digest=sha(canon)
                    c=cycles.setdefault(digest,dict(period=len(ring),states=canon,members={},
                          N=Counter(sizes(z)[0] for z in ring),K=Counter(sizes(z)[1] for z in ring),
                          NK=Counter('%d,%d'%sizes(z) for z in ring)))
                    assert c['states']==canon
                    c['members'][idx]=[rep[0],rep[1],j]
        tables[rule+Q]=dict(by_parent=freq,by_terminal=parents,paths=paths)
    for a,b in combinations(cycles,2):
        x,y=map(lambda h:set(cycles[h]['states']),(a,b))
        compact[a+'/'+b]=len(x&y)
    return dict(hash_and_ledger_checks=verified,cycles=cycles,intersections=compact,origin=tables,rare=rare)
def reads(n,rule,diag):
    grouped=defaultdict(dict)
    for row in csv.DictReader(read(n,'readings.csv').decode().splitlines()):
        if row['rule']==rule and row['delay']=='512' and row['queue'] in ('B','C'):
            row['J']=row['P0']+row['P1']
            grouped[row['input_id'],row['queue']][row['history']]=row
    out={};ids={};details={}
    for q in ('B','C'):
        sums=defaultdict(Counter);lists=defaultdict(lambda:defaultdict(list))
        for (r,w),group in grouped.items():
            if w!=q:continue
            assert len(group)==8
            ok={h:x for h,x in group.items() if x['state']}
            states=Counter(x['state'] for x in ok.values())
            details[r+q]={}
            for ch in ['state','N','P0','P1','J']:
                cc=Counter(x[ch] for x in ok.values())
                assert '' not in cc
                sums[ch]['valid']+=len(ok)
                sums[ch]['distinct']+=len(cc)
                sums[ch]['distinct_complete']+=len(cc) if len(ok)==8 else 0
                details[r+q][ch]=[len(cc),sum(i==1 for i in cc.values())]
                for h,x in group.items():
                    z=r+'/'+h
                    typ='missing' if h not in ok else 'merged' if states[x['state']]>1 else 'collision' if cc[x[ch]]>1 else 'unique'
                    sums[ch][typ]+=1;lists[ch][typ].append(z)
                    if ch=='state' or h not in ok:continue
                    if cc[x[ch]]==1 and x[ch] and x['state']:assert states[x['state']]==1
                    if q=='B' and typ=='collision':
                        others=[a for a in ok.values() if a[ch]==x[ch] and a['history']!=h]
                        for c2 in ('N','J','P0','P1'):
                            sums[ch]['unique_in_'+c2]+=int(sum(a[c2]==x[c2] for a in ok.values())==1)
                        sums[ch]['all_same_topology']+=int(all(a['state'].translate(str.maketrans('','','01'))==x['state'].translate(str.maketrans('','','01')) for a in others))
        out[q]=dict(counts=sums,ids=lists)
    for ch in ['N','P0','P1','J']:
        counts=Counter();loss=defaultdict(list);hits=set()
        for (r,w),base in grouped.items():
            if w!='B':continue
            for h,x in grouped[r,'C'].items():
                z=r+'/'+h
                if not x[ch]:reason='absent'
                else:
                    dist={a:sum(i!=j for i,j in zip(x[ch],v[ch])) for a,v in base.items()}
                    winners=[a for a in dist if dist[a]==min(dist.values())]
                    reason='hit' if winners==[h] else 'tie' if h in winners else 'wrong'
                    if reason=='hit':hits.add(z)
                source=next(t for t,l in out['B']['ids'][ch].items() if z in l)
                counts[source+'_'+reason]+=1;loss[source+'_'+reason].append(z)
        ref=diag['candidates'][rule]['C']['identity'][ch]
        assert len(hits)==ref['strict'] and out['B']['counts'][ch]['unique']==ref['clean_unique']
        ids[ch]=dict(counts=counts,ids=loss)
    windows={}
    if rule in ('S1g','S1h','S1c'):
        for (r,q),grp in grouped.items():
            if q!='B':continue
            traces={}
            for h,row in grp.items():
                if r+'/'+h not in out['B']['ids']['N']['collision']:continue
                x=parse(row['state']);states=[];roots=[];bits=''
                for _ in range(32):
                    x=replay(x,rule)[0];states.append(string(x))
                    b,l,right=x[0],int(bool(x[1])),int(bool(x[2]))
                    roots.append((b,l,right));bits+=str(b^l)+str(b^right)
                assert bits==row['N']
                traces[h]=states,roots
            for h,j in combinations(traces,2):
                if grp[h]['N']!=grp[j]['N']:continue
                a,b=traces[h];c,d=traces[j]
                windows[r+'/'+h+'~'+j]=dict(first_equal=next((i for i,(l,m) in enumerate(zip(a,c),1) if l==m),None),
                    raw_root_diff=sum(l!=m for l,m in zip(b,d)),J_distinct=grp[h]['J']!=grp[j]['J'])
    return dict(**out,matching=ids,groups=details,collision_window=windows)
def ledgers(n,diag,tr):
    result={}
    for c,v in diag['edits'].items():
        result[c]={}
        for q in ('A','B'):
            rows=defaultdict(Counter)
            for key,e in v[q].items():
                a,h=key.split('/')
                t=tr[c][q][a]
                if q=='B':t=t[h]
                deltaK=t['K_end']-t['K_init'];deltaN=t['N_end']-t['N_init']
                assert deltaK==e['bud']-e['death']+e['fold_delta_K']+e['new_parent_K']
                assert deltaN==e['expand']-e['absorb']+e['bud']-e['death']
                for group in ('all','cross' if t['exploded'] else 'finish'):
                    row=rows[group];row.update(e);row.update(steps=t['stop'],n=1,dK=deltaK,dN=deltaN)
            result[c][q]=rows
    assert sum(v[q]['all']['n'] for v in result.values() for q in ('A','B'))==624
    return result
def drift(tr):
    bins=defaultdict(Counter)
    for key,a in tr['A'].items():
        n,k=[zlib.decompress(base64.b64decode(a[f+'_series'])) for f in 'NK']
        assert len(n)==len(k)==a['stop']+1 and (n[-1],k[-1])==(a['N_end'],a['K_end'])
        for x,y,u,v in zip(n,n[1:],k,k[1:]):
            for b in ['N'+str(sum(x>=i for i in (20,40,80))), 'K'+str(sum(u>=i for i in (4,8,12,16)))]:
                bins[b].update(frames=1,dN=y-x,dK=v-u)
    return bins
def lineage(rare):
    bycase={}
    for a in rare:
        if a['step']!=4:continue
        x=parse(a['recent'][0]);rows=[]
        for i in range(1,7):
            x,_,ops,mid=replay(x,'S1f')
            def visit(z,path):
                if z:
                    if k(z) and z[0]:yield (path,z[3])
                    yield from visit(z[1],path+'0')
                    yield from visit(z[2],path+'1')
            rows.append(dict(t=i,mid=string(mid),post=string(x),K1=list(visit(mid,'')),op=ops))
        bycase[a['id']]=rows
    return bycase
def main():
    d=dict(drift={},ledgers={},observations={},sources=sources)
    for n,cs in [(11,['G2b','S1b']),(12,['S1c']),(13,['S1f','S1h','S1g'])]:
        dg=get(n,'diagnostics');tr=get(n,'trajectories_summary')
        d['ledgers'][n]=ledgers(n,dg,tr)
        for c in cs:
            d['observations'][c]=reads(n,c,dg)
            d['drift'][c]=drift(tr[c])
        if n==13:
            d.update(reconstruct(tr,dg['edits']))
            d['death_rates']=dg['death_rates']
            d['lineage']=lineage(d['rare'])
            for q in 'AB':
                a=Counter()
                for v in d['origin']['S1f'+q]['by_parent'].values():a.update(v)
                assert a['11']==sum(a.values())-dg['death_rates']['S1f'][q]['deaths']
                assert sum(a.values())==dg['death_rates']['S1f'][q]['eligible']
            for ring in d['cycles'].values():
                agg=Counter()
                for state in ring['states']:agg.update(replay(parse(state),'S1b')[1])
                ring['edits']=agg
    assert d['ledgers'][11]['S1b']==d['ledgers'][12]['S1b']==d['ledgers'][13]['S1b']
    (HERE/'diagnosis.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':main()

#!/usr/bin/env python3
"""Run with python3 -B sim_r19.py. Only writes into this directory."""
import sys
sys.dont_write_bytecode=True
import hashlib, json, csv, time, zipfile, subprocess, math
from pathlib import Path
from collections import Counter
from itertools import product, combinations
from concurrent.futures import ProcessPoolExecutor
from experiment import Model,wt
from verify import Ref

ROOT=Path(__file__).resolve().parent
S=11
T=200
SEEDS=[13,97,509,3049,8123,17011,27077,65537]
TIMES=[0,1,2,5,10,20,50]
def sha(b):
    return hashlib.sha256(b).hexdigest()
def js(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'))
def put(name,x):
    (ROOT/name).write_text(json.dumps(x,indent=2,sort_keys=True,ensure_ascii=False)+'\n')
def score(ok):
    return 'PASS' if ok else 'FAIL'
def protected():
    home=ROOT.parents[1]
    paths=subprocess.check_output(['git','ls-files','-z',':/'],cwd=home).decode().strip('\0').split('\0')
    paths=[p for p in paths if not p.startswith('atom/round19/')]
    paths.append('atom/stage4b_design/STAGE4B_THEORY.md')
    return {p:sha((home/p).read_bytes()) for p in sorted(set(paths))}
def move(p,c,k=1,side=S):
    q=list(p)
    q[c//2]+=k*(-1)**c
    if side:
        q[c//2]%=side
    return tuple(q)
def diff(x,y):
    return tuple((a-b)%S for a,b in zip(x,y))
def dist(x,y):
    return sum(min(a,S-a) for a in diff(x,y))
def ham(a,b):
    return sum(wt(a.get(x,0)^b.get(x,0)) for x in a.keys()|b.keys())
def pack(m):
    return [[*x,v] for x,v in sorted(m.items())]
def digest(m):
    return sha(js(pack(m)).encode())
def normal(P):
    if not P:
        return ()
    freqs=Counter(i for x,i in P)
    c=min(freqs,key=lambda i:(freqs[i],i))
    return min(tuple(sorted((i,diff(x,y)) for x,i in P)) for y,j in P if j==c)
def first(keys):
    found={}
    for i,k in enumerate(keys):
        if k in found:
            return dict(start=found[k],period=i-found[k],repeat=i)
        found[k]=i
    return None

def inputs(d):
    o=(0,)*d
    cases={'solo':[(o,0)],'head':[(move(o,0,-1),0),(move(o,1,-1),1)],
           'orth':[(move(o,0,-1),0),(move(o,2,-1),2)],
           'all':[(move(o,c,-1),c) for c in range(2*d)],
           'triple':[(move(o,c,-1),c) for c in (0,1,2)]}
    for j,seed in enumerate(SEEDS):
        state=seed
        def rnd(n):
            nonlocal state
            state=(1664525*state+1013904223)%(2**32)
            return (state>>8)%n
        P=[]
        for _ in range(100000):
            z=tuple(rnd(S) for i in range(d))
            c=rnd(2*d)
            new=[(z,c)]
            if j>=4:
                b=(c+2+2*rnd(d-1))%(2*d)
                b=(b//2)*2+rnd(2)
                k=1+rnd(4)
                new=[(move(z,c,-k),c),(move(z,b,-k),b)]
            if len(set(x for x,i in new))<len(new):
                continue
            if any(x==y or (i==h and dist(x,y)<5) for x,i in new for y,h in P):
                continue
            P.extend(new)
            if len(P)==4*d:
                break
        assert len(P)==4*d
        cases['seed'+str(seed)]=sorted(P)
    box=[]
    for a,b in product((0,5),repeat=2):
        z=(a,b)+(0,)*(d-2)
        box.extend([(z,int(a==0)),(z,2+int(b==0))])
    cases['open']=box
    return cases

def check(d,bare=False):
    start=time.perf_counter()
    m=Model(d,S,bare)
    r=Ref(d,S,bare)
    n=2*d
    o=(0,)*d
    k=2*d+1
    assert m.theta==[4,5,6,7][d-2]
    assert len(m.near(o))==len(set(m.near(o)))==k
    assert len(m.exact)==2**n and min(map(wt,m.guard[1:]))==d
    assert all(m.guard[i]==r.witness[i] for i in range(2**n))
    ball=[x for x in product(range(-3,4),repeat=d) if sum(map(abs,x))<=3]
    ports=sum(2**i*math.comb(d,i)*math.comb(3,i) for i in range(1,min(d,3)+1))
    assert len(ball)==len({tuple(a%S for a in p) for p in ball})==ports+1
    assert max(len(set(m.near(o))&set(m.near(tuple(a%S for a in p)))) for p in ball if p!=o)==2
    cases=inputs(d)
    info=dict(d=d,S=S,cells=S**d,ports=ports,edges_per_cell=ports//2,edges_total=ports*S**d//2,
              bits=m.width,signal_bits=n,check_bits=m.width-n,radius=3,theta=m.theta,t_err=d-1,K=k)
    counts=Counter()
    traces={}
    def run(name,P,H,model=m,ref=r,flip=(),natural=False):
        a=model.encode(P)
        b=model.encode(P)
        c=ref.encode(P)
        for p,i in flip:
            for f in (a,b,c):
                f[p]=f.get(p,0)^(1<<i)
                if not f[p]:
                    del f[p]
        saved=[]; paths=[]; hashes=[]; hits=[]; turns=[]; ghosts=[]; loads=[]; used=[]; bad=[]
        now=sorted(P)
        for t in range(H+1):
            assert a==b==c,(name,t)
            h=digest(a)
            assert h==digest(b)==digest(c)
            hashes.append(h)
            counts['frames']+=1
            saved.append(a)
            paths.append(now)
            if natural:
                assert model.encode(now)==a and len(now)==len(set(now))
                loads.append(sum(wt(v&model.mask) for v in a.values()))
                used.append(len({i for x,i in now}))
                bad.append(sum(1 for (x,i),(y,j) in combinations(now,2)
                               if i==j and sum(map(abs,(a0-b0 for a0,b0 in zip(x,y))))<5) if not model.side else
                           int(any(i==j and dist(x,y)<5 for (x,i),(y,j) in combinations(now,2))))
            if t==H:
                break
            res=model.step(a)
            again=model.step(b)
            alt=ref.step(c)
            assert res==again==alt,(name,t,'independent transition')
            a,now,hit,turn,raw=res
            b=again[0]; c=alt[0]
            assert len(now)==len(set(now))
            if natural and not bare:
                assert len(now)==len(P)
            hits.append(hit); turns.append(turn); ghosts.append(raw-len(now))
        traces[name]=hashes
        if natural:
            exact=first(hashes)
            if exact: assert saved[exact["start"]]==saved[exact["repeat"]]
            peak=max(map(len,paths))
            peak_bits=max(sum(wt(v) for v in x.values()) for x in saved)
            first_gain=next((j for j in range(1,len(paths)) if len(paths[j])>len(paths[j-1])),None)
            # Normalize the actual field. The extra centers of the ablation
            # cannot be inferred uniquely from an overlapping bit map.
            full=[sorted(x.items()) for x in saved]
            cache={}
            if model.side:
                for h0,row in zip(hashes,full):
                    if h0 not in cache:
                        cache[h0]=normal(row)
            rel=first([cache[h0] for h0 in hashes]) if model.side else None
            tail=full[-21:]
            speed=None
            if model.side and tail[-1] and len(set(hashes[-21:]))>1:
                for y,j in tail[1]:
                    if tail[0][0][1]!=j:
                        continue
                    v=diff(y,tail[0][0][0])
                    if all(sorted((tuple((z+t*w)%S for z,w in zip(x,v)),i) for x,i in tail[0])==row
                           for t,row in enumerate(tail)):
                        speed=v
                        break
            return dict(initial=len(P),final=len(now),survival=min(1,len(now)/len(P)),count_ratio=len(now)/len(P),max_particles=peak,first_gain=first_gain,physical_peak=peak_bits,
                        live_bits_peak=max(loads),directions_peak=max(used),collision_sites=sum(hits),
                        effective_sites=sum(turns),collision_frames=[i for i,h in enumerate(hits) if h],
                        effective_frames=[i for i,h in enumerate(turns) if h],exact=exact,mod_translation=rel,empty=not now,static=len(set(hashes[-21:]))==1,
                        drift=bool(speed and any(speed)),velocity=speed,fragment_rate=0,
                        close_frames=sum(bool(x) for x in bad),ghost_votes_rejected=sum(ghosts),ballistic=sum(turns)==0 and first_gain is None,
                        initial_density=len(P)/S**d if model.side else None,trace=sha(''.join(hashes).encode()))
        return saved,paths,hits,turns

    natural={name:run(name,p,T,natural=True) for name,p in cases.items() if name!='open'}
    op=run('open',cases['open'],T,Model(d,0,bare),Ref(d,0,bare),natural=True)
    op.update(a=4,b=4,old_product=16,beyond=op['effective_sites']>16,space='Z^d')
    assert op['effective_sites']==160 and op['exact']['period']==5
    assert op['collision_frames']==list(range(0,200,5))
    multi=[a for j,a in natural.items() if j.startswith('seed')]
    g1=dict(status=score(not bare and not any(v['first_gain'] for v in natural.values())),sample_status=score(not any(v['first_gain'] for v in natural.values())),universal_count_bound=not bare,runs_equal=True,independent_equal=True,fragment_rate=0,
            peak_particles=max(v['max_particles'] for v in natural.values()),
            peak_active_bits=max(v['live_bits_peak'] for v in natural.values()),
            peak_directions=max(v['directions_peak'] for v in natural.values()),
            ghost_votes_rejected=sum(v['ghost_votes_rejected'] for v in natural.values()))
    slow=sum(not (v['empty'] or v['static'] or v['drift']) and
             (v['mod_translation'] is None or v['mod_translation']['period']>2*S) and
             any(t>=100 for t in v['collision_frames']) and v['effective_sites']>0 for v in multi)
    g2=dict(status=score(slow>=4 and op['beyond'] and (op['exact'] is None or op['exact']['period']>12)),cases=natural,
            open=op,qualified_seeds=slow,survival=sum(v['survival'] for v in multi)/8,
            collisions=sum(v['collision_sites'] for v in multi),effective=sum(v['effective_sites'] for v in multi),
            static=sum(v['static'] for v in multi),drift=sum(v['drift'] for v in multi),
            periods=[v['exact']['period'] if v['exact'] else None for v in multi],
            reduced=[v['mod_translation']['period'] if v['mod_translation'] else None for v in multi])
    g3rows=[]
    for i,(ca,cb) in enumerate(product((0,1),(2,3))):
        A=[(move(o,ca,-1),ca)]
        B=[(move(o,cb,-1),cb)]
        star=[(move(B[0][0],ca,3),cb)]
        W=[((5,5)+(0,)*(d-2),ca^1)]
        port=move(o,ca,-1)
        for watcher in (0,1):
            ys={}; vectors={}; active={}; raw={}; centers={}
            for key,base in [('empty',[]),('A',A),('B',B),('AB',A+B),('star',A+star)]:
                states,paths,hits,turns=run('g3-%d-%d-%s'%(i,watcher,key),base+W*watcher,2)
                raw[key]=states[-1].get(port,0)
                ys[key]=raw[key]&m.mask
                active[key]=sum(turns)
                centers[key]=paths[-1]
                if watcher:
                    q=move(W[0][0],ca^1,2)
                    assert (q,ca^1) in paths[-1]
                    vec=[diff(x,q) for x,h in paths[-1] if x!=q]
                    vectors[key]=sorted(vec)
            inter=ys['AB']^ys['A']^ys['B']^ys['empty']
            ok=bool(inter and active['AB']==1 and active['star']==0)
            if watcher:
                ok=ok and vectors['AB']!=sorted(vectors['A']+vectors['B'])
            g3rows.append(dict(pair=[ca,cb],watcher=watcher,port=port,full_words=raw,Y=ys,I=inter,
                               vectors=vectors,centers=centers,active=active,status=score(ok)))
    g3=dict(status=score(all(x['status']=='PASS' for x in g3rows)),rows=g3rows,
            passed=sum(x['status']=='PASS' for x in g3rows))
    rows=[]
    # A same-channel empty neighbor, next to the imminent crossing.
    for site,P in [('vacuum',[]),('moving',[(o,0)]),('near',cases['orth'])]+([] if bare else [('guard',cases['orth'])]):
        base=run('g4-'+site+'-base',P,50)[0]
        target=move(o,1) if site=='guard' else o
        if site=='near':
            pattern=[(x,0) for x in m.near(o) if x not in m.near(move(o,1))]
            pattern.append((move(o,0,2),0))
        elif site=='guard':
            pattern=[(target,n+j) for j in range(4)]
        else:
            pattern=[(x,0) for x in m.near(o)]
        for size in range(1,5):
            damage=pattern[:size]
            assert len(set(damage))==size
            alt=run('g4-'+site+'-'+str(size),P,50,flip=damage)[0]
            ds=[ham(a,b) for a,b in zip(base,alt)]
            assert ds[0]==size
            if size<d:
                assert not any(ds[1:])
            kind='healed' if ds[1]==0 else ('bounded_50' if max(ds[1:])<=4*m.width*k else 'avalanche')
            rows.append(dict(site=site,k=size,flips=damage,dh=ds,samples=[ds[u] for u in TIMES],
                             outcome=kind,status=score(ds[1]==0)))
    g4=dict(status=score(all(x['dh'][1]==0 for x in rows if x['k']<d)),
            times=TIMES,rows=rows,healed=[sum(x['k']==l and x['dh'][1]==0 for x in rows) for l in range(1,5)])
    dense=[(move(o,c),0) for c in range(n)]
    original=run('dense-base',dense,50)[0]
    wound=[(o,0 if bare else n)]
    altered=run('dense-hit',dense,50,flip=wound)[0]
    distances=[ham(x,y) for x,y in zip(original,altered)]
    g1['dense_count_pair']=[len(dense),len((m.step(original[0]))[1])]
    assert g1['dense_count_pair'][1]==n+int(bare)
    g4['dense_stress']=dict(flips=wound,dh=distances,status=score(distances[1]==0))
    g4['sparse_status']=g4['status']
    assert bare or distances==[1]+[d]*50
    g4['dense_stress'].update(samples=[distances[u] for u in TIMES],outcome='healed' if distances[1]==0 else ('bounded_50' if max(distances[1:])<=4*m.width*k else 'avalanche'))
    g4['status']=score(distances[1]==0 and g4['sparse_status']=='PASS')
    costs=dict(status=score(m.width<=n and ports//2<56),bits_over=m.width-n,hard_radius=score(info['radius']<=3))
    g2['ballistic_seeds']=sum(x['ballistic'] for x in multi)
    g2['seed_order']=SEEDS
    g2['seed_density']=4*d/S**d
    report=dict(parameters=info,G1=g1,G2=g2,G3=g3,G4=g4,cost=costs,
                status=score(all(z['status']=='PASS' for z in (g1,g2,g3,g4,costs))),
                reasons=[cause for cause,flag in [('physical_bits_over_2d',m.width>n),('shared_edges_at_least_56',ports//2>=56),
                ('dense_one_bit_not_healed',distances[1]>0),('nonconservative',g1['status']=='FAIL'),('open_short_cycle',op['exact'] is not None and op['exact']['period']<=12),('few_long_multibody_cases',slow<4)] if flag])
    report['seconds_full_dimension']=round(time.perf_counter()-start,6)
    return report,counts['frames'],traces

def paired(d):
    main,count,seq=check(d)
    ctrl,n2,s2=check(d,True)
    main['bare_2d_control']=ctrl
    seq.update({'bare-'+k:v for k,v in s2.items()})
    return main,count+n2,seq

def main():
    if not __debug__:
        raise RuntimeError('Run without -O')
    start=time.perf_counter()
    before=protected()
    old=json.loads((ROOT/'protected-before.json').read_text())
    assert before==old,'protected file set differs'
    inputs_all={'D'+str(d):inputs(d) for d in range(2,6)}
    put('inputs.json',inputs_all)
    with (ROOT/'cases.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['dimension','suite','case','steps'])
        for dim,group in inputs_all.items():
            for key in group:
                w.writerow([dim,'G1/G2',key,200])
            for key in ['dense-hit','dense-base']:
                w.writerow([dim,'G4',key,50])
            for i,j,key in product(range(4),range(2),['empty','A','B','AB','star']):
                w.writerow([dim,'G3','g3-%d-%d-%s'%(i,j,key),2])
            for site,l in product(['vacuum','moving','near','guard'],['base',1,2,3,4]):
                w.writerow([dim,'G4','g4-%s-%s'%(site,l),50])
    with (ROOT/'cases.csv').open() as f:
        records=list(csv.reader(f))[1:]
    with (ROOT/'cases.csv').open('a',newline='') as f:
        w=csv.writer(f)
        for dim,suite,key,steps in records:
            if '-guard-' not in key:
                w.writerow([dim,suite,'bare-'+key,steps])
    with ProcessPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(paired,range(2,6)))
    with (ROOT/'cases.csv').open() as f:
        csvlist=list(csv.reader(f))[1:]
    summary={}; verification={'differing_rows':0,'frames':0,'dimensions':{}}
    with (ROOT/'frames.sha256').open('w') as f:
        for d,(result,num,frames) in enumerate(results,2):
            tag='D%d'%d
            summary[tag]=result
            verification['frames']+=num
            verification['dimensions'][tag]=dict(frames=num,status=result['status'],G3=result['G3'],G4=result['G4'],
                open=result['G2']['open'],traces={k:v['trace'] for k,v in result['G2']['cases'].items()})
            ctrl=result['bare_2d_control']
            verification['dimensions'][tag]['bare_2d_control']={k:ctrl[k] for k in ['status','G1','G3','G4']}
            verification['dimensions'][tag]['bare_2d_control'].update(open=ctrl['G2']['open'],
                traces={k:v['trace'] for k,v in ctrl['G2']['cases'].items()})
            assert {k:len(v)-1 for k,v in frames.items()}=={key:int(t) for dim,suite,key,t in csvlist if dim==tag}
            for key,seq in frames.items():
                for index,h in enumerate(seq):
                    f.write('%s  %s/%s/%03d\n'%(h,tag,key,index))
            print(tag,num,round(result['seconds_full_dimension'],3),result['G2']['periods'],
                  result['G2']['reduced'],result['G3']['passed'],result['G4']['healed'],flush=True)
    verification['seconds_parallel']=round(time.perf_counter()-start,6)
    verification['hash_match']=True
    verification['protected_file_count']=len(before)
    verification['identical_protected']=protected()==before
    verification['frames_sha256']=sha((ROOT/'frames.sha256').read_bytes())
    put('summary.json',summary)
    put('verification.json',verification)
    after=protected()
    assert after==before
    put('protected-after.json',after)
    design=(ROOT/'SPEC.md').read_bytes().split('## 非盲附录'.encode())[0]
    (ROOT/'DESIGN.md').write_bytes(design)
    (ROOT/'design.sha256').write_text(''.join(sha((ROOT/key).read_bytes())+'  '+key+'\n' for key in ['DESIGN.md','SPEC.md']))
    names=['DESIGN.md','REVIEW.md','cases.csv','inputs.json']
    with zipfile.ZipFile(ROOT/'AGY-blind.zip','w') as z:
        for key in names:
            z.writestr(zipfile.ZipInfo(key),(ROOT/key).read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(ROOT/'AGY-blind.zip') as z:
        assert z.namelist()==names and z.testzip() is None
    (ROOT/'SHA256SUMS.txt').write_text(''.join(sha(p.read_bytes())+'  '+p.name+'\n' for p in sorted(ROOT.iterdir())
        if p.is_file() and p.name!='SHA256SUMS.txt'))
if __name__=='__main__':
    main()

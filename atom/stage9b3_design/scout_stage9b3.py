import sys
sys.dont_write_bytecode=True
import math, json, hashlib, os, time
from pathlib import Path
from functools import lru_cache
from random import Random
from itertools import product, combinations
from collections import Counter, defaultdict, deque
from statistics import mean, stdev
from multiprocessing import get_context

ROOT=Path(__file__).resolve().parent
SIZES=(6,10,14)
PPM=(1500,2250,3375,5063)
def pop(x):return bin(x).count("1")
def indices(x):return [j for j in range(x.bit_length()) if x>>j&1]
def mask(ids):return sum(1<<j for j in ids)
# Slot addresses, not physical wires: columns are indexed in each layer's
# direction of travel. All cross-layer connections are at the same x,y.
@lru_cache(None)
def board(B):
    assert B>=2
    n=B*B
    pred=[];voters=[];clients=[[] for _ in range(6*n)]
    for i in range(6*n):
        a,s=divmod(i,n);c,y=divmod(s,B)
        # layer 0 reads layer 5 at the very same west face
        base=(i-y-B) if a or c else 6*n-B
        pred.append(tuple(base+h for h in (y,y-1,y+1) if 0<=h<B))
        v=[a*n+k*B+h for k in (c-1,c,c+1) if 0<=k<B
           for h in (y-1,y,y+1) if 0<=h<B]
        if not len(v)%2:v.append((a^1)*n+(B-1-c)*B+y)
        assert len(v) in (5,7,9)
        voters.append(tuple(v))
        for j in v:clients[j].append(i)
    return pred,voters,clients

# Symbol q+2*v; no true input/epoch or provenance is used in the gates.
@lru_cache(None)
def tables(mode):
    m=1 if mode=='raw' else 3
    r=(1<<m)-1
    center=tuple((d&1)*r+(d>>1)*(r+1)*r for d in range(4))
    pilot=[];plain=[];joint=[[],[]];cert=[];vote_cert=[]
    for x in range(1<<(2*m)):
        u=pop(x&r);v=pop(x>>m);q=int(2*u>m);b=int(2*v>m)
        pilot.append(q^b);plain.append(q+2*b)
        for parity in (0,1):
            total=u+(m-v if parity else v)
            a=int(total>m)
            joint[parity].append(4 if total==m else a+2*(a^parity))
        vote_cert.append(bool(q and b))
        cert.append(u+v>m if mode=='joint' else bool(q and b))
    return 2*m,center,pilot,plain,joint,cert,vote_cert

def majority(row,bits):
    return int(sum(bits[j] for j in row)>len(row)//2)

def decision(i,s,pred,B):
    # Return None on refusal. Decoded upstream payload and request are both used.
    if s[i]==4:return None
    p=pred[i];a=s[p[0]]
    if a==4 or any(s[j]!=a for j in p[1:]):return None
    out=a^3 if i<B else a
    return out if out==(s[i]^3) else None

def decode_all(raw,B,mode,tie=None):
    _,_,pil,d,joint,*_=tables(mode)
    if mode!='joint':return [d[x] for x in raw]
    votes=[pil[x] for x in raw]
    result=[]
    for i,row in enumerate(board(B)[1]):
        b=majority(row,votes);v=joint[b][raw[i]]
        if v==4 and tie is not None:v=tie+2*(tie^b)
        result.append(v)
    return result

def fault_positions(random,den,N):
    j=int(math.log1p(-random())/den)
    while j<N:
        yield j
        j+=1+int(math.log1p(-random())/den)

def trial(job):
    B,ppm,rep,b,mode,H=job
    seed=450000000000+B*10**9+ppm*1000+rep*2
    noise=Random(seed).random;act=Random(seed+1).random
    den=math.log1p(-ppm/1e6)
    pred,voters,clients=board(B)
    w,center,pil,dec,joint,cert,pc=tables(mode)
    paired=mode=='joint';full=(1<<w)-1
    n=B*B;N=6*n
    raw=[center[2*b]]*N;symbol=[2*b]*N;pilot=[b]*N
    # Only the following audit variables, not the physical rule, know ages.
    height=[0]*N;tag=[full]*N;trusted=[True]*N;vp=[True]*N
    pub=[2*b]*N
    tx=rx=done=0;fired=attempts=healed=0
    received=[0,0];cohort=[0,0];output=[0,0]
    first_launch=first_complete=first_receive=0
    miss=None;failure=None;detail=None;trace_count=0
    for t in range(1,H+1):
        pos=0
        if ppm:
            touched=set();dirty=set()
            for loc in fault_positions(noise,den,w*N):
                h,bit=divmod(loc,w);raw[h]^=1<<bit
                tag[h]&=~(1<<bit);touched.add(h)
            for h in touched:
                x=pil[raw[h]]
                if x!=pilot[h]:
                    pilot[h]=x
                    if paired:dirty.update(clients[h])
                vp[h]=pc[tag[h]]
            check=dirty|touched
            # Simultaneous batch decoding. Changes to provenance alone never
            # change a symbol. The local vote may depend on a damaged neighbor.
            for h in check:
                symbol[h]=joint[majority(voters[h],pilot)][raw[h]] if paired else dec[raw[h]]
            if paired:
                inspect=set()
                for h in touched:inspect.update(clients[h])
                for h in inspect:
                    trusted[h]=cert[tag[h]] and bool(majority(voters[h],vp))
            else:
                for h in touched:trusted[h]=cert[tag[h]]
            # A published slot is a physical two-field interstage register.
            # Observe invalid consensus and unscheduled changes before any use.
            bad=sorted(h for h in check if symbol[h]!=pub[h])
            if bad:
                ties=[i for i in bad if symbol[i]==4]
                inconsistent=[i for i in bad if symbol[i]!=4 and (symbol[i]&1)^(symbol[i]>>1)!=b]
                # Static/transfer majority audit with erasures counting against.
                lost=[]
                for a in (0,3):
                    ages=height[a*n:(a+1)*n]
                    if min(ages)!=max(ages):continue
                    layer=symbol[a*n:(a+1)*n];desired=pub[a*n]
                    if any(sum(x!=4 and (x^desired)&bit==0 for x in layer)<=n//2 for bit in (1,2)):
                        lost.append(a)
                if lost:failure='rest'
                elif mode!='joint' and inconsistent and len(inconsistent)<N:failure='cut'
                elif paired and ties and all(majority(voters[i],pilot)==b for i in range(N)):
                    failure='tie_lock'
                elif ties or inconsistent:failure='context'
                else:failure='unscheduled'
                detail=[lost,[[i,raw[i],pub[i],symbol[i],tag[i]] for i in bad]]
                break
        for pos in range(1,N+1):
            attempts+=1;i=int(act()*N)
            cur=symbol[i];p=pred[i];incoming=symbol[p[0]]
            # Hot equivalent of decision(). Only local published fields are read.
            ok=(incoming==(cur if i<B else cur^3) and incoming==symbol[p[1]]
                and (len(p)==2 or incoming==symbol[p[2]]))
            old=raw[i]
            if ok:
                out=incoming^3 if i<B else incoming
                assert out==decision(i,symbol,pred,B)
                inc=int(i<B)
                target=height[i]+1
                if any(height[j]+inc!=target for j in p):
                    failure='order';detail=[i,height[i],[height[j] for j in p]];break
                if out!=((2*b)^(3*(target%2))):
                    failure='write';detail=[i,out,target];break
                edge=0 if i<B else (1 if 3*n<=i<3*n+B else -1)
                if edge>=0:
                    # True full opposite register at *every* edge transfer.
                    other=3*n if not edge else 0
                    level=target-inc
                    ref=(2*b)^(3*(level%2))
                    if any(height[j]!=level or symbol[j]!=ref for j in range(other,other+n)):
                        failure='delivery';detail=[i,target];break
                    if target!=cohort[edge]+1 or (edge==0 and rx!=level) or (edge==1 and tx!=level):
                        failure='double';detail=[i,target];break
                if not miss and (not trusted[i] or not all(trusted[j] for j in p)):
                    miss=[t,pos,i,[j for j in (i,)+p if not trusted[j]]]
                if edge>=0:
                    received[edge]+=1
                    if received[edge]==B:
                        received[edge]=0;cohort[edge]+=1
                        if edge:
                            rx+=1;output[out>>1]+=1
                            first_receive=first_receive or t
                        else:
                            tx+=1;first_launch=first_launch or t
                            if tx>=2:
                                done+=1;first_complete=first_complete or t
                                if not miss:trace_count+=1
                fired+=1;height[i]=target;pub[i]=out;symbol[i]=out
            else:
                out=cur
                if old!=center[cur]:healed+=1
            # Re-encode on refusal or success. No observer controls this write.
            raw[i]=center[out]
            # Before stopping, every context has the true parity. Replacing a
            # pilot with this local decoded parity can only reinforce its vote.
            if pilot[i]!=pil[raw[i]]:
                pilot[i]=pil[raw[i]]
                if paired:assert all(majority(voters[h],pilot)==pil[raw[i]] for h in clients[i])
            if not miss and trusted[i] and tag[i]!=full:
                tag[i]=full
                if not vp[i]:
                    vp[i]=True
                    if paired:
                        for h in clients[i]:
                            trusted[h]=cert[tag[h]] and bool(majority(voters[h],vp))
        if failure:break
    if not ppm:assert not failure and not miss and done and all(x==full for x in tag)
    assert symbol==decode_all(raw,B,mode)
    assert done==max(tx-1,0) and sum(output)==rx
    return dict(B=B,ppm=ppm,rep=rep,b=b,mode=mode,H=H,seed=seed,T=t,K=done,
        Te=miss[0] if miss else t,Ke=trace_count,reason=failure,detail=detail,position=pos,
        proof_loss=miss,attempts=attempts,updates=fired,heals=healed,launch=tx,receive=rx,
        partial=received,outputs=output,first=[first_launch,first_receive,first_complete],
        progress=[min(height),max(height)],state=bytes(raw).hex(),tags=bytes(tag).hex())

def jobs():
    work=[(B,p,j,b,mode,640 if not p else 65536)
         for B in SIZES for mode in ('raw','repeat','joint')
         for p in ((0,)+PPM if mode=='joint' else (0,3375))
         for j in range(8 if not p else 96) for b in (0,1)]
    Random(45000).shuffle(work)
    start=time.time();rows=[]
    with get_context('spawn').Pool(int(os.getenv('SCOUT_WORKERS','9'))) as pool:
        for h,r in enumerate(pool.imap_unordered(trial,work,chunksize=2),1):
            rows.append(r)
            if h%256==0 or h==len(work):print(h,len(work),round(time.time()-start,1),flush=True)
    rows.sort(key=lambda r:tuple(r[k] for k in ('mode','B','ppm','rep','b')))
    for a,b in zip(rows[::2],rows[1::2]):
        assert a['b']==0 and b['b']==1
        for k in a.keys()-{'b','outputs','state','detail'}:assert a[k]==b[k],(a,b,k)
        assert a['outputs']==b['outputs'][::-1]
        m=tables(a['mode'])[1][2]
        assert all(x^y==m for x,y in zip(bytes.fromhex(a['state']),bytes.fromhex(b['state'])))
        if a['detail']:
            assert a['reason'] in ('rest','cut','tie_lock','context','unscheduled')
            assert a['detail'][0]==b['detail'][0]
            assert [[i,x^m,u^2,4 if v==4 else v^2,t] for i,x,u,v,t in a['detail'][1]]==b['detail'][1]
    return rows

# Directed tests deliberately continue past primary stopping markers.
def safe_graph(B):
    # Complete reachable graph on canonical phase transitions, not all noisy words.
    pred=board(B)[0];N=6*B*B
    seen={0};todo=deque([0]);edges=0;term=0
    while todo:
        s=todo.popleft();count=0
        for b in range(2):
            d=[2*b^(3*((s>>i)&1)) for i in range(N)]
            for i,p in enumerate(pred):
                mismatch=[((s>>i)^(s>>j)^int(i<B))&1 for j in p]
                z=decision(i,d,pred,B)
                assert (z is not None)==all(mismatch)
                if z is None:continue
                assert z==d[i]^3
                if b:continue
                if i<B or 3*B*B<=i<3*B*B+B:
                    start=3*B*B if i<B else 0
                    assert all(d[j]==d[p[0]] for j in range(start,start+B*B))
                nxt=s^(1<<i);count+=1
                if nxt not in seen:seen.add(nxt);todo.append(nxt)
        edges+=count;term+=int(not count)
    assert not term
    return dict(B=B,reachable=len(seen),enabled_arcs=edges,dead=term,inputs=2)

def tie_bound(B,i,d):
    # Test a tentative repair at a single erasure; align neighboring symbols
    # across the inverting seam. No unwrapping of a global tick.
    n=B*B;pred=board(B)[0]
    j=pred[i][0];k=i+B if i<6*n-B else i%B
    if d[j]==4 or d[k]==4:return None
    a=d[j]^(3 if i<B else 0);b=d[k]^(3 if k<B else 0)
    return a if a==b else None

def walk(B,raw,mode,b,rounds=2,patch=False):
    # Iterate actual single-site events through a supported word; stop on stasis.
    raw=raw[:];d=decode_all(raw,B,mode)
    pred,voters,clients=board(B)
    _,center,pil,*_=tables(mode)
    moves=[];repairs=[];age=[0]*len(raw)
    for _ in range(rounds):
        last=len(moves)+len(repairs)
        for i in range(len(raw)):
            if d[i]==4:
                if patch:
                    v=tie_bound(B,i,d)
                    if v is not None:
                        raw[i]=center[v];repairs.append(i);d=decode_all(raw,B,mode)
                continue
            v=decision(i,d,pred,B)
            if v is not None:
                assert v==(2*b^(3*((age[i]+1)%2)))
                assert all(age[j]+int(i<B)==age[i]+1 for j in pred[i])
                age[i]+=1;d[i]=v;moves.append(i)
            was=raw[i];raw[i]=center[d[i]]
            if v is None and raw[i]!=was:repairs.append(i)
            if pil[was]!=pil[raw[i]]:d=decode_all(raw,B,mode)
        if last==len(moves)+len(repairs):break
    assert d==decode_all(raw,B,mode)
    return dict(events=len(moves),repairs=repairs,span=[min(age),max(age)],
                state_sha256=hashlib.sha256(bytes(raw)).hexdigest(),
                stuck=all(decision(i,d,pred,B) is None for i in range(len(d))))

def adversary(B,b):
    n=B*B;N=6*n;pred=board(B)[0]
    centers=tables('joint')[1];old=2*b;new=old^3
    clean=[centers[old]]*N
    def change(pairs,initial=clean):
        r=initial[:]
        for i,m in pairs:r[i]^=m
        return r
    def fire(i,pairs,initial=clean):
        return decision(i,decode_all(change(pairs,initial),B,'joint'),pred,B)
    def attack(i,pairs,initial=clean):
        out=fire(i,pairs,initial);minus=[]
        for h,(j,m) in enumerate(pairs):
            for a in indices(m):
                sub=pairs[:h]+[(j,m^(1<<a))]+pairs[h+1:]
                v=fire(i,sub,initial)
                minus.append(v)
                assert v!=out
        return dict(target=i,edits=pairs,out=out,minus=minus)
    # Same mask in each input, no reference-dependent polarity.
    low=[]
    for mode,m in [('raw',1),('repeat',3),('joint',7)]:
        z=[tables(mode)[1][old]]*N;z[0]^=m
        result=walk(B,z,mode,b,4)
        assert result['stuck']
        removed=[]
        for a in indices(m):
            y=z[:];y[0]^=1<<a
            tr=walk(B,y,mode,b,2)
            assert tr['span']==[2,2] and not tr['stuck']
            removed.append(tr)
        low.append(dict(mode=mode,slot=0,mask=m,result=result,deleted=removed))
    boundary=3*n;middle=B*(B//2)+B//2
    # All six-bit midpoint masks at the first site. Each of three deletions
    # must restore physical state, not just the output.
    for subset in combinations(range(6),3):
        m=mask(subset)
        mid=change([(0,m)])
        assert decode_all(mid,B,'joint')[0]==4
        for j in subset:
            restored=walk(B,change([(0,m^(1<<j))]),'joint',b,2)
            assert restored['span']==[2,2] and restored['state_sha256']==hashlib.sha256(bytes(clean)).hexdigest()
    # A genuine partial wave with all preceding columns completed.
    s=clean[:]
    head=middle-middle%B
    for i in range(head):
        assert decision(i,decode_all(s,B,'joint'),pred,B)==new
        s[i]=centers[new]
    blocked=change([(middle,7)],s);d=decode_all(blocked,B,'joint')
    assert d[middle]==4 and tie_bound(B,middle,d) is None
    post=change([(middle,63)],s)
    assert blocked==change([(middle,56)],post)
    # Continue an exact front until every address refuses.
    ages=[int(i<head) for i in range(N)];front_moves=0
    for _ in range(4):
        start=front_moves
        for i in range(N):
            v=decision(i,d,pred,B)
            if v is not None:
                assert all(ages[h]+int(i<B)==ages[i]+1 for h in pred[i])
                d[i]=v;ages[i]+=1;front_moves+=1
        if start==front_moves:break
    assert all(decision(h,d,pred,B) is None for h in range(N))
    assert tie_bound(B,middle,d) is None
    # Flat area can use two-sided repair. At the live seam the same patch fails.
    flat=walk(B,change([(middle,7)]),'joint',b,1,True)
    erased=change([(middle,7)])
    assert tie_bound(B,middle,decode_all(erased,B,'joint'))==old
    erased[middle]=centers[old]
    assert walk(B,erased,'joint',b,2)['span']==[2,2]
    seam=walk(B,change([(0,7)]),'joint',b,4,True)
    assert seam['stuck']
    common=change([(0,7)])
    issued=change([(0,63)])
    assert common==change([(0,56)],issued)
    force=[decision(0,decode_all(common,B,'joint',q),pred,B) for q in (0,1)]
    assert force==[new,None]
    repeat=attack(0,[(0,27)],issued)
    # A false echo from the initial state; a false front with target intact.
    early=attack(boundary,[(boundary,27)])
    wave=attack(boundary,[(h,27) for h in pred[boundary]])
    # Immediate wrong west write with both fields wrong vs data only.
    dual=attack(0,[(h,27) for h in (0,)+pred[0]])
    data=attack(0,[(h,24) for h in (0,1,B,N-B,N-B+1,N-2*B,N-2*B+1)])
    assert (repeat['out'],early['out'],wave['out'],dual['out'],data['out'])==(new,old,new,old,old^1)
    # A literal scan of the damaged flat wave followed by three deletion trials.
    recovered_front=[]
    for j in range(3):
        raw=change([(middle,7^(1<<j))],s);height=[int(i<head) for i in range(N)]
        symbols=decode_all(raw,B,'joint')
        for i in list(range(head,N))+list(range(N)):
            v=decision(i,symbols,pred,B)
            assert v is not None and all(height[h]+int(i<B)==height[i]+1 for h in pred[i])
            height[i]+=1;raw[i]=centers[v];symbols[i]=v
        assert raw==clean and min(height)==max(height)==2
        recovered_front.append(N*2-head)
    return dict(B=B,b=b,minimum=low,midpoint_masks=20,deleted_count=60,
        recovered_front=recovered_front,
        interior=dict(slot=middle,prefix_length=head,mask=7,post_mask=56,
        more_events=front_moves,stuck=True,bracket=None),flat_first_scan=flat,
        seam_patch=seam,indistinguishable=dict(before=7,after=56,identical=common[0],force=force),
        repeat=repeat,early=early,wave=wave,wrong_both=dual,wrong_data=data)

def exhaustive():
    # Exhaust all error words within one slot for every canonical symbol, then
    # exhaust fault placements on one and on two different slots using locality.
    summary=[]
    for d in range(4):
        parity=(d>>1)^(d&1)
        _,C,pil,_,decode,cert,pc=tables('joint')
        counter=Counter()
        for m in range(64):
            wt=pop(m);x=C[d]^m
            s=decode[parity][x]
            assert s==(d if wt<=2 else 4 if wt==3 else d^3)
            if wt<=2:assert cert[63^m]
            if wt<=1:assert pil[x]==parity and pc[63^m]
            counter[wt]+=1
        summary.append(dict(center=C[d],hist=list(counter[i] for i in range(7))))
    single=[]
    for B,b in product(SIZES,(0,1)):
        N=6*B*B
        _,C,pil,_,joint,*_=tables('joint')
        # Test each local mask against every affected pilot stencil at every address.
        pred,voters,clients=board(B)
        cnt=Counter()
        for i in range(N):
            for h in range(1,4):
                for group in combinations(range(6),h):
                    raw=C[2*b]^mask(group)
                    for j in clients[i]:
                        ones=b*(len(voters[j])-1)+pil[raw]
                        assert int(2*ones>len(voters[j]))==b
                    assert joint[b][raw]==(2*b if h<3 else 4)
                    cnt[h]+=1
        single.append(dict(B=B,b=b,one=cnt[1],two_same=cnt[2],three_ties=cnt[3],
                           two_distinct_proved=math.comb(N,2)*36))
    return dict(words=summary,spatial=single)

def meanse(A):
    return [mean(A),stdev(A)/math.sqrt(len(A))]

def leading(B):
    n=6*B*B;q=-math.expm1(n*math.log1p(-1/n))
    factor=20*n*(6-6*q+q*q)/(q*q)
    return dict(B=B,service=q,coefficient=factor)

def summaries(rows):
    buckets=defaultdict(list)
    for a in rows:
        if not a['b']:buckets[a['mode'],a['B'],a['ppm']].append(a)
    groups=[];adj=[];contrasts=[]
    for (mode,B,p),cell in sorted(buckets.items()):
        assert len(cell)==(96 if p else 8)
        cause=Counter(x['reason'] or 'censor' for x in cell)
        strict=Counter('evidence' if x['proof_loss'] else x['reason'] or 'censor' for x in cell)
        record=dict(mode=mode,B=B,ppm=p,n=len(cell),H=cell[0]['H'],causes=dict(cause),strict=dict(strict),
            zero=sum(x['K']==0 for x in cell),zero_e=sum(x['Ke']==0 for x in cell),
            censored=cause['censor'],censored_e=strict['censor'],
            throughput=sum(x['K'] for x in cell)/sum(x['T'] for x in cell),
            accepted=sum(x['updates'] for x in cell)/sum(x['attempts'] for x in cell) if any(x['attempts'] for x in cell) else None)
        for key in ('T','K','Te','Ke','heals','receive','updates','attempts'):
            record[key]=meanse([r[key] for r in cell])
        if mode=='joint' and p:
            c=leading(B)['coefficient']
            record['leading_estimate']=1/(c*(p/1e6)**3)
            record['empirical_ratio']=record['T'][0]/record['leading_estimate']
        groups.append(record)
    for B in SIZES:
        cells=[r for r in groups if r['mode']=='joint' and r['ppm'] and r['B']==B]
        for u,v in zip(cells,cells[1:]):
            rec=dict(B=B,lo=u['ppm'],hi=v['ppm'])
            for k in ('T','K','Te','Ke'):
                rec[k]=math.log(u[k][0]/v[k][0])/math.log(v['ppm']/u['ppm'])
            adj.append(rec)
    # Descriptive post-scout interval family for the lowest noise point.
    R=Random(450099);m=20000
    cells=[buckets['joint',B,PPM[0]] for B in SIZES]
    diffs=[[[],[]] for _ in range(len(SIZES)-1)]
    for _ in range(m):
        prev=None
        for j,cell in enumerate(cells):
            t=k=0
            for _ in range(len(cell)):
                r=cell[int(R.random()*len(cell))];t+=r['Te'];k+=r['Ke']
            if prev is not None:
                diffs[j-1][0].append(t-prev[0]);diffs[j-1][1].append(k-prev[1])
            prev=t,k
    for j,group in enumerate(diffs):
        for vec,key in zip(group,('Te','Ke')):
            vec.sort()
            point=mean([x[key] for x in cells[j+1]])-mean([x[key] for x in cells[j]])
            contrasts.append(dict(B=[SIZES[j],SIZES[j+1]],metric=key,delta=point,
                                  low=vec[124]/96,high=vec[19874]/96))
    return dict(groups=groups,slopes=adj,low_contrasts=contrasts,boot=dict(seed=450099,ranks=[125,19875],draws=m))
def finish(rows):
    obj=dict(version='R45',rows=rows,statistics=summaries(rows),leading=[leading(b) for b in SIZES],
        small_graph=[safe_graph(b) for b in (2,3)],audit=exhaustive(),
        attacks=[adversary(B,b) for B,b in product(SIZES,(0,1))],
        mirrors=len(rows)//2,physical=len(rows))
    def stable(s):
        if isinstance(s,float):return round(s,9)
        if isinstance(s,dict):return {k:stable(v) for k,v in s.items()}
        if isinstance(s,list):return [stable(v) for v in s]
        return s
    payload=(json.dumps(stable(obj),sort_keys=True,separators=(',',':'))+'\n').encode()
    (ROOT/'scout_results.json').write_bytes(payload)
    print(len(payload),hashlib.sha256(payload).hexdigest())

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    finish(jobs())

from clock2 import *
from verify_r54_s1 import damage,mask
from concurrent.futures import ThreadPoolExecutor
exe=bin2/"witness"
def replay(j):
    charge(True)
    b=j.b;d=14*b*b
    z=j.cond.lstrip('L')
    slow=1 if z.startswith('W') else 2 if z.startswith('H') else 0
    neg={'NB0':3,'NB':1,'NN':2,'PNB':1}.get(z,0)
    r=j.seed%10000//10
    q=j.boards[0]
    end=q.final[0] if j.k and b==18 and r==0 else 0
    at=sorted(set([j.sig[0],j.group[0]]+[g[0] for y in j.boards for g in (y.final,y.shared)]+[s.e for y in j.boards for s in y.scores]))
    head=[j.seed,j.sig[0],end,b,400000 if j.c in (6,7) else 110000,int(z=='X'),slow,int(z[-1]) if slow else 1,neg,len(at)]
    _,lock=damage(j)
    arg=struct.pack('<%dQ%dH'%(10+len(at),d),*head,*at,*[lock.get(i,4096) for i in range(d)])
    p=subprocess.run([exe],input=arg,capture_output=True,check=True)
    checkpoint={}
    size=104+24*b*b
    assert len(p.stderr)==size*len(at)
    for i,e in enumerate(at):
        data=p.stderr[i*size:i*size+size]
        h=struct.unpack_from('<12Qd',data)
        assert h[0]==e
        checkpoint[e]=(h,list(struct.iter_unpack('<3Q',data[104:])))
    def sig(a,m=None):
        h,cells=checkpoint[a[0]]
        assert h[:11]==a[:4]+a[5:10]+a[11:] and h[-1]==a[4]
        if m:
            assert h[11]==m.v['LOCKED'] and cells==[x[:3] for x in m.cells]
    sig(j.group);sig(j.sig)
    for y in j.boards:
        sig(y.shared,y.common);sig(y.final,y.full)
        for s in y.scores:
            h=checkpoint[s.e][0]
            assert (s.a,s.f,s.bursts,s.clock)==(h[1],h[2],h[3],h[-1])
    doc=dict(key=j.key,events=j.sig[0],checkpoints=len(at),address=sha(p.stderr),oracle=end)
    if not end:return doc
    stream=p.stdout;pos=0;idx=[0]*6;stopped=set()
    while pos<len(stream):
        k,e,a,f,bursts,K,why,side,phase,x,y,l,r,out,holds,clock=struct.unpack_from('<15Qd',stream,pos);pos+=128
        assert k not in stopped
        s=q.scores[k]
        if not why:
            z=s.events[idx[k]]
            assert (e,a,f,side,phase,l,r,x,y,-1 if out==mask else out)==z[:10]
            assert stream[pos:pos+b*2]==z[-1][:b*2]
            idx[k]+=1;pos+=2*b
        else:
            stopped.add(k)
            assert (e,a,f,bursts,K,WHY[why],clock,idx[k])==(s.e,s.a,s.f,s.bursts,s.K,s.why,s.clock,s.n)
            assert stream[pos:pos+2*d]==s.raw;pos+=2*d
            if e==end:assert holds==q.full.v['REJECT']
    assert len(stopped)==6 and pos==len(stream)
    doc.update(six=sha(stream),edges=sum(idx))
    return doc

if __name__=='__main__':
    import collections
    alarm();t=time.monotonic()
    assert jread('structure.json')['ok']
    check(P/'raw.sha256')
    assert (src/'replay.c').read_bytes()==Path('src/witness.c').read_bytes().replace(b'==5441',b'==5442')
    subprocess.run(['clang',*common.flags,'-I'+str(common.orig),src/'replay.c','src/oracle.c','-o',exe],check=True)
    rows=[]
    with ThreadPoolExecutor(8) as pool:
        q=collections.deque()
        for j in packets():
            q.append(pool.submit(replay,j))
            if len(q)>=48:rows.append(q.popleft().result())
            if len(rows) and len(rows)%400==0:print('replay',len(rows),round(time.monotonic()-t),flush=True)
        rows.extend(z.result() for z in q)
    assert len(rows)==3520 and sum(bool(x['oracle']) for x in rows)==19
    assert sum(x['events'] for x in rows)==jread('structure.json')['counts']['E6']
    store(P/'replay.json',dict(ok=True,rows=rows,at=used(),seconds=time.monotonic()-t))
    print('Replay OK')

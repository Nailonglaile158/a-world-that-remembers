from cross import *
def authorized():
    r=json.loads((G/'G3.json').read_text())
    assert r['verdict']=='PASS' and r['cases']==8258 and r['services']==285599793
def paircheck():
    authorized()
    t=time.monotonic()
    seen=set();roles=collections.Counter();stats=(ct.c_uint64*4)()
    for b in widths:
        initial(b)
        D=14*b*b
        def map_pair(i,j):
            sites={i:0,j:1}
            wire=[]
            for v in (i,j):
                z=lib.wire(v)[:17]
                for k in z[:16]:wire.append(-1 if k<0 else sites.setdefault(k,len(sites)))
                wire.append(z[16])
            # Only the signs of column and row offsets enter the backdrop.
            ys=[int(k%b>i%b) for k in sites]
            xs=[int((k//b-i//b)%(14*b) in (1,2)) for k in sites]
            return tuple(wire),tuple(ys),tuple(xs)
        for i in range(D):
            for offset,j in enumerate(lib.wire(i)[:16]):
                if j<0:continue
                roles['P' if offset<7 else 'U' if offset<14 else 'H']+=1
                seen.add(map_pair(i,j))
    for w,ys,xs in sorted(seen):
        n=len(ys)
        lib.pairs((I*34)(*w),n,(I*n)(*ys),(I*n)(*xs),stats)
    total=list(stats);extra=(ct.c_uint64*4)()
    for p,u,h,old,z in vectors:
        v=view(p,u,h)
        i=b*2+(0 if len(p)==4 else 3)
        for loc,j in enumerate(lib.wire(i)[:16]):
            if j<0:continue
            w,ys,xs=map_pair(i,j)
            vals=(W*36)()
            vals[0]=old
            for a,value in zip(w[:16],list(v.p)+list(v.u)+list(v.h)):
                if a>=0:vals[a]=value
            assert lib.atom(old,v)==z
            lib.special((I*34)(*w),vals,extra)
    store('G4_pairs.json',dict(seconds=time.monotonic()-t,topologies=len(seen),
          raw_pairs=roles,counts=total,D=list(extra)))
def cycles():
    authorized()
    t=time.monotonic();fn=cscheduler();count=0;steps=0;lengths=collections.Counter()
    def close(key,begin,acts,pre):
        nonlocal steps,count
        seen={state():(begin,status()[26:28])}
        for k in range(1,33):
            err=play(acts,int(not key.startswith("IE/")));steps+=len(acts)-1
            if key.startswith('IE/'):validate(0,clean=False)
            if err:break
            st=state()
            if st in seen:
                first,prior=seen[st]
                n=status()[26:28]
                if min(n[i]-prior[i] for i in (0,1))>=2:
                    count+=1;lengths[k+begin-first]+=1
                    return [key,first,k+begin,[n[i]-prior[i] for i in (0,1)],sha(st)]
                break
            seen[st]=(k+begin,status()[26:28])
        store('G4_block.json',dict(case=key,step=k,code=err,board=board().hex(),edges=edges()))
        raise RuntimeError('unclosed or non-progressing loop: '+key)
    with gzip.open(G/'G4_cycles.jsonl.gz','wt') as out,gzip.open(G/'G3.jsonl.gz','rt') as records:
        for (key,c),line in zip(cases(),records):
            row=json.loads(line)
            b=c['B'];locked=initial(b,int(c['s'],2),c['holes'])
            seq=second(fn,c)
            assert sha(seq.tobytes())==row['prefix_sha'] and not play(seq,1)
            assert row['key']==key and board() and sha(board())==row['end_sha'] and row['edges']==edges()
            live=array.array('i',[i for i in range(14*b*b) if i not in locked]+[-1])
            result=close(key,16,live,row)
            out.write(json.dumps(result)+'\n')
        assert count==8258
        def extra(key,b,inp,holes,seq,lock=None,slot=None):
            locked=initial(b,inp,holes,lock,slot)
            assert not play(seq,1)
            live=array.array('i',[i for i in range(14*b*b) if i not in locked]+[-1])
            out.write(json.dumps(close(key,status()[3],live,None))+'\n')
        early=json.loads((G/'G2.json').read_text())['data']
        for hi,inp,rev,fill,y,*_ in early['A']:
            extra('A/'+str((hi,inp,rev,fill,y)),14,inp,range(hi,hi+6),
                  tape(14,rev,{y},(98,y) if fill else None)+tape(14,rev)*3)
        for b,k,h,m,rev,*_ in early['C']:
            skip={l*b*b+(b-1-y if m else y) for l in [0,10] for y in range(h)}
            extra('C/'+str((b,k,h,m,rev)),b,0,range(2*b-k,2*b) if m else range(b,b+k),
                  (tape(b,rev,skip)+tape(b,rev))*7)
        for val,rev,*_ in early['IE']:
            locked=initial(18,holes=[0,1,2],lock={3:val})
            assert not play(tape(18,rev)*6)
            live=array.array('i',[i for i in range(4536) if i not in locked]+[-1])
            out.write(json.dumps(close('IE/'+str((val,rev)),6,live,None))+'\n')
        for b,rev,x in itertools.product(widths,range(2),range(4)):
            for n in (0,b//2-1):
                extra('B/'+str((b,rev,x,n)),b,x,range(b*b-b,b*b-b+n),tape(b,rev)*4)
            for y in [0,1,b-2,b-1]:
                for kind in ('slot','lock'):
                    extra('stuck/'+str((b,rev,x,y,kind)),b,x,[],tape(b,rev)*5,**{kind:{y:L[x]}})
    store('G4_release.json',dict(seconds=time.monotonic()-t,closed=count,additional_steps=steps,cycles=lengths))
if __name__=='__main__':
    if sys.argv[1]=='pairs':paircheck()
    else:cycles()


from stress import *
from itertools import combinations as choose
start=time.monotonic()
def held_tape(b,sl,skip):
    return array.array('i',(i for i in range(14*b*b) if i not in sl and i not in skip))
def trial(b,holes,delay,save=False):
    sl=initial(b,0,holes)
    seq=held_tape(b,sl,delay)
    e=play(seq,1)
    assert e in (0,3,4)
    if not save:return bool(e)
    return seq[:status()[7]+1],edges(),board(),lib.scan(),e
def witness(key,b,holes,delay,slim=False):
    seq,log,w,act,err=trial(b,holes,delay,True)
    assert err and log
    bad,_=errors(log,0)
    orig=list(seq)
    removed=[]
    if slim:
        sl=initial(b,0,holes)
        def fails(seq):
            initial(b,0,holes)
            return play(seq,1)==4
        # First delete chunks, then iterate single deletions to a fixed point.
        size=1
        while size<len(seq):size*=2
        while size:
            i=0
            while i<len(seq):
                shorter=seq[:i]+seq[i+size:]
                if fails(shorter):seq=shorter
                else:i+=size
            size//=2
        while True:
            length=len(seq)
            for i in range(len(seq)-1,-1,-1):
                shorter=seq[:i]+seq[i+1:]
                if fails(shorter):seq=shorter
            if len(seq)==length:break
        assert all(not fails(seq[:i]+seq[i+1:]) for i in range(len(seq)))
        assert fails(seq) and status()[7]+1==len(seq)
        log=edges();w=board();act=lib.scan();bad,_=errors(log,0)
    initial(b,0,holes);assert play(seq[:-1],1)==0;before=board();assert play(seq[-1:],1)==4 and board()==w
    row=dict(name=key,B=b,holes=list(holes),first_column_delayed=list(delay),initial_input='00',
         original_first_failure_prefix=orig,actions=list(seq),one_delete_minimal=slim,pre=before.hex(),
         post=w.hex(),active=act,log=log,bad=bad,last_slot=seq[-1],services=len(seq))
    (out/(key+'.json')).write_text(json.dumps(row,indent=1)+'\n')
    return [key,b,list(holes),list(delay),len(orig),len(seq),act]
book=[];probes=[];seen=set()
for b,h,y in ((14,[0,1,2,3,4,6],13),(18,list(range(8)),17)):
    if trial(b,h,[y]):book.append(witness('cone%d'%b,b,h,[y]))
    else:book.append(['survived',b])
def patterns(b):
    # All small half-frontier masks; a full hard contiguous boundary and scattered dissent.
    for n in range(1,b//2+1):
        if b<=10 or n<=2:
            for t in choose(range(b),n):yield (),t
        else:
            for j in range(b-n+1):yield (),tuple(range(j,j+n))
    bound=b//2-1
    for h in range(1,bound+1):
        if b<=10:layouts=list(choose(range(b),h))
        else:
            base=set(range(h))
            layouts=[tuple(range(j,j+h)) for j in range(b-h+1)]
            layouts.extend(tuple(sorted((base-{x})|{y})) for x in base for y in range(h,b))
        for hs in layouts:
            avail=sorted(set(range(b))-set(hs))
            # B/2 new words, no majority at launch. Search propagation without a legal start.
            n=b//2-h
            if b<=10:delays=choose(avail,n)
            else:
                delays=[tuple(avail[:n]),tuple(avail[-n:])]
                if n==1:delays=list(choose(avail,1))
            for d in delays:yield hs,d
small=[]
for b in widths:
    counts=collections.Counter();best=None
    for h,d in patterns(b):
        if (b,h,d) in seen:continue
        seen.add((b,h,d));hit=trial(b,h,d)
        counts['with_hole' if h else 'hard']+=1
        if hit:
            counts['bad_hole' if h else 'bad_hard']+=1
            score=(len(h)+len(d),len(h),h,d)
            if best is None or score<best:best=score
    if best:
        h,d=best[-2:];small.append((b,len(h)+len(d),h,d))
        book.append(witness('width%d'%b,b,h,d))
    probes.append([b,dict(counts)])
if small:
    b,n,h,d=min(small)
    # Minimize the defect/held set separately from action-prefix minimization.
    def sub(s):return [t for k in range(len(s)+1) for t in choose(s,k)]
    _,_,h,d=min((len(x)+len(y),len(x),x,y) for x in sub(h) for y in sub(d) if trial(b,x,y))
    book.append(witness('order_min',b,h,d,True))
# Tight double-stuck absorbing state and one-at-a-time ablation.
def stuck(sites):
    b=6;slots=initial(b,0,slot={i:0 for i in sites});a=lib.scan();before=board()
    seq=held_tape(b,slots,[]);seq.append(-1)
    assert not play(seq*8)
    after=board()
    return dict(B=b,locked=sites,input='00',active_at_start=a,active_after=lib.scan(),before=before.hex(),after=after.hex(),
        edges=edges(),changes=status()[60],schedule=list(seq),repeat=8)
ablate=[stuck(s) for s in ([],[0],[1],[0,1])]
assert [bool(r['active_at_start']) for r in ablate]==[True]*4
(out/'stuck.json').write_text(json.dumps(ablate,indent=1)+'\n')
# periodic attacks: alternating missing strips, full-state return after six sweeps.
periods=[]
for b,n,h in [(14,6,4),(18,7,5),(18,8,6)]:
    for mirror in (0,1):
        for rev in (0,1):
            holes=range(2*b-n,2*b) if mirror else range(b,b+n)
            skip={l*b*b+(b-1-y if mirror else y) for l in [0,10] for y in range(h)}
            slots=initial(b,0,holes)
            states=[]
            for sweep in range(14):
                seq=[i for i in tape(b,rev,skip if sweep%2==0 else ()) if i not in slots]
                assert not play(seq)
                if sweep in (1,7,13):states.append(sha(state()))
            bad,counts=errors(edges(),0)
            periods.append(dict(b=b,n=n,h=h,mirror=mirror,reverse=rev,counts=counts,states=states,bad=bad,active=lib.scan()))
result=dict(probes=probes,witness=book,cycles=periods,seconds=time.monotonic()-start)
(out/'red.json').write_text(json.dumps(result,indent=1)+'\n')
print(probes,book,[(x['active_after'],x['changes']) for x in ablate])


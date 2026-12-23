"""One-shot physical failures, with no background noise."""
from core36 import *
from itertools import combinations,product
from collections import Counter
from math import comb
import json
def coface(a,b):return b in r.raw.window(a)
def damage(z,group,style):
    masks={}
    for e in group:
        i=z.G.grid.id(e)
        if style=='zero':x=z.words[i]
        elif style=='invert':x=(1<<z.b)-1
        else:x=style+((style<<z.w) if z.f else 0)
        masks[i]=x
    return masks
def apply(z,fs):
    for i,v in fs.items():z.flip(i,v)
def audit_orders(f,m):
    records=[]
    G=eng.graph(10,f)
    def test(g,style,label):
        z=cut(f,m,4,10)
        fs=damage(z,g,style)
        mask=sum((fs[G.grid.id(e)]%2**z.w)<<(z.w*K.index(e)) for e in g)
        bad=r.sampler(K,m)([j for j in range(6*z.w) if mask>>j&1],0)
        result=[]
        for order in (g,g[::-1]):
            z=cut(f,m,4,10)
            apply(z,fs)
            z.run(layer_order(z,order,Random(36)))
            assert z.success==G.n
            diff=delta(z)
            result.append((sum(map(r.wt,diff.values())),int(z.memory),int(bool(set(diff)-G.box)),diff))
        records.append(dict(m=m,wire=f,mode=label,edges=''.join(str(K.index(e)) for e in g),
              coface=int(len(g)==2 and coface(*g)),mask=mask,probe=int(bad),forward=result[0][0],
              reverse=result[1][0],M=int(any(x[1] for x in result)),
              outside=int(any(x[2] for x in result)),different=int(result[0][-1]!=result[1][-1])))
        if len(g)==1 or (style=='invert' and len(g)==2):assert not bad and not any(x[0] for x in result)
        if len(g)==2 and style=='zero' and coface(*g):assert bad and all(x[0] for x in result)
    for size in (1,2,3):
        for group in combinations(K,size):
            for code in ('zero','invert'):test(group,code,code+str(size))
            if size==2:
                for h in range(1,1<<r.WIDTH[m]):test(group,h,'identical')
    return records

def joint(f,m):
    G=eng.graph(10,f)
    w=r.WIDTH[m]
    x=G.grid.id(X)
    y=G.grid.id(Y)
    # Identical and independent per-edge masks. Exact static K probe counts.
    pairs={tuple(sorted((G.grid.pos(a),G.grid.pos(b)))) for a in G.box for b in G.near[a]}
    hist=Counter()
    examples={}
    for a,b in sorted(pairs):
        same=coface(a,b)
        hist['pairs',same]+=1
        hit=r.sampler((a,b),m)
        for u in range(1,1<<w):
            if hit([j for j in range(2*w) if u>>(j%w)&1],0):
                hist['probe',same]+=1
                examples.setdefault(str(same),[a,b,u])
    xy=r.sampler((X,Y),m)
    both=0
    for a,b in product(range(1,1<<w),repeat=2):
        both+=xy([j for j in range(2*w) if (a+(b<<w))>>j&1],0)
    # One physical address is arbitrary in BOTH data slots. Register
    # weights 0..5,6,7 exhaustively classified separately by phase decode.
    z=Board(10,f,m,[3]*G.grid.n)
    good=0
    for e in range(1<<z.b):
        old=z.words[x]
        z.words[x]^=e
        assert not z.probe()[1]
        val,g,o=z.local[0](x,z.words,z.lv,0)
        assert (val,g,o)==(r.pair(m,f,4),0,r.clean(m,3))
        z.words[x]=old
        good+=1
    witnesses=[]
    for left,right in ((31,0),(63,0),(967,0),(31,31),(63,1),(63,63)):
        z=Board(10,f,m,[3]*G.grid.n)
        z.flip(x,((1<<z.b)-1)+(left<<z.b))
        if right:z.flip(y,right<<z.b)
        z.run([~x,~y])
        cause=s.lock(G,z.lv)
        z.run([x,y])
        witnesses.append([left,right,cause,z.success,z.alarm,z.memory])
        if left==31:assert z.success==2 and not z.alarm and not z.memory
        if left==63:assert cause=='invalid' and z.success==0
        if left==967:assert z.alarm and z.memory
    return dict(m=m,wire=f,coface=hist['pairs',True],other=hist['pairs',False],
                coface_hits=hist['probe',True],other_hits=hist['probe',False],
                example=examples,XY_nonzero=both,XY_den=(2**w-1)**2,
                all_data=good,joint=witnesses)

def main():
    check()
    phase={}
    for a,c in enumerate(CODE):
        for h in range(8):
            hist=Counter(DEC[c^mask] for mask in s.masks(18)[h])
            assert sum(hist.values())==comb(18,h)
            if h<=5:assert hist[a]==comb(18,h)
            if h==6:assert hist[3]==18564
            if h==7:assert hist[3]==30240
            phase[str((a,h))]=dict(hist)
    summary=[]
    rows=[]
    for m,f in product((2,3,4),(0,1)):
        summary.append(joint(f,m))
        rows+=audit_orders(f,m)
    save('bursts.csv',rows)
    (ROOT/'joint.json').write_text(json.dumps(dict(phase=phase,same_and_adjacent=summary),
                                             sort_keys=True,indent=2)+'\n')
    print('bursts',len(rows),flush=True)
if __name__=='__main__':main()

"""Supplemental deterministic mixed five-flip check and compatibility replay.
No additional random environments enter the inference sample.
"""
from guard40 import check,ROOT
import engine40 as e
from random import Random
import json,sys
from collections import Counter

def joint():
    rng=Random(409821)
    counts=Counter()
    for trial in range(1024):
        z=e.fresh(3+trial%2);G=z.G
        order=z.ids.copy();rng.shuffle(order)
        for i in order[:trial%197]:
            assert e.offered(G,z,i)
            t=z.local[i&1](i,z.words,z.lv,z.lv[i])
            assert t==e.expected(z,i)
            e.grant(z,i,t)
        i=order[trial%200]&~1
        cells=sorted({i}|{j&~1 for j in G.near[i]})
        next_port={a:rng.randrange(2) for a in cells}
        noisy={a:b*2047 for a,b in next_port.items()}
        hits=rng.sample(range(59*len(cells)),5)
        for h in hits:
            a=cells[h//59];j=h%59
            if j>=48:
                noisy[a]^=1<<(j-48);counts['ticket']+=1
            else:
                z.flip(a+j//24,1<<(j%24));counts['data' if j%24<6 else 'phase']+=1
        assert all(z.lv[j]==z.k[j]%3 for j in z.ids)
        seq=[i]*7+cells+cells
        rng.shuffle(seq)
        for a in seq:
            side,noisy[a]=e.arb(noisy[a])
            assert next_port[a]==side
            next_port[a]^=1
            j=a+side
            e.cas(z,j^1,z.ph[j^1])
            assert z.ph[j^1]==e.c.CODE[z.k[j^1]%3]
            allow=e.offered(G,z,j)
            assert allow==all(z.k[m]>=z.k[j] for m in G.near[j])
            if allow:
                triple=z.local[j&1](j,z.words,z.lv,z.lv[j])
                assert triple==e.expected(z,j)
                e.grant(z,j,triple);counts['grant']+=1
            else:
                e.repair(z,j);counts['deny']+=1
                v=e.refresh(z,j)
                if v is not None:
                    assert v==e.real(z,j)
                    counts['shadow_checked']+=1
            assert z.ph[j]==e.c.CODE[z.k[j]%3]
    assert counts['ticket']+counts['data']+counts['phase']==5120
    return counts
def main():
    check()
    results=joint()
    a,b=json.loads((ROOT/'tracks.json').read_bytes())
    checked=0
    for r in a+b:
        if r['rep']!=17:continue
        k=(r['ppm'],r['rep'])
        y=e.absence((r['plan'],)+k) if 'plan' in r else e.contest((r['scenario'],r['model'])+k)
        assert json.loads(json.dumps(y))==r
        checked+=1
    assert checked==75
    out=dict(seed=409821,mixed=results,trials=1024,replayed=checked,rep=17,python=sys.version.split()[0])
    print(out)
    (ROOT/'joint.json').write_text(json.dumps(out,sort_keys=True)+'\n')
if __name__=='__main__':main()

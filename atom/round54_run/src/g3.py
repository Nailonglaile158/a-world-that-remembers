"""Run locked schedules directly. No random flips, no sampling from any 522-series stream."""
from stress import *
import gzip
def cases():
    for key,c in hist('hands')().items():yield ('hands/'+key,c)
    fn=hist('case')
    for b in widths:
        for r in range(2048):yield ('case/%d/%d'%(b,r),fn(b,r))
def record():
    for name in ('G0','G1','G2'):assert (G/(name+'.json')).exists()
    prior=gzip.open('../round52/gate1/G3.jsonl.gz')
    start=time.monotonic()
    total=0;count=0;mins=[10**9]*3;aggregate=[0]*20
    status3='PASS';failure=None
    with gzip.open(G/'G3.jsonl.gz','wt',compresslevel=1) as out:
        for key,c in cases():
            b=c['B'];source=int(c['s'],2)
            old=json.loads(next(prior))
            assert old['spec']==c and old['key']==key
            if c['r']>=0:assert c['seed']==501730000+1000*b+c['r']
            seq=schedule(c,initial(b,source,c['holes']))
            assert sha(seq.tobytes())==old['prefix_sha'] and len(seq)-16==old['services']
            code=play(seq,1)
            lib.scan();st=status();log=edges()
            pos=st[7]+1;end=board()
            if not code:
                if not st[8]:code=12
                elif st[9]:code=13
                elif any(sum(e[4]==0 and e[3]//2==p and e[1]>=8 for e in log)<2 for p in (0,1)):code=14
                else:
                    try:validate(source)
                    except AssertionError:code=15
            count+=1;total+=st[2]
            row=dict(key=key,spec=c,prefix_sha=sha(seq[:pos].tobytes()),services=st[2],status=st[:62],
                     end_sha=sha(end),edges=log,error=code)
            for i,z in enumerate(st[42:62]):aggregate[i]+=z
            release=[sum(e[4]==0 and e[3]//2==p and e[1]>=8 for e in log) for p in (0,1)]
            mins=list(map(min,mins,[st[8]]+release))
            if code:
                status3='FAIL'
                before=None
                if code in (3,4):
                    initial(b,source,c['holes'])
                    assert play(seq[:pos-1],1)==0
                    before=board().hex()
                failure=dict(row,actions_with_sweep_delimiters=seq[:pos].tolist(),post=end.hex(),pre=before,
                             first_action=st[6],sweep=st[3]+1,instant=[e for e in log if e[0]==st[2]],release=release)
                store('G3_first_failure.json',failure)
            out.write(json.dumps(row,separators=(',',':'))+'\n')
            if code:break
    if not failure:assert total==285599793 and count==8258
    store('G3.json',dict(verdict=status3,seconds=time.monotonic()-start,services=total,cases=count,
          minimum=mins,branch_commit=aggregate,failed_key=None if not failure else failure['key']))
    if failure:raise SystemExit('G3 FAIL — stopped at '+key)
if __name__=='__main__':record()


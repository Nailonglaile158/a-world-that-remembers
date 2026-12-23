"""R31. Build inputs, replay, audit and sign local files. No sandbox writes."""
import csv
import time
import zipfile
from collections import Counter
from raw import ROOT,dump,sha,json
import inputs,tapes,replay,continuous,lifetime,six

def verify_freeze():
    for line in (ROOT/'FREEZE.sha256').read_text().splitlines():
        h,p=line.split('  ')
        if sha((ROOT/p).read_bytes())!=h:
            raise ValueError('Frozen protocol changed: '+p)

def sign():
    names='''AGY-blind.zip BLIND_SPEC.md FREEZE.sha256 REPORT.md SPEC.md
    experiment.py inputs.py raw.py tapes.py replay.py continuous.py lifetime.py six.py
    mapping.json small.json histograms.json circuits.json continuous.json survival.csv
    six.json long.json spot.json frames.sha256 summary.json'''.split()
    (ROOT/'SHA256SUMS.txt').write_text(''.join(sha((ROOT/p).read_bytes())+'  '+p+'\n' for p in sorted(names)))

def check_race(ar,c,r):
    # Independent XOR process in the co-moving initial layer names.
    _,bit,_,_,_=ar.meta[c['id']]
    full=c['wire']=='full'
    w=c['w']
    safe=lambda m:lifetime.good(w,bit,m)
    old=0
    edits=ar.edits(c)
    limit=(1<<w)-1
    def orient(v,t):
        v &= limit
        if t%2:
            return (v&4)|((v&1)<<1)|((v&2)>>1)
        return v
    for s in range(1,129):
        prev=new=old
        stall=False
        for j,(_,_,m) in enumerate(edits[2*s-2:2*s]):
            new^=orient(m,s)<<(w*j)
            if full:
                prev^=orient(m>>w,s-1)<<(w*j)
            stall|=lifetime.weight(m>>(w*(1+full)))>(1 if c['bpc']==5 else 2)
        bad=not safe(new) or (full and not safe(prev))
        if bad or stall:
            assert (r['first'],r['cause'],r['tie'])==(s,'stall' if stall else 'memory',bad and stall)
            return
        old=0 if c['mode'] else new
    assert r['first'] is None and r['cause']=='censored'

def assemble():
    ar=tapes.Archive()
    def read(name):
        return json.loads((ROOT/name).read_bytes())
    small=read('small.json')
    s3=read('circuits.json')
    s4=read('continuous.json')
    results={row['id']:row for row in small+s3+s4}
    assert len(results)==len(ar.cases)==5692
    index=[]
    counts=Counter()
    trials=Counter()
    lens={k:sum(n for off,n in v['spans']) for k,v in ar.tapes.items()}
    for c in ar.cases:
        name=c['id']
        g=ar.meta[name][0]
        trials[g]+=1
        if g=='S4':
            check_race(ar,c,results[name])
        hashes=results[name]['hashes']
        assert sorted(map(int,hashes))==c['checkpoints']
        assert c['checkpoints'][-1]==lens[c['tape']]
        for j in c['checkpoints']:
            digest=hashes[str(j)]
            assert len(bytes.fromhex(digest))==32
            index.append(f'{digest}  {name}/{j}\n')
            counts[g]+=1
    path=ROOT/'frames.sha256'
    path.write_text(''.join(index))
    with zipfile.ZipFile(ROOT/'AGY-blind.zip') as z:
        assert z.testzip() is None
        assert set(z.namelist())=={'BLIND_SPEC.md','index.json','attempts.bin','faults.bin'}
        for c in ar.cases:
            assert set(c)==set('id tape initial w wire mode bpc faults checkpoints'.split())
    with (ROOT/'survival.csv').open() as f:
        intervals=list(csv.DictReader(f))
    flags=[r for r in intervals if r['covered']=='False']
    s1=[r for r in small if 'bad' in r]
    by_code={}
    for b in (5,8):
        by_code[b]=Counter(results[c['id']]['reason'] for c in ar.cases
                           if c['bpc']==b and ar.meta[c['id']][0]=='S2')
    long=read('long.json')
    summary=dict(cases=trials,checkpoints=counts,frames=len(index),index_sha=sha(path.read_bytes()),
                 blind_sha=sha((ROOT/'AGY-blind.zip').read_bytes()),
                 S1=dict(heal_safe=sum(not results[c['id']]['bad'] for c in ar.cases
                                   if ar.meta[c['id']][0]=='S1' and c['mode']==1),
                         bad=sum(r['bad'] for r in s1)),
                 S2=by_code,S3=dict(end_dH=sum(r['core_dH'] for r in s3),attempts=sum(r['attempts'] for r in s3)),
                 S4=dict(counts=Counter(r['cause'] for r in s4),simultaneous=sum(r['tie'] for r in s4),
                         flips=sum(r['flips'] for r in s4),attempts=sum(r['attempts'] for r in s4),
                         denied=sum(r['denied'] for r in s4),outside=flags,intervals=len(intervals),
                         spot_requests=sum(x+y for _,x,y in read('spot.json'))),
                 long=dict(N=long['N'],max_error=long['max_error'],review=long['review']))
    dump('summary.json',summary)
    print('frames',len(index),'zip',summary['blind_sha'],flush=True)

def run():
    if not __debug__:
        raise RuntimeError('Run without -O to enable audit checks.')
    start=time.monotonic()
    verify_freeze()
    inputs.compile_inputs()
    ar=tapes.Archive()
    dump('small.json',replay.short(ar))
    replay.circuits(ar)
    six.run()
    lifetime.run()
    tapes.prepare_all()
    continuous.run()
    continuous.spot()
    for key in tapes.exceptions(ar):
        tapes.phase_file(key).unlink()
    (ROOT/'.phase_work').rmdir()
    assemble()
    verify_freeze()
    sign()
    print('done, seconds',round(time.monotonic()-start,1))

if __name__=='__main__':
    run()

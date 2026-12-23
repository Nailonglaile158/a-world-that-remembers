"""One command replay. Never writes to the review sandbox or edits the specs."""
import sys
sys.dont_write_bytecode=True
from engine import check,ROOT
import csv,statistics,hashlib,math,json,subprocess,os
from itertools import groupby

def slope(rr,y):
    xs=[math.log(float(r['p'])) for r in rr]
    ys=[math.log(float(r[y])) for r in rr]
    mx=statistics.mean(xs)
    return sum((x-mx)*v for x,v in zip(xs,ys))/sum((x-mx)**2 for x in xs)

def summarize():
    from direct import params,summary
    from collections import Counter
    rows=list(csv.DictReader((ROOT/'direct.csv').open()))
    assert len(rows)==len(list(params()))==312
    count=Counter()
    with (ROOT/'samples.csv').open() as fp:
        data=csv.reader(fp)
        next(data)
        for key,g in groupby(data,lambda r:int(r[0])):
            r=rows[key]
            samples=[tuple(v if j==2 else int(v) for j,v in enumerate(t[1:])) for t in g]
            assert len(samples)==int(r['n'])
            assert all(t[0]==i and t[1]>=1 and t[6]<=t[5] and t[8]<=t[7] and t[9]<=t[10]
                       for i,t in enumerate(samples))
            assert all(str(v)==r[k] for k,v in summary(samples).items())
            count[r['kind']]+=len(samples)
            if r['kind']=='phase':assert int(r['censor'])==int(r['M'])==0
            elif r['kind']=='mixed':assert all(t[1]<=96 for t in samples)
    assert count=={'phase':129600,'mixed':12288}
    fits=[]
    ph=[r for r in rows if r['kind']=='phase' and r['L']=='12']
    for key,q in groupby(ph,lambda r:(r['wire'],r['model'],r['plan'])):
        x=list(q)
        assert len(x)==4
        fits.append(['raw-freeze',*key,slope(x,'mean')])
    low=list(csv.DictReader((ROOT/'bounds.csv').open()))
    for plan,q in groupby(low,lambda r:r['plan']):
        x=list(q)
        assert len(x)==5
        fits.append(['conditional-exit','both','P18',plan,slope(x,'exit_mean')])
        fits.append(['exit-law','both','P18',plan,slope(x,'lower')])
    with (ROOT/'fits.csv').open('w') as fp:
        wr=csv.writer(fp,lineterminator='\n')
        wr.writerow(['series','wire','model','plan','slope'])
        wr.writerows(fits)
    assert all(0<float(r['lower'])<=float(r['upper']) for r in low)
    assert len(low)==30
    meta=json.loads((ROOT/'mapping.json').read_text())
    count['exit']=sum(int(r['n']) for r in low)
    count['tapes']=len(meta)
    count['attempts']=sum(r['n'] for r in meta)
    count['fault_records']=sum(r['faults'] for r in meta)
    count['frames']=sum(len(r['points']) for r in meta)
    assert count['frames']==len((ROOT/'frames.sha256').read_text().splitlines())
    print(dict(count),flush=True)

def main():
    check()
    with subprocess.Popen([sys.executable,'-B',str(ROOT/'blind.py')]) as replay:
        with subprocess.Popen([sys.executable,'-B',str(ROOT/'lifetime.py')]) as bounds:
            import direct
            direct.main()
            assert bounds.wait()==0
        assert replay.wait()==0
    summarize()
    manifest=ROOT/'SHA256SUMS.txt'
    if manifest.exists():
        for row in manifest.read_text().splitlines():
            h,n=row.split()
            assert hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==h,n
        print('manifest OK')
if __name__=='__main__':main()

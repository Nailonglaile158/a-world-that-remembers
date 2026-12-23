"""R32 single entry point, run with python3 -B. No writes to sibling archives."""
import multiprocessing as mp
import time
import csv
from raw import ROOT,json,dump,sha
import checks,audit,direct,extension,blind

def verify():
    for name in ('FREEZE.sha256','EXTENSION.sha256'):
        for line in (ROOT/name).read_text().splitlines():
            h,k=line.split('  ')
            if sha((ROOT/k).read_bytes())!=h:
                raise RuntimeError('frozen input differs: '+k)

def sign():
    names='''AGY-blind.zip BLIND_SPEC.md SPEC.md REPORT.md FREEZE.sha256 EXTENSION.md EXTENSION.sha256
    raw.py field.py direct.py checks.py extension.py audit.py blind.py experiment.py
    frames.sha256 replay.json mapping.json audit.json phase.json samples.csv direct.csv fits.json
    extension.json extension_samples.csv comparison.csv summary.json'''.split()
    (ROOT/'SHA256SUMS.txt').write_text(''.join(sha((ROOT/n).read_bytes())+'  '+n+'\n' for n in sorted(names)))

def summarize(tests):
    def read(path):
        return json.loads((ROOT/path).read_bytes())
    au=read('audit.json')
    phase=read('phase.json')
    co={(a['size'],'full' if a['full'] else 'zero',a['w']):a['mean_cE'] for a in au}
    fits=read('fits.json')
    ext=read('extension.json')
    with (ROOT/'direct.csv').open() as f:
        rows=list(csv.DictReader(f))
    blindrows=read('replay.json')
    protected=[b for a in au for b in a['buckets'] if b['weight']<a['w']]
    assert all(not any(b['counts'].values()) for b in protected)
    for r in ext:
        for q in r['rows'][2:]:
            rows.append(dict(q,V=r['V'],wire=r['wire'],curve='extra8'))
    summary=dict(crosscheck=tests,protected_masks=sum(b['n'] for b in protected),
        phase={k:sum(r['counts'][k] for r in phase) for k in ('clean','invalid','cycle')},
        cases=len(blindrows),frames=sum(r['frames'] for r in blindrows),
        requests=sum(r['requests'] for r in blindrows),
        samples=sum(int(r['N']) for r in rows),windows=sum(int(r['windows']) for r in rows),
        censored=sum(int(r['censored']) for r in rows),primary_windows=sum(r['windows'] for r in fits),
        zip_sha=sha((ROOT/'AGY-blind.zip').read_bytes()),frames_sha=sha((ROOT/'frames.sha256').read_bytes()))
    assert summary['frames']==len((ROOT/'frames.sha256').read_text().splitlines())
    dump('summary.json',summary)
    with (ROOT/'comparison.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow('V wire curve p cE cP leading_power asymptotic_mean direct_mean ratio sample_se_mean'.split())
        for r in rows:
            curve=r['curve']
            if curve=='keep8':
                continue
            n=int(r['V'])
            w=2 if curve=='v9heal8' else 3
            p=float(r['p'])
            e=co[n,r['wire'],w]
            h=n*(10 if curve=='heal5' else 56)
            degree=2 if curve in ('v9heal8','heal5') else 3
            lead=(e if w==degree else 0)+(h if curve=='heal5' or degree==3 else 0)
            approx=1/(lead*p**degree)
            writer.writerow([n,r['wire'],curve,p,e,h,degree,approx,r['mean'],float(r['mean'])/approx,
                             float(r['sd'])/int(r['N'])**.5])
    print(summary,flush=True)

def run():
    if not __debug__:
        raise RuntimeError('Enable assertions for verification.')
    started=time.monotonic()
    verify()
    with mp.Pool(7) as pool:
        audit.run(pool)
        replay=pool.apply_async(blind.run)
        agreement=pool.apply_async(checks.tests)
        direct.run(pool)
        extension.run(pool)
        replay.get()
        tests=agreement.get()
    summarize(tests)
    verify()
    sign()
    print('seconds',round(time.monotonic()-started,2),flush=True)

if __name__=='__main__':
    run()

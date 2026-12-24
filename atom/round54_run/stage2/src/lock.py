from clock2 import *
import census, csv
from collections import Counter
def run(name,action=None):
    charge(True)
    cmd=[sys.executable,'-B',src/name]
    if action:cmd.append(action)
    subprocess.run(cmd,check=True,timeout=7199-used())
def census_and_anomalies():
    check(P/'raw.sha256');check(H/'receipt.sha256')
    r=census.census(packets())
    assert sum(n['total'] for n in r[-1].values())==21760
    with (P/'ports.csv').open() as f,(P/'exceptions.csv').open('x') as out:
        lines=csv.reader(f);w=csv.writer(out)
        head=next(lines);w.writerow(head)
        count=0
        for row in lines:
            count+=1
            if row[7]!='KCAP':w.writerow(row)
        assert count==84480
    assert jread('replay.json')['ok'] and jread('structure.json')['ok']
def main():
    alarm();os.umask(0o077)
    assert not (P/'opened.json').exists()
    assert not (P/'blind.sha256').exists()
    t=time.monotonic()
    census_and_anomalies()
    seal(P/'exceptions.sha256',[P/x for x in ['raw.sha256','replay.json','structure.json','exceptions.csv','ports.csv','mechanism_totals.json']])
    run('escrow.py','encode')
    d=P/'anonymous'
    with (d/'input.json').open('rb') as a,(P/'blind.json').open('xb') as b:
        subprocess.run([sys.executable,'-I','-B',src/'anonymous.py'],stdin=a,stdout=b,check=True,cwd=d,timeout=7199-used())
    blind=jread('blind.json')
    assert len(blind['summary'])==68 and len(blind['results'])==90
    from bijection import validate
    try:receipt=validate(load(d/'input.json'),blind)
    except Exception:
        import traceback
        (P/'first_difference.txt').write_text(traceback.format_exc())
        raise
    store(P/'bijection.json',receipt)
    store(P/'preopen.json',dict(at=used(),seconds=time.monotonic()-t,integrity=True,prepared=time.time()))
    seal(P/'blind.sha256',[p for p in P.rglob('*') if p.is_file() and 'tmp' not in p.parts]+[H/'receipt.sha256'])
    check(P/'blind.sha256')
    print('Sealed raw + structure + replay + blind',flush=True)
if __name__=='__main__':main()

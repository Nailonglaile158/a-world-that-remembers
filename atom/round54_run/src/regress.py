from s1_run import *
import base64,zlib
start=time.monotonic()
truth=ROOT.parent/'round50/r50_v3_results.json'
assert digest(truth)=='913e786a5f553e926928317ff1feb34c0f83b15ee168ea0f3f2eb5edbfd1b723'
groups={(h['group'],h['B'],h['r']):h for h in json.loads(truth.read_bytes())['groups'] if h['group'] in ('S','X','B','N') and h['r']<2}
old=[json.loads(l) for l in gzip.open('../round52/gate1/R32.jsonl.gz')]
gs=[json.loads(l) for i,l in enumerate(gzip.open('gate1/G3.jsonl.gz')) if i in (0,65,66,1101,2114,4162,6210,8257)]
assert len(old)==len(groups)==32
from fixture import hist
scheduled=hist('scheduled')
def test(i):
    p=subprocess.Popen(['build/pool'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    res=dict(i=i,pid=p.pid,G=check_g(p,gs[i],scheduled),R=[])
    try:
        for x in old[i::8]:
            key=tuple(x['meta']['case']);f=groups[key]
            assert f['seed']==x['seed']
            for u,row in enumerate(x['rows']):
                for h,y in enumerate(row['runs'][:4]):
                    z=f['rows'][u]['runs'][h]
                    assert all(z[k]==y[k] for k in ('act','flips','bursts','K','clock','why','events'))
                    assert zlib.decompress(base64.b64decode(z['raw']))==bytes.fromhex(y['raw'])
            doc=check_r(p,x)
            m,b,r=key
            raw,=request(p,('F %d %d %d\n'%(b,dict(S=0,X=1,B=8,N=9)[m],r)).encode())
            j=parse(raw)
            for a,y in zip(history(j),x['rows']):assert a['runs'][:4]==y['runs'][:4]
            doc.update(four=sha(raw),E4=j.sig[0])
            res['R'].append(doc)
    finally:
        p.stdin.close();assert p.wait()==0
    return res
with ThreadPoolExecutor(8) as ex:workers=list(ex.map(test,range(8)))
Path('gate1/R32.json').write_text(json.dumps(dict(seconds=time.monotonic()-start,workers=workers,archive=digest(truth)),indent=1)+'\n')

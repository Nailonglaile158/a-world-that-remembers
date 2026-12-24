"""Read only re-verification of sealed prefixes. Compile in a temporary directory in stage1."""
from verify_stage1 import *
import subprocess,tempfile
def run():
    check_list('stage1/raw.sha256')
    t=time.monotonic()
    with tempfile.TemporaryDirectory(dir=P) as tmp:
        exe=Path(tmp)/'recount'
        subprocess.run(['cc',*jread('preflight.json')['flags'],str(ROOT/'src/s1_witness.c'),
            str(ROOT/'src/oracle.c'),'-o',str(exe)],env=dict(os.environ,TMPDIR=tmp,CLANG_MODULE_CACHE_PATH=tmp+'/modules'),check=True)
        out=subprocess.check_output([str(exe)])
    result=[]
    stored={j.key:j for j in packets() if j.seed in (5221060060010,5221000180000)}
    for key,u,k in [((5221060060010,6,8,1),1,5),((5221060060010,6,8,1),2,4),
                    ((5221000180000,18,0,1),0,4),((5221000180000,18,0,2),0,4)]:
        j=stored[key];q=j.boards[u];s=q.scores[k];b=j.b
        for e in s.events:
            h=struct.pack('<6i',*e[:4],e[11],e[13])+e[-1][:2*b]
            assert out.startswith(h)
            out=out[len(h):]
        n,a,f,hold,edge,empty,cross=struct.unpack_from('<7i',out)
        assert (n,a,f)==(s.n,s.a,s.f)
        out=out[28:]
        assert out.startswith(s.raw)
        out=out[len(s.raw):]
        if b==18:
            v=q.full.v
            assert s.e==q.final[0] and [hold,edge,empty,cross]==[v['REJECT'],v['EDGE_NEW']+v['EDGE_OLD'],
                v['EMPTY_NEW']+v['EMPTY_OLD'],v['C1']+v['C2']+v['C12']]
        result.append(dict(key=list(key),u=u,port=PORT[k],E=s.e,K=s.K,why=s.why,n=n,board=sha(s.raw),diff=0))
    assert not out
    return result,time.monotonic()-t
if __name__=='__main__':
    results,elapsed=run()
    if (P/'witness.json').exists():
        assert results==jread('witness.json')['results']
        print('4/4 OK')
    else:print(json.dumps(dict(results=results,elapsed=elapsed)))

"""Read-only raw review. Regenerate derived files in a temporary directory inside build."""
from run import *
import review,report,shutil,tempfile
def audit():
    groups=('pilot','main','control','validation','widths')
    required={'pilot':8,'main':64,'control':32,'validation':136,'widths':128}
    streams=set()
    cores=['atom.c','atom.h','R50.inc','worker.c','build.py','run.py','s1_r.inc','reject.inc','r_append.inc']
    with tempfile.TemporaryDirectory(dir=ROOT/'build') as d:
        dest=Path(d)
        # Read originals, emit summaries only into the temporary review folder.
        review.P=dest
        for g in groups:
            m=json.loads((P/g/'manifest.json').read_text())
            for f in cores:assert digest(ROOT/'src'/f)==m['source'][f]
            assert len(m['blocks'])==required[g]
            if g in groups[:3]:
                expected=[(b,c,i,arms,key(g,b,c,i)) for b,c,i,arms in plans(g,4)]
            elif g=='validation':expected=[(6,c,i,[0,4],5320400060000+10*i) for c,n in ((8,128),(0,8)) for i in range(n)]
            else:expected=[(b,8,i,[1,4],key('control',b,8,i)) for b in [6,10,14,18] for i in range(32)]
            for block,exp in zip(m['blocks'],expected):
                b,c,i,arms,seed=exp
                assert (block['b'],block['c'],block['r'],block['arms'],block['seed'])==exp
                assert str(seed).startswith('5320')
                streams.add(seed)
                raw=(P/g/block['file']).read_bytes()
                assert sha(raw)==block['sha']
                js=list(read(raw))
                assert [j.key for j in js]==[(seed,b,c,k) for k in arms]
                assert [j.sig[0] for j in js]==block['events']
                for j in js:
                    assert j.group==js[0].group and j.wound==js[0].wound
                    for a,z in zip(j.boards,js[0].boards):
                        assert a.shared==z.shared and a.shared[0]<=a.final[0]
            review.review(g)
            for path in dest.glob(g+'_*.csv'):
                assert path.read_bytes()==(P/path.name).read_bytes(),path
        report.ROOT=dest
        report.results()
        assert (dest/'SMOKE_REPORT.md').read_bytes()==(ROOT/'SMOKE_REPORT.md').read_bytes()
    streams.update(5320300180000+10*i for i in range(4))
    assert len(streams)==302,len(streams)
    assert len(set(x+i for x in streams for i in range(6)))==6*len(streams)
    print('Verified',sum(required.values()),'blocks and',len(streams),'base seeds including ablations')
if __name__=='__main__':audit()

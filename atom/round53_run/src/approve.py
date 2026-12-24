from fixture import *
from s1_format import ledger,COND,ARM
import runpy,gzip
pin()
def fetch(s):return json.loads((G/(s+'.json')).read_text())
def verify():
    for f,h in fetch('build')['binary'].items():assert digest(tmp/f)==h
    assert fetch('build')['binary']['check.dylib']==fetch('build_preview')['binary']['check.dylib']
    assert len(fetch('G0')['data'])==4 and len(fetch('G1')['data']['D'])==18 and len(fetch('G2')['data']['A'])==256
    assert fetch('G3')['services']==285599793 and fetch('G3')['verdict']=='PASS'
    assert fetch('G4_release')['cycles']=={'6':8856} and fetch('G4_pairs')['counts'][:2]==[238323600,927202032]
    assert len(fetch('boundary')['data'])==5
    for a,z in zip(fetch('R32')['workers'],fetch('R32_preview')['workers']):
        assert len(a['R'])==4 and a['R']==z['R'] and a['G']==z['G'] and not any(r['diff'] for r in a['R'])
    assert len(fetch('R32')['workers'])==8
    p=runpy.run_path(str(root.parent/'round53/plan.py'))
    p['verify_sources']()
    expect={(p['seed'](1,g,b,r),b,label) for g,b,lab,_,_ in p['rows']() for label in lab.split() for r in range(4)}
    assert expect=={(s,b,COND[c]+'.'+ARM[a]) for _,keys in ledger() for s,b,c,a in keys}
    assert len(expect)==272
    return p
if __name__=='__main__':
    p=verify()
    store('dependencies.json',dict(p['FILES'],prefix=p['PREFIX'],contract=digest(root.parent/'round53/DESIGN_AND_PREREG_FINAL.md'),plan=digest(root.parent/'round53/plan.py')))
    store('ledger.json',list(ledger()))
    n=0
    for b in widths:
        initial(b)
        size=b*b*14
        perm=lambda i:(size-1-i+83)%size
        x=[(i*91+53)%4096 if i%3==0 else L[i%8] for i in range(size)]
        y=[None]*size
        for i in range(size):y[perm(i)]=x[i]
        for i in range(size):
            w=lib.wire(i)[:17]
            def pins(arr,idx):
                v=[arr[idx(i)] if i>=0 else 4096 for i in w[:16]]
                return View((W*7)(*v[:7]),(W*7)(*v[7:14]),(W*2)(*v[14:]),w[-1])
            a=pins(x,int);z=pins(y,perm)
            assert bytes(a)==bytes(z)
            h=lib.atom(x[i],a)
            assert h==lib.atom_fast(y[perm(i)],z)==lib.atom(h,z)==lib.atom(x[i],mirror(z))==lib.reference(x[i],a,0)&65535
            n+=1
    names='G0 G1 G2 G3 G4_pairs G4_release boundary R32 R32_preview'.split()
    charged=sum(fetch(i)['seconds'] for i in names)
    # reserve additional time for static checks, builds, initial G0..G2 and boundary parser debugging
    store('verdict.json',{'pass':True,'permutations':n,'elapsed':charged,'charge':math.ceil(charged)+30,'at':time.time()})
    print('Gate1 PASS',n,charged)

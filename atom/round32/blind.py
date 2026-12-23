"""Input compiler and literal, unshortened replay of the neutral binary files."""
from array import array
import itertools
import sys
import zipfile
from field import *
from direct import CURVES
from collections import Counter

def build():
    assert sys.byteorder=='little'
    pool=array('I')
    plans={}
    records=[]
    shuffle=Random(320321)
    def tape(n,seed,custom=0):
        key=n,seed,custom
        if key in plans:
            return plans[key]
        rng=Random(322000+seed)
        T=n+2
        grid=Grid([-7-3*T,7+3*T,-5-2*T,5+2*T])
        start=len(pool)
        cuts=[]
        for t in range(1,T+1):
            ext=T-t
            ordinary=[(x,y,z) for y in range(-5-2*ext,6+2*ext) for x in range(-7-3*ext,8+3*ext)
                      for z in (0,1) if (x,y,z) not in LEFT+RIGHT]
            rng.shuffle(ordinary)
            l,r=list(LEFT),list(RIGHT)
            rng.shuffle(l)
            rng.shuffle(r)
            if t==3 and custom:
                if custom in (1,2):
                    ordinary=list(K if custom==1 else K[::-1])+[i for i in ordinary if i not in K]
                else:
                    rp=Random(custom)
                    for prior in (1,2,0,0)[:seed+1]:
                        l,ordinary,r=order(rp,VPLUS,prior)
            seq=(l if t>1 else [])+ordinary+r
            if t==1:
                rng.shuffle(r)
                seq+=r
            pool.extend(map(grid.id,seq))
            cuts.append(len(pool)-start)
        plans[key]=(grid,cuts,[start,len(pool)-start])
        return plans[key]
    def add(meta,n,seed,custom,V,w,full,heal,b,windows):
        grid,cuts,span=tape(n,seed,custom)
        ff=[(cuts[1+j],grid.id(e),m) for j,masks in enumerate(windows) for e,m in zip(V,masks)]
        assert len(ff)==len(V)*n
        cp=[0,cuts[1],cuts[-1]]
        if n>1:
            cp.extend((cuts[2],cuts[1+n//2],cuts[-2]))
        else:
            cp.append(cuts[1]+2+6)
        row=dict(w=w,wire='full' if full else 'zero',mode=heal,bpc=b,
                 initial=sorted([grid.id(i),pack(w,1,0)] for i in K),
                 checkpoints=sorted(set(cp)))
        records.append((row,meta,ff,(n,seed,custom)))
    audits=json.loads((ROOT/'audit.json').read_bytes())
    for a in audits:
        V=K if a['size']==6 else VPLUS
        w,full=a['w'],a['full']
        def mask(m):
            low=(1<<w)-1
            return [((m>>(w*j))&low)|(((m>>(w*(len(V)+j)))&low)<<w) for j in range(len(V))]
        m=a['examples']['R31']['mask']
        for k in (1,2):
            add(['witness',len(V),m,k],1,k,k,V,w,full,1,8,[mask(m)])
        e=a['examples']['random_pair']
        for k in (2,3):
            add(['order',len(V),e['mask'],k],1,k,e['seed'],V,w,full,1,8,[mask(e['mask'])])
        for k,m in enumerate([1,1<<(w*len(V)-1),1|(1<<w),3,
                               (1<<(w*len(V))) if full else (1<<(2*w)),7]):
            add(['data',len(V),m],1,30+k,0,V,w,full,1,8,[mask(m)])
    for V,full in itertools.product((K,VPLUS),(0,1)):
        shift=3*(1+full)
        pairs=[m for m in range(256) if pop(m)==2]
        for k in range(4):
            add(['multi',len(V),k],1,40+k,0,V,3,full,1,8,
                [[pairs[(5*k+j)%28]<<shift for j in range(len(V))]])
        for kind in (0,1,3):
            m=next(x for x in range(256) if pop(x)==(4 if kind==1 else 3) and DECODE[8][199^x]==kind)
            for index in (0,len(V)-1):
                add(['phase',len(V),index,m],1,50+kind,0,V,3,full,1,8,
                    [[(m if j==index else pairs[j])<<shift for j in range(len(V))]])
        for label,w,heal,b,_,_,_ in CURVES:
            for k,p in enumerate((.01,.025,.045,.07)):
                rng=Random(3208000+len(V)*100+k)
                windows=[]
                for t in range(8):
                    masks=[]
                    for e in V:
                        word=sum((rng.random()<p)<<j for j in range(14))
                        low=(1<<w)-1
                        masks.append((word&low)|((((word>>3)&low)<<w) if full else 0)|
                                     (((word>>6)&((1<<b)-1))<<(w*(1+full))))
                    windows.append(masks)
                add(['stream',len(V),label,k,p],8,60+k,0,V,w,full,heal,b,windows)
    names=list(plans)
    shuffle.shuffle(names)
    rename={k:f'T{j:03}' for j,k in enumerate(names)}
    tapes={rename[key]:dict(box=g.box,spans=[span]) for key,(g,_,span) in plans.items()}
    shuffle.shuffle(records)
    cases=[]
    data=bytearray()
    meta={}
    for j,(row,info,ff,key) in enumerate(records):
        name=f'Q{j+1:04}'
        meta[name]=info
        row.update(id=name,tape=rename[key],faults=[len(data)//16,len(ff)])
        cases.append(row)
        for entry in ff:
            data.extend(struct.pack('<QII',*entry))
    files={'BLIND_SPEC.md':(ROOT/'BLIND_SPEC.md').read_bytes(),
           'index.json':js(dict(tapes=tapes,cases=cases)),
           'attempts.bin':pool.tobytes(),'faults.bin':bytes(data)}
    with zipfile.ZipFile(ROOT/'AGY-blind.zip','w') as z:
        for k,v in files.items():
            z.writestr(zipfile.ZipInfo(k,(2026,1,1,0,0,0)),v,compress_type=8,compresslevel=6)
    dump('mapping.json',meta)
    print('compiled',len(records),len(pool),len(data)//16,flush=True)

def run():
    build()
    with zipfile.ZipFile(ROOT/'AGY-blind.zip') as z:
        assert z.testzip() is None
        assert z.namelist()==['BLIND_SPEC.md','index.json','attempts.bin','faults.bin']
        idx=json.loads(z.read('index.json'))
        pool=array('I',z.read('attempts.bin'))
        data=z.read('faults.bin')
    meta=json.loads((ROOT/'mapping.json').read_bytes())
    results=[]
    frames=[]
    cache={}
    totals=Counter()
    audit=json.loads((ROOT/'audit.json').read_bytes())
    for c in idx['cases']:
        assert set(c)==set('id tape initial w bpc mode wire faults checkpoints'.split())
        tape=idx['tapes'][c['tape']]
        grid=Grid(tape['box'])
        seq=array('I')
        for start,n in tape['spans']:
            seq.extend(pool[start:start+n])
        name=c['id']
        tag=meta[name]
        full=c['wire']=='full'
        w=c['w']
        key=grid.D,w,full,c['mode'],c['bpc']
        if key not in cache:
            cache[key]=Device(grid,w,full,c['mode'],c['bpc'])
        dev=cache[key]
        i,n=c['faults']
        edits={}
        for j,t,m in struct.iter_unpack('<QII',data[16*i:16*(i+n)]):
            edits.setdefault(j,[]).append((t,m))
        ph,level,k=[bytearray(grid.n) for _ in range(3)]
        words=dev.init(c['initial'])
        blocked=0
        last=0
        for j in sorted(set(edits)|set(c['checkpoints'])):
            for t in seq[last:j]:
                if not dev.step(t,words,ph,level,k):
                    blocked+=1
            last=j
            for t,m in edits.get(j,[]):
                ph[t]^=dev.flip(words,t,m)
                level[t]=DECODE[dev.b][ph[t]]
            if j in c['checkpoints']:
                frames.append(f'{frame(full,ph,k,words)}  {name}/{j}\n')
        assert last==len(seq)
        record=dict(id=name,requests=last,blocked=blocked,frames=len(c['checkpoints']))
        if tag[0]!='stream':
            want={grid.id(i):pack(w,0,1)+(pack(w,1,0)<<3 if full else 0) for i in K}
            d=sum(pop(words.get(j,0)^want.get(j,0)) for j in set(words)|set(want))
            record['end_data_distance']=d
            if tag[0] in ('order','witness'):
                a=next(a for a in audit if (a['size'],a['w'],a['full'])==(tag[1],w,full))
                ex=a['examples']['random_pair' if tag[0]=='order' else 'R31']
                assert d==ex['distances'][tag[3]-(tag[0]=='witness')],(tag,d,ex['distances'])
            if tag[0]=='multi' or (tag[0]=='data' and pop(tag[2])<w):
                assert not blocked and not d and all(ph[j]==CODE[dev.b][s%3] for j,s in enumerate(k))
            if tag[0]=='phase':
                assert blocked
        results.append(record)
        totals[tag[0]]+=1
    (ROOT/'frames.sha256').write_text(''.join(frames))
    dump('replay.json',results)
    print('blind',totals,len(frames),sum(r['requests'] for r in results),flush=True)

if __name__=='__main__':
    run()

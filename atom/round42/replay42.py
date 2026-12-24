"""Standalone byte-array replay. No experiment or mapping imports.
reconstruct(archive) takes only the zip, not the comparison files."""
from pathlib import Path
from struct import Struct
from hashlib import sha256
from zipfile import ZipFile
from collections import defaultdict,Counter
import json,re,sys

def parse(path):
    raw=path.read_bytes()
    assert raw[:4]==b'PK\x03\x04' and raw[-22:-18]==b'PK\x05\x06'
    with ZipFile(path) as z:
        assert z.namelist()==['BLIND_SPEC.md','index.json','actions.bin','faults.bin']
        assert not z.comment and not z.testzip()
        for info in z.infolist():
            assert not info.extra and not info.comment and info.date_time==(2000,1,1,0,0,0)
        spec=z.read('BLIND_SPEC.md').decode('utf-8')
        forbidden=r'hold|turn|copy|toom|r4[0-9]|stage|agy|项目|阶段|种子|盲审|参考|答案|提示|哈希值|预期|反例|斜率|结论|[0-9a-f]{64}'
        assert not re.search(forbidden,spec,re.I)
        text=z.read('index.json').decode()
        doc=json.loads(text)
        assert text==json.dumps(doc,separators=(',',':'))+'\n' and list(doc)==['cases']
        cases=doc['cases'];actions=z.read('actions.bin');flips=z.read('faults.bin')
    assert len(cases)==len({x['id'] for x in cases})==712
    a=f=0;extracted=[]
    for rec in cases:
        assert set(rec)==set('id gate L initial parts actions faults checkpoints'.split())
        assert re.fullmatch(r'[1-9][0-9]{7}',rec['id'])
        L=rec['L'];n=L**2
        assert type(L) is int and 1<=n<65535
        assert rec['parts']==1 or (rec['parts']==2 and L%2==0)
        assert rec['gate'] in (0,1,2)
        assert re.fullmatch('[0-9a-f]{%d}'%(2*((n+7)//8)),rec['initial'])
        assert int.from_bytes(bytes.fromhex(rec['initial']),'little')<1<<n
        off,c=rec['actions'];first,d=rec['faults']
        assert off==a and first==f and c>=1 and d>=0
        assert rec['checkpoints']==sorted(set(rec['checkpoints'])) and rec['checkpoints'][0]==0 and rec['checkpoints'][-1]==c
        a+=c;f+=d
        extracted.append((rec,actions[off*2:a*2],flips[first*6:f*6]))
    assert 2*a==len(actions) and 6*f==len(flips)
    return extracted

def reconstruct(path):
    jobs=parse(path)
    lines=[];coverage=Counter()
    log=Struct('<IHB');tail=Struct('<6I')
    for rec,raw,flips in jobs:
        name=rec['id'];l=rec['L'];g=rec['gate'];n=l*l
        dual=rec['parts']==2
        original=bytes.fromhex(rec['initial'])
        init=[(original[i//8]>>(i%8))&1 for i in range(n)]
        cells=init.copy()
        east=[i+1 if i%l+1<l else None for i in range(n)]
        north=[i+l if i+l<n else None for i in range(n)]
        nbr=[tuple(j for j in (east[i],north[i],i-1 if i%l else None,i-l if i>=l else None)
                   if j is not None) for i in range(n)]
        group=[int(dual and i%l>=l//2) for i in range(n)]
        err=[0,0];t=k=u=v=0;goal=(n//rec['parts']+1)//2
        stream=sha256()
        seq=[a[0] for a in Struct('<H').iter_unpack(raw)]
        assert seq[0]==65535
        changes=defaultdict(list)
        for j,i in Struct('<IH').iter_unpack(flips):
            assert 1<=j<=len(seq) and seq[j-1]==65535 and i<n
            changes[j].append(i)
        def toggle(i):
            err[group[i]]+=1 if cells[i]==init[i] else -1
            cells[i]^=1
        def frame(j):
            bits=bytearray(len(original))
            for i,x in enumerate(cells):bits[i//8]|=x<<(i%8)
            assert err==[sum(1 for i,x in enumerate(cells) if group[i]==a and x!=init[i]) for a in (0,1)]
            h=sha256(bits+tail.pack(t,k,u,v,*err)).hexdigest()
            lines.append('%s  %s/%d\n'%(h,name,j))
        frame(0)
        stops=set(rec['checkpoints'])
        for j,i in enumerate(seq,1):
            if i==65535:
                if t and k==0:coverage['empty']+=1
                t+=1;k=0;out=2
                for x in changes[j]:toggle(x)
            else:
                assert i<n
                k+=1
                if not g:
                    sides=[cells[x] for x in (east[i],north[i]) if x is not None]
                    alter=bool(sides) and all(vv!=cells[i] for vv in sides)
                else:
                    needed=1 if g==1 and len(nbr[i])==2 else 2
                    alter=sum(cells[i]!=cells[x] for x in nbr[i])>=needed
                if alter:toggle(i)
                out=cells[i]
            if not u and max(err)>=goal:u,v=t,k
            stream.update(log.pack(j,i,out))
            if j in stops:frame(j)
        if k==0:coverage['empty']+=1
        coverage['no_mark' if not u else 'at_flip' if not v else 'at_action']+=1
        coverage['windows']+=t
        lines.append('%s  %s/stream\n'%(stream.hexdigest(),name))
    out=''.join(lines).encode()
    assert all(coverage[k]>0 for k in ['no_mark','at_flip','at_action','empty'])
    return out,dict(archive=sha256(path.read_bytes()).hexdigest(),cases=len(jobs),
        actions=sum(len(a)//2 for _,a,b in jobs),flips=sum(len(b)//6 for _,a,b in jobs),
        frames=len(lines)-len(jobs),streams=len(jobs),coverage=coverage,frames_sha256=sha256(out).hexdigest(),
        schema=True,consumed=True,python=sys.version.split()[0])
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    root=Path(__file__).resolve().parent
    out,info=reconstruct(root/'AGY-blind.zip')
    assert out==(root/'frames.sha256').read_bytes()
    info['byte_match']=True
    (root/'verification.json').write_text(json.dumps(info,sort_keys=True)+'\n')
    print(info)

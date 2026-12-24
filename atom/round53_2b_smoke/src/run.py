"""Paired exploration. Each C process checks all common events in its block."""
from records import *
import subprocess,time
from concurrent.futures import ThreadPoolExecutor,as_completed
os.chdir(ROOT)
def read(raw):
    pos=0
    while pos<len(raw):
        size,=struct.unpack_from('<I',raw,pos);pos+=4
        yield parse(raw[pos:pos+size]);pos+=size
    assert pos==len(raw)
def plans(group,winner):
    if group=='pilot':
        for c in (0,1,4,5):
            for r in range(2):yield 18,c,r,[1,2,3,4]
    elif group=='main':
        for c in (0,1,2,3,10,11,4,5,8,9):
            for b in ([18] if c not in (8,9) else [6,10,14,18]):
                for r in range(4):yield b,c,r,[0,winner]
    elif group=='control':
        for r in range(32):yield 6,8,r,[0,winner,winner+4]
    else:raise ValueError(group)
def key(group,b,c,r):
    return 5320000000000+100000000*('pilot','main','control').index(group)+1000000*({3:2,5:4,9:8,11:10}.get(c,c))+10000*b+10*r
def one(group,plan):
    b,c,r,arms=plan;seed=key(group,b,c,r)
    data=subprocess.check_output(['build/smoke',*map(str,[b,c,seed,*arms])])
    js=list(read(data))
    assert [j.key for j in js]==[(seed,b,c,k) for k in arms]
    for j in js:
        assert j.group==js[0].group and j.wound==js[0].wound
        assert all(q.shared==q0.shared for q,q0 in zip(j.boards,js[0].boards))
        for q in j.boards:
            v=q.full.v
            assert v['AOK']+v['LOCKED']==q.final[1]
            assert not any(s.why=='H_safe' for s in q.scores)
    dest=P/group/('%s_%02d_%02d.bin'%(COND[c],b,r))
    dest.write_bytes(data)
    return dict(file=dest.name,seed=seed,b=b,c=c,r=r,arms=arms,sha=sha(data),events=[j.sig[0] for j in js])
def jobs(group):
    for z in json.loads((P/group/'manifest.json').read_text())['blocks']:
        data=(P/group/z['file']).read_bytes()
        assert sha(data)==z['sha']
        yield from read(data)
if __name__=='__main__':
    group=sys.argv[1];winner=int(sys.argv[2]) if len(sys.argv)>2 else 2
    start=time.monotonic()
    (P/group).mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=7) as ex:
        rows=list(ex.map(lambda a:one(group,a),plans(group,winner)))
    meta=dict(seconds=time.monotonic()-start,blocks=rows,source={f.name:digest(f) for f in Path('src').glob('*') if f.is_file()})
    (P/group/'manifest.json').write_text(json.dumps(meta,indent=1)+'\n')
    print(group,len(rows),meta['seconds'])

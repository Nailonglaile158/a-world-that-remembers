"""Read-only review: no compiler, no output files, no simulator import or new event seeds."""
from pathlib import Path
import array,ast,base64,collections,gzip,hashlib,itertools,json,os,random,struct,sys,zlib
assert __debug__
root=Path(__file__).resolve().parents[1]
G=root/'gate1'
def sha(b):return hashlib.sha256(b).hexdigest()
def read(name):return json.loads((G/(name+'.json')).read_bytes())
def lines(name):
    with gzip.open(G/(name+'.jsonl.gz'),'rt') as f:
        for line in f:yield json.loads(line)
def panel(h):
    b=bytes.fromhex(h)
    return struct.unpack('<%dH'%(len(b)//2),b)
def frozen():
    raw=(root.parent/'round50/r50_v3.py').read_bytes()
    assert sha(raw)=='7a4b45ddb4115e42d95ff0d1b790358af5b8fb159f2b2515832b149c2b3460af'
    tree=ast.parse(raw)
    c=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and n.targets[0].id=='V2_C')
    k=c.split("typedef struct {int a,f")[0].encode()
    assert len(k)==3797 and sha(k)=='5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642'
    env=dict(random=random,SS=(6,10,14,18),READERS=('P2s','P3s'),INPUT=('00','01','10','11'),MASK=2**64-1)
    defs=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in {'hands','case','scheduled','stream','mix','cell'}]
    exec(compile(ast.Module(body=defs,type_ignores=[]),'static fixtures','exec'),env)
    return env
def decode(codes,r,mask):
    table=[]
    for v in range(4096):
        good=[i for i,x in enumerate(codes) if (x^v)&mask==0 and bin(x^v).count('1')<=r]
        assert len(good)<=1;table.append(good[0] if good else -1)
    return table
L=(0,0x3d2,0xc33,0xfe1,0xcdc,0xf0e,0xef,0x33d)
R=(0,3856,3266,978,9,3865,3275,987)
def replayspec(env,c,row,repeat):
    # Only services in the frozen deterministic red-team schedule.
    raw=(root.parent/'round52_1a/RULE_C12_SYMMETRIC.md').read_text()
    ref=raw.split('### 3.3')[1].split(chr(96)*3+'python')[1].split(chr(96)*3)[0]
    d={};exec(compile(ref,'symmetric reference','exec'),d)
    b=c['B'];nn=b*b*14;inp=int(c['s'],2)
    w=[0xaaa if env['cell'](b,i) in c['holes'] else L[inp] for i in range(nn)]
    def apply(i):
        x,y=divmod(i,b)
        def cut(dx,offset):
            return {k:w[((x-dx)%(b*14))*b+y+k] for k in offset if 0<=y+k<b}
        w[i]=d['step'](w[i],cut(1,range(-3,4)),cut(2,range(-3,4)),cut(0,(-2,2)),not x)
    def rawboard():return struct.pack('<%dH'%nn,*w)
    for _,addr in env['scheduled'](c):
        if addr>=0:apply(addr)
    assert sha(rawboard())==row['end_sha']
    states={16:rawboard()}
    for p in range(17,repeat[2]+1):
        for i in range(nn):
            if env['cell'](b,i) not in c['holes']:apply(i)
        states[p]=rawboard()
    assert states[repeat[1]]==states[repeat[2]]
def check_r():
    raw=(root.parent/'round50/r50_v3_results.json').read_bytes()
    assert sha(raw)=='913e786a5f553e926928317ff1feb34c0f83b15ee168ea0f3f2eb5edbfd1b723'
    cases={(v['group'],v['B'],v['r']):v for v in json.loads(raw)['groups'] if v['group'] in 'SXBN' and v['r']<2}
    table=decode(R,2,45);assert table.count(-1)==3800
    for p in lines('R32'):
        key=tuple(p['meta']['case']);g=cases.pop(key);b=key[1]
        assert p['seed']==g['seed'] and len(p['rows'])==4
        for row,old in zip(p['rows'],g['rows']):
            assert row['input']==old['input'] and len(row['runs'])==6
            for now,arch in zip(row['runs'][:4],old['runs'][:4]):
                assert all(arch[k]==now[k] for k in now if k!='raw')
                assert bytes.fromhex(now['raw'])==zlib.decompress(base64.b64decode(arch['raw']))
            for st in row['runs'][4:]:
                order=[0,0];level=int(row['input'],2);last=K=0;why=None
                for n,e in enumerate(st['events']):
                    a,f,z,q,l,r,x,y,v,h,buf=e
                    assert why==None and last<=a<=last+1024*14*b*b
                    assert q==1-order[z];order[z]=q
                    assert h==0 and l==r==sum(table[t]==4*q+v for t in panel(buf))>b//2
                    assert x==l*(v//2) and y==r*(v%2)
                    if n%2!=z:why='order'
                    elif v!=(2,2,3,1)[level]:why='data'
                    else:
                        last=a
                        if z:level=v
                        elif n:K+=1
                        if K==25:why='KCAP'
                if not why:
                    assert st['act']==last+1024*14*b*b;why='timeout'
                else:assert st['events'][-1][:2]==[st['act'],st['flips']]
                assert (why,K)==(st['why'],st['K']) and len(panel(st['raw']))==14*b*b
    assert not cases
def seedcheck():
    meta=read('seeds')['data']
    # Independent decode of packed integer fields. No PRNG initialization.
    final=[]
    for phase in [1,2]:
        for j in range(8):
            for b in ((18,) if j in (2,3,7) else (6,10,14,18)):
                ns=[80 if b==18 else 64,80 if b==18 else 64,36,80,10,10,64,12]
                for r in range(4 if phase==1 else ns[j]):
                    for stream in range(6):
                        a=5220000000000+phase*1000000000+j*10000000+b*10000+r*10+stream
                        final.append(a)
                        assert a//10**9 in (5221,5222)
    assert len(final)==len(set(final))==6600
    assert sha(struct.pack('<6600Q',*sorted(final)))==meta['FINAL']['digest']
    for key in ('R50','R51max'):
        assert meta[key]['high']<min(final)
    assert max(final)<5230000000000 and min(final)>5220071000000
    # D0 and D1 lie in 5210,5220,5230 billion bands even allowing j=7.
    assert {x//10**9 for x in final}.isdisjoint({5210,5220,5230})
def main():
    if '--preseal' not in sys.argv:
        for line in (root/'GATE1_SHA256SUMS.txt').read_text().splitlines():
            digest,name=line.split('  ',1)
            assert sha((root/name).read_bytes())==digest,name
    assert sha((root/'DESIGN_AND_PREREG_FINAL.md').read_bytes())=='a96b9dc98dc9463d966af3645e262b43ab702418ce203a87dcbbdd34e73b6ac2'
    seedcheck()
    env=frozen()
    assert read('pages')['checks']==98304
    for pair in read('pages')['counts'].values():
        for checks in pair:assert checks[0]==sum(checks[1:]) and min(checks)>0
    assert sum(i>=0 for i in decode(L,2,0))==632
    assert read('seeds')['data']['FINAL']['count']==6600
    g=read('G2')['data']
    assert len(g['A'])==256 and len(g['C'])==12 and all(len(set(r[-2]))==1 for r in g['C'])
    for w in read('cones')['data']:
        event=next(x for x in w['first'] if x[3]==1 and x[4]==0)
        b=w['b'];assert event[2]%b==b//2 and event[6]==b//2+1
    hand=env['hands']()
    names=['hands/'+x for x in hand]+['case/%d/%d'%(b,r) for b in env['SS'] for r in range(2048)]
    cycles=list(lines('G4_cycles'));assert len(cycles)==8856
    assert all(y-x==6 and min(hits)>=2 for _,x,y,hits,_ in cycles)
    total=0;chosen=0;traces=0
    for num,row in enumerate(lines('G3')):
        assert row['key']==names[num]==cycles[num][0]
        c=row['spec'];st=row['status'];b=c['B']
        assert not row['error'] and st[3]==16 and st[8]>0 and st[9]==0
        assert st[60]==st[61] and sum(st[42:58])==st[2]==st[59]+st[60]
        total+=st[2]
        if c['r']==-1:assert hand[row['key'][6:]]==c
        else:assert env['case'](b,c['r'])==c
        sample=(num in (0,65,66,2114,4162,6210,8257) and '--sample' in sys.argv) or '--all' in sys.argv
        if sample or '--schedules' in sys.argv:
            seq=array.array('i',(i for _,i in env['scheduled'](c)))
            assert len(seq)==st[2]+16 and sha(seq.tobytes())==row['prefix_sha']
        if sample:
            replayspec(env,c,row,cycles[num]);chosen+=1
        groups=[[[],[],[]],[[],[],[]]]
        for edge in row['edges']:
            pos,sw,i,j,t,v,l,r,x,y,h=edge
            if t==3:continue
            assert i//b==(0,7*b,3*b,10*b)[j] and panel(h).count(L[v])==l==r>b//2
            groups[j//2][t].append((pos,sw,i,j,v,h))
        for group in groups:
            assert group[0]==group[1]==group[2] and sum(e[1]>=8 for e in group[0])>=2
            v=int(c['s'],2)
            for i,(_,_,addr,j,new,_) in enumerate(group[0]):
                if not i%2:v=(6,6,7,5,2,2,3,1)[v]
                assert j%2==i%2 and new==v
                traces+=1
    assert total==285599793 and num==8257
    assert read('G3_cross')['cases']==8258 and read('G4_pairs')['counts'][3]<=64
    if '--det-only' not in sys.argv:check_r()
    print('OK: 8258 /',total,'services /',traces,'physical edges / reference replays',chosen)
if __name__=='__main__':main()


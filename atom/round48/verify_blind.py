"""Standalone reader. The reference file is opened only after all frames are built."""
import sys
sys.dont_write_bytecode=True
if not __debug__:raise RuntimeError('No -O')
import json,zipfile,re
from hashlib import sha256
from pathlib import Path
from struct import iter_unpack,pack
BASE=Path(__file__).resolve().parent

def read_zip(path):
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None and not z.comment
        assert sorted(z.namelist())==sorted(['BLIND_SPEC.md','index.json','input.bin','CHECKSUMS.txt'])
        assert all(not m.extra and not m.comment for m in z.infolist())
        content={k:z.read(k) for k in z.namelist()}
    check=content.pop('CHECKSUMS.txt').decode().splitlines()
    assert sorted(check)==sorted(sha256(v).hexdigest()+'  '+k for k,v in content.items())
    doc=content['BLIND_SPEC.md'].decode()
    assert not re.search(r'R4[78]|stage|spatial|retry|上帝原子|一个会记得的世界|预期|参考|第.{0,3}轮|[0-9a-f]{64}|\.py\b|/Users/|Gemini|AGY|bootstrap',doc,re.I)
    items=json.loads(content['index.json'])
    data=content['input.bin'];offset=0;seen=set()
    assert len(items)==192
    for item in items:
        assert set(item)=={'id','n','u','a','f','w'}
        uid=item['id'];n=item['n'];u=item['u']
        assert uid not in seen and re.fullmatch('[0-9a-f]{16}',uid)
        seen.add(uid)
        assert u in (0,1) and 2<=n and all(0<=j<n*n for j in item['a'])
        assert all(0<=j<14*n*n for j in item['f'])
        tape=[]
        for start,k,m in item['w']:
            assert offset==start and min(k,m)>=0
            offset+=2*(k+m)
            assert offset<=len(data)
            v=[t[0] for t in iter_unpack('<H',data[start:offset])]
            assert len(set(v[:k]))==k and all(i<42*n*n for i in v[:k]) and all(i<14*n*n for i in v[k:])
            tape.append((v[:k],v[k:]))
        yield uid,n,u,item['a'],item['f'],tape
    assert offset==len(data)

def decode(uid,n,u,absent,locked,tape,observe=None):
    plane=n**2;total=plane*14
    # Compute parents using layer-local offsets; no shared layout, lookup table or observer.
    words=[u<<1]*total;valid=[7]*total;ages=[0]*total
    banned=set(locked);parents=[]
    for z in range(total):
        layer,t=divmod(z,plane);c,y=divmod(t,n)
        if ((n-1-c if layer&1 else c)*n+y) in absent:
            banned.add(z);valid[z]=0;ages[z]=-1;words[z]+=4
        base=(z-y-n)%total
        parents.append([base+j for j in (y,y-1,y+1) if 0<=j<n])
    # Immutable row of the transaction log (without the timestamp)
    state=(0,1,u*2,3-u*2,0,0,0,0,0,0,0,0)
    chain=bytearray();seq=0
    def check(t,p):
        nonlocal state
        side,h,src,dst,k,j,o0,o1,C,lt,lp,L=state
        bank=7*side*plane;other=7*plane-bank
        trigger=bank+3*plane
        def enough(array,start,length,expected):
            return array[start:start+length].count(expected)*2>length
        if not enough(words,other,n,src):C=1
        elif not enough(words,other,plane,src):C=2
        elif enough(words,trigger+2*plane,n,dst):C=3
        elif any(enough(words,a*plane,n,v) for a in (3,5,10,12) for v in ((u*2)^1,(u*2)^2)):C=4
        elif enough(words,trigger,n,dst):
            if not L and not all(enough(ages,other,m,h+side-1) for m in (n,plane)):
                lt,lp,L=t,p,1
            if not enough(words,bank,n,dst):C=5
            elif not enough(words,bank,plane,dst):C=6
            else:
                if not L:
                    if h not in ages[trigger:trigger+n]:L=2
                    elif not enough(ages,bank,n,h):L=3
                    elif not enough(ages,bank,plane,h):L=4
                    if L:lt,lp=t,p
                src=dst
                if side==0:
                    if h>1:
                        k+=1
                        if L==0:j+=1
                else:
                    if dst<2:o0+=1
                    else:o1+=1
                    h+=1;dst=3-dst
                side=1-side
        nxt=(side,h,src,dst,k,j,o0,o1,C,lt,lp,L)
        if t==0 or nxt!=state:chain.extend(pack('<14I',t,p,*nxt))
        if observe and (t==0 or nxt!=state):observe(t,p,nxt)
        state=nxt
        return C!=0
    def frame(t,p):
        nonlocal seq
        fields=[uid,str(seq),str(t),str(p)]
        for stream in (bytes(words),bytes(valid),pack('<%di'%total,*ages),chain):
            fields.append(sha256(stream).hexdigest())
        seq+=1
        return (' '.join(fields)+'\n').encode('ascii')
    done=check(0,0)
    yield frame(0,0)
    if done:return
    for t,(flip,action) in enumerate(tape,1):
        for bit in flip:
            i,j=divmod(bit,3);assert i not in banned
            words[i]^=2**j;valid[i]&=~(2**j);ages[i]=-1
        done=check(t,0)
        yield frame(t,0)
        if done:return
        for p,i in enumerate(action,1):
            if i in banned:continue
            before=words[i];x=i//plane
            srcs=[z for z in parents[i] if words[z]<4]
            if len(srcs)==0:
                words[i]|=4;valid[i]=0;ages[i]=-1
            elif len({words[z] for z in srcs})==1:
                words[i]=words[srcs[0]]^(3 if i<n else 0)
                ages[i]=next((ages[z]+(i<n) for z in srcs if ages[z]!=-1),-1)
                valid[i]=7 if ages[i]!=-1 else 0
            if before!=words[i] and (x in (0,7) or (x in (3,5,10,12) and i%plane<n)):
                if check(t,p):
                    yield frame(t,p)
                    return
        if action:yield frame(t,len(action))

if __name__=='__main__':
    frames=b''.join(line for case in read_zip(BASE/'AGY-blind.zip') for line in decode(*case))
    reference=(BASE/'frames.sha256').read_bytes()
    if frames!=reference:
        for i,(a,b) in enumerate(zip(frames.splitlines(),reference.splitlines()),1):
            if a!=b:raise AssertionError((i,a,b))
        raise AssertionError('length or line ending mismatch')
    print('archive and frames verified',frames.count(b'\n'),sha256(frames).hexdigest())

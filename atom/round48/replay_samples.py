"""Cross-check fixed full stochastic samples with the independent tape decoder."""
import sys
sys.dont_write_bytecode=True
if not __debug__:raise RuntimeError('Do not optimize')
from verify_blind import decode
from pathlib import Path
import json,zlib,base64,math
from random import Random
from hashlib import sha256
import struct
ROOT=Path(__file__).resolve().parent

def replay(row):
    B=row['B'];seed=row['seed'];b=row['b']
    assert seed==4800000000000+10**9*B+210000000
    gates=14*B*B
    noise=Random(seed);order=Random(seed+1)
    def stream():
        for _ in range(16384):
            f=[];index=-1
            while True:
                index+=1+math.floor(math.log1p(-noise.random())/math.log1p(-.021))
                if index>=3*gates:break
                f.append(index)
            yield f,order.choices(range(gates),k=gates)
    events=[]
    for frame in decode('x',B,b,[],[],stream(),lambda t,p,state: events.append((t,p,state))):last=frame
    parts=last.decode().split()
    assert list(map(int,parts[2:4]))==[row['T'],row['position']]
    for key,digest in zip(('state','tags','stamps'),parts[4:7]):
        assert sha256(zlib.decompress(base64.b64decode(row[key]))).hexdigest()==digest
    # Validate the transaction sequence independently by logging milestones of the tape decoder.
    state=events[-1][-1]
    assert list(state[:2])==[row['side'],row['epoch']]
    assert list(state[4:8])==[row['K'],row['Ke'],*row['outputs']]
    assert [None,'static_edge','static_plane','premature','alien_marker','delivery_edge','delivery_plane'][state[8]]==row['reason']
    assert (state[9] or row['T'])==row['Te']
    assert sha256(b''.join(struct.pack('<14I',t,p,*s) for t,p,s in events)).hexdigest()==parts[-1]
    print(B,b,seed,row['T'],row['K'],row['Te'],row['Ke'],parts[-1],flush=True)
    return parts[-1]

if __name__=='__main__':
    if '--during' in sys.argv:
        rows=[json.loads(line)[1] for line in (ROOT/'sampling.part').open() if line.endswith('\n')]
    else:rows=json.loads((ROOT/'results.json').read_text())['rows']
    checks=[]
    for B in [6,10,14,18]:
        a,=[r for r in rows if r['mode']=='spatial' and r['B']==B and r['rep']==0 and r['ppm']==21000]
        for r in (a,a['mirror']):checks.append([B,r['b'],r['seed'],replay(r)])
    (ROOT/'sample_replay.json').write_text(json.dumps(checks,separators=(',',':'))+'\n')

"""Independent dense NumPy replay from recorded bitmaps. Batch all backgrounds."""
import csv
from pathlib import Path
import numpy as np

def read(name):
    with Path(__file__).with_name(name).open() as f:
        return list(csv.DictReader(f))

def step(z,t,swap):
    # Use four Boolean planes instead of a sparse lookup table.
    p=t%2
    if p:
        z=np.roll(z,(-1,-1),axis=(-2,-1))
    a,b,c,d = (z[...,j::2,i::2] for j in range(2) for i in range(2))
    one = (a.astype('uint8')+b+c+d)==1
    diag = ((a&d&~b&~c)|(b&c&~a&~d)) & swap
    planes = [np.where(one,x,y)^diag for x,y in ((d,a),(c,b),(b,c),(a,d))]
    for plane,value in zip((a,b,c,d),planes):
        plane[...] = value
    return np.roll(z,(1,1),axis=(-2,-1)) if p else z

def verify():
    source=read('backgrounds.csv')
    data=read('readings.csv')
    n=0
    for label in ('main','no_swap','sham','empty'):
        swap=label!='no_swap'
        ids=[0] if label=='empty' else list(range(1,101))
        expected={(int(r['background_id']),int(r['delay']),r['branch']):r
                  for r in data if r['rule']==label}
        # The whole causal cone fits inside a 208 by 208 grid (radius at most 98).
        o=104
        z=np.zeros((len(ids),2,2*o,2*o),bool)
        for k,i in enumerate(ids):
            if i:
                z[k,:,o-4:o+4,o-4:o+4]=np.array(list(source[i-1]['bitmap'])).reshape(8,8)=='1'
        z[:,0,o-14,o-14]=True
        z[:,1,o-(14 if label=='sham' else 12),o-14]=True
        for t in range(1,65):
            z=step(z,t-1,swap)
            if t not in (32,48,64):
                continue
            for branch in ('window','world'):
                # At transplant the rest is blank. Use a smaller grid for those runs.
                if branch=='window':
                    h=32
                    start=np.zeros((len(ids),2,64,64),bool)
                    start[...,26:38,26:38]=z[...,o-6:o+6,o-6:o+6]
                else:
                    h=o
                    start=z
                out=[]
                for on in (False,True):
                    u=start.copy()
                    u[...,h-10,h-10]=on
                    pieces=[]
                    for j in range(20):
                        u=step(u,t+j,swap)
                        if j>=15:
                            pieces.append(u[...,h+6:h+11,h+6:h+11].copy())
                    out.append(np.stack(pieces,axis=2).reshape(len(ids),2,125))
                for k,i in enumerate(ids):
                    r=expected[i,t,branch]
                    for s,key in enumerate('AB'):
                        for on in (0,1):
                            bits=''.join('1' if b else '0' for b in out[on][k,s])
                            assert bits==r[key+str(on)]
                    delta=out[0][k]^out[1][k]
                    assert int(r['diff'])==np.count_nonzero(delta[0]^delta[1])
                    n+=1
        print(label,'passed')
    assert n==len(data)==1806
    print('Verified',n*4*125,'readout bits')

if __name__=='__main__':
    verify()

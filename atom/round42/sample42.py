"""Run the frozen experiment. All mirror trajectories are executed separately."""
from guard42 import ROOT,check
from engine42 import plans,seedof,simulate
from audit42 import audit
from stats42 import verify
from multiprocessing import get_context
from random import Random
import time,os,json

def save(name,obj):
    (ROOT/name).write_text(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n')

def main():
    check()
    tasks=list(plans(False))+list(plans(True))
    assert len(tasks)==122880+10240
    assert len({seedof(*j) for j in tasks})==len(tasks)//2
    save('boundary.json',audit())
    print('Frozen checks and deterministic audit passed',flush=True)
    Random(4200042).shuffle(tasks)
    result=[[],[]]
    start=time.perf_counter()
    with get_context('spawn').Pool(int(os.environ.get('R42_WORKERS','8'))) as pool:
        for i,row in enumerate(pool.imap_unordered(simulate,tasks,chunksize=4),1):
            result[int(row[6]>=42001000000000)].append(row)
            if i%4096==0 or i==len(tasks):
                print('tracks',i,len(tasks),'seconds',round(time.perf_counter()-start,2),flush=True)
    check()
    for a in result:a.sort()
    for ct,rows in enumerate(result):
        verify(rows,bool(ct))
        save(['tracks.json','exponential.json'][ct],rows)
    check()
if __name__=='__main__':main()

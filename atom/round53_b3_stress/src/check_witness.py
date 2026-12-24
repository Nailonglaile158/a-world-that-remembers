"""Recalculate historical evidence hashes on a deterministic subset, without writing to zero/."""
from stress import *
tested=events=0
for i,line in enumerate(gzip.open(out/'cases.jsonl.gz')):
    row=json.loads(line)
    if i%257==0 or row['active']==0:
        z=run(row['mode'],row['key'],row['spec'])
        assert z==row
        events+=z['total'];tested+=1
for name in ['order_min','width14','width18','cone14','cone18']:
    d=json.loads((out/(name+'.json')).read_text());initial(d['B'],0,d['holes'])
    assert play(d['actions'][:-1],1)==0 and board().hex()==d['pre']
    assert play(d['actions'][-1:],1)==4 and board().hex()==d['post'] and edges()==d['log']
h=json.loads((out/'minimal.json').read_text())
initial(h['stuck_B'],0,slot={i:h['locked_word'] for i in h['locked_slots']})
assert not play(h['stuck_moves']) and lib.scan()==0 and board().hex()==h['post']
print('Verified witnesses and',tested,'schedules;',events,'services')

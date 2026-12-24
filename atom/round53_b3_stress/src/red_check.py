"""Verify the destructive prefix, reduced prefix and minimal double fault on the real B3."""
from stress import *
from itertools import combinations
T=time.monotonic()
results={}
for name in ('order_min','width14','width18','cone14','cone18'):
    d=json.loads((out/(name+'.json')).read_text());acts=d['actions']
    def replay(seq):
        initial(d['B'],0,d['holes'])
        return play(seq,1)
    assert replay(acts[:-1])==0 and board().hex()==d['pre']
    assert play(acts[-1:],1)==4 and board().hex()==d['post'] and edges()==d['log']
    if name=='order_min':
        assert all(not replay(acts[:i]+acts[i+1:]) for i in range(len(acts)))
    results[name]=len(acts)
# Adjacent double fault, B=6 input 00, actions are all indispensable.
moves=[2,3,4,5,10,11]
def replay_stuck(seq):
    initial(6,0,slot={0:0,1:0});assert not play(seq);return lib.scan()
assert replay_stuck(moves)==0
after=board()
assert after.hex()==json.loads((out/'stuck.json').read_text())[-1]['after']
assert all(replay_stuck(seq)>0 for i in range(6) for seq in combinations(moves,i))
# Exhaust all no-lock and single legal stuck words under the same ascending schedule.
minimum=504
for i in range(504):
    live=array.array('i',[k for k in range(504) if k!=i]+[-1])
    for value in L:
        initial(6,0,slot={i:value})
        assert not play(live*8,1)
        minimum=min(minimum,lib.scan());assert minimum
# How many stale votes arise outside the designated constant faults?
res=collections.Counter()
for line in gzip.open(out/'cases.jsonl.gz'):
    d=json.loads(line)
    if not d['stale']:continue
    c=d['spec'];slots=reset(c);b=c['B'];seq=schedule(c,slots)
    assert not play(seq) and sha(board())==d['end']
    w=lib.words()[:b*b*14]
    for i in range(0,len(w),b):
        for x in L:
            if w[i:i+b].count(x)*2<=b:continue
            for j in range(i,i+b):
                if w[j] in L and x!=w[j] and L.index(x)//4==L.index(w[j])//4:
                    res['locked' if j in slots else 'live']+=1
results.update(stale_votes=res,stuck_moves=moves,stuck_B=6,stuck_input='00',locked_slots=[0,1],locked_word=0,post=after.hex(),
               tested_subsequences=63,legal_single=504*8,min_single_active=minimum,seconds=time.monotonic()-T)
(out/'minimal.json').write_text(json.dumps(results,indent=1)+'\n')
print('witness OK',res,minimum)

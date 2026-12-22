"""Probe each double after the unforced survey. Interventions are post hoc."""
from survey import HERE,coords,save,starts,walk,RULE
from collections import defaultdict
import csv

def doubles():
    groups=defaultdict(list)
    with (HERE/'rings.csv').open() as f:
        for r in csv.DictReader(f):
            groups[int(r['width']),int(r['idx'])].append(
                frozenset(tuple(map(int,item.split(','))) for item in r['ring'].split()))
    for (width,i),qs in groups.items():
        if len(qs)!=2:
            continue
        s=next(z for j,z in starts(width,i) if i==j)
        yield (width,i),s,list(walk(s,RULE,32))[-1],qs

def endpoints(z,qs):
    return ''.join(str(int(q<=z)) for q in qs)

def experiments(z,qs,pt):
    a,b=qs
    ss=[set(),a,b,a|b,z-b,z-a,z]
    obs=[]
    for s in ss:
        out=list(walk(s|{pt},RULE,32))[-1]
        obs.append(endpoints(out,qs))
    return obs

def rays():
    for x in range(-16,16):
        for y in range(-16,16):
            if (abs(x+.5)==15.5 or abs(y+.5)==15.5) and abs(x+.5)<=15.5 and abs(y+.5)<=15.5:
                if abs(x+16*(1-2*(x%2))+.5)<14 and abs(y+16*(1-2*(y%2))+.5)<14:
                    yield (x,y)
if __name__=='__main__':
    rows=[]
    for key,initial,z,qs in doubles():
        for pt in rays():
            if pt in z:
                continue
            cols=('empty','left','right','pair','world_left','world_right','world')
            rows.append(dict(width=key[0],idx=key[1],port=coords([pt]),
                             **dict(zip(cols,experiments(z,qs,pt)))))
    save("pairs.csv",rows)
    print(len(rows),'probe positions tested')

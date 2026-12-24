from stats51 import *
from export51 import view
def widths(batch):
 data=defaultdict(list)
 for t in tasks(batch):
  x=loadjob(t)
  data[t[1],t[2]].append([[view(v) for v in row['runs']] for row in x['rows']])
 detail=[];totals=[]
 for label in (ARMS if batch=='3' else ('S','M2')):
  tmp={};s={}
  for b in SS:
   mat=data[label,b]
   cols=[]
   for i,name in enumerate(READ):
    for k in ('K','T','cap','positive'):
     def value(v):
      if k=='K':return v['K']
      if k=='T':return v['A']
      if k=='cap':return int(v['why']=='KCAP')
      return int(v['K']>0)
     cols.append([sum(value(row[i]) for row in env) for env in mat])
   reps=sums(indices(batch,0,b),cols)
   for k,col in enumerate(cols):
    d=256*(14*b*b if k%4==1 else 1)
    ans=ci(sum(col)/d,(x/d for x in reps[k]))
    s[b,k]=(sum(col)/d,reps[k],d)
    totals.append(dict(condition=label,B=b,reader=READ[k//4],metric=['K','T','cap','positive'][k%4],ci=ans))
  for a,b in zip(SS,SS[1:]):
   for k in range(16):
    x,l,u=s[a,k];y,r,v=s[b,k]
    ans=ci(y-x,((rr*u-ll*v)/(u*v) for ll,rr in zip(l,r)))
    detail.append(dict(condition=label,edge=[a,b],reader=READ[k//4],metric=['K','T','cap','positive'][k%4],ci=ans))
 decision={}
 for label in set(q['condition'] for q in detail):
  means={(q['B'],q['reader']):q['ci'][0] for q in totals if q['condition']==label and q['metric']=='K'}
  lower={(q['edge'][0],q['reader']):q['ci'] for q in detail if q['condition']==label and q['metric']=='K' and q['reader'] in READ[2:]}
  zero=[b for b in SS if all(means[b,j]==0 for j in READ[2:])]
  negative=[b for b in SS[:-1] if all(lower[b,j][2]<0 for j in READ[2:])]
  decision[label]=dict(zero=zero,negative=negative,grade='BROKEN' if zero or negative else 'SURVIVED' if all(x[1]>0 for x in lower.values()) else 'DEGRADED')
 put(BATCH/f'widths_{batch}.json',dict(levels=totals,edges=detail,decision=decision))
if __name__=='__main__':
 for batch in sys.argv[1:]:widths(batch)

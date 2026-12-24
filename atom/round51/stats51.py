"""Unrounded environment-block estimates. No trajectory generation."""
from blocks import *
from operator import sub
from collections import defaultdict,Counter
import csv,io
def csvout(name,rows):
 p=BATCH/name;p.parent.mkdir(exist_ok=True,parents=True)
 with p.open('w',newline='') as f:
  w=csv.writer(f,lineterminator='\n')
  w.writerows(rows)
def val(x,n=5):return 'NA' if x is None else f'{x:.{n}f}'
def show(v,n=4):return val(v[0],n)+' ['+', '.join(val(x,n) for x in v[1:3])+']'
def band(rows):
 mx=[0.0]*N
 for row,boots in rows:
  z=row['ci'][0]
  for i,x in enumerate(boots):mx[i]=max(mx[i],abs(x-z))
 q=sort(mx)[18999]
 for row,_ in rows:
  z=row['ci'][0];row['sim']=[z,z-q,z+q]
 return q
def compare0():
 h=read(BATCH/'historical_stats.json')
 jobs={k:groupinfo(k) for k in ('0H','0N')}
 cells=[];ds=[];family=[];samp={}
 names=['K','T','cap','positive']+list(WHY[1:])
 for g,b in jobs['0H']:
  for j,name in enumerate(READ):
   def get(which):
    ar=jobs[which][g,b]
    v=[[sum(z[j]['K'] for z in a) for a in ar],[sum(z[j]['act'] for z in a) for a in ar],
       [sum(z[j]['cap'] for z in a) for a in ar],[sum(z[j]['K']>0 for z in a) for a in ar]]
    v.extend([sum(z[j]['why']==k for z in a) for a in ar] for k in WHY[1:])
    di=indices('0N' if which=='0N' else '0Href',int(g=='X'),b)
    return [(sum(col),reps) for col,reps in zip(v,sums(di,v))]
   old,new=get('0H'),get('0N')
   for k,(a,c) in enumerate(zip(old,new)):
    d=256*(14*b*b if k==1 else 1)
    v=dict(group=g,B=b,reader=name,metric=names[k],historical=a[0]/d,new=ci(c[0]/d,(x/d for x in c[1])),diff=ci((c[0]-a[0])/d,((x-y)/d for x,y in zip(c[1],a[1]))))
    cells.append(v)
    if k<3:samp[g,b,j,k]=(c,a,d)
 for g,j,(a,b),k in itertools.product(('S','X'),range(4),zip(SS,SS[1:]),range(3)):
  l,hl,u=samp[g,a,j,k];r,hr,v=samp[g,b,j,k]
  draws=[(y*u-x*v)/(u*v) for x,y in zip(l[1],r[1])]
  ref=h['edges'][g][f'{a}-{b}'][READ[j]][names[k]]
  x=ci((r[0]*u-l[0]*v)/(u*v),draws)
  diff=ci(x[0]-ref[0],(z-(y*u-w*v)/(u*v) for z,y,w in zip(draws,hr[1],hl[1])))
  row=dict(group=g,reader=READ[j],edge=[a,b],metric=names[k],ci=x,hist=ref,diff=diff)
  ds.append(row)
  if j>=2 and k==0:family.append((row,draws))
 assert len(family)==12
 q=band(family)
 put(BATCH/'comparison0.json',dict(cells=cells,edges=ds,halfwidth=q,positive=sum(t['ci'][1]>0 for t,_ in family),sim_positive=sum(t['sim'][1]>0 for t,_ in family)))
 csvout('0H_vs_0N.csv',[['model','B','reader','metric','0H','0N','lo','hi','N-H','lo','hi']]+[[x['group'],x['B'],x['reader'],x['metric'],x['historical'],*x['new'],*x['diff']] for x in cells])
 csvout('0_edges.csv',[['model','reader','edge','metric','0H','lo','hi','0N','lo','hi','diff','lo','hi','sim_lo','sim_hi']]+[[x['group'],x['reader'],str(x['edge']),x['metric'],*x['hist'],*x['ci'],*x['diff'],*x.get('sim',[None]*3)[1:]] for x in ds])
def effects(c,i,e,j):return (c,i,e,j,c-i,c-e,c-j,i-j,e-j,i+e-c-j)
labels=['C','I','E','IE','L_I','L_E','L_IE','I-IE','E-IE','Gamma']
def factor():
 jobs=groupinfo('3')
 family=[];rows=[];witness=[];individual=[];wci=[]
 for b in SS:
  ix=indices('3',0,b)
  for j,name in enumerate(READ):
   data=[[[jobs[g,b][r][u][j]['K'] for g in ARMS] for u in range(4)] for r in range(64)]
   co=[[0]*64 for _ in range(9)]
   for r,row in enumerate(data):
    for u,(c,i,e,z) in enumerate(row):
     k=8 if not c else 4*int(i>0)+2*int(e>0)+int(z>0)
     co[k][r]+=1
     witness.append([b,r,IN[u],name,c,i,e,z,k])
   for u in range(4):
    vals=Counter(8 if not c else 4*int(i>0)+2*int(e>0)+int(z>0) for c,i,e,z in (env[u] for env in data))
    individual.append([b,IN[u],name,*[vals[m] for m in range(9)]])
   boot=sums(ix,co)
   for m in range(8):
    den=256-sum(co[8]);num=sum(co[m])
    xx=[x/(256-y) for x,y in zip(boot[m],boot[8]) if y!=256]
    wci.append(dict(B=b,reader=name,code=m,n=num,den=den,ci=ci(num/den if den else None,xx),valid=len(xx)))
   for kind in ('K','cap'):
    cols=list(zip(*[effects(*(sum(v if kind=='K' else int(v==25) for v in values) for values in zip(*env))) for env in data]))
    for metric,col,z in zip(labels,cols,sums(ix,cols)):
     draws=[v/256 for v in z]
     x=dict(B=b,reader=name,measure=kind,metric=metric,ci=ci(sum(col)/256,draws))
     rows.append(x)
     if kind=='K' and b>=14 and j>=2:family.append((x,draws))
 assert len(family)==40
 q=band(family);dec={}
 for b in (14,18):
  table={(x['reader'],x['metric']):x['sim'] for x,_ in family if x['B']==b}
  def lo(k):return min(table[j,k][1] for j in READ[2:])
  def hi(k):return max(table[j,k][2] for j in READ[2:])
  dec[b]={g:lo('C')>1 and hi(g)<=1 and lo('L_'+g)>0 for g in ('I','E')}
  dec[b]['synergy']=min(lo(k) for k in ('C','I','E'))>1 and hi('IE')<=1 and min(lo(k) for k in ('Gamma','I-IE','E-IE'))>0
  dec[b]['superadditive']=lo('Gamma')>0
 put(BATCH/'factor/effects.json',dict(rows=rows,sim_radius=q,decision=dec,witness=wci))
 csvout('factor/witness.csv',[['B','r','input','reader',*ARMS,'code']]+witness)
 csvout('factor/witness_input.csv',[['B','input','reader',*['IEJ'+format(k,'03b') for k in range(8)],'C0']]+individual)
 csvout('factor/effects.csv',[['B','reader','measure','metric','point','lo','hi','simlo','simhi']]+[[x[k] for k in ('B','reader','measure','metric')]+x['ci']+x.get('sim',[None]*3)[1:] for x in rows])
if __name__=='__main__':
 check()
 if '0' in sys.argv:compare0()
 if '3' in sys.argv:factor()

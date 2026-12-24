"""All main-port endpoints; paired analysis by environment, not by input."""
from stats51 import *
CATS=['parent_short','parent_other','residue','flip','child_mixed','order','timeout','tie']
def raw(group):
 for item in read(BATCH/f'files_{group}.json')['shards']:
  if '/mechanism/' in item['path']:
   with gzip.open(item['path'],'rb') as f:
    for x in f:yield json.loads(x)
def ratio(a,b,aa,bb):
 valid=[u/v if v else None for u,v in zip(aa,bb)]
 return ci(a/b if b else None,valid)+[sum(x is not None for x in valid)],valid
def add(x,y):return [a+b for a,b in zip(x,y)]
def analyse():
 data=defaultdict(list);cross=Counter();period=Counter()
 for g in ('3','4'):
  for v in raw(g):
   c,b,r,p=v['condition'],v['B'],v['r'],v['reader']
   data[c,b,p,'all'].append(v)
   if g=='4':
    period[c,b,p,'risk' if v['at_risk'] else 'prior',v['why']]+=1
    if v['at_risk']:data[c,b,p,'risk'].append(v)
   if v['why']=='data':
    cross[c,b,p,v['source'],v['duration'],v['exposure'],v['erased'],v['lock_contact'],v['illegal']]+=1
 for b in SS:
  for p in READ[2:]:
   s=data['S',b,p,'all'];m=data['M2',b,p,'all']
   assert len(m)==len(s)==256
   for x,y in zip(s,m):
    assert x['seed']==y['seed'] and x['input']==y['input'] and x['at_risk']==y['at_risk']
    if not x['at_risk']:assert [x[k] for k in ('A','F','E','why','K')]==[y[k] for k in ('A','F','E','why','K')]
 csvout('mechanism/cross.csv',[['condition','B','reader','source','duration','residue','erase','locked_read_or_slice','illegal_parent','count']]+[[*k,n] for k,n in sorted(cross.items())])
 csvout('mechanism/period.csv',[['condition','B','reader','status','why','n']]+[[*k,n] for k,n in sorted(period.items())])
 results=[];diffs=[];faults=Counter();sensitivity=[]
 keys=['endpoints','failed','data',*CATS,'p1','p64','unexplained','recovered','lost','censored']
 for p in READ[2:]:
  for mode,conditions in [('all',(*ARMS,'S','M2')),('risk',('S','M2'))]:
   pairs={}
   for c in conditions:
    grp='4' if c in ('S','M2') else '3'
    allsum=None;cnt=Counter()
    for b in (*SS,0):
     if b:
      cells={k:[0]*64 for k in keys}
      for v in data[c,b,p,mode]:
       r=v['r'];why=v['why']
       cells['endpoints'][r]+=1
       if why=='KCAP':continue
       if why=='H_safe':faults['H_safe']+=1;continue
       cells['failed'][r]+=1;cells[v['category']][r]+=1
       if why=='data':
        cells['data'][r]+=1
        if v['source']=='unexplained':cells['unexplained'][r]+=1
        if v['recovered']:cells['recovered'][r]+=1
        if v['lost']:
         cells['lost'][r]+=1
         for threshold in (1,64):
          if v['parent'] and v['lost']['dA']<=threshold:cells['p'+str(threshold)][r]+=1
        else:cells['censored'][r]+=1
      counts={k:sum(a) for k,a in cells.items()};cnt.update(counts)
      boots=dict(zip(keys,sums(indices(grp,0,b),list(cells.values()))))
      if allsum is None:allsum={k:list(boots[k]) for k in keys}
      else:
       for k in keys:allsum[k]=add(allsum[k],boots[k])
     else:counts=dict(cnt);boots=allsum
     assert sum(counts[k] for k in CATS)==counts['failed']
     entry=dict(condition=c,B=b,reader=p,set=mode,counts=counts,intervals={})
     selections=[(k,'failed') for k in CATS]+[('parent_short','data'),('parent_short','endpoints'),('p1','failed'),('p64','failed'),('recovered','data'),('failed','endpoints')]
     for k,den in selections:
      name=k+'/'+den
      a,w=ratio(counts[k],counts[den],boots[k],boots[den])
      entry['intervals'][name]=a
      if c in ('Ctrl','S'):pairs[b,name,c]=a[0],w
      elif c in ('IE','M2'):
       base='Ctrl' if c=='IE' else 'S'
       z,v=pairs[b,name,base]
       delta=[u-t for u,t in zip(w,v) if u is not None and t is not None]
       diffs.append(dict(condition=c+'-'+base,B=b,reader=p,set=mode,metric=name,
        ci=ci(a[0]-z if z is not None and a[0] is not None else None,delta),valid=len(delta)))
     results.append(entry)
 put(BATCH/'mechanism/summary.json',dict(results=results,deltas=diffs,interval_format=['estimate','lower','upper','valid'],B0='all widths pooled counts, independent within-width environment bootstrap'))
 csvout('mechanism/counts.csv',[['condition','B','reader','set',*keys]]+[[x['condition'],x['B'],x['reader'],x['set'],*[x['counts'][k] for k in keys]] for x in results])
def paired4():
 jobs=defaultdict(dict)
 for t in tasks('4'):
  obj=loadjob(t)
  for u,row in enumerate(obj['rows']):
   for j,v in enumerate(row['runs']):
    w=v['edges'][50] if v['K']>=25 else None
    jobs[t[2],j,t[1]][t[3],u]=(min(25,v['K']),int(v['K']>=25),w[0] if w else v['A'],int(bool(row['inject'] and row['inject'][j]>=0)))
 out=[]
 for b,j in itertools.product(SS,range(4)):
  for risk in (False,True):
   ctrl,exp=[jobs[b,j,k] for k in ('S','M2')]
   envs=[[i for i in [(r,u) for u in range(4)] if not risk or exp[i][3]] for r in range(64)]
   for m,metric in enumerate(('K','cap','T')):
    x=[sum(exp[k][m]-ctrl[k][m] for k in env) for env in envs]
    n=[len(env) for env in envs];d=14*b*b if m==2 else 1
    a,nn=sums(indices('4',0,b),[x,n])
    entry,_=ratio(sum(x),d*sum(n),a,[d*y for y in nn])
    out.append(dict(B=b,reader=READ[j],set='risk' if risk else 'all',metric=metric,n=sum(n),ci=entry))
 put(BATCH/'mechanism/M2_minus_S.json',out)
if __name__=='__main__':analyse();paired4()

"""Materialize human-readable supporting tables once the archive checks pass."""
from stats51 import *
from verify51 import GROUPS
def pct(x):return '—' if x is None else f'{x:.2%}'
def clock(s):return '%d:%02d:%02d'%(int(s//3600),int(s//60)%60,int(s)%60)
def table(title,rows):
 out=['| '+' | '.join(title)+' |','|'+'---|'*len(title)]
 for row in rows:
  assert len(row)==len(title)
  out.append('| '+' | '.join(str(z) for z in row)+' |')
 return '\n'.join(out)
def record0():
 d=read(BATCH/'comparison0.json')
 rows=[]
 for e in d['edges']:
  if 'sim' in e:
   rows.append([e['group']+'/'+e['reader'],'→'.join(map(str,e['edge'])),show(e['hist']),show(e['ci']),show(e['sim'])])
 o=table(['带/口','宽度','0H ΔK [95%]','0N ΔK [95%]','0N ΔK [同时带]'],rows)
 h={(x['group'],x['reader'],x['B'],x['metric']):x for x in d['cells']}
 r=[];anomalies=[]
 for g,p,b in itertools.product(('S','X'),READ,SS):
  def cell(k):return h[g,p,b,k]
  def count(w):
   x=cell(w)
   return str(int(256*x['historical']))+'→'+str(int(256*x['new'][0]))
  r.append([g+'/'+p,b,val(cell('K')['historical'],3)+'→'+val(cell('K')['new'][0],3),count('cap'),count('data'),count('order'),count('tie'),count('timeout')])
  for k in ['K','cap','data','order','tie','timeout']:
   diff=cell(k)['diff']
   if diff[1]>0 or diff[2]<0:anomalies.append([g+'/'+p,b,k,show(diff)])
 return o,table(['带/口','B','均 K','满圈','data','order','tie','timeout'],r),table(['带/口','B','指标','新减旧 [单项 95%]'],anomalies)
def record3():
 data=read(BATCH/'factor/effects.json')
 rows=[];ints=[]
 for b,p in itertools.product(SS,READ[2:]):
  h={z['metric']:z for z in data['rows'] if z['B']==b and z['reader']==p and z['measure']=='K'}
  rows.append([b,p,*[val(h[k]['ci'][0],3) for k in labels]])
  if b>=14:
   for k in labels:ints.append([b,p,k,show(h[k]['ci']),show(h[k]['sim'])])
 return table(['B','读口',*labels],rows),table(['B','读口','对比','估计 [单项 95%]','估计 [40 项同时带]'],ints)
def mechanisms():
 d=read(BATCH/'mechanism/summary.json')
 rows=[];split=[]
 for x in d['results']:
  if x['B']!=0:continue
  z=x['counts'];v=x['intervals']
  rows.append([x['condition'],x['set'],x['reader'],z['endpoints'],z['failed'],z['data'],*[z[k] for k in ('parent_short','parent_other','residue','flip','child_mixed','order','timeout')]])
  split.append([x['condition'],x['set'],x['reader'],show(v['parent_short/failed']),show(v['parent_short/data']),show(v['parent_short/endpoints']),z['p1'],z['p64'],z['recovered']])
 return table(['组','队列','口','总数','失败','data','父短','父其余','残码','翻位','子/混合','order','超时'],rows),table(['组','队列','口','父短/首错','父短/data','父短/端点','≤1','≤64','见恢复'],split)
def grades(g):
 return table(['组','预注册判级','双口样本全零 B','同段倒退的小宽'],[[k,v['grade'],v['zero'] or '—',v['negative'] or '—'] for k,v in read(BATCH/f'widths_{g}.json')['decision'].items()])
def extra_tables():
 rows=[]
 for g in GROUPS:
  for v in read(BATCH/f'summary_{g}.json'):
   rows.append([v.get(k,0) for k in ['group','condition','B','reader','cap_view','input','n','mean_K','mean_T','cap_rate','positive_rate',*WHY[1:]]])
 csvout('all_endpoints.csv',[['batch','condition','B','reader','cap_view','input','n','mean_K','mean_T','cap_rate','positive_rate',*WHY[1:]]]+rows)
 for g in ('3','4'):
  w=read(BATCH/f'widths_{g}.json')
  csvout(f'edges_{g}.csv',[['condition','reader','small','large','metric','point','lo','hi']]+[[x['condition'],x['reader'],*x['edge'],x['metric'],*x['ci']] for x in w['edges']])
def report_cost():
 rows=[];events=secs=jobs=0
 for name in ['0H','2H','0N','3micro','3','4']:
  x=read(BATCH/(name+'.json'))
  rows.append([name,x['jobs'],f"{x['events']:,}",val(x['seconds'],2),val(x['rate']/1e4,2),x['checks'].get('ports','—')])
  events+=x['events'];secs+=x['seconds'];jobs+=x['jobs']
 assert jobs==2572
 rows.append(['合计',jobs,f'{events:,}',val(secs,2),val(events/secs/1e4,2),'—'])
 return table(['阶段','作业','环境事件','实测秒','万事件/秒','历史对照口数'],rows),events,secs
def hazard():
 a=read(BATCH/'verification.json')
 return {k:sum(x.get(k,0) for x in a['stages'].values()) for k in ['H_safe','unexplained','ports','edges','diagnoses']}
if __name__=='__main__':
 print(record0()[2])

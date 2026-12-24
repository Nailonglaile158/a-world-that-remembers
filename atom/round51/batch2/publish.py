"""Render numerical tables and the phase map from saved results, with no model calls."""
from pathlib import Path
import csv,json,math,html
D=Path(__file__).resolve().parent
B=[6,10,14,18]
H=['P2s','P3s','P2m','P3m']
def read(path):return json.loads((D/path).read_bytes())
def dump(name,rows):
 with (D/name).open('w',newline='',encoding='utf-8') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
  w.writeheader()
  for row in rows:
   assert row.keys()==rows[0].keys()
   w.writerow({k:'NA' if v is None else v for k,v in row.items()})
def vec(row,name,x):
 for suffix,v in zip(('','_lo','_hi','_valid','_constant'),x):row[name+suffix]=v
def tables(stats):
 endpoint=[];levels=[];edges=[];survival=[];fits=[];grades=[]
 for stage,s in stats.items():
  for v in read(stage+'/table.json'):
   n=v['N'];nf=n-v['KCAP'];b=v['B']
   r=dict(batch=stage,p_ppm=v['p'],B=b,reader=v['reader'],input=v['input'],n=n,fail=nf,
          K_sum=v['K'],mean_K=v['K']/n,A_sum=v['A'],mean_T=v['A']/(14*b*b*n),
          K_positive=v['positive'],positive_rate=v['positive']/n)
   for why in ('KCAP','data','order','tie','timeout','H_safe'):
    r[why]=v[why];r[why+'_per_all']=v[why]/n
    if why not in ('KCAP','H_safe'):r[why+'_per_fail']=v[why]/nf if nf else None
   endpoint.append(r)
  for p in sorted(map(int,s['points'])):
   pt=s['points'][str(p)]
   grades.append(dict(batch=stage,p_ppm=p,single_interval_grade=pt['grade'],sample_zero_B='|'.join(map(str,pt['all_zero'])),
              both_negative_from_B='|'.join(map(str,pt['negative_edges'])),both_compatible=pt['both_compatible']))
   for h in H:
    z=pt['ports'][h];base=dict(batch=stage,p_ppm=p,reader=h)
    for b in B:
     v=z['levels'][str(b)]
     r=dict(**base,B=b,n_env=v['n'],d=v['events'],exposure=v['exposure'],sum_S=v['sum_S'])
     for k in ('K','T','cap','positive','lambda','lambda_no1','h1','h2_5','h6_15','h16_25'):vec(r,k,v[k])
     for lo,hi,fail,den in v['segments']:
      r[f'd_{lo}_{hi}']=fail;r[f'Y_{lo}_{hi}']=den
     for k in ('env0','env1'):
      for item in ('active','failed','zero_fail_upper95'):r[k+'_'+item]=v[k][item]
     levels.append(r)
     for a in v['km']:
      r=dict(**base,B=b,t=a['t'],Y=a['Y'],d=a['d'])
      for k in ('h','S'):vec(r,k,a[k])
      survival.append(r)
    for edge in z['edges']:
     a,b=edge['edge'];r=dict(**base,B_from=a,B_to=b)
     for k in ('K','T','cap'):vec(r,'delta_'+k,edge[k])
     l,u=edge.get('sim',(None,None));r.update(sim_lo=l,sim_hi=u,sign=None if l is None else '+' if l>0 else '-' if u<0 else '?')
     edges.append(r)
    for key in ('fit','sensitivity'):
     fit=z[key]
     r=dict(**base,first_t=1 if key=='fit' else 2,beta_confidence=fit['confidence'],decision=fit['decision'],
       exclusions='|'.join(fit['reasons']),failed_checks='|'.join(k for k,x in fit['checks'].items() if not x))
     for x in fit['points']:
      for item in ('rate','active','failure_env'):r[item+str(x['B'])]=x[item]
     for k,x in fit['coef'].items():vec(r,k,x)
     fits.append(r)
 for name,data in zip(['endpoints','levels','survival','edges','fits','grades'],[endpoint,levels,survival,edges,fits,grades]):
  dump(name+'.csv',data)

def picture(stats):
 # Columns always have fixed ppm coordinates. Hatch indicates an absent design cell.
 grid=list(range(30000,210001,5000))
 left=191;step=32;ink='#122d3d';sub='#3e5b69';pos='#006a62';neg='#ad3927';unresolved='#e4e9ec'
 out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1424 1020" width="1424" height="1020" role="img" aria-labelledby="name desc">',
 '<title id="name">Round 51 · 标准均匀噪声相图</title><desc id="desc">1A 和 1B 四宽受限均 K，及 1B 同时带符号。网格间断处不外推。</desc>',
 '<defs><pattern id="blank" width="6" height="6" patternUnits="userSpaceOnUse"><rect width="6" height="6" fill="#f6f8fa"/><path d="M0 6L6 0" stroke="#d9e2e7"/></pattern></defs>',
 '<rect width="1424" height="1020" fill="white"/>',
 '<g font-family="PingFang SC, Noto Sans CJK SC, sans-serif" style="font-variant-numeric:tabular-nums">']
 def txt(x,y,t,size=14,color=ink,weight=400,anchor='start'):
  out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{html.escape(str(t))}</text>')
 def rect(x,y,w,h,c,title=None):
  tip='' if not title else '<title>'+html.escape(title)+'</title>'
  out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" fill="{c}">{tip}</rect>')
 def color(k):
  c1=(246,231,188);c2=(13,81,110);f=k/25
  return '#%02x%02x%02x'%tuple(round(a*(1-f)+b*f) for a,b in zip(c1,c2))
 txt(42,42,'Round 51   /   均匀噪声下的有限尺寸相图',26,ink,700)
 txt(42,73,'上帝原子 1.0    ·    S    /    25 圈右截尾    /    横轴为 p（千 ppm）    /    仅显示两主口',15,sub)
 txt(846,40,'受限均 K',14,ink,600)
 for i in range(26):rect(933+i*10,24,11,16,color(i))
 for i in range(0,26,5):txt(939+i*10,58,i,12,sub,400,'middle')
 rect(1236,23,35,22,'url(#blank)');txt(1283,40,'未测',14,ink,600)
 for section,(stage,y,caption) in enumerate([('1A',105,'1A    粗扫    /    每宽 24 环境'),('1B',423,'1B    加密确认    /    每宽 32 个新环境'),('1B',742,'1B    ΔK 同时带    /    大宽减小宽')]):
  signs=section==2;rows=3 if signs else 4
  txt(42,y+11,caption,18,ink,700)
  if signs:
   txt(620,y+9,'＋ 全带为正',15,pos,700);txt(775,y+9,'− 全带为负',15,neg,700);txt(926,y+9,'? 含零，未决',15,sub,600)
   txt(1372,y+9,f"{stats['1B']['family_size']} 项同族  /  半宽 {stats['1B']['half_width']:.4f}",14,ink,500,'end')
  else:txt(1372,y+11,'格内为均 K，四舍五入到一位小数',13,sub,400,'end')
  for i,p in enumerate(grid):
   x=left+step*i
   txt(x+15,y+38,p//1000,12,ink if p==110000 else sub,700 if p==110000 else 400,'middle')
  for r,h in enumerate(H[2:]):
   top=y+46+r*(rows*29+9)
   txt(42,top+rows*14+4,h,17,ink,700)
   for j in range(rows):
    yy=top+j*29
    txt(174,yy+19,str(B[j])+' → '+str(B[j+1]) if signs else 'B = '+str(B[j]),14,sub,500,'end')
    for i,p in enumerate(grid):
     x=left+step*i;pt=stats[stage]['points'].get(str(p))
     if pt is None:rect(x,yy,30,27,'url(#blank)');continue
     z=pt['ports'][h]
     if signs:
      d=z['edges'][j];lo,hi=d['sim'];v=d['K'][0]
      c,t,fg=(pos,'+', 'white') if lo>0 else (neg,'−','white') if hi<0 else (unresolved,'?',sub)
      tip=f"{stage} {h} {p} ppm  ΔK = {v:.6f} [{lo:.6f}, {hi:.6f}]"
     else:
      d=z['levels'][str(B[j])];v=d['K'][0];c=color(v);fg='white' if v>14 else ink
      t=f'{v:.1f}';tip=f"{stage} {h} {p} ppm  B={B[j]}  K={v:.6f}  λ={d['lambda'][0]:.7f}"
     out.append('<g><title>'+html.escape(tip)+'</title>')
     rect(x,yy,30,27,c);txt(x+15,yy+18,t,16 if signs else 11,fg,600,'middle');out.append('</g>')
 txt(42,1002,'同一连续区段内，相邻已定号点异号才构成交叉括区。图上 0.0 可能为舍入，判定使用未舍入值。',14,sub)
 out.append('</g></svg>')
 (D/'phase.svg').write_text('\n'.join(out)+'\n')
if __name__=='__main__':
 s={stage:read(stage+'/stats.json') for stage in ('1A','1B')}
 tables(s);picture(s)


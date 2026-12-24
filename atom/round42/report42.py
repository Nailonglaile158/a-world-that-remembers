"""Typeset only recorded quantities. Rebuilding the report does not draw new trials."""
from guard42 import ROOT,check
from hashlib import sha256
from math import log10,log,sqrt,fsum
from itertools import product
from collections import Counter
import json
def sha(p):return sha256(p.read_bytes()).hexdigest()
def load(s):return json.loads((ROOT/(s+'.json')).read_bytes())
check()
summary=load('summary');audit=load('boundary');verify=load('verification')
delivery=load('delivery');cross=load('crosscheck')
assert verify['byte_match'] and verify['archive']==delivery['source_sha256']==delivery['destination_sha256']==sha(ROOT/'AGY-blind.zip')
assert verify['frames_sha256']==sha(ROOT/'frames.sha256')
main=summary['primary'];clock=summary['exponential']
S=(6,10,14,18,22);R=('hold','turn','copy');M=('uniform','edge');P=(55000,65000,75000,90000)
A={(ct,x['rule'],x['schedule'],x['form'],x['ppm'],x['L']):x for ct,ds in enumerate((main,clock)) for x in ds['cells']}
def get(l,s='uniform',ct=0,r='hold',p=65000,f=0):return A[ct,r,s,f,p,l]
def npos(ds):return sum(x['positive'] for x in ds['contrasts'])
def failures(ds):return '、'.join('%s %s→%s'%(x['schedule'],x['L0'],x['L1']) for x in ds['contrasts'] if not x['positive']) or '无'
def show(x,d=3):return format(x,'.%df'%d)
def decision(ds):return '通过' if ds['pass_all'] else '未通过'
def graphic():
    svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1440 574" width="1440" height="574" role="img" aria-labelledby="title"><title id="title">各尺寸受限寿命均值与标准误</title>',
    '<rect width="1440" height="574" fill="#f8fafc"/><g font-family="PingFang SC, Noto Sans CJK SC, sans-serif" fill="#172b42">']
    def tx(x,y,text,size=17,anchor='start',color='#172b42',weight=400):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}" font-weight="{weight}">{text}</text>')
    def ln(x,y,a,b,color,w=1,extra=''):
        svg.append(f'<line x1="{x}" y1="{y}" x2="{a}" y2="{b}" stroke="{color}" stroke-width="{w}" {extra}/>')
    tx(39,51,'单格局部门与全片受限寿命',30,weight=650)
    tx(40,86,'hold   /   p = 0.065   /   每个点 256 个独立环境   /   误差线为 ±1 SE',18,color='#51697d')
    for x,c,label in [(935,'#056f79','等权触发'),(1140,'#c14923','边界权重 4')]:
        ln(x,63,x+40,63,c,4)
        tx(x+55,70,label,19)
    for panel,(ct,form,caption) in enumerate([(0,0,'固定动作数 · 均匀态'),(1,0,'指数触发钟 · 均匀态'),(0,2,'固定动作数 · 左右分块')]):
        a=panel*470+20
        svg.append(f'<rect x="{a}" y="118" width="455" height="413" fill="white" rx="10" stroke="#dde6ee"/>')
        tx(a+22,157,caption,21,weight=600)
        x0=a+80
        def xx(i):return x0+82*i
        def yy(v):return 475-272*(log10(v)-log10(4))/(4-log10(4))
        for t in [5,10,30,100,300,1000,3000,10000]:
            y=yy(t)
            ln(x0-6,y,x0+338,y,'#e2e9f0')
            tx(x0-14,y+5,str(t),14,'end','#60748a')
        for i,l in enumerate(S):tx(xx(i),503,str(l),16,'middle')
        for s,c in zip(M,('#056f79','#c14923')):
            points=[]
            for i,l in enumerate(S):
                z=get(l,s,ct,f=form)
                x=xx(i)+(-2 if s=='uniform' else 2)
                value=z['mean'];y=yy(value);lo=yy(value-z['se']);hi=yy(value+z['se'])
                ln(x,lo,x,hi,c,2)
                for h in [lo,hi]:ln(x-5,h,x+5,h,c,1.6)
                points.append((x,y))
            for (x,y),(u,v) in zip(points,points[1:]):
                ln(x,y,u,v,c,2.6,'' if s=='uniform' else 'stroke-dasharray="7 4"')
            for x,y in points:
                svg.append(f'<circle cx="{x}" cy="{y}" r="3.6" fill="{c}"/>')
    tx(39,561,'横轴为边长 L，纵轴为受限寿命均值（对数轴）。指数钟按连续时间计，单位间隔施加一次噪声。',16,color='#51697d')
    svg.append('</g></svg>')
    (ROOT/'scaling.svg').write_text('\n'.join(svg)+'\n')
graphic()
lines=[]
def say(s):lines.append(s.strip()+'\n')
def table(headers,rows):
    def one(xs):return '| '+' | '.join(map(str,xs))+' |'
    say('\n'.join([one(headers),one(['---']*len(headers))]+[one(xs) for xs in rows]))
def section(s):say('## '+s)
def table_ci(ds):
    table(['触发','L','较小尺寸均值','较大尺寸均值','差值','双侧 99.375% 区间','下限 > 0'],
          [[x['schedule'],'%s→%s'%(x['L0'],x['L1'])]+[show(get(l,x['schedule'],int(ds is clock))['mean'],5) for l in (x['L0'],x['L1'])]+[show(x['delta'],6),'['+', '.join(show(v,6) for v in x['ci'])+']','是' if x['positive'] else '否'] for x in ds['contrasts']])
def series(ct,s,f=0):return '、'.join(show(get(l,s,ct,f=f)['mean'],2) for l in S)
def celltable(form):
    table(['规则','次序','p']+['L='+str(l) for l in S],
       [[r,s,show(p/1e6)]+['%.3f / %d'%(x['mean'],x['censored']) for x in [get(l,s,0,r,p,form) for l in S]] for r,s,p in product(R,M,P)])
def slopes(form):
    by={(x['rule'],x['schedule'],x['form'],x['L'],x['low']):x for x in main['slopes']}
    table(['规则','次序','p 区间']+[str(l) for l in S],
       [[r,s,'%.3f→%.3f'%(p/1e6,q/1e6)]+['%.3f%s'%(x['slope'],'＊' if x['censored'] else '') for x in [by[r,s,form,l,p] for l in S]] for r,s,(p,q) in product(R,M,zip(P,P[1:]))])
def ci_detail(ds):
    return ['%s %d→%d'%(x['schedule'],x['L0'],x['L1']) for x in ds['contrasts'] if not x['positive']]
say('# R42 · 开边异步单宏观位的尺度反转')
say('阶段 9B-1 正式报告 ｜ 第 32 轮 AGY 物理隔离送审版')
say('**预注册主门槛%s，%d/8 个区间下限严格为正。** 主档为 hold、均匀初态、p=0.065，比较固定截止 32,768 窗内的受限寿命。%s'%(decision(main),npos(main),'' if main['pass_all'] else '未通过的比较为'+failures(main)+'。'))
say('按 L=6、10、14、18、22 排列，等权异步均值为 %s 窗，边点权重四倍时为 %s 窗。指数触发钟独立对照中有 %d/8 个区间下限为正。%s该对照单独计分。'%(series(0,'uniform'),series(0,'edge'),npos(clock),'' if clock['pass_all'] else '未通过的比较为'+failures(clock)+'。'))
say('![hold 的三个可比观察面板](scaling.svg)')
say('''**适用范围。** 结果只评价在有限开边阶梯上记住一个预置均匀位。读出采用离线严格多数观察，局部容错读出电路尚未验证。不能推出固定 p 下任意大 L 的单调性、每单位面积可保持恒定信息量、自治供能或运行中的计算寿命。左右分块的低噪指数另为一阶。9B-2 未混入。外部 AGY 尚待独立复核。''')
say('从 L=6 到 L=22，固定动作数的等权均值增至 %.2f 倍，边界偏置均值增至 %.2f 倍。按 R41 已复核的固定尺寸低噪结论，d_hold=L/2+1，d_turn=L/2，五档指数分别为 4、6、8、10、12 和 3、5、7、9、11。第 6 节逐档重放了相应构造。'%(get(22)['mean']/get(6)['mean'],get(22,'edge')['mean']/get(6,'edge')['mean']))
section('1　冻结与可复现性')
say('''实际用于采样的 [FREEZE.sha256](FREEZE.sha256) 摘要为 `%s`。guard42.py 固定该清单摘要，Python 以 -B 且启用断言运行，导入实验模块前逐文件校验。第一次预检在取分块初态时误把元组当整数异或，尚未发出任何采样任务即停止。修正为取其第 4 个初态后，逐尺寸验证确定性构造并重新冻结。初次废弃清单摘要为 `9e4e9c5ba267a2bc9d03fe0b015135ef79fa51d6c4742118fb8151beda080eb4`。种子、配额和统计规则未改。最终清单在正式采样前、采样结束后、汇总及本报告生成时均校验。未补抽。'''%sha(ROOT/'FREEZE.sha256'))
say('正式冻结清单如下。')
say('```text\n'+(ROOT/'FREEZE.sha256').read_text()+'```')
say('''[SPEC.md](SPEC.md) 规定每格一位、北东南西相对端口、有放回逐点触发。m 为与自身异值的现有邻居数。hold 在 m≥2 时翻转，turn 在度为二时 m≥1 即翻，其余同 hold。copy 在北东均存在时取本位与两邻多数，只剩一个则复制，均缺则保持。三种真值表在各端口掩码上逐一验证取补交换律。所有格独立同噪，翻位与动作子流独立。''')
table(['约束','执行和边界'],[
['无绝对坐标','几何只生成相对端口和缺边信息。编号、左右划分和失忆检测仅用于布置与评分。'],
['无全局时钟、奇偶或广播','局部位立即原地写。触发允许重复与漏服，不按棋盘或全片轮扫。噪声窗只属外部实验台。'],
['无规则内尺寸上限','同一真值表用于所有 L。每窗 L² 次是比较相同每格平均服务量的外部预算。指数钟另去掉该固定次数。'],
['无外部免费燃料','开边两端不相接，无虚拟外围、无清扫、补包、重置或规则内额外供能。外部触发是服务假设，未解决耗散。']])
say('''五尺寸 × 三规则 × 两调度 × 四档 × 四初态 × 256 = 122,880 条主轨道。每窗先对整片物理位作独立伯努利异或并观察，再做 L² 次有放回更新，每次立即观察。uniform 按格等权。edge 对缺任一邻居者权重 4，其他 1。观察全片或任一初始半片首次至少半数位出错，平手即失忆。时间 0 只在原始首窗字段表示右删失。动作 0 在命中时表示加噪后立即失忆。真实末窗命中和右删失分开保存。

每个环境的两个镜像实际各跑一次，分别为全零与全一、左一与右一。主实验 61,440 对、指数钟 5,120 对首窗、位置、终态逐位互补均零差异。统计仅保留每对的初态 0 或 2。含分块共有 240 个主统计单元与 20 个连续时间单元。不同尺寸使用独立环境。''')
say('''令 l、r、s、p 分别是尺寸、规则（copy、turn、hold）、次序（uniform、edge）、噪声（0.055、0.065、0.075、0.090）的零基序号。f=0…3，rep=0…255，c 区分主轨道 0 和指数钟 1。新的种子区间与 R41 完全分离。
 
```text
a = 48l + 16r + 8s + 2p + floor(f/2)
seed = 42000000000000 + c×1000000000 + 1000×(256a+rep)
```

噪声用 seed，点选择用 seed+1，指数间距用 seed+2。作业调度洗牌种子 4200042 不影响轨道。原始字段顺序见 summary.json 的 fields。tracks.json 和 exponential.json 保留每条的种子、终态、计时、调用数和误位数。''')
say('主实验共执行 {:,} 次局部动作，指数钟对照 {:,} 次。两镜像的动作均计入工作量。8 个工作进程混排采样用时 745.35 秒，另计确定性核验和统计。'.format(*[sum(x['calls']*2 for x in ds['cells']) for ds in (main,clock)]))
section('2　主比较及删失')
say('''对每个尺寸的 256 个环境有放回重抽，按调度、尺寸分层，取较大尺寸均值减较小尺寸均值。Random(42065032) 只启动一次，先 uniform 后 edge。每种调度 50,000 次，每次按 L 升序取 5×256 个 int(random()×256) 索引，同一尺寸在两个相邻差中复用。各区间取升序第 157、49,844 项。名义双侧 99.375%，每项 α=0.05/8。Bonferroni 不要求各差独立，家族控制依赖单区间的实际覆盖率，百分位 bootstrap 属有限样本近似。''')
table_ci(main)
worst=max(main['contrasts'],key=lambda x:-x['ci'][0])
say('最小下限为 %.6f 窗，来自 %s 的 %d→%d。该值按未四舍五入的端点判定。'%(worst['ci'][0],worst['schedule'],worst['L0'],worst['L1']))
def censor(ds,form=None):
    cells=[x for x in ds['cells'] if form is None or x['form']==form]
    return [[show(p/1e6),len(g),sum(x['censored'] for x in g),max(x['censored'] for x in g),sum(x['censored']>12 for x in g)] for p in P if (g:=[x for x in cells if x['ppm']==p])]
table(['主实验 p','单元数','删失环境总数','单元最大删失 / 256','超过 5% 的单元数'],censor(main))
pmax=main['max_censored_main']
say('主档全体单元的最大删失为 %d/256（%.3f%%），%s。全报告用 Y=min(T,32768)，未补齐未知尾部，所有尺寸均按受限寿命解释。'%(pmax,pmax/2.56,'触发只报受限寿命条款' if pmax>12 else '未触发 5% 限制'))
table(['主档策略','L','均值','SE','加噪后立即命中','单点动作时命中','右删失'],
      [[s,l,show(x['mean'],5),show(x['se'],5),x['at_noise'],256-x['at_noise']-x['censored'],x['censored']] for s in M for l in S for x in [get(l,s)]])
section('3　指数触发钟的独立控制')
say('''另跑 10,240 条，只有 hold、p=0.065。等权时每格为独立 Exp(1) 触发间距。偏置时各点速率为 L²wᵢ/Σw。叠加后按 Exp(L²) 抽相邻事件的时间差，再用独立权重选端，等价于逐格独立泊松过程。跨过下一次加噪边界后利用无记忆性重启指数等待，允许重复触发、空窗及任意动作数。每单位时间平均仍为 L² 次。噪声保持单位时间间隔，未改成连续翻转过程。

第 t 窗的噪声发生于连续时间 t−1，若动作触发失忆则加窗内实际等待时间。表中均值单位为连续时间，不能把与离散窗数的小差值全归因于调度。区间沿用同一套重抽索引，数据环境独立。只作控制，不扩充预注册的 8 个比较。''')
table_ci(clock)
table(['触发','L','均匀态均值 ± SE','均匀删失','分块态均值 ± SE','分块删失','实际触发数 / 期望强度积'],
 [[s,l,'%.3f ± %.3f'%(x['mean'],x['se']),x['censored'],'%.3f ± %.3f'%(y['mean'],y['se']),y['censored'],show(x['calls']/(x['mean']*256*l*l),5)] for s in M for l in S for x,y in [(get(l,s,1),get(l,s,1,f=2))]])
say('末列为均匀态停止之前的总触发数除以 L² 乘全组实际观察时间之和，供核对工作量。'+('在本组独立指数时钟下，所有相邻区间也均为正，支持尺度增长不依赖固定的每窗动作个数。' if clock['pass_all'] else '连续时间控制未得到八项一致的正下限，不能声称完全排除了动作预算效应。'))
section('4　均匀宏观位全表')
say('''每格列出受限寿命均值 / 右删失环境数，环境分母均为 256。每组全零与全一互补严格等值。β=ln(低 p 受限均值/高 p 受限均值)/ln(p高/p低)。带＊表示任一端有删失。所有 β 只描述该噪声区间，其标准误按独立档的一阶误差传播列于 summary.json。''')
celltable(0)
say('### 均匀态相邻噪声档的局部斜率')
slopes(0)
say('''固定尺寸的低噪寿命指数和有限 p 的受限斜率回答不同问题。不能因为某个 β 超过六就把该档当成渐近证明，也不能由低噪指数单独推出固定 p 下随尺寸无限增长。copy 的东北角虽然没有两个指定邻居，仍照常受噪。一次角点翻转就能向西、向南扩散。较长的传播路程可能让有限窗寿命也随尺寸增长，所以仅凭尺寸曲线不足以判断纠错阶数。''')
say('''**观察到的限制。** 主候选在 p=0.065→0.075 的等权五档 β 约为 3.80、6.34、9.27、9.06、11.06，14 到 18 出现回落。边点四倍权重下为 2.73、3.21、2.90、3.99、4.66，这一有限区间内没有越过六。主门槛只检验固定 p 下相邻尺寸的寿命增量，并未要求每个有限区间的 β 都单调。p=0.055 的等权 L=22 情形，hold 有 130/256、turn 有 124/256 条轨道右删失。此时表中受限均值不能解释为完整均值，相关 β 受截止影响明显。''')
section('5　分块态独立账')
say('''左一右零与左零右一逐条互补，两半分别有独立多数要求。任一侧平手即记失忆。以下仍按均值 / 删失数列出，不进入第 2 节的八项检验。''')
celltable(2)
say('### 分块态相邻噪声档的局部斜率')
slopes(2)
say('''一条平直分界在 hold、turn 下无噪固定。在界面旁放一个异色种子，可顺次让同列各点同时看见已扩张的一侧和纵向的异色邻居，把界面移动一列。达到新固定界面后，无须在同一窗内再凑若干伤。因此一列一次、分窗积累就能失忆。对于任一未失忆现场，至少一色有八连通横贯或纵贯路径（平面二色通路对偶）。按连通顺序在对角邻接处先补一个直角，再沿已有边补齐包围框。至多一次指定新伤即可给该贯穿色至少两格厚度，随后每个非空噪声窗再用一伤扩展。固定 L 时所需有限动作序列有正常数概率。无噪固定态给出相反的首次翻位时间下界，故 d_split=1。copy 甚至可在无噪下由东北角扩散，d_split=0。此次未证明两位或多位独立存储可共享同样的尺度增益。''')
section('6　确定性硬门槛与证明核查')
say('''均匀态的 b 为单批种子经某个合法异步次序首次达到失忆线的最小重量。d 则是固定 L 且 p→0 下 E T=Θ_L(p^−d) 的指数。条带成本与 b 必须区分。带宽足够的条带不会被无噪动作移除，因此从条带走到失忆线可以分许多非空噪声窗完成。''')
W=audit['witnesses']
table(['L','规则','b','批量闭包面积 / 失忆线','去一伤最大面积','d','贯穿后逐行扩展数','分块 b','分块 d'],
 [[w['L'],w['rule'],w['burst'],'%d / %d'%(w['area'],w['L']**2//2),
 max(t['area'] for t in w['deleted']['seeds']),w['d'],len(w['span_extensions']) if 'span_extensions' in w else '—',w['split_burst'],w['split_d']] for w in W])
counts=Counter()
for w in W:
    for k,vv in w['deleted'].items():counts[k]+=len(vv)
say('''**最小性的下界。** 取初始全零。把所有翻过的点都作为种子，只允许增加 1 的单调闭包支配任何实际轨迹。反向可依次触发可增长点而暂缓回退，因此闭包也是存在性攻击。每个种子初始为 1×1 框，曼哈顿距离至多二的两框并成外包矩形，不增半周长总账。固定一框外的点至多有一个正交邻居在框内。hold 的 s 个种子总面积上界为 s²。turn 的角点可以单邻增长，每个不同角至多额外加一单位半周长。单角框面积至多 s(s+1)，双角框至少横跨一轴，至多 L(2s+2−L)。三角或以上必须满足 2s+4≥2L。按所有种子数拆分取上界和的最大值，见 boundary.json 的 cap。这个证明只在观察者端，规则看不到矩形。

**构造。** hold 从 (j,j) 连续下种，turn 从 (j+1,j) 下种并借角点补齐。每个斜对角种子可先补直角后扩充一行一列。对五个 L 都构造出越线次序，反向穷举每一颗种子的删除并计算删后完整闭包。copy 只需东北角一伤。分块界面从右半为一的初态出发，在底行从界面左二格起每隔两格一伤，每伤推进两列，故 b_split=ceil(L/8)。未达到该预算时，接到源半片的每伤新增宽度至多二，远端角仍无法接上；孤立框面积也至多每伤 2L，达不到 L²/4。''')
say('''**寿命指数。** hold 的 k=L/2+1，turn 的 k=L/2。少于 k 伤时连一条贯穿框都不够，面积也不到半片。每一非贯穿错块可沿两轴选未贴外边的一侧，逐个剥离该方向的极端错点。至少两个正确邻居在场，动作合法。固定 L、点选择概率均为正，在一空噪声窗内回零的条件概率有正常数下界。直到下一次回零为止，非空噪声窗之间的空档概率按几何和有界，出现累计 k 伤的概率从任一零态窗末计为 O_L(p^k)。对截止前各起点并界得到寿命下界。

hold 的底行偶数列再加最东格需 k 伤，补齐单边行后角点平票保持。turn 的底行奇数列至 L−3 再加 (L−2,1) 需 k 伤，可补齐稳定双行带。构造后每次非空噪声窗指定一个新伤和有限局部顺序即能扩展一行。对任意未失忆现场，只需先翻缺失的带种子；若种子已齐，可在有利空位放一伤。指定 j 伤条件于非空窗的概率为 Θ_L(p^(j−1))。在有限个非空窗内完成扩张的条件概率至少 c_L p^(k−1)，每次等待非空窗为 O_L(1/p)，得 E T 上界。上述构造只证明某些有限触发次序有正概率，不能引申为任意敌对调度下的保证。''')
say('删一伤完整闭包独立于指定攻击路径重建。全片受损集 %d 次、贯穿种子 %d 次、分块种子 %d 次，均低于各自逻辑失忆线。稳定条带还检查了逐行补全后的全部局部门。'%tuple(counts[k] for k in ('seeds','span_seeds','split_seeds')))
say('### L=22 边界见证')
for w in W:
    if w['L']!=22 or w['rule']=='copy':continue
    say('**%s**。单批点号 %s。15 伤理论面积上界 %d，失忆线 242。贯穿点号 %s，掩码 `%s`，逐一删去后最大闭包面积 %d。分块点号 %s。'%(w['rule'],w['seeds'],w['cap'][15],w['span_seeds'],w['span_mask'],max(u['area'] for u in w['deleted']['span_seeds']),w['split_seeds']))
say('点号为 yL+x，以西南为 0。记录中的十六进制掩码采用低位在先的位编号。每一条原始攻击、动作位置、逐颗去伤的补全顺序和单伤推进路径都保留在 boundary.json。')
table(['4×4 全状态图','状态数','首次半片成本','非空固定态成本'],[[x['rule'],65536,x['loss'],x['stable']] for x in audit['small']])
table(['6×6 独立位集闭包','最大枚举重量','枚举数','最大可达面积','失忆线'],[[x['rule'],x['max_weight'],x['checked'],x['max_area'],18] for x in audit['six']])
say('4×4 以合法单点翻转代价零、外翻代价一求全图最短路。6×6 穷举所有低于最小代价的集合，闭包只用于穷举计算，不是物理更新方式。')
cert=load('certificates')['count']
say('冻结外另用 certificate42.py 交叉复核。4×4 改用 Dijkstra，6×6 用逐点队列递减未满足邻居数，74,519 个低重集合的最大可达面积与主程序一致。另验 %d 个闭包、%d 个去一伤、%d 次单伤扩展，核实 %d 次固定截面。它不导入冻结引擎，不增加正式样本。'%(cert['closures'],cert['deletions'],cert['extensions'],cert['fixed']))
section('7　独立核对与隔离交付')
say('''正式采样与统计运行于 Python 3.12.16。Python 3.9.6 的 verify42.py 不导入主引擎，以逐位数组、现场邻居计数、独立实现的指数间隔和几何采样，重建全部 %d 个统计单元各一条 rep=47 的轨道，首窗、位置、末态、计数一致，连续计时绝对误差小于 10⁻⁹。另核对 %d 对镜像、%d 个单元均值与 %d 条盲带前缀。用 getrandbits(64) 从两个连续的 32 位输出中取首字最高字节，独立重建全部 50,000 次原始重抽索引。%d 个正式均差和两端点均一致。'''%(cross['raw_reexecutions'],cross['mirror_pairs'],cross['cell_means'],cross['blind_prefix_matches'],cross['intervals']))
tally=Counter(x['group'] for x in load('mapping').values())
table(['主仓内部配额','条数'],[[k,tally[k]] for k in sorted(tally)])
say('''同一个输入及其镜像分别匿名并全局洗牌。额外退化尺寸为 L=1、2、3、4。随机短带只取预定 rep=47 的 16 窗输入；提前命中后盲带仍继续回放，首标记只写一次。定向短带逐例覆盖单批与去一伤、条带形成和逐行扩张、平手边界和连续空窗。不同噪声种子的样本并未按结果筛选。参考帧和映射只保留在主仓。''')
say('''Python %s 独立解包器只读 ZIP 构造输出，不导入主引擎，不读取答案或映射。重建完全部输出后才与参考文件比较。通过结构白名单、无多余字段与元数据、无规则历史名或结论提示的检查，全部记录连续消费。%d 例、%d 条动作记录（含开窗）、%d 条翻位记录、%d 个检查点和 %d 份操作流摘要逐字节一致。共 %d 窗，含 %d 个零触发窗。首标记发生在噪声后 %d 例、点动作后 %d 例、无标记 %d 例。'''%(verify['python'],verify['cases'],verify['actions'],verify['flips'],verify['frames'],verify['streams'],*[verify['coverage'][k] for k in ('windows','empty','at_flip','at_action','no_mark')]))
say('''ZIP 仅含 BLIND_SPEC.md、index.json、actions.bin、faults.bin。隔离目录只投送 `%s`，%d 字节。两处 SHA-256 均为 `%s`。这是本地独立解包结果，未代替 AGY 外审。'''%(delivery['destination'],delivery['bytes'],delivery['source_sha256']))
section('8　复现命令和文件摘要')
say('''在本目录使用以下命令。主数据按存档版本重建。不同运行时的浮点舍入或压缩库可能改变文件末位和 ZIP 字节。报告、盲包工具和独立复核器随总清单校验，均不影响冻结的采样和主检验。deliver42.py 单独处理交付，拒绝覆盖不同内容的同名文件。下列复现步骤不再次投送。

```sh
shasum -a 256 -c FREEZE.sha256
R42_WORKERS=8 python3.12 -B sample42.py
python3.12 -B stats42.py
python3.12 -B blind42.py
python3 -B replay42.py
python3 -B certificate42.py
python3 -B verify42.py
python3.12 -B report42.py
shasum -a 256 -c SHA256SUMS.txt
```

下列为其余全部文件的 SHA-256。报告本身由总清单覆盖，清单自身摘要随交付消息另列以免循环引用。''')
report=ROOT/'ROUND42_REPORT.md'
items=sorted(x for x in ROOT.iterdir() if x.is_file() and x.name not in (report.name,'SHA256SUMS.txt'))
say('```text\n'+''.join(sha(x)+'  '+x.name+'\n' for x in items)+'```')
section('给 Gemini 的下一步建议')
say('独立重建八项 bootstrap、连续时间轨道和 L=22 两种最小种子，复查分块边界与删失。对外只交匿名 ZIP，在收回独立源码和 frames.sha256 之前不披露主仓分组、预期数值或摘要。9B-2 仍需单独论证相位历史、破锁与因果对齐。')
report.write_text('\n'.join(lines))
(ROOT/'SHA256SUMS.txt').write_text(''.join(sha(x)+'  '+x.name+'\n' for x in sorted(items+[report])))

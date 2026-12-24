"""Create complete numerical appendices from verified packets."""
from summarize import *
order=[('S',10),('S',14),('S',18)]+[(c,18) for c in ('X','E','IE','W2','H2','W3','H3')]+[(c,b) for c in ('NegB','NegN') for b in (6,10,14,18)]
def fmt(x):return ('%.6f'%x).rstrip('0').rstrip('.') if isinstance(x,float) else str(x)
def table(head,rows):
    out=['| '+' | '.join(head)+' |','|'+'---|'*len(head)]
    for row in rows:
        assert len(row)==len(head)
        out.append('| '+' | '.join(map(fmt,row))+' |')
    return '\n'.join(out)+'\n'
def metric(ss):
    n,k,q,pos,*stops=stats(ss)
    return fmt(k)+' · '+fmt(100*q)+'% · '+'/'.join(map(str,stops[:-1]))
def delta(a,b):
    dk,dq,u,e,d,*_=pair(a,b)
    return f'{fmt(dk)} · {fmt(100*dq)} · {u}/{e}/{d}'
def short(g):
    return table(['宽 18','R','A1','A2'],[[c,*[' / '.join(fmt(stats(g[a,c,18,p])[1]) for p in PORT[2:]) for a in ARM]]
        for c,b in order if b==18 and not c.startswith('Neg')])
def make(jobs,g):
    folder=root/'data'
    m=json.loads((folder/'manifest.json').read_text());l=json.loads((folder/'lock.json').read_text())
    e=sum(j.sig[0] for j in jobs);wall=m['seconds'];size=sum(r['size'] for r in m['blocks'])
    z=json.loads((root/'local.json').read_text())
    hsafe=sum(s.why=='H_safe' for ss in g.values() for s in ss)
    dst=[f"""## 运行及核验

**探索性冒烟，不用于正式终审。** 每个工况、宽度、架构和读口有 4 个独立环境×4 输入。每个环境内的输入、读口与同带工况有关联。均值对四个环境等权，未作总体非劣效或显著性推断。只跑锁定的 5310… 账本。

- 先确定性自检。三臂各 216 局，共 648 局通过。覆盖清洁周期、单槽与三槽初伤、固定角格、三格连洞、旧 IE 锚点及四组实际静态伤址。每局 x 正向推进，分别检查 y 的升序和降序，八扫均有净改动，健康槽逐扫达到整板正确字，锁定槽保持原值。每个 m/d 口各 16 条正确沿、K=7，未见死锁或吸收。固定洞的恢复指其余槽正常推进。未证明任意公平调度活性。逐局见 [zero.csv](data/zero.csv)。
- 另做局部静态检查，各臂在宽 10 的不同针数、门型、八字和所有非全洞掩码上通过 {z['clean_masks'][0]:,} 个一致活父夹具。四针 [36,0,0,64]、直通旧子 9 时，R 拒写，A1 与 A2 写回 0。两处同相脏父的 [64,128,0,0] 例中 R/A1/A2 分别提交 {z['two_dirty_writes']} 个槽。另测平票、全洞、同相与双相分裂防回滚。见 [local.json](local.json)。
- {l['hardware'].replace(chr(10),' / ')}{l['compiler'].splitlines()[0]}，Python {l['python'].split()[0]}，{' '.join(l['flags'])}。先核对冻结 R 的 3,797 字节前缀，构建与门控共 {l['build_gate_seconds']:.3f} 秒。8 个常驻 C99 进程，逐作业清零。开跑前的补丁、设计及种子表散列见 [lock.json](data/lock.json)。
- 共 44 个独立基础种子、216 作业、864 板、5,184 个六口端点，其中 m+d 为 3,456。累计 {e:,} 个环境事件，含池启动、写片与片哈希的墙时 {wall:.3f} 秒，吞吐 {e/wall/1e4:,.2f} 万事件/秒。按每作业截止计一次，不乘四输入。44 个小端片共 {size:,} 字节。每片含种子、伤址、权重、随机流、计数、原始发沿截面和各自首停终板。
- 离线重数原片并校验首停、终板锁定位置和 12 位范围、键域、流状态、伤址和权重。0 缺轨，H_safe={hsafe}。跨臂同一条件下逐动作核对外生带及实址，44 个组前缀、288 个同工况输入共同前缀均一致。权重采用绝对容差 1e-12，整数与小端字节仍精确核验。未独立回放每次未发沿动作。实际耗时仅为本轮样本，不能按上轮池速保证时长。

## 阴性逐端点审计

每臂 m+d 合计 512 个端点。每个阴性每宽 64 个，m 与 d 各 32 个。下表给出 K>0 端点数，最后一列为三臂各自仅有一沿的 m+d 端点数。出现孤立沿不等同于完成一圈。
"""]
    rows=[]
    for c,b in order[10:]:
        arrays=[[s for p in PORT[2:] for s in g[a,c,b,p]] for a in ARM]
        rows.append([c,b,*[f'{sum(s.K>0 for s in ss[:32])}/{sum(s.K>0 for s in ss[32:])}' for ss in arrays],
                     '/'.join(str(sum(s.n==1 for s in ss)) for ss in arrays)])
    dst.append(table(['条件','宽','R m/d','A1 m/d','A2 m/d','单沿 R/A1/A2'],rows))
    failures=[[j.arm,j.cond,j.b,j.seed,format(u,'02b'),PORT[k],s.K,s.why] for j in jobs if j.cond.startswith('Neg')
              for u,q in enumerate(j.boards) for k,s in enumerate(q.scores) if k>=2 and s.K]
    if failures:dst.append(table('臂 工况 宽 seed 输入 口 K 首停'.split(),failures))
    dst.append("""## 全量 m/d 对照

每格依次为 **均 K · 满圈率 · order/tie/data/KCAP/timeout/H_safe 次数**，六类之和为 16。W 是西列，H 是西列与上下边行的并集，数字为减速倍率。E 是三孔，IE 在相同三孔上另锁一个旧非法整格。s 投影和静默端点见 [means.csv](means.csv)，逐输入及板散列见 [endpoints.csv](endpoints.csv)。
""")
    dst.append(table(['工况','宽','读口',*ARM],[[c,b,p,*[metric(g[a,c,b,p]) for a in ARM]] for c,b in order for p in PORT[2:]]))
    dst.append("""## 同带得失

每格依次为 **均 K 差 · 满圈率差（百分点）· 逐输入升/平/降数**。后列分开看 A2 的增量。详细环境差与最大降幅在 [paired.csv](paired.csv)。
""")
    dst.append(table(['工况','宽','口','A1−R','A2−R','A2−A1'],[[c,b,p,*[delta(g[a,c,b,p],g[t,c,b,p])
        for a,t in [('A1','R'),('A2','R'),('A2','A1')]]] for c,b in order[:10] for p in PORT[2:]]))
    dst.append("""## 擦除救援与父刷新

同一工况、输入、环境三臂取最早六口全停前缀。以下为每 16 板合计的有效服务、精确孔与非法残码同窗服务数、其中有任意净写的次数、救援接受量、A2 追加父写尝试。救援接受可能同值不写。锁表在物理决策之后屏蔽提交，追加尝试不等同落板。计数同前缀但各臂内部状态可不同。见 [mechanism.csv](mechanism.csv) 的 common 与 full 两套记录。
""")
    rows=[]
    for c,b in order[:10]:
        for a in ARM:
            v=list(map(sum,zip(*(q.common for j in jobs if (j.arm,j.cond,j.b)==(a,c,b) for q in j.boards))))
            rows.append([c,b,a,v[0],v[3],v[12],v[5],v[7]])
    dst.append(table('工况 宽 臂 有效服务 孔与残码 该窗净写 救援接受 追加尝试'.split(),rows))
    dst.append('### 每环境伤址与均 K\n\n均 K 顺序为 P2m / P3m / P2d / P3d，每项仅平均该次 4 输入。E 未施加非法字，保留其抽数。\n')
    rows=[]
    for c in ('E','IE'):
        for r in range(4):
            w=next(j.wound for j in jobs if j.cond==c and j.seed%10000//10==r)
            rows.append([c,r,str(w[2:]),f'{w[0]}/{w[1]}' if c=='IE' else '—',
                *[' / '.join(fmt(stats(g[a,c,18,p][4*r:4*r+4])[1]) for p in PORT[2:]) for a in ARM]])
    dst.append(table(['题','r','洞','格/非法字',*ARM],rows))
    return '\n'.join(dst)
if __name__=='__main__':
    js=audit();g=group(js)
    txt=(root/'src/conclusion.md').read_text()+'\n'+short(g)+'\n'+make(js,g)
    if '--check' in sys.argv:assert (root/'SMOKE_REPORT.md').read_text()==txt
    else:(root/'SMOKE_REPORT.md').write_text(txt)

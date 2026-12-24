from closeout import *
from fractions import Fraction
import csv
def signed_deficit():
    values={b:[0]*96 for b in (6,10)}
    rows=0
    for k in csvload(P/'ports.csv'):
        b=int(k['B'])
        if b in values and k['condition']=='P' and k['port']=='P3d' and k['arm']=='C':
            values[b][int(k['seed'])%10000//10]+=int(k['K']);rows+=1
    assert rows==768 and sum(values[6])==7 and sum(values[10])==519
    x=[Fraction(a-b,4) for a,b in zip(values[10],values[6])]
    z=plan['vstat'](x,0,-25)
    v=jread('verdict.json')
    fail=[h for h in v['items'] if not h['ok']]
    assert len(fail)==1
    h=fail[0]
    assert h['family']=='F3.gap' and h['name']=='P10-6' and h['port']=='P3d' and z==Fraction(h['test']) and z<160
    return f"""
## 签收要点与盲表标签事件

**46/47，内部未通过，保留 1.0。** 唯一未过项为 F3 的 400k 题 C.P3d、宽 6→10。逐端点重数分别 7/384 和 519/384 圈，均值差 +4/3 圈。以 96 个环境按 r 配对，V(0)={float(z):.12f}，未严格超过 160。混合乘积单侧下界 −0.150205622 圈。自举百分位虽然为 [{float(Fraction(h['boot'][0])):.6f}, {float(Fraction(h['boot'][1])):.6f}]，只作敏感性分析。不能由此判定总体倒退，也不能按自举替换正式未过项。

- 宽 18 八项核心 C.d 共 3840/3840 达 25。长程共 511/512 达 100。LS 在 5342070180110、输入 10、P2d 于 K=75 因 order 停止。长题正式分母为每题 16 个环境。
- W5 双 d 共 93/96 封顶，三条 data 首停分别在 5342050180030 输入 10 的 P2d（K=0），以及 5342050180100 输入 11 的 P2d、P3d（K=16、18）。H5 双 d 为 96/96。样本防退过关不构成五倍确认性优效。
- 本阶段 21760 个负控主端点无现行违规。原 NB/NN 套用旧判有 405 个 K>0，扩至四题有 435 个。不能称阴性全域为零。

**一次开钥后的索引纠错。** 盲表程序把二项尾缓存字典直接附上标签并重复使用。开钥后第一次按匿名标识建表时发现 90 行只有 80 个不同标签，故停止该读取路径。原始输入、盲表、封条和 opened.json 未改动，未重复开钥。用同封的 anonymous/input.json 固定任务次序对应每一行。10 个错标均为同类型、同 n、同尾额、成功数同为 0 或同为 n 的常数行。逐行核原始环境向量、精确尾、界、百分位和判决，再禁用二项缓存重算，全 90 行除这 10 个匿名标签外零差异。F3 不使用该缓存。详见 stage2/identity_audit.json、stage2/src/reconcile.py。请复核此项执行偏差。该读取修正没有变更预注册统计量、方向、样本或过关条件，未以修订表覆盖原始盲表。

外部独立包已按授权仅制备和扫描，未代跑、未发送，亦未取得外审结果。由于正式内部条件未满足，即使后续逐位复现也不自动晋级。
"""
def main():
    os.umask(0o077)
    extra=signed_deficit()
    closeout()
    for file in ('STAGE2_REPORT.md','NEXT_FOR_GEMINI.md'):
        p=ROOT/file
        s=p.read_text().replace('## 主要结果',extra+'\n## 主要结果',1)
        if file.startswith('NEXT'):
            full=(ROOT/'STAGE2_REPORT.md').read_text()
            s=s.replace('## 机时与隔离','## 逐项复核\n\n'+full.split('## 逐项判定\n',1)[1].split('## 五倍逐口',1)[0]+'\n## 机时与隔离')
            s='\n'.join(('|STAGE2_REPORT.md|`'+digest('STAGE2_REPORT.md')+'`|') if x.startswith('| STAGE2_REPORT.md |') else x for x in s.splitlines())+'\n'
            s+='|stage2/identity_audit.json|`'+digest(P/'identity_audit.json')+'`|\n'
        p.write_text(s)
    paths=[q for q in ROOT.rglob('*') if q.is_file() and q!=ROOT/'SHA256SUMS.txt' and P/'tmp' not in q.parents]
    with open('SHA256SUMS.txt','w') as f:
        for p in sorted(paths,key=lambda x:str(x.relative_to(ROOT))):print(digest(p),p.relative_to(ROOT),sep='  ',file=f)
    print('files',len(paths),'budget',jread('settled.json')['total']/60)
if __name__=='__main__':main()

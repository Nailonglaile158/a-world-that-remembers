"""Settle after independent audits. Never changes any sealed inputs."""
from reports import *
from clock2 import charge
import purity
def closeout():
    alarm()
    assert jread('verdict.json')['passed'] in (True,False)
    assert jread('purity.json')==purity.inspect()
    check(P/'blind.sha256')
    t=jread('timer.json')
    reserve=120
    before=charge()
    assert before+reserve<=7200
    store(P/'settled.json',dict(total=before+reserve,wall=before-oldcost()-t['preflight'],previous=oldcost(),preflight=t['preflight'],
          stopDispatch=6900,hard=7200,reserve=reserve,lastPool=jread('manifest.json')['at'],verdict=jread('verdict.json')['passed']))
    status,core,cash=write_reports()
    ext=purity.external
    files=['GATE1_REPORT.md','STAGE1_REPORT.md','STAGE2_REPORT.md','EXECUTION_AMENDMENT.md','custody/s2.commit','stage2/analysis.sha256','stage2/manifest.json','stage2/raw.sha256','stage2/structure.json','stage2/replay.json','stage2/blind.sha256','stage2/opened.json','stage2/verdict.json','stage2/sensitivity.csv','stage2/test_values.csv','stage2/all_negative.csv','stage2/Z_distribution.csv','stage2/positive_only.csv','stage2/six_ports.csv','stage2/settled.json','agy38_host/index.csv','agy38_host/receipt.sha256','stage2/purity.json','verify.sh']
    handoff=f"""## 给 Gemini 的下一步建议

{status}

{core}
## 机时与隔离

{cash}

外审目录为 {ext}/ 。输入索引 {idx}，68 例、408 口。仅含规定五件，结构、散列、隐藏项、链接、元数据与明文扫描通过，未发现答案、可试探真值的校验器或主仓信息。清理后 macOS 仍维护 com.apple.provenance 和目录 com.apple.macl，已在 purity.json 中逐项列字节数。没有把私有结果放入隔离区。只能将外部目录内五个普通文件的内容供独立实施方使用。请勿复制主机目录、程序、内部摘要、映射、密钥或报告。待 AGY 独立封存回传后，再在主机离线比对全部轨迹和逐沿、终板及停口记录。

### 五项复核

1. 检查已签源、旧收据与新分片封条，核对每键两臂和同题共同最早停口、流 5 例外及地址重放。
2. 验结构、预指定直距见证、M 起止账和 4∶3、5∶2 窗。区分完整服务暴露与共同前缀。
3. 核盲表和开钥顺序，重算 47 项与五倍点值。逐项真值见 STAGE2_REPORT.md、verdict.json 及 test_values.csv，环境簇敏感性见 sensitivity.csv。
4. 重数 all_negative.csv 和 positive_only.csv，对照两阶段旧判与新判、Z_distribution.csv 各阈值，禁止把短圈计为零。
5. 检查累计 115/120 分钟线、主机侧 receipt.sha256 与外部独立清单。固定边界反例、m 口失效和有限观察窗仍应随结论披露。

### 一键只读复核

```sh
cd '/Users/wang/Documents/ai语言推进/atom/round53_run' && /bin/sh verify.sh
```

只读取已封存数据与清单。不会派发作业、重开钥或代替外审。SHA256SUMS.txt 按相对路径列出本目录文件，排除自身与 stage2/tmp。旧根清单、交接与核验脚本保存在 stage2/prior*。校验外部清单时必须保留原路径。下面列出关键散列。

"""
    handoff+=tab('文件 SHA-256',([f,'`'+digest(f)+'`'] for f in files+[(ext/'BLIND_MANIFEST.sha256').as_posix()]))
    Path('NEXT_FOR_GEMINI.md').write_text(handoff)
    paths=[q for q in ROOT.rglob('*') if q.is_file() and q!=ROOT/'SHA256SUMS.txt' and P/'tmp' not in q.parents]
    with open('SHA256SUMS.txt','w') as f:
        for p in sorted(paths,key=lambda x:str(x.relative_to(ROOT))):print(digest(p),p.relative_to(ROOT),sep='  ',file=f)
    print('sealed',len(paths))
if __name__=='__main__':closeout()

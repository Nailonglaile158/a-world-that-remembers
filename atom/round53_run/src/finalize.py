from s1_format import *
import time,math
os.chdir(ROOT)
b=jread('budget.json')
m=jread('manifest.json')
elapsed=195+time.time()-m['start_unix']
reserve=30
forecast=(elapsed+reserve)/60+10+b['pool2']
assert forecast<=100
with (P/'settlement.json').open('x') as f:
    json.dump(dict(wallIncludingDevelopment=elapsed,extraSealSeconds=reserve,remainingNonpoolMinutes=10,updatedMinutes=forecast),f,indent=2)
with open('STAGE1_REPORT.md','a') as f:
    f.write(f"""
### 交接时预算更新

上述 {b['total']:.6f} 分钟是首次出表时的合同预测。至最终封存前，把报告编制和再次复核之间的墙钟间隔也计入，累计按 {elapsed:.3f} 秒，再留本次封存 30 秒，仍另保留后续非池 10 分钟，全程保守更新为 **{forecast:.6f} 分钟**。两次核算均在 100 和 120 分钟线内。等待审批与外部审计独立计时，不得再据此预支额外样本。

一键只读检查在运行目录执行 `/bin/sh verify.sh`。阶段封条和 SHA256SUMS.txt 均按相对路径校验。"""+'\n')
s=f"""## 给 Gemini 的下一步建议

建议签收闸门 1 与 Stage 1 后再由项目方书面决定是否放行。**当前停在闸门 2。未启动 5342，未制作或外发 AGY #38。**

目录为 /Users/wang/Documents/ai语言推进/atom/round53_run/ 。签约原件未改。按项目方书面修订，同机分程序，按阶段分盐、分映射、分承诺，Stage 1 封盲表后开一次钥。同一账户仍有访问权限，未达到签前第三方托管。不要把 custody、原片或结果交给外审。

|核查项|实测|
|---|---|
|闸门 1 PASS|G3 原 8258 局、285599793 活服务，G4 全板 8856 个有推进六扫环，R32 零差异。五个已知失效边界复现|
|闸门 2 PASS|84 键、504 入口、272 作业、1088 板、6528 端点，零缺轨、零 H_safe、零未定位差异，126/126 通过|
|宽 18 C.d|S/X/E/IE/W2/H2/W3/H3 合计 256/256 达 25。LS/LE/LW3/LH3 共 128/128 达 100|
|400k C.d 均 K|按宽 6/10/14/18，P2 为 0、0.5625、19.8125、25，P3 为 0、0.625、14、24.5625|
|五倍|W5 为 24.3125 / 25，H5 为 25 / 25。慢带强依赖 d，m 不成立|
|阴性|1536 个 m+d 端点无现行违规。R52 原 NB/NN 判法会否决 C，NB 有 20 次 K=1，新增 NB0 另有 6 次。均在宽 6/10|
|工程预算|池时 {m['seconds']:.6f} 秒，{b['v1']:.6f} 百万事件/秒，按 30 计。后续 3200 作业含余量的池时 {b['pool2']:.6f} 分钟，首次全程估计 {b['total']:.6f}，交接保守更新 {forecast:.6f} 分钟，两条线均通过|

### 五项优先复核

1. 查 gate1/dependencies.json、build.json 与 seal.sha256。比对 G3 的历史调度、G4 六扫增量、R32 四口与六口。boundary.json 的 6 步吸收与四条错序是固定域外边界，不能声称任意调度安全。
2. 核 stage1/manifest.json、raw.sha256、structure.json 和 witness.json。独立重放所有外生带与 19 个预指定 C 板六口，不能声称所有板都做了独立物理重演。
3. 核承诺时间、blind.sha256、opened.json、408 行匿名统计与双方向差。逐端点比 negative.csv 和 Z.csv，旧判与新判分别签收。四环境不足以检验 F5。
4. 查 slices.csv 的 5341050180020 输入 10 P2d 在 K=14 及 5341060180030 输入 11 P3d 在 K=18 的 data 首错。复核 divergence.csv、mechanisms.csv 和 cells.csv。M 全程新增 805180、退出 804927、期末 253，无法据此推断标记的净贡献。
5. 用 work.csv 和 budget.json 逐行重算 33 个单元的最大费用，核 v、计费截点及 settlement.json。E4、E6 分别为 {b['E4']}、{b['E6']}。不得累加共带板或重复块时长。

### 一键只读复核

```sh
cd '/Users/wang/Documents/ai语言推进/atom/round53_run' && /bin/sh verify.sh
```

该命令不启动工作池，不开钥。含全目录散列、逐沿重数、阴性、守恒、历史收据、匿名表及预算核对。不要重跑生产、封存或解盲入口。核验脚本修正及开带前 LE 检查修正见两份报告。完整散列见 SHA256SUMS.txt，清单自身不自引。以下列出关键档。

|相对路径|SHA-256|
|---|---|
"""
for path in ['EXECUTION_AMENDMENT.md','GATE1_REPORT.md','STAGE1_REPORT.md','gate1/seal.sha256','gate1/G3.jsonl.gz','gate1/G4_cycles.jsonl.gz','gate1/R32.json','gate1/boundary.json','build/check.dylib','build/pool','src/oracle.c','src/verify_r53_s1.py','src/audit_receipts.py','custody/s1.commit','custody/s2.commit','stage1/manifest.json','stage1/raw.sha256',*[str(x) for x in sorted(P.glob('runs-*.bin')) for x in [x.relative_to(ROOT)]],'stage1/structure.json','stage1/witness.json','stage1/blind.sha256','stage1/opened.json','stage1/checks.json','stage1/budget.json','stage1/settlement.json']:
    s+=f'|{path}|`{digest(path)}`|\n'
Path('NEXT_FOR_GEMINI.md').write_text(s)
with open('SHA256SUMS.txt','x') as f:
    for path in sorted(str(x) for x in Path('.').rglob('*') if x.is_file() and x.name!='SHA256SUMS.txt'):
        h=digest(path) if not path.endswith('.key') else json.loads(Path(path.replace('.key','.commit')).read_text())['sha256']
        print(h,path,sep='  ',file=f)
print(round(forecast,5))

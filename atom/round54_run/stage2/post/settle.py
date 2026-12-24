from reports import *
from clock2 import used,alarm
alarm()
assert not (P/'settled.json').exists()
now=time.time()
start=jread('timer.json')['start'];dispatch=jread('dispatch.json')['start']
wall=now-dispatch;preflight=dispatch-start;reserve=150
v=jread('verdict.json')
assert jread('purity.json')['host_digest_intersection']==0
record=dict(previous=600,preflight=preflight,wall=wall,reserve=reserve,asOf=now,
            total=600+preflight+wall+reserve,lastPool=jread('manifest.json')['at'],
            stopDispatch=6900,verdict=v['passed'])
assert record['total']<=7200 and record['lastPool']<6900
store(P/'settled.json',record)
status,core,ann,cash=write_reports()
pack=jread('purity.json')
keyfiles=['STAGE2_REPORT.md','verify.sh','gate1/seal.sha256','stage1/blind.sha256','stage2/prior.sha256','custody/s2.commit','stage2/prelock.sha256','stage2/build.sha256','stage2/bin/pool','stage2/ledger.json','stage2/tasks.json','stage2/manifest.json','stage2/raw.sha256','stage2/structure.json','stage2/replay.json','stage2/exceptions.sha256','stage2/anonymous/input.json','stage2/bijection.json','stage2/blind.json','stage2/blind.sha256','stage2/opened.json','stage2/verdict.json','stage2/pressure_prefix.csv','stage2/F3_pairs.csv','stage2/sensitivity.csv','stage2/test_values.csv','stage2/six_ports.csv','stage2/all_negative.csv','stage2/positive_only.csv','stage2/Z_distribution.csv','stage2/settled.json','stage2/post/OUTPUT_NOTE.md','stage2/post/adapter.py','stage2/src/adjudicate.py','agy39_host/index.csv','agy39_host/host.sha256','agy39_host/receipt.sha256','stage2/purity.json']
keys=tab('主机侧文件 SHA-256',([k,digest(k)] for k in keyfiles))
public=tab('外审侧文件 SHA-256',([k,x['sha256']] for k,x in pack['files'].items()))
head=f"""## 给 Gemini 的下一步建议

{status}

## 封存检查

开带前已封 90 项唯一匿名任务与判决程序，独立 Stage 2 承诺 {load('custody/s2.commit')['sha256']}。47 正向、27 反向、16 辅助，R.NB 辅助按实有 64。开钥前以新对象逐行无缓存重算，90/90 唯一且输入输出双射，无漏行、错位、碰撞或精确值差异。全程与共同前缀逐板 M 守恒，外生重放 3520 作业，C 宽 18 全 19 题 r=0 输入 00 直距回放。无缺轨、尾截断、H_safe 或地址分歧。其它板按原片逐沿重数。主机轨迹仅在正式运行时流式计算，最终独立一致性仍需外审。

{core}
{ann}
## 机时复核

{cash}

## 待办与外审隔离

1. 在 {ROOT} 运行 /bin/sh verify.sh。先核两个阶段与闸门收据，再核 90 ID 和 47 项，重点核查高压宽 10 的全体与前缀。复核不启动生产、重演物理、再开钥或执行外审。
2. 按 stage2/F3_pairs.csv 和 pressure_prefix.csv 逐项核对首段 256、后两段 96 的不同 r 集合。核对各臂 m 与 d 的分离。单阶段成绩不证明任意调度正确或无限尺度行为。
3. 独立检查负控端点、Z 分布和五倍附加点值。正式硬门与旧线分别签收。
4. 仅将隔离目录交获授权的审计方。请对方先自行封存回传再由主机侧核对所有沿、A/F、停因、K、终板与轨迹。主机侧资料和交接单不得提供给盲审方。
5. 待项目方另行安排外审与签收。没有运行或外发 #39。外审不能补偿内部未通过项。

外审目录为 {pack['folder']}。五件清单及明文检查通过，未发现主仓路径、源码、泄题数据、注释、软链接、隐藏文件或真值摘要。系统管理的非文本属性逐项见 stage2/purity.json。主机仅保存收据与私有真值。

{public}
{keys}
总清单 SHA256SUMS.txt 按相对路径排序，覆盖本交接及全部正式产物，自身与暂存除外。
"""
(ROOT/'NEXT_FOR_GEMINI.md').write_text(head)
print(status.split('。')[0],record['total']/60)

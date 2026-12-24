# 复核与重跑

所有命令在 atom/round53_b3_stress 下运行。保留相邻的 ../round53_2b_smoke/src/atom.c、atom.h 和 ../round50/r50_v3.py。原档仅作为输入。脚本在 macOS 3.9.6 与 Apple clang 上验证。Python 的 -B 禁止字节码缓存，不要加 -O。

## 只读检查

~~~sh
shasum -a 256 -c SHA256SUMS.txt
/usr/bin/python3 -B src/verify.py
/usr/bin/python3 -B src/report.py --check
~~~

第一条检查全部文件。第二条检查固定散列、主带与扩展抽样、整数流状态、锁址、共同前缀、原片、分票与首停、零噪声记录。第三条从原始包在内存重建全部 CSV、图、预算和报告，逐字节比较。最后两条通过不表示没有物理反例。

## 独立物理复放

以下会在本目录 build/ 内写编译产物。check_witness 重放 104 局零噪声及最小反例。replay 以独立直接距离投票重放六个噪声样本，已有 recount.json 时只比较证据。

~~~sh
/usr/bin/python3 -B src/build_gate.py
/usr/bin/python3 -B src/check_witness.py
/usr/bin/python3 -B src/replay.py
~~~

## 全量复现到新目录

以下会重新计算，使用原有 5330… 样本，不增加统计量。按顺序运行，勿与另一编译同时执行。输出目录分别为 replay/、extension_replay/ 和 zero_replay/。只使用空的新目标目录，不要覆盖原始数据。时间、并发排程、压缩头及含墙时的包哈希可以变化。

~~~sh
/usr/bin/python3 -B src/launch.py --replay
/usr/bin/python3 -B src/extension.py --replay
/usr/bin/python3 -B src/build_gate.py
/usr/bin/python3 -B src/stress.py --replay
/usr/bin/python3 -B src/pairs.py --replay
/usr/bin/python3 -B src/red.py --replay
/usr/bin/python3 -B src/red_check.py --replay
/usr/bin/python3 -B src/compare.py
~~~

## 证据格式

- data/ 和 extension/ 的 lock.json 为运行前规则，manifest.json 为执行收据。文件 g-B-r.bin 内依次为 R、B3 两个包，前置小端 uint32 字节数。解析入口 src/common.py 的 parse。每包包括种子、宽、条件、臂、损伤、截止与共带摘要、格权重，四输入依次 00/01/10/11。每板前缀与末态都有计量，随后依次 P2s、P3s、P2m、P3m、P2d、P3d。每个端点存逐沿、累计计数、配对墙时与实际终板 uint16 小端。沿原片补零到 18 槽。计数依次为有效服务、锁子、拒写、无净改、净写槽数、父净写及分支。每个事件的时钟、种类与目标抽数由种子复原。
- zero/cases.jsonl.gz 每行包含一个调度的输入、初伤、锁定、种子、前缀与沿哈希、16 扫判定和续扫状态。spec.r 与 seed 可直接复播。stale 计入锁定槽，锁定与可动归因见 minimal.json。反例 pre/post 和逐沿原片均用小端十六进制，动作地址从 0 起。order_min.json 保存完整原前缀与删减后的序列，stuck.json 保存双卡消融。
- 生成和验证均不调用历史目录中的可执行脚本。R50 只抽取前缀、调度与布局函数。构造补扫驱动时只替换外部噪声参数与可接收的条件索引。B3 的 VERSION=3 固定。非正式冒烟的进程时间不计入未来正式统计。

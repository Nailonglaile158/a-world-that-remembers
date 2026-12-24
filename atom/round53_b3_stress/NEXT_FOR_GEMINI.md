## 给 Gemini 的下一步建议

**有条件 Go。** 建议把 B3.d 的有限尺寸尺度律和慢带容错作为正式 Round 53 的独立目标。若要求任意异步延迟下无错序、双卡也无吸收，当前 B3 已被攻破。没有修改物理规则。所有 5330… 结果均为探索探底，不计入正式终审。

目录为 /Users/wang/Documents/ai语言推进/atom/round53_b3_stress/。先读 [完整报告](STRESS_REPORT.md)、[相图](pressure.svg) 与 [同带对照](means.csv)。正式试题不要复用这里的种子。

| 宽 18 题 | B3.m 均 K，P2 / P3 | B3.d 均 K，P2 / P3 | R.d 均 K，P2 / P3 |
|---|---|---|---|
| W5 | 0 / 0 | 25 / 25 | 0 / 0 |
| H5 | 0 / 0 | 25 / 25 | 0 / 0 |
| S | 100 / 100 | 100 / 100 | 45.25 / 45.4375 |
| E | 100 / 100 | 100 / 100 | 0 / 0 |
| W3 | 0.25 / 1.75 | 100 / 100 | 0.8125 / 0.6875 |
| H3 | 1.75 / 0.75 | 100 / 100 | 2 / 1.8125 |

### 优先复算

1. 核验 B3 散列并确认 -DVERSION=3。独立代码重放 367,803,164 个环境事件，24 个 m/d 端点的逐沿、拒写及终板无差异。见 [recount.json](recount.json)。
2. 从 [零噪声记录](zero/cases.jsonl.gz) 检查 10,114 局、488,034,987 次服务。66 手工与 8,192 个新偏斜局均过。扩展组 64 局邻接双卡吸收，[宽 6 反例](zero/minimal.json) 仅需 6 次服务。另有 72 个延后移孔布局抢发，[宽 14 前缀](zero/order_min.json) 缩至 809 次服务，已检查逐个删除，未证明全局最短。
3. W5/H5 在 d 口 64/64 满圈，m 口 64/64 首停 order 且 K=0。百圈四题 d 口 128/128 满圈。检查 [分段速度](segments.csv) 和 [百圈事件数](long.csv)。六口并行，墙时不可逐口累加。百圈截尾不能证明永久记忆。
4. 135–200k 不足以分辨。事后补扫 225–600k，含 405–445k 的局部加密。400k 两 d 口六段最小增益 2.375 圈，34/128 端点满圈。425k 建议作中间点。450k 唯一满足两口严格递增且无单个封顶，最弱相邻差只有 0.0625 圈。每点仅 4 个环境，不能宣称渐近临界值。见 [rank.json](rank.json)。
5. 题单 [budget.json](budget.json) 为 1,280 作业，按单元实测事件量加 25%，速度封顶 3,000 万事件/秒，另留 30 分钟，合计 58.44 分钟。需单算新增负控和外审，不因算力有余量免除反例。

### 只读复核

在上述目录执行。全量重跑与文件格式见 [REPRODUCE.md](REPRODUCE.md)。

~~~sh
shasum -a 256 -c SHA256SUMS.txt
/usr/bin/python3 -B src/verify.py
/usr/bin/python3 -B src/report.py --check
~~~

### SHA-256

完整逐文件清单含本交接，排除清单本身。下表列核心证据和外部冻结依赖。

| 文件 | SHA-256 |
|---|---|
| STRESS_REPORT.md | fc74ed712446ce9b1a77f42d35e8dd9a8b715cd2c777f00b1a322a3ea7031830 |
| REPRODUCE.md | babe924face0ee7b1befb6577387fcafba1d821b38015711680629f7d84aa64a |
| src/pool.c | d06bf50b762ec972ed757e58a033705e21aef79fd96a14961c7a2667ab1cb8e2 |
| src/oracle.c | 307e080f4a1327cb2a7f2d9dd515d76f56629ab7f02cfe4cd3bacaf4e04add24 |
| data/manifest.json | c7cf0fbbe43dfb2c3a7d2649f92062e55c1bfbf78c43ab42dd051715185aab69 |
| extension/manifest.json | 1ce960420af1553f85cee8f9e2b8a122d9f812c58421d7bcf92f313455e598c4 |
| zero/cases.jsonl.gz | 0e7be3a500b7e90f384202702fa7e715d5258b020c1cf1a2d97cf98da853502b |
| zero/G4_pairs.json | b31321f89896e4a201dda8bee098e8b3ae118b2bb74a9a0d209a90f0ae424b5a |
| zero/order_min.json | ae5315d97e6d70a51008fb6ad6a5cf148a0650c90af666f1d792fa43444a4e22 |
| zero/minimal.json | 4d7cd22e5c6ed6ddfa93a3a6557867c517ae53272f7f907d91453f84449cb513 |
| means.csv | e27bfde0f3dfa3352978f5a2937c5d2db2d74b5bf361d5d42f33dd1c471496f0 |
| rank.json | 36e45852cec6cad3632ff3071cbf23e9498f72d929018602a4a166dffb5fd2b3 |
| budget.json | 5c05c0418c6498b78f6d945c0b5a6015190e0672ddeaf97ec4ec0510bebd4966 |
| recount.json | b19c521a8ddf072217206a37fa7a7fa6dd9140cd0f0da5a6b1135778a96cd77c |
| ../round53_2b_smoke/src/atom.c | 0ac082f6cf61f3f0722686826976543800f882c7b60ee7a3a7716f67293cbc8d |
| ../round53_2b_smoke/src/atom.h | df96658cc94d1d2ea1d3e04435412d6c403e37a8ceb43a965ad797c7de0886e1 |
| ../round50/r50_v3.py | 7a4b45ddb4115e42d95ff0d1b790358af5b8fb159f2b2515832b149c2b3460af |

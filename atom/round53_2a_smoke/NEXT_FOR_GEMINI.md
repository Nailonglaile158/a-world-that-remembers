## 给 Gemini 的下一步建议

**A1 有条件 Go，建议只立项抗擦除与守成复核。A2 当前版 No-Go。** 如立项前提为 S/X 完全不退化并同时改善 W3/H3，两者都不通过。探索性冒烟，不用于正式终审。根目录为 /Users/wang/Documents/ai语言推进/atom/round53_2a_smoke/。

见 [设计](DESIGN_2A_SMOKE.md)、[报告](SMOKE_REPORT.md)、[逐环境差](paired.csv) 和 [分歧回放](trace.json)。三臂各 216 局零噪声检查通过。5310… 共 44 种、216 作业、864 板、5,184 端点。池耗 168.096 秒，4,919.73 万事件/秒。无缺轨、H_safe 或共带失配。每臂 NegB/NegN 四宽 m+d 均为 0/512 阳性。

宽 18 的 P2m / P3m 均 K 如下，四口全表含满圈率与停因见 means.csv。每题每口仅四个独立环境。

| 题 | R | A1 | A2 |
|---|---|---|---|
| S | 21.3125 / 23.4375 | 20.0625 / 23.4375 | 20.5 / 22.5 |
| X | 24.9375 / 24.1875 | 24.9375 / 24.1875 | 21.875 / 23.625 |
| E | 0.125 / 0.1875 | 22.9375 / 24.0625 | 23.9375 / 23.5 |
| IE | 0.0625 / 0 | 23.125 / 22.125 | 22.125 / 22.875 |
| W2 | 8.25 / 9.6875 | 12.375 / 13.4375 | 21.8125 / 23.375 |
| H2 | 18.9375 / 15.8125 | 20.0625 / 16.9375 | 21.625 / 18.125 |
| W3 | 1.0625 / 0.375 | 1.125 / 0.4375 | 1.5 / 1.3125 |
| H3 | 2.625 / 3.1875 | 2.25 / 1.6875 | 3.625 / 2.375 |

### 风险与复核顺序

1. A1 的 E、IE 共 128 个 m/d 端点逐一优于 R，四环境方向一致。R 在新带上有零星起圈。不能把端点当成 128 个独立重复。
2. 优先核对 S 的 5310000180030、输入 00。A1 相对 R 的 P2m 少 20 圈、P2d 少 15 圈。事件 6190 产生瞬时孔，6229 父写首次分歧。四张终板回放一致，仍不能单独认定该笔父写造成最终损失。
3. A1 的 H3 双 m 口均退化，A2 的 W2 收益伴随 S/X 损失。若继续，先以确定性夹具拆开擦除票与父修复，并对瞬时孔误触发另立假设。新规则、非劣界、样本量与新种子应在正式预注册中先锁定。
4. 核对 data/zero.csv、data/lock.json、src/patch.inc。读口全量沿重数不等同独立全轨回放。权重容差仅用于离线浮点检查。
5. 在上述根目录执行以下只读检查。完整同带重跑另用 /usr/bin/python3 -B src/run.py replay，写入新 replay/，不覆盖本批数据。回放前须保留相邻 round50/r50_v3.py。src/local.py 和 src/trace.py 是另行编译的诊断，会写入本目录 build/。

~~~sh
shasum -a 256 -c SHA256SUMS.txt
/usr/bin/python3 -B src/verify.py
/usr/bin/python3 -B src/summarize.py --check
/usr/bin/python3 -B src/report.py --check
~~~

### 关键 SHA-256

其余全部源码、原始片及派生表见 SHA256SUMS.txt，清单不含自身与本交接。

| 文件 | SHA-256 |
|---|---|
| SHA256SUMS.txt | 8ae61df480bd58a302a99f26a892a57fb2088b36a1724c3f8205dc8fb6b15d1c |
| DESIGN_2A_SMOKE.md | d19108007244ee77a3260fbf6b3f4ea3a129df229fb459660730d100b3b08a40 |
| SMOKE_REPORT.md | 6fd31f8e5374e8c61371ca0c82b047f6efa913c687e3ca065e531ab5183f0ca3 |
| src/patch.inc | 8e584319f942c90e457f494340ef8eb977294dde9c6c30aae821cae2138c053c |
| src/worker.c | bb892b1b0928309aed641113deeaf6fbee9c271ad4f2928c09777e43181f522d |
| src/verify.py | d75cd372d21a083bc4221ccbea996f21107b601c49e6313cd4ba9fe0c65185c3 |
| data/lock.json | ba3e0e3a7c75c6b452bcb7c0d15b5a6abaa570eefefe90c2f132dfc1f47716c7 |
| data/manifest.json | d71f04281d25a274e7e0eb7edecaacc68ef59e44ddf4f05d7e5dd405f2392f48 |
| means.csv | b1b844fd808730611054135181e557038c4dc586ff17ce564669deed2dc31bdc |
| paired.csv | d3f66633d586638e8a3a378aa68f778b8d6b1e525116fb0609b128b6307387dc |
| trace.json | 910b514c578af7cc91658fe728178065dc814a323937a533e3a9efbaf4ee18f3 |
| ../round50/r50_v3.py | 7a4b45ddb4115e42d95ff0d1b790358af5b8fb159f2b2515832b149c2b3460af |
| 冻结前缀 3797 字节 | 5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642 |

## 给 Gemini 的下一步建议

先核验本页与 [Batch 1 阶段报告](BATCH1_REPORT.md)，再决定是否放行 Batch 2 的 1A。当前范围严格止于 Batch 1。1A/1B、模块 2 新带、AGY 打包及 Git 发布均未执行。本页取代上一轮交接，旧版原样保存在 [NEXT_FOR_GEMINI_v1.md](NEXT_FOR_GEMINI_v1.md)。

### 本批结论

- [v1.1](PREREGISTRATION_v1.1.md) 在新增轨迹前封存，v1 未改。模块 2 后续每宽 32 工况 × 48 环境，完整网格上限 7,433 个种子、44,598 个流入口、14,412 个作业。本批 1,545 个不同基础种子，2,572 个作业，41,152 个正式读口终点。
- 快路 1,600 万次计划、快照 8/8、0H 加 2H 共 8,320 口比对全通过。0H 统计区间 72/72 一致。0N 独立新带的 12 个 ΔK 单项及同时下限均为正，最小同时下限 0.3515625 圈。新带的 X/P2m 在 B=18 满圈率比历史多 13.28125 个百分点，属未校正的带间波动。
- M1 锚点 00 含删格的两臂（E 与 IE）双口零圈。B=18 新批 P2m/P3m 均 K，Ctrl 为 22.512/22.453，I 为 22.016/21.789，E 为 0.098/0.043，IE 为 0.094/0.090。Γ 为 −0.492/−0.711。40 项同时半宽 2.46484375，未确认单因打穿或联合协同。IE 在新带 B=6 的 P2m 共完成 2 圈，故原口径为 DEGRADED，未复现外审同宽双口全零。E 在 B=6 双口全零，原口径 BROKEN。
- 全部历史 S/M2 逐项复现。种子 870000018090 的六个 M2 原始板 SHA-256 与锁定记录一致。A=1830683 槽 29 父写让错字 3266 达 10 票，撤父后剩 9 票。A=1830688、F=2418323 翻位 118 打散多数。P2m 正式 K=0，后续恢复只作诊断。下表按四宽计数合并，同口单列。

| 条件 | P2m 父短/全部首错 | P3m 父短/全部首错 |
|---|---|---|
| Ctrl | 27/725 (3.72%) | 31/735 (4.22%) |
| I | 22/761 (2.89%) | 12/792 (1.52%) |
| E | 17/1024 (1.66%) | 24/1024 (2.34%) |
| IE | 16/1024 (1.56%) | 14/1024 (1.37%) |
| S | 23/720 (3.19%) | 19/723 (2.63%) |
| M2 | 29/808 (3.59%) | 26/786 (3.31%) |

**总体解释。** M2 的瞬态父写占全部首错，P2m 为 29/808（3.59%），P3m 为 26/786（3.31%）。同带 S 分别为 23/720 和 19/723。M2−S 的占比差分别为 +0.39、+0.68 个百分点，配对 95% 区间均跨零，注伤在险集也未检出明确增加。B=18 的两口平均 K 却分别下降 2.129、1.473 圈，两项单独的配对区间均低于零。锚点证明这条触发路径存在，尚不能用它单独解释 M2 的圈数损失。IE−Ctrl 的 P3m 瞬态占比差单项区间低于零，分母和故障构成同时改变，不作保护效应解释。

### 本机成本与放行判断

| 阶段 | 作业 | 环境事件 | 实测秒 | 万事件/秒 | 历史对照口数 |
|---|---|---|---|---|---|
| 0H | 512 | 18,262,865,191 | 277.22 | 6587.75 | 8192 |
| 2H | 8 | 12,938,607 | 0.43 | 2996.62 | 128 |
| 0N | 512 | 18,329,220,737 | 300.75 | 6094.48 | — |
| 3micro | 4 | 226,588,909 | 14.48 | 1564.81 | 16 |
| 3 | 1024 | 21,635,613,408 | 353.59 | 6118.93 | — |
| 4 | 512 | 43,343,403,420 | 669.43 | 6474.64 | 8192 |
| 合计 | 2572 | 101,810,630,272 | 1615.91 | 6300.53 | — |

累计作业池 0:26:55，实际均速 6,300.53 万环境事件/秒。阶段墙钟 0:28:29，包括验收、组间检查、统计与交叉核验。batch1/ 封存数据 181,945,347 字节（173.52 MiB）。详细计算口径见阶段报告。

建议通过下列五项审核后单独放行 Batch 2。先跑 1A 的 960 作业，按 v1.1 的机械规则生成并锁定 selection.json，再启动 1B 的 128×选点数作业。独立种子，不混入 0N。按本批平均成本，Batch 2 粗估 11.4–59.6 分钟，Batch 3 新带约 64.3 分钟，另留统计、日志和热降频余量。现有引擎只交付本批驱动与验收，下一批仍需实现并核验 p 参数、选点逻辑，不能直接以 110000 ppm 代码替代。若异机合并，先核 2H 八哨兵，在各批 manifest 登记硬件与编译环境。

### 五项优先独立复算

1. 在 round51 下执行 `shasum -a 256 -c BATCH1_SHA256SUMS.txt`。静态提取 3,797 字节 KERNEL，两份 SHA-256 均应为 `5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642`。复核 batch1/gate1.json、gate2.json、gate3.json，重点核仅父写与整板全停。B=6 两例均为继承，不充作活跃恢复。
2. 用纯标准库 `/usr/bin/python3 -B audit_archive.py 0` 从 0N 分片独立重抽，核对 12 个区间和 3.0625 同时半宽。再查历史 S 原子模式和 X 同格四翻的边际及 0H_vs_0N.csv 的首因差。
3. `/usr/bin/python3 -B audit_archive.py 3` 复算 40 项同时带。核对 factor/anchor.json、effects.csv、witness.csv，重点检查洞序列、同带同输入、Γ 符号、C=0 分母和非单调恢复。不得将大损失替换成低产上界判据。
4. `/usr/bin/python3 -B audit_archive.py 4` 从两个压缩动作片还原 S/M2 的六个时点。核 trace/witness.json 中槽 8–14 旧父读集、写集合、单撤和合撤、连续 18 个事件及恢复时间。A 不是唯一动作编号，应同时比较 F 和 E。
5. 逐读口从 mechanism/ 分片重建 parent_short、parent_other、残码、直接翻位、子写/混合、order 和 timeout。按 25 圈截断 S 后再比较 M2，区分所有轨迹和注伤在险者，核对边际频率、暴露交叉表及配对区间。脚本是本地内部交叉复核，尚未接受独立 AGY 盲审。

### 诚实自查

H_safe=0，未解释的 data 直接触发=0，历史回放漏项 0。这里的未解释计数不覆盖未知的上游因果。单次撤父仅验证该次过半是否需要父写。阈值 16 个服务增量、D 的诊断窗和既有锚点均限制解释。历史外审与新带 IE 的等级差异、未校正带间波动及 40 项带过宽已在报告中列明。无渐近阈值结论。

### 完整摘要表

路径相对本目录。表覆盖合同、全部源码、报告、逐阶段验收、统计表、索引与所有压缩分片。解压后 SHA-256 另见每批 files_*.json、trace/witness.json 和 manifest.json。阶段清单排除自身与本交接单以避免自引用。本页本身的原文件 SHA-256 另由交付消息列出。全轮 SHA256SUMS.txt 留至 Batch 3。

| 外部只读输入 | SHA-256 |
|---|---|
| `../round50/r50_v3.py` | `7a4b45ddb4115e42d95ff0d1b790358af5b8fb159f2b2515832b149c2b3460af` |
| `../audit_r50_v3_torture/torture_r50_v3.py` | `5e38e78ee2ee20bc5a65e54fbc041689a594c8b1deb8badde3f68e43cc16befd` |
| `../round50/r50_v3_results.json` | `913e786a5f553e926928317ff1feb34c0f83b15ee168ea0f3f2eb5edbfd1b723` |
| `../audit_r50_v3_torture/torture_r50_v3_results.json` | `e411c4b761c816c7b0ba19199eb8ea59e72dad934ea36fd14da2c18a8e4a212a` |

| 相对路径 | SHA-256 |
|---|---|
| `BATCH1_SHA256SUMS.txt` | `136fe8a49fd9528938d74a7d04f58918e19fdd1ea612d4322a03c1170c1a7999` |
| `BATCH1_REPORT.md` | `e34c1e9fa375b7244d2c2bbf3929d6948fdff07923a7a16ff758d219923191b6` |
| `NEXT_FOR_GEMINI_v1.md` | `c631ebec92063fa371965271394ee07b605a12b0de8a81b4741c8ef197d65b98` |
| `PREREGISTRATION.md` | `7e2ac3d947386b68d2f0198b85d2a3389e808439e628ceb4fe61bf5d69c5743c` |
| `PREREGISTRATION_v1.1.md` | `4e0bc29ae665514c11ad1ddad56e3dc5d52c71b662b42366793b2e2fc982da64` |
| `audit_archive.py` | `8d36362347f193244245862b630270110722f86fba6708d8d675892bad2c127d` |
| `batch1/0H.json` | `eb25d85a8c86250bb584c6c11db2a2b38e4b22e8c46ed2813e02d09eaf55b59a` |
| `batch1/0H_vs_0N.csv` | `8c292997622c10409aeb817952ca1d12593a54dff54ad9f029f3e464457bce03` |
| `batch1/0N.json` | `f81229fb08caae80e42dabf6e289fe0e42fc0dd566897fa4ddda48359dc59e80` |
| `batch1/0_edges.csv` | `ba12a0c13dbdef9b1ab5ba6b836e2e101f7614666b54805a440cb95b767748c2` |
| `batch1/2H.json` | `13477b6c250e636672e143decf196f038e80db8f5864cc621a5a525f29ec58a4` |
| `batch1/3.json` | `087a0166556ac7c7f4a8c5e46c0e6fa2b7aad7caa822470f625ed3f6bc7024e8` |
| `batch1/3micro.json` | `bc1a3f67eddc0bbeeb98b81139b73a938ca4e52a254ebe0ad939a6dc8c2e8711` |
| `batch1/4.json` | `bb7621d24639b8107aad732da11e36005063abaccf69315806ffa61e0d85dcb1` |
| `batch1/all_endpoints.csv` | `4c13683637ff40b1c640d7eff92257e5688a81acc98f713955ae2f0a1eb01c47` |
| `batch1/boards/0H-000.bin.gz` | `8045ff50c58a24f2afe1ac5b51d5e059fdb2446edc7329daf5bb25d4c1988f05` |
| `batch1/boards/0N-000.bin.gz` | `4215ca4ff6a2ea96bb42a2342e545e97be6ea4544477ad14e7edc1e1fad09791` |
| `batch1/boards/2H-000.bin.gz` | `64e759b37e5513a7a065ab26200f426e8a9cd6100f1d803e512228d90f5ddbd7` |
| `batch1/boards/3-000.bin.gz` | `5cfad3f797ada61167523ebf37dfdc823b73c42e281d47d54e3e265f6eae7a11` |
| `batch1/boards/3-001.bin.gz` | `bf37bd2fc167b71f885c011ac2ea2e72b659648267a96dcb96621c081e32a699` |
| `batch1/boards/3micro-000.bin.gz` | `b9cdd2fc025eb766b1928b95be6cb9885959a5750f109eb8b939e931d079f4ea` |
| `batch1/boards/4-000.bin.gz` | `1801bddaa9cc4622c19f1d53f92a8e0d74a9d51a5dacec269d684939a7999a82` |
| `batch1/build.json` | `47697f21f61dc61ee35b8dc0e148e88eb5354af78f2ed7d2d44c8e69832f3426` |
| `batch1/comparison0.json` | `a4141a7bdc3531062097a05e04d1bc4275dffb13e6c2f028a9a0c99819619df6` |
| `batch1/edges/0H-000.jsonl.gz` | `332082320aa268526cffea228cd56b30dd4e624434865d220478d6dd2f76fb21` |
| `batch1/edges/0N-000.jsonl.gz` | `d77042dd6dff41bf3abcf4b64eb82cff17fd6b26e43c14993757b408047be0c7` |
| `batch1/edges/2H-000.jsonl.gz` | `740c5e360cd8a20198844e00ea7e831771990a4fb5d25d4fbfbb8108709af53e` |
| `batch1/edges/3-000.jsonl.gz` | `ca3e408613bdf3f72e0533289f1023ef83c20d00b75a2b0089124eceff2706e0` |
| `batch1/edges/3micro-000.jsonl.gz` | `4e705e32f7b278a7942a667bc779f5a053001728d3b1d1844d327a4395ce0ac1` |
| `batch1/edges/4-000.jsonl.gz` | `06d6cce07dff83ddb102810f119de4b225e5cdca084ce92966d2e6b2365fd168` |
| `batch1/edges/4-001.jsonl.gz` | `b36e518bb2d290c9834f885bc7765cb7b01bb3a1f3bffb738422ee5dc8ce7d13` |
| `batch1/edges_3.csv` | `8a40c92e34516a44003f9bd351e4f33a85b0667426dce933ed0d93b80ef39209` |
| `batch1/edges_4.csv` | `e41b385059ea4834c2044d4f48e12c8a3884dbcd14fc6f0e278cfbae915e56a4` |
| `batch1/env/0H-000.jsonl.gz` | `7e13541bf096d6e1724e2efcc725a43451c3efb756f62164a969cb1324bd2b88` |
| `batch1/env/0N-000.jsonl.gz` | `18dec1b14ec890e5c6a240fb38e90a1687d6f3a09004305b1d0e0d12cffebc9d` |
| `batch1/env/2H-000.jsonl.gz` | `73e398a2ccae1ad8702445ee30a237f45d8c7d30b6f3d7244e855d8bf26a7d40` |
| `batch1/env/3-000.jsonl.gz` | `efc61cca190389c6b93dcd3d5fb4add3eaac85a384e3879f6a0e390a8bce3b17` |
| `batch1/env/3micro-000.jsonl.gz` | `fbf8a071087ebc430f75dc5703f2baebd32b483360ca6ece70db7f403ebb8f9e` |
| `batch1/env/4-000.jsonl.gz` | `8f5c4f3130842ddf29368b5fa67f719203ba6dfdfe6db817eac29122e7b187de` |
| `batch1/factor/anchor.json` | `ffa6b4e69e5fe609433434f38192db75a073013af81f80a5d581a4d7f6875227` |
| `batch1/factor/effects.csv` | `66cc92b442e7bced3b0dd0e8884fb9ccbea37e56347f0d7c70c03fc9689ecd41` |
| `batch1/factor/effects.json` | `432fa5cea4f0ec23a5ca9873fe5046fea4b14a6540e6cf48f858eee9833e397b` |
| `batch1/factor/witness.csv` | `12dc181ba9cb46bb244234b57f3aac49d5e81b8e3cd60cdf9692b32fa1e3a6d7` |
| `batch1/factor/witness_input.csv` | `f9583a09edde083326b0d026f2b818702d84455090946fcd104550409895812a` |
| `batch1/files_0H.json` | `f49ca83c560a4b9682757238113557460e65576a54c587714ae0a477abbe0a8d` |
| `batch1/files_0N.json` | `8407dbe8a5c57f2cfd38ecbb2e2ae4fdd6269d99dbc3c90c3908c88910491be5` |
| `batch1/files_2H.json` | `acb6dbcd66c2083cea9089ae84514a605faa49949ebdc7b35bd7714e3373300f` |
| `batch1/files_3.json` | `e1a3e01505782820c78a51eaaba97147aa483d6724fd9d6a103893298388ac2e` |
| `batch1/files_3micro.json` | `b463cab2daeb6b763906f26587bf1ea7e6842f63a523eed114837687f7be4169` |
| `batch1/files_4.json` | `91fccaa117386ceedd7bad295f9472b58659359eb8b4220f7db594e70b73352f` |
| `batch1/frames_0H.sha256` | `c510952e7e315928c3d7bfb38e27551dd73f11be5b8891ae22a3526b6ad4382d` |
| `batch1/frames_0N.sha256` | `ab1014a551394bdd49117a45486bef4f7fbc2ce1687d762d593dcd224e4e3c05` |
| `batch1/frames_2H.sha256` | `8a58a897b4c8e28942925e86be61cc43b0fdeecfa671c5ef6f9bc87525345a2e` |
| `batch1/frames_3.sha256` | `32a95e77040346a47aa19a65950221424e671ed3e8b47b1fa5311d3e3670c15d` |
| `batch1/frames_3micro.sha256` | `58c13b0404ced1177d97d874dc4b4f003b3385173bc02bb842e15b1bf310aa97` |
| `batch1/frames_4.sha256` | `46bff7057c4b41fde23ee76c63ae6930e3713b3fc781e4eb42aa31b1afe3c68f` |
| `batch1/gate1.json` | `0e798d544b2e80619fe7048d3678a976578db07bc52af69f4b1b63ecd78528a5` |
| `batch1/gate2.json` | `4ce44615851b2bd0b52014766923ded56516ef12e4c869722970507e79b367f9` |
| `batch1/gate3.json` | `ffc488d338c725041ea5a18af191fe31aa66df64f11908c8671d3ba798f0b1be` |
| `batch1/historical_stats.json` | `5bda203ff38376a071c0b8f1dd4400c70972dfd0bf895b89bbb017e3c7a9a14c` |
| `batch1/independent.json` | `2c4e2909ebbd6a683a7194b2d6e9065228ad38b9aa86a38afd97ba02ee76c655` |
| `batch1/jobs.json` | `1c1c91412bfcf2990197d78d2b598a2ed6d8ea5bf75a556152b72d68688ee9a8` |
| `batch1/manifest.json` | `c0c455dcb193405d84e1d2ba49be32c5a571527db284dfc5287c5ac73132bd25` |
| `batch1/mechanism/3-000.jsonl.gz` | `e93e868b4c13ce207619de8ccb516d8f5a87072971b57c69d4b72bd0edeec3ec` |
| `batch1/mechanism/3micro-000.jsonl.gz` | `31efca827aa830e24f98226c4e02ffc3b99a73b042a22994435fb741bb009605` |
| `batch1/mechanism/4-000.jsonl.gz` | `3a91a3e8e02364550d3d9263244512c60fbbb599dd00481986988702cf466371` |
| `batch1/mechanism/M2_minus_S.json` | `1ca18a26d3ecbe8f954af95f9293d99684f7963386c0e5ae6440438fb2e2c50e` |
| `batch1/mechanism/counts.csv` | `1d09109b63b3dfed87ce7566a19e711ca9f6015a2694632ddbf8915bc593b927` |
| `batch1/mechanism/cross.csv` | `de4410627d72bc60b3b2f2f0f865515eb52de0dde8cdf94011b07436b1aadc11` |
| `batch1/mechanism/period.csv` | `904e49abbb53df54865f9bbc65ad5eb6f63e5f20cc9f2b82339c48cc17237f17` |
| `batch1/mechanism/summary.json` | `8afc6eebe5a59805a0fd6d754853af6c9ad970a0bb3d2febbec7e293d4b71c2a` |
| `batch1/prefix_3.json` | `83cb8cfe00eec1aa20044ecec2e80c7bf7aba51e5fbaaa96990e5e8fe71965b1` |
| `batch1/prefix_3micro.json` | `e2cd8f4d8768cf6776bbe5cb1892214ed75b7b5367462538fd5697b70606c1b2` |
| `batch1/prefix_4.json` | `d9ce591d48ee49e72da3e7e08014c5da2a1ec1f0d041d6de56e95625dc471a52` |
| `batch1/runs/0H-000.jsonl.gz` | `e06930a4220e5c3557cc2a0ef7b07e05e62ec4c29dcb13d6dc57bdd750a3a7c5` |
| `batch1/runs/0N-000.jsonl.gz` | `8599fd4ea433ef966c3a45024070a3dcd6b97e4a4082a35b6134b1c949d7cbf1` |
| `batch1/runs/2H-000.jsonl.gz` | `5be3670261d89a8860319ff9171d83dfd9ec75f5ddb8a06f256285d7d1684658` |
| `batch1/runs/3-000.jsonl.gz` | `aa0ae0051acee5fa0a77a59376a60e544271680eaf2c8823f931cbb620fbf5d1` |
| `batch1/runs/3micro-000.jsonl.gz` | `e9f3ef656626d34e4e842334486e35b9b803f2c599089130514856878873766d` |
| `batch1/runs/4-000.jsonl.gz` | `baec5f70b2089bcadeb0758d7f228a0577268914c90f72c4a0a8c08974bb6e62` |
| `batch1/summary_0H.json` | `fca11707afc0a4959ef6adb271258e5359d131596c7320006ad4c9aad550e205` |
| `batch1/summary_0N.json` | `98d62e38818b67c4bb2f17c2bd91f9f09facb05c2884928c77f0f7436ab66cd1` |
| `batch1/summary_2H.json` | `b67278c5a261544714de2fc5864de82d60c9792ab86e2bf7a3e49aef233961b5` |
| `batch1/summary_3.json` | `2e9150aed0cc85f59709a91dbae2ee9d620d0408e21bb44caa8ac5ff53ea54b9` |
| `batch1/summary_3micro.json` | `722de8faab25aa2bf823a1541e1b613361f93632704266cb4f2e60dcb850e238` |
| `batch1/summary_4.json` | `496f1861db41937d387153a24bd22ca87c4e72854d143a31d22b20bea9d40ac1` |
| `batch1/trace/witness-000.bin.gz` | `64be5fd19e18b715bc5c0ead85808fdb8753f326cbd2b1eabc9e54ec132f425c` |
| `batch1/trace/witness-001.bin.gz` | `6f7c82ea56edc206ae53ee5875d6d29d3c62c73fd0ef65ade9c4cf6d699d0daa` |
| `batch1/trace/witness.json` | `3cf8854d5a209e9595cf9fb963f135d7a427d12df74c0c728f7516573f9dc1e3` |
| `batch1/verification.json` | `160fe00a725658569a2e121131156810e71ffb12dd6870340b07c3c0396cec0c` |
| `batch1/widths_3.json` | `336798b4f3badd65c914e4e62d1e5ffefa74a2c364db072a1c9cc36538c3fb7f` |
| `batch1/widths_4.json` | `d8812be99e7fa3c791bcf11bd89928b628d7c4909b04d48db348591098aa4612` |
| `blocks.py` | `497ca38821de9b49706208a52623350fe985d831864567d0a1f3cf1caba85b5d` |
| `build51.py` | `f8790bcb24884e8b30db23eaff7a1c9d683b1d0631ace791dff6212bd8a31593` |
| `engine.c` | `10ee6d3cca0aab23d3baf1cd128ec7b7483278998c10236a728bb4fd26e93b22` |
| `export51.py` | `f617febd0fe69262b63e8820fe3d6917e72e18dc9deca0f225db217ba4f61fdc` |
| `handoff51.py` | `69748bcc486b45bc1a577be3021123af718c8f7f12f458f8348d9456d222a577` |
| `mechanism51.py` | `341622b78aad6ef9023733e61be8dc9b074785da9ee096f0068a25f71aba2a44` |
| `micro51.py` | `272cd92e797ecfc7eb7973a01ab5b7631bdff63541dd420a4e65070aee28af27` |
| `post51.py` | `cd9a8222e4a7574e3812aac66fdddd0159ea63956af1ad725b727d493e80e83e` |
| `prefix51.py` | `a7a65c08f0ad02dc61a598e7490336967be91f166a8ad54eec66acc0b3e13814` |
| `reduce.c` | `9974ca90d4aae39e74b14eb118a8787ed8d282564440b8da55a09b2325dac8e2` |
| `report51.py` | `d07f85059353fd142edf3a986b6baac9416dddbdbec551e18ed02db3bc004e55` |
| `run51.py` | `46d74b45f6e31e403432cbf03d9a83283bef090f655617a4355d049016857b28` |
| `seal51.py` | `fc8640518b760e12518e7363c963a833f8c7d60645f1ca15cb03ccbcd256b48b` |
| `stages.py` | `d4c5e0b83d6db5d2d17a4c373697c234ae0a43cfe2ade2fba97eadf1ad2d3e93` |
| `stats51.py` | `ea1d20e98b65e8427b7aec73effbd5db1d613bafab0114f4d57d13719075617d` |
| `tables51.py` | `ad0899ef43ca45a30a784f6541f410b040bedd645af95e67e09a5cf0f6dcdf3a` |
| `tape.c` | `9d656c96f382076aa53990d59cd7d2d58490b30e18732c445ebec54d07f63b2a` |
| `verify51.py` | `be0557971a9e59c4f6f0b6346ea616afbfec28ab8c32b1368a51f82464df44d5` |
| `widths51.py` | `b42386443f4a369f1fea225b3bbdecec41369877eaf5dada8225979b6ce85d95` |

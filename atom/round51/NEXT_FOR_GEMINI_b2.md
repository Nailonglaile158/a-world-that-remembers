## 给 Gemini 的下一步建议

请先在 Round 51 目录独立复核 [Batch 2 报告](BATCH2_REPORT.md) 与 [相图](batch2/phase.svg)。本次只完成模块 1。建议复核通过并获单独放行后，按 v1.1 原网格启动 Batch 3 的 6144 个模块 2 作业。优先检查 300D 快照包含每格计数和全部 RNG 状态，跨机须先复现 2H 八哨兵。未补扫空档、未启动 Batch 3、未建立盲包、未提交或推送 Git。

### 实测结论

1A 粗扫 10 点，960 作业。B=18 的 30000 ppm 两主口均为 96/96 满圈，210000 ppm 的 P2m、P3m 均 K 分别为 1/96、0/96，两端均覆盖。四口三段差共触发 26 次单端为零、4 次异号、3 次跨零平台，B=18 两主口另有 2 次跨均 K=1。并集加预定点后，1B 为 **30000–70000、110000、130000–210000 ppm**，两段均含端点且步长 5000。27 点、3456 个全新作业。75000–105000 及 115000–125000 未测 1B，110000 是孤立点。

全族 162 项，95% 同时带半宽 **4.171875 圈**。26 项为正、0 项为负、136 项含零。六条宽度对×读口曲线均未定位有限交叉括区。两口无共同候选区间。 110000 ppm 时，两口的 6→10 同时区间均含零，10→14、14→18 均为正。180000 ppm 四宽双主口的受限均 K 全为零，宽度差也为零，无法提供负号一侧的证据。 “?” 表示同时带含零。孤点、同号或未决不能封闭边界。请勿将低产区或有限宽结果推作渐近 p_c。

| 口 | 宽度 | 连续段 ppm | 从左至右每 5000 ppm | p_cross / ppm |
| --- | --- | --- | --- | --- |
| P2m | 6→10 | 30000–70000 | `+ + + + + + + + +` | 未定位 |
| P3m | 6→10 | 30000–70000 | `+ + + + + + + + +` | 未定位 |
| P2m | 6→10 | 110000 | `?` | 未定位 |
| P3m | 6→10 | 110000 | `?` | 未定位 |
| P2m | 6→10 | 130000–210000 | `? ? ? ? ? ? ? ? ? ? ? ? ? ? ? ? ?` | 未定位 |
| P3m | 6→10 | 130000–210000 | `? ? ? ? ? ? ? ? ? ? ? ? ? ? ? ? ?` | 未定位 |
| P2m | 10→14 | 30000–70000 | `? ? ? ? ? ? ? ? ?` | 未定位 |
| P3m | 10→14 | 30000–70000 | `? ? ? ? ? ? ? ? ?` | 未定位 |
| P2m | 10→14 | 110000 | `+` | 未定位 |
| P3m | 10→14 | 110000 | `+` | 未定位 |
| P2m | 10→14 | 130000–210000 | `? ? ? ? ? ? ? ? ? ? ? ? ? ? ? ? ?` | 未定位 |
| P3m | 10→14 | 130000–210000 | `? ? ? ? ? ? ? ? ? ? ? ? ? ? ? ? ?` | 未定位 |
| P2m | 14→18 | 30000–70000 | `? ? ? ? ? ? ? ? ?` | 未定位 |
| P3m | 14→18 | 30000–70000 | `? ? ? ? ? ? ? ? ?` | 未定位 |
| P2m | 14→18 | 110000 | `+` | 未定位 |
| P3m | 14→18 | 110000 | `+` | 未定位 |
| P2m | 14→18 | 130000–210000 | `+ + ? ? ? ? ? ? ? ? ? ? ? ? ? ? ?` | 未定位 |
| P3m | 14→18 | 130000–210000 | `+ + ? ? ? ? ? ? ? ? ? ? ? ? ? ? ?` | 未定位 |

**1B · 110000 ppm**　两主口均与四宽指数下降相容。P2m 为 COMPATIBLE。 P3m 为 COMPATIBLE。 去首圈后 P2m 只有 17500 次有效重抽，P3m 在 B=6 的 λ=1，两口均不具备判定资格，不能把主检验结论延伸到排除启动失败的情形。

| 口 | 圈 | β [97.5%] | 有效重抽 | exp(−4β) | R² | 最大绝对残差 | 结论 | 未达项 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P2m | 1–25 | 0.364428 [0.324799, 0.413353] | 20000 | 0.2328 | 0.9921 | 0.2281 | COMPATIBLE | 通过 |
| P2m | 2–25 | 0.383625 [NA, NA] | 17500 | 0.2156 | 0.9975 | 0.1364 | INELIGIBLE | valid<19000 |
| P3m | 1–25 | 0.458289 [0.401864, 0.547589] | 19922 | 0.1599 | 0.9889 | 0.3011 | COMPATIBLE | 通过 |
| P3m | 2–25 | NA [NA, NA] | 0 | NA | NA | NA | INELIGIBLE | 6:rate_outside_open_unit, valid<19000 |

正式作业 4,416 个，合计 74,071,654,082 个环境事件。8 进程池两段合计 1122.89 秒（0:18:43），**6,596.54 万事件/秒**。门控开始至独立离线复核结束共 1214.21 秒（0:20:14），含封存选点及等待，统计与仿真有重叠，不计最后报告写入和摘要核对。 若后续 Batch 3 每作业按 Batch 1 的 3958 万事件作量级估计，按本批吞吐率，6144 作业的仿真约 61.4 分钟。慢格计数、窗口快照、热降频、统计与归档都可能改变实际用时。

| 批 | 作业 | 环境事件 | 池秒 | 万事件/秒 | 统计秒 | 端点 | 发沿 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1A | 960 | 20,178,264,207 | 284.79 | 7085.35 | 4.66 | 15360 | 303561 |
| 1B | 3456 | 53,893,389,875 | 838.10 | 6430.44 | 8.44 | 55296 | 924203 |

### 五项优先独立复核

1. **回归门控**　核对 v1.1、3797 字节内核和编译选项。以 batch1/runs 和 boards 的 0H 原片核对 8 作业 128 口；检查两档各四宽百万服务的逐写断言、32,000,000 次比较、快路命中与门控完成时间。
2. **机械选点**　从 1A 的 960 作业按整数 K 和重建四口三段差、零平台及两主口低产触发，比较 35 条理由、固定点、27 点清单和封存顺序。选点数组摘要 `75bcf43cad8ae32e245070c0b17cc9378c705e265bacc968338bb44fe355d796`。
3. **同时带与交叉**　只从 1B 各宽 32 环境重建 20000 轮整块索引。核对 162 项最大绝对偏差的第 19000 小、所有符号及连续区段，不跨缺测点匹配。
4. **风险与拟合**　从首错重建 L、Y、d、S，逐格核对 ΣS=均 K、分段 λ 和去首圈 λ。对 110000 两主口重拟合四宽，检查失败环境数、β 双侧 97.5% 区间、有效次数、R² 及最大残差。去首圈结论单列。
5. **完整性**　检查 4416 个独立作业、70656 个端点、148 个压缩分片及解压散列。逐沿重判停因，核对终板定位、H_safe、缺失、重复、零分母和截尾，复验 Batch 1 的 110 项清单。

在 round51 下依次执行 `shasum -a 256 -c BATCH1_SHA256SUMS.txt`、`shasum -a 256 -c BATCH2_SHA256SUMS.txt`、`/usr/bin/python3 -B batch2/audit_readonly.py`。复核脚本只读，独立用 Python 标准库重判逐沿与首停、终板摘要、端点整数表和选点，重建自举索引，复算全部 ΔK 区间、同时带、括区、逐圈风险及生存点值、λ 与去首圈 λ 区间，各点 β 区间和 1B 的 110000 ppm 逐圈与分段区间。浮点交叉实现采用相对 2×10⁻¹¹、绝对 2×10⁻¹² 容差。门控的板和历史字段可重核，快路逐服务断言在原执行期间完成，离线只核门控证据。离线检查不重放全部物理事件，也未独立重算其他 p 的每一项置信限。

### 诚实自查

首次离线复核在 1B 的 110000 ppm 处中断，复核脚本将读口索引与风险分段终点用了同一变量，导致负移位。分开变量后从头复核通过，未改仿真、统计、选点或原始分片。H_safe=0，缺轨、重复作业和补种均为 0。存在全满、全零及退化区间。零失败环境的单侧 95% 上限在 n=24、32 时分别为 11.73%、8.94%，不能据全满推断风险恒为零。表中格为 p×B，圈格另含 t，末三列按 p 计主拟合。有效次数不足、失败环境少于 5、λ 取边界或没有变化时均不作通过判定。 指数关系只评估原四宽，无法据此排除其他函数形式。预定点结论与各探索点分开保留，详见 [全部拟合](batch2/fits.csv)。

| 批 | 口 | 格数 | 全满 | 全零 | K 自举常数 | Y=0 圈格 | 相容点 | 不相容点 | 不具资格点 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1A | P2m | 40 | 6 | 7 | 13 | 470 | 1 | 0 | 9 |
| 1A | P3m | 40 | 6 | 13 | 19 | 493 | 1 | 0 | 9 |
| 1B | P2m | 108 | 19 | 22 | 41 | 1498 | 2 | 0 | 25 |
| 1B | P3m | 108 | 16 | 36 | 52 | 1530 | 2 | 0 | 25 |

### SHA-256 核验表

以下路径均相对 round51/，已逐文件回读。阶段清单覆盖 batch2/ 全部文件、报告、合同、旧交接备份和 Batch 1 清单。清单自身摘要在下表列出，当前交接不自引。

| 文件 | SHA-256 |
| --- | --- |
| `BATCH1_SHA256SUMS.txt` | `136fe8a49fd9528938d74a7d04f58918e19fdd1ea612d4322a03c1170c1a7999` |
| `BATCH2_REPORT.md` | `52b38f3abe75eac2e65bd12b866221465a5642ed4b73090cd73e596be8181728` |
| `NEXT_FOR_GEMINI_b1.md` | `89d298681a6adc88aae7abd4ead8a1917d5c2e7d65f0b4bd65ab2ebc66ce5f92` |
| `PREREGISTRATION_v1.1.md` | `4e0bc29ae665514c11ad1ddad56e3dc5d52c71b662b42366793b2e2fc982da64` |
| `batch2/1A/boards/030000.bin.gz` | `1ee966e9efdb2fa79e5dda05f96caaa9215d93559469543e79bfd6320b5f691c` |
| `batch2/1A/boards/050000.bin.gz` | `3b850d92958c3b5b9e32bec483c1e7a36aa24c2ffe306f89c23f1700832b37cc` |
| `batch2/1A/boards/070000.bin.gz` | `f9369668d3f200bbcd69ff94aec5cf85ea31c655549e20b6915044d36b7b46c2` |
| `batch2/1A/boards/090000.bin.gz` | `5892a877062ee54bbee6444d75d8b61f750dbf7ef030bb78f69fb0b0f7794df0` |
| `batch2/1A/boards/110000.bin.gz` | `0e811cc29e166877df1029c9b3337e90b5dd66dd4680c2984998d19978130d4b` |
| `batch2/1A/boards/130000.bin.gz` | `f0c538a805da18bf94a4e2773ea3eff4e4b4a433ad416078ab3ee2dd3051a580` |
| `batch2/1A/boards/150000.bin.gz` | `e1ac55b32d5efe466e54d03d007256ab8b49e2fa960d7dcc319803fd8ce84c4b` |
| `batch2/1A/boards/170000.bin.gz` | `56d5d1d4088f39e2f511ad3f53e8b17b344fa9cee7eee643a40f2d558939b567` |
| `batch2/1A/boards/190000.bin.gz` | `df625ba412d163590e3ffc6a9d618f732257de499683abcc1061c3b3a7568e38` |
| `batch2/1A/boards/210000.bin.gz` | `aba40d7eb8fc87004079bc39816b20e1a9a7ecb8479ba65023a6c5e8ebf50a0f` |
| `batch2/1A/edges/030000.jsonl.gz` | `ea5aefe4618a755eac26016b515443a82b242cb2038cb75859f9637a5b09ead1` |
| `batch2/1A/edges/050000.jsonl.gz` | `03821d34340a3e75a63b57a9b613151424a6f2ad2d313bf68eb72b7eed3a7137` |
| `batch2/1A/edges/070000.jsonl.gz` | `a1090cb51f78c075c7a3625d74be7b119ab7bd031147c00a896df08033d6506c` |
| `batch2/1A/edges/090000.jsonl.gz` | `f992e72da2c0f8d7fc5b19f20518495c29beb231f77fcae5b79b8c36744e99d3` |
| `batch2/1A/edges/110000.jsonl.gz` | `5bf7ce29580de40ffed966c1466cf54651c8e7e5365a69af333503b1b837cd9a` |
| `batch2/1A/edges/130000.jsonl.gz` | `782becf509002b3af1ee5a5796185f121fc855f569e9914c26503bbaf35df722` |
| `batch2/1A/edges/150000.jsonl.gz` | `9b462ba470da5679434635bbdac6e22e6d0cd625088cb896033a7343764caa41` |
| `batch2/1A/edges/170000.jsonl.gz` | `ac89840eb3bbcaa9085d8f323f546c7516dfa3f8c65d8be8b6c6976f646197c2` |
| `batch2/1A/edges/190000.jsonl.gz` | `25207c303c09457bd7a0e8576fb44c9202459600a7431d3ee5963b49ad60860e` |
| `batch2/1A/edges/210000.jsonl.gz` | `26ce1c604b42f2f2952bc3a18d8eabe1797cb3a7a9813db513fab53895ece9de` |
| `batch2/1A/env/030000.jsonl.gz` | `0c858f4ebc4113b6dceeab2f687f6fd7aff2748cb6b7f7305fac75ca9f99fd25` |
| `batch2/1A/env/050000.jsonl.gz` | `cf675e7aab25d8ceb1bb0d17fbb615eab497259379fadc3b7637072e19acf199` |
| `batch2/1A/env/070000.jsonl.gz` | `24a0a7db9ec29bf0ffd1b3426fabc7a4e2a04f6efea7d652a62883db9a3b9f37` |
| `batch2/1A/env/090000.jsonl.gz` | `8def95785ab058f02f361a6421d2d4617e2301ad3592bd2a352cb95a64f3936a` |
| `batch2/1A/env/110000.jsonl.gz` | `d002b8437698c6340e63dc664e2f72ae3de86f8e24d56840a9b2beea9048ad11` |
| `batch2/1A/env/130000.jsonl.gz` | `18a5ae537760eef38d651cecd60fcae2326375cc5f3dc0f11bd9f2ce73fa4d2c` |
| `batch2/1A/env/150000.jsonl.gz` | `7c61b3d59b04566aaa01721d937bac3f485033186ce86b20e17895f7b5f8ad7c` |
| `batch2/1A/env/170000.jsonl.gz` | `f476ddc70f402c4b8ac32dd6fa5887fb6f3427e232896d25b8b5a6d3cb9e276a` |
| `batch2/1A/env/190000.jsonl.gz` | `1a93bd80ff2694742b4c481dfe08729aa46e1f71ac234a1101c49a43c50b97c2` |
| `batch2/1A/env/210000.jsonl.gz` | `b559b4fb7b0263f52ec64970cc6c24896dc856d3a4f5b9d39f455ea7e2331d55` |
| `batch2/1A/frames.sha256` | `dca16eaf312d73da98cbaddd7cc9d1578a7920862976b70c6184050c47cca61a` |
| `batch2/1A/runs/030000.jsonl.gz` | `cb22c6a9fa47dca9c156d4e7a67ac6564f5be68800d5fc1236f2bdb58f3a6db5` |
| `batch2/1A/runs/050000.jsonl.gz` | `7443845662a6d233e0367d524f32c0ab4b5ffd80340578988db236d0e21f4db3` |
| `batch2/1A/runs/070000.jsonl.gz` | `19ab0fe00ab9f8767ef85ca31943bb2694188dc155591284edb8bf4a3b3be8c4` |
| `batch2/1A/runs/090000.jsonl.gz` | `1b9a7268d15db824f26f24f0540cbf6e10d9840134699b353b408b127fbdfc12` |
| `batch2/1A/runs/110000.jsonl.gz` | `cdc3474e22026c7f0f6574c3172c375f1d98c875d8809260bb8274b3da9c194a` |
| `batch2/1A/runs/130000.jsonl.gz` | `1b071fdd8d467aba649913936fa5f4bac3b0c931da054431e1895beba492bb81` |
| `batch2/1A/runs/150000.jsonl.gz` | `0ffd4047bcfa25a5708cf6a5a9c10835f877ca13496b1e7895e8dfdcbc44d494` |
| `batch2/1A/runs/170000.jsonl.gz` | `9479bf7cb0abb0bcb8e4e621766b88b21f6c70542e146706dfc5e73b0d571554` |
| `batch2/1A/runs/190000.jsonl.gz` | `a1cb2d20581a3267a5217bdda98157b57ee40ab62dc7395219ec5db6086916ce` |
| `batch2/1A/runs/210000.jsonl.gz` | `f453079dee91df482f017c44c5117181766edccf25c76781addf06af6f423dd3` |
| `batch2/1A/stage.json` | `9b45b2810882affa456821d71d7713e08cbf99b47f12e671c0cfa1706cc506f3` |
| `batch2/1A/stats.json` | `9f17dbbf67f2f6526ebfaf2a5fe028b37e74a4b8e0c04e654053b25fab9d9ba7` |
| `batch2/1A/table.json` | `9b7274c2f28051d522bee81c668510609449d8fe7f4f64032e702e91f935354f` |
| `batch2/1B/boards/030000.bin.gz` | `9f64c85c4de2d0e20db85ba7da4fa701270e0e42f3deda94ccd4ad568f9807a5` |
| `batch2/1B/boards/035000.bin.gz` | `3884148c7e5a230767d0dd929e9b28bc9a3f6c86db42d47e3ed2b338e0c3c0f1` |
| `batch2/1B/boards/040000.bin.gz` | `2fc51423feef88fe27ffe703b87318dc1b1e04e88266a981495b755dbfa5c30b` |
| `batch2/1B/boards/045000.bin.gz` | `e695420aafdbfaebada45fddf25a25904b2a6e4ad63c578e0604022e304f1c92` |
| `batch2/1B/boards/050000.bin.gz` | `f0f024d38c89c65ddcca2b6ddb85f25256abbf21446f3bfb11cce0590bd13590` |
| `batch2/1B/boards/055000.bin.gz` | `8395734255facba945b2ceaf97f9c3313610c905029d30a6cfebdbfd33fb5fe6` |
| `batch2/1B/boards/060000.bin.gz` | `7b458bb8cf02598fcaac1c625e90605b6739dddecc9922796ecc54704f8aa00d` |
| `batch2/1B/boards/065000.bin.gz` | `dba017237b587df98def5bab6772f744c3001ddc1c716031bf45ba0780461201` |
| `batch2/1B/boards/070000.bin.gz` | `33b0666a3df39907ed9792a3e08c8d2f0a705f319e5aab2aa69ffd769dad4055` |
| `batch2/1B/boards/110000.bin.gz` | `e7dd2332ce73c9f9c047eb260e958f98c87080c25822d3fca9a402745614a404` |
| `batch2/1B/boards/130000.bin.gz` | `835613e9387f3821ca045cc8ca2e45ce3a53a02e2eabdc9078c781509e0338df` |
| `batch2/1B/boards/135000.bin.gz` | `f497698fc725aeef0de02c2bd70240eb9000ac1831f95bde2a0e767d9f41f448` |
| `batch2/1B/boards/140000.bin.gz` | `ac672d07657122ace239ebd1513dd4e005ea13c10d95bf94bf2de8e3524ced78` |
| `batch2/1B/boards/145000.bin.gz` | `36ed1ce083bcab80a1f5e1dd0086ccf28702f0a946d2824eb54835108bf73f97` |
| `batch2/1B/boards/150000.bin.gz` | `3b997529056b6e001becc67cf42bf2c2ffc04246e159e2dd238b92341eed09db` |
| `batch2/1B/boards/155000.bin.gz` | `774256aa6825ef4c9b000d492fa22681244f41ed8b583bc847ec762e1dfb6b73` |
| `batch2/1B/boards/160000.bin.gz` | `d01ab5b1fd77adcd0efa157a75c8e7e1f2511c9463d35c65adc32f20dd763630` |
| `batch2/1B/boards/165000.bin.gz` | `5999bd5f188dfdfa3d3e68220c9f758f7d9d641240e149c34900bec563cc7813` |
| `batch2/1B/boards/170000.bin.gz` | `4241788a4534d9ef745e9cf03fee8e6a0e55372332d675490c434bd50b47c40c` |
| `batch2/1B/boards/175000.bin.gz` | `2c06cc215d0e19ff90eb5dd0c5ffb03f325c692fdc597616c83ead7a996e28ac` |
| `batch2/1B/boards/180000.bin.gz` | `8380157edfcf1f4d7dca99789c1015ce6748d85c08c7ecf80c8f47504bb3cf8d` |
| `batch2/1B/boards/185000.bin.gz` | `f141e4a0cfd0eb97bbebe414a4b5b3dd6106c31340540437547fed9d2efa3fc4` |
| `batch2/1B/boards/190000.bin.gz` | `74f23ca4390757f1115c3a29c50f91a17ededccb652b936d1c0b6f4c7bb814e1` |
| `batch2/1B/boards/195000.bin.gz` | `b6f3047c2857c5daa5325b8bc11ce819971c9b03ea743c844431e6aed4830fff` |
| `batch2/1B/boards/200000.bin.gz` | `48061b5bd6f04bc021a10f0ce48cf898c11ec0eda12411a41b1c8232606eab45` |
| `batch2/1B/boards/205000.bin.gz` | `1e0a9d43aeaf8b9629c51e9a14b9d11fabb54ed487db898db9b6bcce5364fbc4` |
| `batch2/1B/boards/210000.bin.gz` | `1d6b61c9f44c3029f394422cb77d1921c3b7f66b14f1f60ed01831e321e676f3` |
| `batch2/1B/edges/030000.jsonl.gz` | `8f3dee8d4806f32b75a685bd08aed5e650f5dbe4f035feeb38fb917b1dff7365` |
| `batch2/1B/edges/035000.jsonl.gz` | `8a0cd003d02f46fb00e0efeeb88363cc64462559e284e1131fbf7c35fbcba44e` |
| `batch2/1B/edges/040000.jsonl.gz` | `cf4aa50bf76fc6312039953d2e282f345cfdbed7f728a5e72caa3305c0bc9dbb` |
| `batch2/1B/edges/045000.jsonl.gz` | `72f24b4aa45028e95dc4a5a2769aebfc96ea84960085108b35f0140bbe3b2ee5` |
| `batch2/1B/edges/050000.jsonl.gz` | `d1d0680f4ad77ac8be522fc6034f557937db528ad7f0095a49f93cc26bae18de` |
| `batch2/1B/edges/055000.jsonl.gz` | `4822472d76e473442ca1d281a2bc891e4300fa284d6eb7ecc88166cc80304442` |
| `batch2/1B/edges/060000.jsonl.gz` | `a21d459ec7918d63bfda05efe1473ebf84d814761fe0b5a595b7a16e2b431381` |
| `batch2/1B/edges/065000.jsonl.gz` | `2af54016ef24fb30de4c928e41cff8bb38c2a6d5c2e78fadbd3785c5874c6493` |
| `batch2/1B/edges/070000.jsonl.gz` | `2e921036ee7b93861a6639c320a8429d5d402570a5352faa8e7af66e023cae74` |
| `batch2/1B/edges/110000.jsonl.gz` | `a2922bd8206780942034c47563f2390a6467fbf69ad34fbc4484df3abedb7de9` |
| `batch2/1B/edges/130000.jsonl.gz` | `73a06d967f694f766fbaaecb323e833e449908b7e94bfcb5c7f1197ddbe8c048` |
| `batch2/1B/edges/135000.jsonl.gz` | `44576fdad36bc2cccfe6353de493df6fce4a02ccdf2c4825df57a95b24331319` |
| `batch2/1B/edges/140000.jsonl.gz` | `95a4b643add48de427a44339e50efc748a1c81953dabe0ef337bc22ce445e071` |
| `batch2/1B/edges/145000.jsonl.gz` | `4542b21171ba1b5945bf878b2e9fd0d86c23e2ba6434aef03cf373055c141eba` |
| `batch2/1B/edges/150000.jsonl.gz` | `1714ffd78f45a86e2396b4d49930154aa3b18d9d2df9a13488bd9092f571c229` |
| `batch2/1B/edges/155000.jsonl.gz` | `53e620322f4293ed09149252a2ba8209eb9ccc99057dad69df7c7ef470b0e792` |
| `batch2/1B/edges/160000.jsonl.gz` | `c2fb70ab4363cf6e345d76106134b896d9b981d71d2e656ccb5f98a90973dd3e` |
| `batch2/1B/edges/165000.jsonl.gz` | `c11dce9fc21354c74db9e2dd4f8a0d157054ef787d6a298d1b93a601fdcd36b3` |
| `batch2/1B/edges/170000.jsonl.gz` | `764c8894baf8e1ce57d022dbcafbc2f50c03619856f9f5897149fb2991f1f302` |
| `batch2/1B/edges/175000.jsonl.gz` | `18063a6ca0c43e926f9ad2c67756a6e948c02b8941d8e7e098679b5e68d5590c` |
| `batch2/1B/edges/180000.jsonl.gz` | `e1911135f462a29b4de32d673b316fcabc4b81af4b11c0892809fda1da0788e1` |
| `batch2/1B/edges/185000.jsonl.gz` | `5b982ab198ac48557e65aec260542748ddd35a827506b1769a670b21267dc184` |
| `batch2/1B/edges/190000.jsonl.gz` | `b1b59e9943be3d7da989d7117c39f296bfcd06c39ff50c75df2fc00c8fd76cb3` |
| `batch2/1B/edges/195000.jsonl.gz` | `8cb25c7919e0438085757e1f598cfeb24f9208c8ca7068d3e628798ac0346d08` |
| `batch2/1B/edges/200000.jsonl.gz` | `30e48e8505483bd6c00514c91309edf0538ae8faf5c7888987b07927d835bc41` |
| `batch2/1B/edges/205000.jsonl.gz` | `343ce8780bf696b2592bba8ba0c8608336a43cbcfd4d1c6668bbe3acf7f7f7cf` |
| `batch2/1B/edges/210000.jsonl.gz` | `450dca6a88b457bef10b94b0ec020eb1fa976a22baad8bea1726c1c895a6a05b` |
| `batch2/1B/env/030000.jsonl.gz` | `9a6e363d9045bf6e88c6b56376e0a3350eaf73e0fc6b42b60413c351816fed93` |
| `batch2/1B/env/035000.jsonl.gz` | `ff8e804281543515ed1d462f3b0dfbb78168ebc2192dceb831ae53298da61718` |
| `batch2/1B/env/040000.jsonl.gz` | `258833b674d33bf77a51f354fb7c9bd3ce8e2b6a95bb4ac54527dd0bf434064d` |
| `batch2/1B/env/045000.jsonl.gz` | `db038d45ad4414bf12f7766accfa78e52d8d3445fd1b0ca6364cb013b1fb87d6` |
| `batch2/1B/env/050000.jsonl.gz` | `89078267fb6551bb8a1f4f4408eefe641434654eb4ed60808e2fcfeb60870e56` |
| `batch2/1B/env/055000.jsonl.gz` | `20549f155a6d94b39dd922a87f2acd0c71f432cb20146a8a89d06e95602a2e13` |
| `batch2/1B/env/060000.jsonl.gz` | `59851b2e3508feb4548400b1e5a227dd29c994435612c257c8da4589be912d4a` |
| `batch2/1B/env/065000.jsonl.gz` | `7b9a2cea8b446ab4d1b33b721d48118547e08d84ea012b1827abb3bf4a81c3ff` |
| `batch2/1B/env/070000.jsonl.gz` | `4b98ac3ca2982e800964401b9824141fa9c2866e6c8b5bc49eddc25f5a76655a` |
| `batch2/1B/env/110000.jsonl.gz` | `4bc701cb03609b3696c8779016ba8f026c8e0e71a608c3cdc2c380532e734cea` |
| `batch2/1B/env/130000.jsonl.gz` | `8da4c4b5570c4040ab21b3f61ab18c15ebb3f279af5d5dec291dd7b55ba975e8` |
| `batch2/1B/env/135000.jsonl.gz` | `d7dd70fc53947e9ad35fba3ddabf9adb5040ac3728b9d2f75aba90e91b3ae0fb` |
| `batch2/1B/env/140000.jsonl.gz` | `2da655c82d2b63bad1c9f40a37d25acc7e9018e8eb898603d3883a1b8d6218b4` |
| `batch2/1B/env/145000.jsonl.gz` | `125982d7a4d050cc5a3dcb3f95214188a69da19d1a72bb98ad4829bf51a98567` |
| `batch2/1B/env/150000.jsonl.gz` | `8fe23d25ca81084d4d1281862378edf785df37665ef6217ac94e9411ef8959b8` |
| `batch2/1B/env/155000.jsonl.gz` | `97a6493927efe702235888579cfc20a5b732b0ab46e5380d904d0a81c9f99043` |
| `batch2/1B/env/160000.jsonl.gz` | `3454c903f1eec05f76caa39ebd9f0f89cb803d3773f646275f52ea6332012b1e` |
| `batch2/1B/env/165000.jsonl.gz` | `70ae89ce1b158359450601907b56bdda0d53d974e0bea0a3842b51e49b8aba7a` |
| `batch2/1B/env/170000.jsonl.gz` | `38829c4399eb3954d79804002094c6f9c7a2f585d136b3212349d2c9b9176168` |
| `batch2/1B/env/175000.jsonl.gz` | `e4f54861021161a229595586902700c09f2ab5b81c7cedbfecb5099d7915f854` |
| `batch2/1B/env/180000.jsonl.gz` | `3a8e4b51a45fbfac8d18464f78acc8dade947c10e3ea87029f428e4e664e99cc` |
| `batch2/1B/env/185000.jsonl.gz` | `e173f32f4e53230f211082310db2308584b99802cdaeee34cfdc5b6d5d3263b6` |
| `batch2/1B/env/190000.jsonl.gz` | `297c3e5b0af6e2aeb281df40b6b19efaeff987add8db82e4b4fc8ff69a3a55ff` |
| `batch2/1B/env/195000.jsonl.gz` | `2b4a093a138f3f839777bbee4524376953ea2bc7b19b5b7798783bb6b98fc58d` |
| `batch2/1B/env/200000.jsonl.gz` | `3046e8b27e23aa7a9fdcff04b514fff956e2bd0cdf5586dcd0062bb1d408ed99` |
| `batch2/1B/env/205000.jsonl.gz` | `6790a3c99949aece006a1499ddabfa35558d11fb92d939cb8adf17d22da8777c` |
| `batch2/1B/env/210000.jsonl.gz` | `bbb24ce6f7041f8a04921be833c1c4e069d36d9a51b0bfc75d9161d9c50260c4` |
| `batch2/1B/frames.sha256` | `9325a109007facf2cf296699112bc2671a3eb30c8ef0129123096c6912195bf9` |
| `batch2/1B/runs/030000.jsonl.gz` | `7d5e3997ad8cc7f2ccb43905cd36346671e612bfcc4a094eda35051dc7020203` |
| `batch2/1B/runs/035000.jsonl.gz` | `c98d7e3c4495f167a2d4b603d64e3d4d7f00956a69c8ce6bcc06cdb45bae90ed` |
| `batch2/1B/runs/040000.jsonl.gz` | `90b21d476aafc20e31b180ad440427adf331ab017ed6a1a8de0068e1d1a81075` |
| `batch2/1B/runs/045000.jsonl.gz` | `aa99aeb298ef6d7d551308ca98068db1f18a89bd51741b4825c70d0daab1ef58` |
| `batch2/1B/runs/050000.jsonl.gz` | `d6e3682d713b66d61dbc5522621e3595194cc06043d0e771122f7b9769f863e0` |
| `batch2/1B/runs/055000.jsonl.gz` | `99060bafcfe20158333006528fbdf5b31abaaa4552b6e2c2d361fb65557682c9` |
| `batch2/1B/runs/060000.jsonl.gz` | `eeaae161b290726678472446f6c390650d9305d3b6b028c5b1997c2d0c3e8611` |
| `batch2/1B/runs/065000.jsonl.gz` | `85f2b23df3a616c90c168f557c77b7c054dd8be7ab471436f70a5bb517ebbddd` |
| `batch2/1B/runs/070000.jsonl.gz` | `37f250802c51edb73bd6c6e9e34bea1742bdd5ff8d4c6eab706ceabdc813e1f7` |
| `batch2/1B/runs/110000.jsonl.gz` | `5b8684df0c71d85d5c07759ca69cba5eea5ca2766e1e3b1e48513622c5b5ea13` |
| `batch2/1B/runs/130000.jsonl.gz` | `df0c5c8a8b4bbbd262204bfaf381487ead3e71b84d919e900da265037c7c5e38` |
| `batch2/1B/runs/135000.jsonl.gz` | `0d3bc82efff9484d6a8ea640df1dbad3341be151602d8c3c6e7891782512026d` |
| `batch2/1B/runs/140000.jsonl.gz` | `d8ee4ab72c9df227bf61ee7b09c208aa1308fa26dc55c4285cc1009870b8ce29` |
| `batch2/1B/runs/145000.jsonl.gz` | `9cf82a4e2117ff652287367e4385817205ce2691cade4ca5dbe5222bc0ccd297` |
| `batch2/1B/runs/150000.jsonl.gz` | `a926782e2bcd1f6c969fbb6aee54e91a261b7307814efd1e87c2f59b3f49726e` |
| `batch2/1B/runs/155000.jsonl.gz` | `5a10fd98cae8125a3332e2550a28cfbed4c898d19479a9b25ad06bde024e0b44` |
| `batch2/1B/runs/160000.jsonl.gz` | `904be8cc7b1a671db5cc7b01985711512dfc93584aba6f6be927448d3e6c9ba2` |
| `batch2/1B/runs/165000.jsonl.gz` | `f667ba581ac9d579a17ef357335dacf6d838ff26e71021ce7d10b6e5454ae176` |
| `batch2/1B/runs/170000.jsonl.gz` | `f11974162fd9c77da0d0e10359026900267c5ab14e3957eb92ce32fab0c6369d` |
| `batch2/1B/runs/175000.jsonl.gz` | `0c3b7fb28ddc370d8faf05034d368d6929db2c619edb16b040af8d9bdb69b58d` |
| `batch2/1B/runs/180000.jsonl.gz` | `4c5cb9aee9ba6c222562fcc846318a8e194d5daafd682fe249feeb1824c2dc0c` |
| `batch2/1B/runs/185000.jsonl.gz` | `eee89d209c2d525ef45e97a8e5f2eba5a81f53c7fa8fa4268ba9f4516256fcd5` |
| `batch2/1B/runs/190000.jsonl.gz` | `df7b8f080ed335ca7ccecaea125cafe14d3d6bcd05bcc0d722d67a9a99cd4891` |
| `batch2/1B/runs/195000.jsonl.gz` | `2e03f49c32b76701cc3a2c345e7bfbd7b5de3d990d2e179124bbcf310c4d152d` |
| `batch2/1B/runs/200000.jsonl.gz` | `3435540c439f57d11e25fb03986e5f940e449394d3ccdebbae3df7071c81964c` |
| `batch2/1B/runs/205000.jsonl.gz` | `a9c1c6bee46e26eed74092221101048d5b7d8b6d0c204723e2e5da8189b31461` |
| `batch2/1B/runs/210000.jsonl.gz` | `102f79efc3090083528929a0a03410e272d9a0e56e4c81d51f3682a3e1ca3610` |
| `batch2/1B/stage.json` | `9330c1b07d73b30b8705399a65b0793337c48dc70e48b638b25d94fc06ec81b0` |
| `batch2/1B/stats.json` | `b74ef8f2f81a94e322b93d32fe691626d3b11ce220398ffbf1e8330ee32320b9` |
| `batch2/1B/table.json` | `42adbb447f77f402e3dabe3ab38a1a71203f2af44c4a7b2007672afefcc8ca0f` |
| `batch2/analyse.py` | `dd26f7b6eae8b45a74e3fdc729435010b3c1f6dff883dc77a9387ed550dfe071` |
| `batch2/audit.json` | `cc4a8eb2ae66fe7e512aed2d2e541bfe37299d577217271b036d685ee1ef3d0e` |
| `batch2/audit_readonly.py` | `8c14787c9d79c0a398fd1146776ca20d21f94bed207310d33de00dcc8cead780` |
| `batch2/edges.csv` | `22508de52d1dd3cd75781345b2a1942882a90536f969be212a19151728cf4bb2` |
| `batch2/endpoints.csv` | `e08d162e601af03e4baaf0025dd9f92122e101b6023e3016f7a78d7d03ccddcf` |
| `batch2/engine_b2.c` | `7b51b3652a52bf48d57e6186c5528795a3509f0743267dc32024f46ab8ae4a8d` |
| `batch2/estimates.c` | `9501939cb63d32d74eeb48fcd3164fdfd37d7487939cf3287f0b6d8e26a20ecb` |
| `batch2/finish.py` | `ba0f27da37bac5e6a32a67720e45eddda06fe27f6e777974ee9586b5c28cde7f` |
| `batch2/fits.csv` | `584abe3bc26363f821384a9e4ca34c17aaad5419fa7960367020c787bbac3b77` |
| `batch2/gate_b2.json` | `e9f88a5a8839cbab50849b9a594b2ae5a607037548dbdf2df71f778b0bc78b9a` |
| `batch2/grades.csv` | `b21f65fa1fea00ed1f7b2e695bcce106864ae437a448c6e5dd1a6241b7db0348` |
| `batch2/launch.py` | `561b6d622c6bbf4595e97376cc879e0111365b8cd2cc1ea5d33d623f57afa9af` |
| `batch2/levels.csv` | `a0a024e0c5f98e058c1b8c46a8fc7efd5e1b7cdb28e8aff81a09aa0058434561` |
| `batch2/manifest.json` | `dbd81411a839bf954ae24480c5c2f7ca9f461724eaae0866a0ff91d3b0aa76da` |
| `batch2/phase.svg` | `1d08f81dfc0e974fdaa2668f0b30422d1be5bd6a25268f90e6148c3e194af598` |
| `batch2/publish.py` | `96aa8e8f05f8baedd7739649c04b65902c21242a789c1cc6fdf13dfb9f676a48` |
| `batch2/reduce_b2.dylib` | `fbb27fdd733d0d3355445bfae7e8a4d5bdb81befa4e187f7b38bd8073546024d` |
| `batch2/report.py` | `737ae31eee13d49088fdb0f36361604f92379e9055c4357da7a36e7aca2da4f3` |
| `batch2/select_grid.py` | `4e9753f9e6c8e4107afe8b57f8b1625e701e6dd4dfa29a5def3d9c4128459795` |
| `batch2/selection.json` | `3a5f27689b1364363a8abd638ca9c96db299bcd0c8aff14b49b6f9da5fa4e491` |
| `batch2/selection.sha256` | `357afef46167d29757be6e6758ec05c9bb03c769d71b1732ad650d696f64abc4` |
| `batch2/survival.csv` | `1f422a4a718c46e8e02b6d7c1ed972e6ffda13267efce1f5b21b8a24c0f6b803` |
| `batch2/worker` | `ef07d6944b5d0dfcb1881acebc6e5968c127d8f294e6bff50e8b4af50ee935c3` |
| `BATCH2_SHA256SUMS.txt` | `82fa036801464277af9d03d6c35a037e68b0b2c33242f7dbe00e64dd721a7806` |

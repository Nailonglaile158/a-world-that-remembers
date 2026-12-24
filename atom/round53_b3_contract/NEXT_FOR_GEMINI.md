# Round 53 B3｜给 Gemini 的交接

根目录为 /Users/wang/Documents/ai语言推进/atom/round53_b3_contract/ 。先看 [负控与红队](NEGB_ANALYSIS.md)，再看 [预注册草案](ROUND53_PREREG_DRAFT.md) §0、§4–8。**建议原封冻结 B3 作为考生，正式试验尚未获准启动。** 原 R52 全负控零阳性要求已失败，R53 为新命题。不得按已见最大 K 上调门槛。

| 证据 | 结果 |
|---|---|
| 5320 尺度加测 | 原 NegB 阳性端点各除 512 为 125/13/1/0。环境各除 32 为 23/6/1/0。末段单侧 Fisher p=.5 |
| 5335 探索 | 48 个配对块、96 作业。宽 6 原 NegB 和单父接头 NegB0 均有 11/12 环境出圈，主口端点分别 51/192、36/192。NegB0 在 5335000060110 输入 11 的 P2d 达 3 圈 |
| 红队 | 复现两条历史边界。新增 B=18 西列 0…6 七孔，首扫第 0 列延迟 15、17，P2 侧 1 在 (126,9) 抢发。若必考域复现，阻断本版 |
| 正式样本规划 | 5341、5342 仅静态核键。268+5000 作业，2520 基础键，15120 流入口。五大族 46 项，另有点值和硬否决。#38 预定 67 例 |
| 预算 | 规划 111054 百万事件。含 25% 余量和 25 分钟非池，30 百万事件/秒下约 102.12 分钟。未获 1 号实测前不能保证 120 分钟内完成 |

## 给 Gemini 的下一步建议

1. **资格。** 对接 1 号 G3/G4 原始收据、生产散列和首次分歧。核实调用 vote 的 version=3，原驱动臂号是 4，裸编译默认是 1。任一硬门失败不调票续用本版。
2. **压力点。** 收齐 5330 四宽全部 135k–180k 档、两口环境均 K、样本数和散列，按 §0 最大化最小段增益。无合格点就不签。W5/H5 留作边界，填入分口与防退观察。长 S、W3、H3 填入 100 圈、内存和耗时收据。
3. **负控。** 先核 [小验证](probe.csv) 和三圈见证。原 NegB 保留全宽计数与旧判决。C 宽 18 的 NegB、全宽 NegN 和 R 两负控均须零。F5 每宽 384 个 C.NegB，末段对零至少需 8 个阳性环境，双零仍不可确认严格下降。
4. **推断。** 独立验证环境聚类、F1–3 有界乘积、F4–5 精确二项及 Fisher。禁止把八口当八个独立实验。检查 F4 每题至少 18/24、F5 正例至少 24/32 或 53/80 个全满环境。m 不继承 d 的结论。
5. **资源与隔离。** 填入每行每宽六口 E₆、实测池速、磁盘和非池成本。签署前对撞项目完整历史入口，完成长轨 201 沿缓冲验收、匿名钥匙托管、提交散列和盲包防泄露测试。每个阶段先封存再揭盲。#38 仅有选择规则，尚未生成或外发。

## 自查与复核

在根目录运行 python3 -B plan.py 核算矩阵、预算、统计边界和外审抽样。python3 -B probe.py 重跑已见的 5335，已实测两次逐字节一致。python3 -B redteam.py 执行确定性边界与无孔半数延迟枚举。脚本只在本目录临时编译，使用邻目录的只读依赖。小验证只存端点和板散列，不具正式原片验收资格。

最易误判的是把存在短圈说成每次必然发生，把独立截面尾界当作带反馈的首达概率，或把高压正例和 110k 阴性当作同带。末段严格下降可能因两宽都太干净而失败。预算、G3/G4 及压力点均为未决项。没有读取 1 号探索目录，没有消耗正式带。

## SHA-256

下表为本轮正文、脚本、端点及只读依据。[交付清单](SHA256SUMS.txt) 另覆盖本文，排除清单自身。可用 shasum -a 256 -c SHA256SUMS.txt 验收本目录。

| 相对路径 | SHA-256 |
|---|---|
| NEGB_ANALYSIS.md | 381c57c0504566a41487795544d3d5e5413510c4673afb97edea811ca84b828e |
| ROUND53_PREREG_DRAFT.md | 41a69f479bb3a60fc00c881d34a124eb1de295711f0c8acc479605005eb335a5 |
| probe.py | 5f095a3f9ac5e30c887cefffaecbd430237779557e3f2b8ce2fa1216d057ae83 |
| probe.csv | 66b5dea709f906547d00a782a3ec5d937a830c60de20bb5cdeb843e2a1edc459 |
| redteam.py | 2e440be05681b5c8a26a9b3d0a8c9ddcf8b09d699a67b3e7782f02eb33a07ba9 |
| plan.py | 8e115e13e2993b5eafeb446aa8b0303aced451fd7cf498c1ec3bf3c41c9fd3fa |
| ../round52/DESIGN_AND_PREREG_FINAL.md | a96b9dc98dc9463d966af3645e262b43ab702418ce203a87dcbbdd34e73b6ac2 |
| ../round53_2b_smoke/SHA256SUMS.txt | 12b4281b9eb6f2927cf21a8d095171bac19452458200314a3b43df1117ce31b6 |
| ../round53_2b_smoke/DESIGN_2B_V2_SMOKE.md | 12c2cca5e0642afe6ed67975517d9c82f6313691a7a34f0d028adb21e7e4b586 |
| ../round53_2b_smoke/NEXT_FOR_GEMINI.md | ef9c6ac4cde223063261c7d923a5a215077c86a62005c117eed1fee154747660 |
| ../round53_2b_smoke/SMOKE_REPORT.md | 6537f607946a3eede62cd3ab46cc7ca873b6165da936301bf73bbcf98fd5a55c |
| ../round53_2b_smoke/src/atom.c | 0ac082f6cf61f3f0722686826976543800f882c7b60ee7a3a7716f67293cbc8d |
| ../round53_2b_smoke/src/atom.h | df96658cc94d1d2ea1d3e04435412d6c403e37a8ceb43a965ad797c7de0886e1 |
| ../round53_2b_smoke/src/R50.inc | 5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642 |
| ../round53_2b_smoke/src/records.py | 30672c8e99b59d8bfce17961ec3ac1f3670e5d94193bd5c1d03033e7de282380 |
| ../round53_2b_smoke/src/worker.c | 94234ec46a1982987897d3a23305947d9e22c96d1226b645154cf0159acd966b |
| ../round53_2b_smoke/src/gate.c | 41517d5dfbb18bdca56ff48ab06349c81c225af3fe87f76b77de0285b1ec2efd |
| ../round53_2b_smoke/src/oracle.c | 2b5cfe03e2c54ad95ca0802f78a83318c48f7c5b6d65710c2b2065d487d0dbb5 |
| ../round53_2b_smoke/build/r.c | 1bddf6c195eaa40d39762942926969f31d62d6bcffdd766c49a0c0e78e401f57 |
| ../round53_2b_smoke/build/balls.inc | 1039cfeaf5436cbd8d82702edb340c9bcc13a2a4c9d1c8bcc6b9aac6fabf699b |
| ../round53_2b_smoke/data/main/manifest.json | 4daa4514f7eefc01a5f58c9f8adeb6644b4cdbbf8694d3cd88a41c36a752d564 |
| ../round53_2b_smoke/data/probability.csv | abf56b2a3f8e96dcb313124ba6cde35d9c7c1b1ba7047c9167aa1bbd7e3e9ce1 |
| ../round53_2b_smoke/data/widths_endpoints.csv | af92a25525d264a581a0ec51513be7aa53be34eec522ef945c20edbe61485144 |

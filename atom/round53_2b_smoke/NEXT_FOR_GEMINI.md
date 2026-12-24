# Round 53 路线 2｜Gemini 复核交接

**原判线 No-Go，保留 B3 继续研究。** 110k 下波前已恢复。宽 6 单父负控仍频繁出圈，不能据此晋级。主测每工况四环境、每环境四输入，读口与同带输入相关。所有结果均为 5320 前缀的探索性数据。

先读 [主报告](SMOKE_REPORT.md) §3–7 和 [设计](DESIGN_2B_V2_SMOKE.md) §2–4。B3 的有效票按距离 0、1、2 权重 4、3、2 竞争。保留全硬邻接异议和带洞冲突保护。主测驱动 arm=4，规则 version=3，外部 d 仍是半径二。R 用原码和原读口，比较的是全体系。

| 检查 | 主要证据 |
|---|---|
| 零噪声 | 三候选 A–D 通过，A 256 局，擦除距离 3/5/7/9，双口径卡字距离 2，三组周期各对 28 沿 |
| 主测正例 | B3 宽 18 八工况双 d 口 256/256 到 K=25 上限。R.d 在 S 为 20.3125/24.3125，W3 为 1.25/0.4375 |
| S/18 | B3 拒写 0.174%，P2d 停止时精确 44.133%、球内 86.024%。前三正确沿中位 A/D 为 0.90、78.09、154.75 |
| W3、H3 | B3.d 均 25/25，m 分别 0.75/1、2/1.75。三倍大宽 d 理想单槽上界 0.579033，收至一位后 0.408480 |
| 主测负控 | B3 的 NegB/6 有 6 个 m 和 7 个 d 阳性，共 13/64。其余宽度主测及全部 NegN 均零。R 主测负控 0/512 |
| 加测 | B3 的 NegB/6、10、14、18 各 32 环境，主口阳性 125、13、1、0，各除 512。单父收至一位的 B3r 在宽 6 仍为 1/512 |
| 留出 | 128 个新宽 6 NegB 环境的最大 K=0/1/2/3 分别为 36/82/9/1。原判线有 92 个环境失败 |

## 给 Gemini 的下一步建议

1. 优先独立重放 [三圈反例](data/validation/NegB_06_98.bin)。种子 5320400060980、输入 11、P3d，第八沿 A=197520 判 order。对照 [五例回放](data/replay.json)，总计 122230580 事件。重放只覆盖选定见证。
2. 查 [固定时长消融](data/ablation.csv)。64D 时 V1 和只取消 HARDMIX 的 openMix 球内均约 16.81%，B3plusMix 和 B3 为 86.63% 和 86.76%。继续逐项分离两锚、异议与票数配额，不宜只改 HARDMIX。
3. 用 [生产核](src/atom.c) 和 [逐距离参考](src/oracle.c) 对拍。优先搜全硬紧密分界、移动孔、多槽延迟和错球复制。A 的 256 局没有证明任意异步调度安全。
4. 从 [主测清单](data/main/manifest.json) 抽查流、地址、锁位、时钟和首次错误。按环境聚类。control 和 widths 宽 6 重叠，不能重复计入。建议补独立 X、E、IE 全前缀回放。
5. 新试验先锁定负控语义、环境最大 K 判线和样本量，保留旧判线并列。正例加长圈数以消除 25 圈截断。宽 6 的 S 加测与宽 18 都封顶，现有结果无法支持严格宽度增长。

## 诚实自查

首要风险是把同一条残余信号产生的相关多口阳性当成独立样本。其次是用全部八球占比替代目标字正确率，或把理想单槽上界当作实际宽度保证。第三是把 B3r 辅助干预当作正式 NegB。三者都会夸大证据。初筛按完成速度选型，留出三圈检查在看过 32 环境后提出，未更改主测评分。

## SHA-256 与复现

工作根目录为 /Users/wang/Documents/ai语言推进/atom/round53_2b_smoke/ 。[逐文件清单](SHA256SUMS.txt) 覆盖本目录交付快照，含本文，排除清单自身。下表另列关键文件和只读参考。先执行 shasum -a 256 -c SHA256SUMS.txt，再运行 python3 -B src/verify.py。完整重跑用 bash src/reproduce.sh，在 build 下另建目录。复核时保留原片。

| 相对路径 | SHA-256 |
|---|---|
| DESIGN_2B_V2_SMOKE.md | 12c2cca5e0642afe6ed67975517d9c82f6313691a7a34f0d028adb21e7e4b586 |
| SMOKE_REPORT.md | 6537f607946a3eede62cd3ab46cc7ca873b6165da936301bf73bbcf98fd5a55c |
| src/atom.c | 0ac082f6cf61f3f0722686826976543800f882c7b60ee7a3a7716f67293cbc8d |
| src/worker.c | 94234ec46a1982987897d3a23305947d9e22c96d1226b645154cf0159acd966b |
| src/R50.inc | 5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642 |
| data/main/manifest.json | 4daa4514f7eefc01a5f58c9f8adeb6644b4cdbbf8694d3cd88a41c36a752d564 |
| data/gate3.json | d9ffb05dd179374aef433d16825c40f065c1c505fa57be0c2a225c3c3d1c258a |
| data/replay.json | 8d185c66c6b901ead5af2cb03d38f0fe2047da7602f6e88fe810cb10f4c12f4f |
| data/validation/NegB_06_98.bin | 4c3039ee32f436a9be2d5a15ca27a8d33dd944fa47cf6f36182cb93ea02df7cf |
| ../round52/STAGE1_REPORT.md | 6f96805e101701c30dc0dceab19cfbbe7f8ac62234e7ac29315751e36013b5b5 |
| ../round52/src/atom.c | 1773481a83d6f5e73a0fc57652e05a9ce1397db153b5798a87202a85c71a42ce |
| ../round52/DESIGN_AND_PREREG_FINAL.md | a96b9dc98dc9463d966af3645e262b43ab702418ce203a87dcbbdd34e73b6ac2 |
| ../round52_1a/RULE_C12_SYMMETRIC.md | 6fd1439131749b999753a1d1452ed61636f1336d00f00118cf797dd2da8d66e3 |
| ../round50/r50_v3.py | 7a4b45ddb4115e42d95ff0d1b790358af5b8fb159f2b2515832b149c2b3460af |

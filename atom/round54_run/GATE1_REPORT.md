# Round 54 · 闸门 1 实跑验收

**PASS。** 新编译、无正式带。硬件 Apple M4，Apple clang version 21.0.0 (clang-2100.4.1.1)，Python 3.9.6，八工人上限。编译参数 `-O3 -std=c99 -fno-math-errno -ffp-contract=off -DVERSION=3`。b.c 引入冻结源码并断言 VERSION==3，R 单独翻译单元前 3797 字节，参考用独立直距 oracle.c。build.json 记录主机、编译器和产物。执行前 plan.py --audit 核对静态依赖，未导出案例。

|项目|实跑验收|
|---|---|
|G0|四宽 9184 槽，17 针上限，半径 3。锁与提交页、写集、地址重编号、反射和幂等通过。19×4×2048 = 155648 个诊断事件，快慢板、六口、流与计数无差异，跨局清零通过|
|G1|双表 4096，C 分层 8/96/528/3464，R.d 296/3800。三种控制逐父值含门 T、18 向量和镜像、3C0→3D2、X、过半与超时边界、51/201 沿。4∶3 硬/软放行 10/35、35/35，5∶2 为 15/21、21/21|
|G2|A 256 局，B 双向擦除 3/5/7/9、单槽与整格卡字 2，2816 与 357632 项、五字双向。C 12 局每对 28 沿并复位|
|G3|原 66 手工局与四宽各 2048 局，seed=501730000+1000B+r。逐局核调度前缀，285599793 活服务，零必考错误。最小末态活性 4，释放后两对最少新沿 13、14|
|G4|402 针型、238323600 局部组，两起手，D 衍生 380 组，最大 5 步，循环无净写。续扫 119760384 步，8856/8856 局进入有推进六扫闭环|
|R32|八工人各四局及一项 G3 重验。冻结 S/X/B/N 四宽 r=0,1，R50 四口 512 端点、R52 六口 768 端点、四口独跑对照。种子、沿、原截面、A/F、突发、K、停因、终板、时钟九位均零差异|

## 预期失效原样复现

双卡宽 6，锁 0、1，服务 2/3/4/5/10/11 后活动为 0。63 个真子序列和去任一锁均未吸收。504×8 单卡最小活动 5。其余四例全部为 P2 侧 1 抢发，物理、m、d 首错相同。

|宽|洞 y|延后 y|首错服务|末槽|N 票|
|---|---|---|---|---|---|
|14|0–4,6|12|809|1379|8|
|14|0–4,6|13|1337|1379|8|
|18|0–7|17|2221|2277|10|
|18|0–6|15,17|2227|2277|10|

809 步逐删复查。动作、前后板与发沿见 gate1/boundary.json。固定反例只核重现，正式带不豁免。

## 统计工程预检

24 行二项夹具，重复零/满、同值异 ID、异向、96 与 256 混长。逐行新建对象并对照有理数尾，拒绝缺行、重名、倒序、改向。合成 t=1 自举 20000 次，两档 uint16 小端字节数 3840000、10240000，最大下标 95、255。F3.gap 向 confirm 显式传 unit，按 pair_ids 固定前缀 256、96、96。P-PNB 96。静态矩阵 1556 键、3520 作业、90 行任务，未建第二阶段密钥或启动其物理流。详见 fixtures.json。

|实跑项|秒|
|---|---:|
|G0|0.731374|
|G1|0.050923|
|G2|1.839806|
|G3|28.982384|
|G4_pairs|15.954567|
|G4_release|39.370753|
|boundary|1.773055|
|R32|36.391668|

分项合计 125.094529 秒，构建与门控保守记 129 秒。预算以连续墙钟计，并行项不重复。

## 冻结核对与本轮构建 SHA-256

|对象|SHA-256|
|---|---|
|contract|bb78c95ac16a9516f0032e8eb9bafc6d7b013b95afcdd02996d2b106818a679f|
|plan|31209b7902d2435364173714e73f46599be8e6ba7b6ba49a4250ad1e222ce080|
|prefix|5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642|
|round50/r50_v3.py|7a4b45ddb4115e42d95ff0d1b790358af5b8fb159f2b2515832b149c2b3460af|
|round53/DESIGN_AND_PREREG_FINAL.md|da0e57be9766f1eb2ec05d2fad20c8eb4bf805a80dcdad991a903928c6a700f0|
|round53/plan.py|c228ecaa6395c5894fe0cf8f07c7cab96c5c53b42f99dcb68c6fe7b80cb76512|
|round53_2b_smoke/src/atom.c|0ac082f6cf61f3f0722686826976543800f882c7b60ee7a3a7716f67293cbc8d|
|round53_run/EXECUTION_AMENDMENT.md|e0b4eeae7695015b7b9870b60ded9b86049ab434ac8809e154cc537a524f87fa|
|round53_run/GATE1_REPORT.md|10c523d21bdf7d2292db4e372c3692e668f1b88c4c49bab3f70f7f8efe46883e|
|round53_run/STAGE2_REPORT.md|1af46be4ba19756db2b33bf594622f865a12d10dd46e290b54ccf77f95a9a25f|
|round53_run/stage2/ports.csv|fe3a3427ea2f914bea9218e9a2859494c64d98d3f6c94c35b8c3c027f3bdeed6|
|round53_run/stage2/six_ports.csv|ca6055ecc84f3a0beff0eaa0e87c12aff7b3439ce26be169bca89fa1007669d4|
|round53_run/stage2/test_values.csv|a64ecc4539fc7bc733eed1ae530ba978c572d9faa6e2e1581e31c2c095bb4e7a|
|round53_run/stage2/work.csv|60da7a3f70f9f31fe01562898431cf0a1f78ce5b1e32f5cf4e95b7d3ebf95655|
|r.c|f0485214e482cd03c61cf35e1887e82d66c47de817ee32efe3ee42ea3b6cad34|
|physics.i|d320eb609795d18a03c67e493ebe4de74a4c4384f660927dab4c9876f0dae07c|
|balls.inc|1039cfeaf5436cbd8d82702edb340c9bcc13a2a4c9d1c8bcc6b9aac6fabf699b|
|pool|9c0ce15ad5884e19a517e75da809bf7e24c8a439cb9569d4afaae1e51cdb3a2a|
|check.dylib|3a1700eb9f5bf98d6fad0735386bbfada74b56cd281059017505f151e93e3fed|
|oracle.c|307e080f4a1327cb2a7f2d9dd515d76f56629ab7f02cfe4cd3bacaf4e04add24|
|s1_worker.c|c5dd1eb4ed751c3f7f8823571d27dc832cb80fb7ee6132fa4b3d93a8024b987e|

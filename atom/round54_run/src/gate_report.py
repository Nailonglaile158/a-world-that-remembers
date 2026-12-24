from protocol import *
def make():
    v=read('gate1/verdict.json');assert v['pass']
    b=read('gate1/build.json');deps=read('gate1/dependencies.json')
    a=read('gate1/G4_pairs.json')
    assert a['D'][0]==380 and a['topologies']==402
    assert read('gate1/G1.json')['data']['ballot']==[10,35,15,21]
    assert read('gate1/G2.json')['data']['counts']==[2816,357632]
    times='\n'.join('|'+k+'|'+str(round(read('gate1/'+k+'.json')['seconds'],6))+'|' for k in 'G0 G1 G2 G3 G4_pairs G4_release boundary R32'.split())
    hashes='\n'.join(f'|{k}|{h}|' for k,h in {**deps,**b['binary'],'oracle.c':digest('src/oracle.c'),'s1_worker.c':digest('src/s1_worker.c')}.items())
    f=read('gate1/fixtures.json')
    assert f['passID'] and f['synthetic']==24 and f['rejected']==4
    s=f"""# Round 54 · 闸门 1 实跑验收

**PASS。** 新编译、无正式带。硬件 Apple M4，{b['compiler'].splitlines()[0]}，Python 3.9.6，八工人上限。编译参数 `{' '.join(b['flags'])}`。b.c 引入冻结源码并断言 VERSION==3，R 单独翻译单元前 3797 字节，参考用独立直距 oracle.c。build.json 记录主机、编译器和产物。执行前 plan.py --audit 核对静态依赖，未导出案例。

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
{times}

分项合计 {v['elapsed']:.6f} 秒，构建与门控保守记 {v['charge']} 秒。预算以连续墙钟计，并行项不重复。

## 冻结核对与本轮构建 SHA-256

|对象|SHA-256|
|---|---|
{hashes}
"""
    with open('GATE1_REPORT.md','x') as out:out.write(s)
if __name__=='__main__':make()

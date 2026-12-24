#!/usr/bin/env python3
"""Round 49. Launch from this directory with python3 -B run49.py."""
from core49 import *
import io
import zipfile
import subprocess
import tempfile

def interval(values):
    assert len(values)==REPS
    values.sort()
    return [values[i] for i in INDEX]

METRICS=('T','K','Te','Ke','Tq','Kq')
def cause(v,mode):
    lost=v.get(mode)
    return ('tag_'+lost[2]) if lost else v['reason'] or 'H'

def stats(rows):
    m=len(rows);B=rows[0]['B'];n=B*B
    def count(k):
        return dict(sorted(collections.Counter(cause(v,k) for v in rows).items()))
    sums={k:sum(v[k] for v in rows) for k in METRICS}
    ef=sum(((v['Te']-1)*28*n+v['loss'][1]) if v['loss'] else v['attempts'] for v in rows)
    out=dict(n=m,means={k:x/m for k,x in sums.items()},sums=sums,
             reasons=count('raw'),strict=count('loss'),quorum=count('qloss'),
             zero=sum(v['K']==0 for v in rows)/m,zero_e=sum(v['Ke']==0 for v in rows)/m,
             censored=count('raw').get('H',0)/m,censored_e=count('loss').get('H',0)/m,
             actual_actions=ef,bits=84*n,actions=28*n)
    out['per1000']=1000*sums['Ke']/sums['Te']
    out['per1000_q']=1000*sums['Kq']/sums['Tq']
    out['cost']=[x/sums['Ke'] if sums['Ke'] else None for x in (84*n*sums['Te'],28*n*sums['Te'],ef)]
    return out

def bootstrap(left,right,seed):
    # 24-bit fields sum without carries. Resample whole environments.
    names=('Te','Ke','Tq','Kq')
    def encode(group):
        z=0
        for v in group:
            for key in names:
                assert v[key]*N<1<<24
                z=(z<<24)+v[key]
        return z
    a=list(map(encode,left));b=list(map(encode,right))
    gen=random.Random(seed).random
    ds=[[] for _ in range(20)]
    for _ in range(REPS):
        x=sum(a[int(gen()*N)] for _ in range(N))
        y=sum(b[int(gen()*N)] for _ in range(N))
        for j in range(15,-1,-1):
            ds[j].append((y&16777215)-(x&16777215));x>>=24;y>>=24
        for j in range(4):
            ds[16+j].append(ds[j][-1]+ds[j+4][-1]+ds[j+8][-1]+ds[j+12][-1])
    out={'seed':seed}
    for i,s in enumerate(INPUTS+('all',)):
        out[s]={}
        for j,key in enumerate(names):
            total=sum(v[key] for rows in right for v in rows if s in (v['s'],'all'))
            total-=sum(v[key] for rows in left for v in rows if s in (v['s'],'all'))
            scale=N*(4 if i==4 else 1)
            out[s][key]=[q/scale for q in [total]+interval(ds[i*4+j])]
    return out

def summary(groups):
    stats_grid={};ci={}
    for p in LEVELS:
        for B in SIZES:
            sub=[groups[B,p,r] for r in range(size_for(p))]
            stats_grid['%d/%d'%(p,B)]={s:stats([v for g in sub for v in g if s in (v['s'],'all')])
                                       for s in INPUTS+('all',)}
        if p!=MAIN:continue
        for a,b in zip(SIZES,SIZES[1:]):
            seed=BOOT+10000*p+a*100+b
            ci['%d/%d-%d'%(p,a,b)]=bootstrap([groups[a,p,r] for r in range(N)],
                                              [groups[b,p,r] for r in range(N)],seed)
    return stats_grid,ci

def check_group(group):
    u=group[0];B=u['B'];M=14*B*B
    assert [v['s'] for v in group]==list(INPUTS)
    for v in group:
        p=v['ppm'];s=v['s'];r=v['r']
        assert (B,p,r)==(v['B'],u['ppm'],u['r'])
        assert v['H']==horizon(p) and v['seed']==environment_seed(B,p,r)
        assert 1<=v['Te']<=v['Tq']<=v['T']<=v['H']
        assert 0<=v['Ke']<=v['Kq']<=v['K']
        assert v['attempts']==(v['T']-1)*2*M+v['pos']
        assert v['reason'] or (v['T']==v['H'] and v['pos']==2*M)
        w,t,st=(unpack(v[a]) for a in ('state','tags','stamps'))
        assert len(w)==M and len(t)==2*M and len(st)==8*M and max(w)<64 and max(t)<8
        assert fingerprint(w+t+st)==v['digest']
        tags=struct.unpack('<%di'%(2*M),st)
        path=stream(s,max(len(v['events'])+3,max(tags)))
        expected=[word(state,j) for j,state in enumerate(path)]
        for i,g in enumerate(tags):
            shift=3*(i>=M)
            assert (t[i]==7)==(g>=0) and g>=-1
            if g>=0:assert ((w[i%M]^expected[g])>>shift)&7==0
        kk=[0,0,0]
        for j,(win,pos,side,h,val) in enumerate(v['events']):
            assert side==j%2 and h==j//2+1 and val==expected[h]
            if side==0 and h>1:
                kk[0]+=1
                for l,k in enumerate(('loss','qloss'),1):
                    kk[l]+=int(not v[k] or [win,pos]<v[k][:2])
        assert kk==[v['K'],v['Ke'],v['Kq']]
        if not p:
            for key in u:
                if key not in ('s','state','digest','events'):assert v[key]==u[key],key
            assert [a[:4] for a in v['events']]==[a[:4] for a in u['events']]
        if not v['joins'] and not u['joins'] and not v['changes'] and not u['changes'] and v['T']==u['T']:
            assert w==bytes(x^word(s,0) for x in unpack(u['state']))
    return True

def integrity(doc):
    # Exhaustive channel exchange and common phase shift at the physical
    # filter. The asymmetric NAND/feedback transform is checked separately.
    def swap(v):
        return ((v&7)<<3)|(v>>3) if v<64 else v
    lut=gates()
    for k,v in enumerate(lut):
        a,b,c=k>>12,(k>>6)&63,k&63
        assert swap(v)==lut[(swap(a)<<12)+(swap(b)<<6)+swap(c)]
        assert lut[k^(9*4161)]==(v^9 if v<64 else v)
    for s in INPUTS:
        for phase in (0,1):
            assert JOIN[word(s,phase)]==word(target(s),phase^1)
    def inspect(x):
        if isinstance(x,dict) and 'digest' in x:
            sig,w,t,st=(x[a] for a in ('digest','state','tags','stamps'))
        elif isinstance(x,list) and len(x)==11 and isinstance(x[7],str) and len(x[7])==64:
            sig,w,t,st=x[7:]
        elif isinstance(x,(list,dict)):
            return sum(inspect(z) for z in (x.values() if isinstance(x,dict) else x))
        else:return 0
        raw,valid,heights=unpack(w),unpack(t),unpack(st)
        assert len(valid)==2*len(raw) and len(heights)==8*len(raw)
        assert fingerprint(raw+valid+heights)==sig
        return 1
    return inspect(doc)

def independent_ci(doc):
    # Recheck pooled differences using plain lists and random.choices.
    groups={key(g[0]):g for g in doc['groups']}
    for p in LEVELS:
        if p!=MAIN:continue
        for a,b in zip(SIZES,SIZES[1:]):
            record=doc['ci']['%d/%d-%d'%(p,a,b)]
            rng=random.Random(record['seed'])
            data=[[tuple(sum(v[k] for v in groups[B,p,r]) for k in ('Te','Ke','Tq','Kq'))
                   for r in range(N)] for B in (a,b)]
            diffs=[[],[],[],[]]
            for _ in range(REPS):
                x,y=(rng.choices(rows,k=N) for rows in data)
                for j in range(4):
                    diffs[j].append((sum(v[j] for v in y)-sum(v[j] for v in x))/(4*N))
            for j,k in enumerate(('Te','Ke','Tq','Kq')):
                assert interval(diffs[j])==record['all'][k][1:]

def packed_json(x):
    return (json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode()

def atomic(path,data):
    tmp=path.with_name(path.name+'.part')
    tmp.write_bytes(data)
    tmp.replace(path)

def locked():
    assert Path.cwd().resolve()==HERE
    items=(HERE/'FREEZE.sha256').read_text().splitlines()
    assert [i.split('  ')[1] for i in items]==['core49.py','run49.py']
    for line in items:
        digest,name=line.split('  ')
        assert fingerprint((HERE/name).read_bytes())==digest,name
    return fingerprint((HERE/'FREEZE.sha256').read_bytes())

def contract():
    assert len(tasks())==1920 and len(set(tasks()))==1920
    seeds=[environment_seed(*t) for t in tasks()]
    both={z for s in seeds for z in (s,s+1)}
    assert len(both)==3840
    old={4927000000000+10**9*B+p*10000+2*r+i+shift
         for B in SIZES for p in (0,10000,10500,11000,12000,17000) for r in range(64)
         for i in (0,1) for shift in (0,50000000000,60000000000)}
    assert not (both & old)
    assert all(s>5000000000000 for s in both)
    return dict(freeze=locked(),base=ROOT,boot=BOOT,levels=list(LEVELS),sizes=list(SIZES),
                inputs=list(INPUTS),n=[size_for(p) for p in LEVELS],H=[horizon(p) for p in LEVELS],
                main=MAIN,reps=REPS,index=list(INDEX),family=['Te','Ke'],confidence=0.9875)

def decide(ci):
    lower={name+'/'+metric:ci[name]['all'][metric][1] for name in sorted(ci) for metric in ('Te','Ke')}
    assert len(lower)==4
    return {'lower':lower,'pass':all(v>0 for v in lower.values())}

def summary_doc(groups):
    assert set(groups)==set(tasks())
    for t in tasks():
        assert key(groups[t][0])==t
        check_group(groups[t])
    grid,ci=summary(groups)
    return dict(contract=contract(),grid=grid,ci=ci,decision=decide(ci),groups=[groups[t] for t in tasks()])

def load_matrix():
    doc=json.loads(OUT.read_bytes())
    assert doc['contract']==contract()
    assert [key(g[0]) for g in doc['groups']]==tasks()
    return doc

def sample():
    reg=contract()
    # Checkpoints are bound to this run and seed. A continuation never resamples.
    cache=HERE/'.samples49'
    cache.mkdir(exist_ok=True)
    def shard(t):
        return cache/('%s.%d.%d.%d'%(reg['freeze'],*t))
    todo=sorted((t for t in tasks() if not shard(t).exists()),key=lambda t:(t[2],t[1]!=MAIN,-t[0],t[1]))
    previous=completed=len(tasks())-len(todo)
    print('fixed',reg,'resume',previous,flush=True)
    if todo:
        with mp.get_context('spawn').Pool(POOL) as pool:
            for g in pool.imap_unordered(job,todo,chunksize=1):
                check_group(g)
                atomic(shard(key(g[0])),packed_json(g))
                completed+=1
                if completed%50==0:print('saved',completed,flush=True)
    groups={t:json.loads(shard(t).read_bytes()) for t in tasks()}
    assert contract()==reg
    atomic(OUT,packed_json(summary_doc(groups)))
    print('matrix complete',flush=True)

def audit_run():
    reg=contract()
    with mp.get_context('spawn').Pool(POOL) as pool:
        doc=deterministic(pool)
    doc['alignment']=alignment()
    doc['freeze']=reg['freeze']
    assert doc['small']['states']==2937 and doc['small']['edges']==6268 and not doc['small']['absorbing']
    assert locked()==doc['freeze']
    atomic(HERE/'audit.json',packed_json(doc))
    print('audit complete',integrity(doc),flush=True)

def verify():
    doc=load_matrix()
    groups={key(g[0]):g for g in doc['groups']}
    assert doc==summary_doc(groups)
    a=json.loads((HERE/'audit.json').read_bytes())
    assert a['freeze']==locked()
    assert a['small']==small() and len(a['holes'])==286
    assert a['truth']==truth() and a['ceiling']==ceiling()
    assert a['attacks']==[attacks(B) for B in SIZES]
    print('audit arrays',integrity(a),flush=True)
    independent_ci(doc)
    print('verified',len(groups),len(groups)*4,doc['decision'],flush=True)

def replay_sample():
    doc=load_matrix()
    sample=[v for g in doc['groups'] for v in g if v['ppm']==MAIN and v['r']==0]
    with mp.get_context('spawn').Pool(POOL) as pool:
        print('independent physical replay',pool.map(raw_reference,sample))

def blind_cases():
    cases=[]
    def add(B,s,holes,steps,kind):
        # kind stays here; only an opaque id is exported.
        ident=fingerprint(('AGY35/'+kind+'/'+str(len(cases))).encode())[:16]
        cases.append(dict(id=ident,B=B,s=s,holes=sorted(holes),steps=steps))
    for B in (2,6,10,14,16):
        M=14*B*B;D=2*M
        full=['range',0,D,1]
        order=[[],full]
        for s in INPUTS:
            if B==2:
                add(B,s,[],[[[],['range',0,D,2]],[[],['range',1,D,2]]]+[order]*5,'small')
                continue
            if B==16:
                for kind in ('flip','erase'):
                    for drop in range(-1,7):
                        f=[6*(M-B+j)+1 for j in range(7) if j!=drop and kind=='flip']
                        cut=[1+j for j in range(7) if j!=drop and kind=='erase']
                        add(B,s,cut,[[f,[0]]]+[order]*6,kind)
                continue
            add(B,s,[],[order]*9,'serial')
            add(B,s,[],[[[],['range',0,D,2]],[[],['range',0,D-2*B,1]],
                        [[],['range',D-2*B,D,2]],[[],['range',0,2*B,1]],
                        [[],['range',D-2*B+1,D,2]],order],'skew')
            for k in range(3):
                for drop in range(-1,B//2):
                    f=[6*(7*B*B+y)+1+3*k for y in range(B//2) if y!=drop and k<2]
                    cut=[(B-1)*B+y for y in range(B//2) if y!=drop and k==2]
                    add(B,s,cut,[[f,[0,1]]]+[order]*6,'edge')
            for side in (0,B-1):
                island=[1,B,B+1] if not side else [B-2,2*B-2,2*B-1]
                hold=[[],['except',D,2*side,2*side+1,D-2*B+2*side,D-2*B+2*side+1]]
                for laps in (3,6):
                    add(B,s,island,[hold]*laps+[[[],[2*side,2*side+1]]]+[order]*7,'isolated')
            for k in (-1,0,1,2,3):
                pins=fan(B)[0] if k<2 else fan(B)[0][:2]
                f=[] if k<0 else [6*j+1+3*(k%2) for j in pins]
                add(B,s,[],[[f,[]],[f,[0,1]],[[],['range',D-2*B,D,1]],order,order],'two')
            for ch in (0,1):
                for n in (2,len(fan(B)[0])//2+1):
                    f=[6*(M-B+j)+1+3*ch for j in range(n)]
                    add(B,s,[],[[f,[0,1]]]+[order]*6,'local')
            for r in (0,1):
                seed=environment_seed(B,MAIN,r)
                add(B,s,[],dict(seed=seed,ppm=MAIN,H=horizon(MAIN)),'random')
    cases.sort(key=lambda c:c['id'])
    assert len(set(c['id'] for c in cases))==len(cases)
    return cases

def decode_actions(a):
    if not a or type(a[0]) is int:return a
    if a[0]=='range':return range(*a[1:])
    assert a[0]=='except'
    return [i for i in range(a[1]) if i not in a[2:]]

def blind_frame(c):
    # Callback sees only post-commit state. The solver receives no frame or digest.
    out=[];B=c['B'];M=14*B*B
    def tap(t,pos,w,la,lb,ta,tb,side,h,k,ke,kq,why,loss,qloss,events):
        status=[None,'static_edge','static_plane','premature','alien_marker','delivery_edge','delivery_plane'].index(why)
        codes=[None,'parent','source','marker','edge','plane']
        def field(v):
            return [v[0],v[1],codes.index(v[2])] if v else [0]*3
        meta=[t,pos,side,h,k,ke,kq,status]+field(loss)+(loss[3:] if loss and loss[2]=='parent' else [0]*4)+field(qloss)+[len(events)]
        assert len(meta)==19
        for event in events:meta.extend(event)
        hashes=[fingerprint(raw) for raw in (w,la+lb,struct.pack('<%di'%(2*M),*(ta+tb)),struct.pack('<%di'%len(meta),*meta))]
        out.append(' '.join(map(str,[c['id'],len(out),t,pos,status,*hashes]))+'\n')
    steps=c['steps']
    if isinstance(steps,list):
        tape=[(f,decode_actions(a)) for f,a in steps]
        res=trial(B,0,0,c['s'],len(tape),c['holes'],tape,tap=tap)
    else:
        p=steps['ppm'];r=(steps['seed']-environment_seed(B,p,0))//2
        assert environment_seed(B,p,r)==steps['seed']
        res=trial(B,p,r,c['s'],steps['H'],tap=tap)
    return ''.join(out),res

def blind():
    locked()
    cases=blind_cases()
    payload={'SPEC.md':SPEC.encode(),'tapes.json':packed_json(cases),'verify_blind.py':CHECKER.encode()}
    payload['BLIND_MANIFEST.sha256']=''.join(fingerprint(buf)+'  '+k+'\n' for k,buf in payload.items()).encode()
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w') as z:
        for k,buf in payload.items():
            zi=zipfile.ZipInfo(k,(2020,1,1,0,0,0))
            zi.external_attr=0o100644<<16
            z.writestr(zi,buf,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    atomic(HERE/'AGY-blind.zip',buffer.getvalue())
    with zipfile.ZipFile(io.BytesIO(buffer.getvalue())) as z:
        assert z.namelist()==list(payload) and z.testzip() is None
        cases=json.loads(z.read('tapes.json'))
    participants=sorted(cases,key=lambda c:0 if isinstance(c['steps'],dict) else 1)
    with mp.get_context('spawn').Pool(POOL) as pool:
        reference=dict(zip((c['id'] for c in participants),pool.map(blind_frame,participants,chunksize=1)))
    frames=''.join(reference[c['id']][0] for c in cases).encode()
    atomic(HERE/'frames.sha256',frames)
    if OUT.exists():
        groups={key(g[0]):g for g in load_matrix()['groups']}
        for c in cases:
            if isinstance(c['steps'],dict):
                v=reference[c['id']][1]
                assert groups[key(v)][INPUTS.index(c['s'])]==v
    with tempfile.TemporaryDirectory(dir=HERE) as work:
        for k,buf in payload.items():(Path(work)/k).write_bytes(buf)
        subprocess.run([sys.executable,'-B',str(Path(work)/'verify_blind.py'),str(HERE/'frames.sha256')],check=True)
    assert locked()
    print('zip',fingerprint(buffer.getvalue()),'frames',fingerprint(frames))

SPEC="""# AGY 35 · 开边双通道端口独立重放规范

请自行实现重放器。返回 ASCII 文件 frames.sha256。输出检查器只检查结构，不判断任何摘要内容。文件内数值除另述外均为十进制，数组下标从零开始。

## 输入

按 BLIND_MANIFEST.sha256 验证三个文件字节。tapes.json 为按执行顺序排列的独立案例数组。id 为不透明标识，B 为方片边长，s 为两个字符组成的初态，holes 为永久缺席的物理格号。令 n=B²，M=14n，D=2M。steps 有两种无损磁带描述。

* 数组时逐窗取 [F,A]。F 依次列出翻位地址。A 为空或纯整数数组时为动作地址序列。["range",a,b,d] 为从 a 开始、步长 d、严格小于 b 的序列。["except",m,...] 为 0 到 m−1 升序去掉其后列出的所有地址。
* 对象时含 seed、ppm、H。逐例新建两条 Python 3.9+ 标准库 random.Random 整数种子流，翻位用 seed，动作用 seed+1。每条流跨窗连续，只调用 random()。共 H 窗，每窗置 j=−1，循环抽翻位流的 U，令 j 增加 1+int(math.log1p(−U)/math.log1p(−ppm/1000000))。若 j≥6M 则本窗 F 结束，越界抽数已消耗，否则将 j 追加到 F，继续循环。计算用 Python 双精度。A 由 D 次 int(U*D) 组成，U 取自动作流。有放回。每个案例从头开始，不沿用其他案例的流。

窗号 t 从 1 开始。位置 p=0 一次性处理全部 F，不在批内判定。随后按 A 的次序从 p=1 开始逐动作执行，包括被跳过的动作。动作地址与位置是两个量。初始位置为 (0,0)。

## 物理布局

槽号 i=xB+y，0≤x<14B，0≤y<B。令 x=ℓB+c，物理列 z 在 ℓ 为偶时取 c，奇时取 B−1−c，物理格号 zB+y。父截面起点 j=((x−1) mod (14B))B，余数非负。近邻父槽依次 j+y、j+max(0,y−1)、j+min(B−1,y+1)。当 x=0，另有宽邻域 J。按 0,−1,+1,−2,+2,…,−12,+12 的次序遍历偏移 δ，仅保留 0≤y+δ<B 的 j+y+δ，最多取前 13 个。缺席位置仍保留，计入分母。标记缺席与片外无针脚有别。

每槽含 A、B 两路三位字 u=q+2v+4e。q 为相位，v 为数据，e=1 表示缺席。对字 W=uA+8uB。另为每路记录三位有效掩码 L 和整字有符号代数 G。初始 W=2·int(s[0])+16·int(s[1])，L=7，G=0。holes 中物理格的全部槽额外置 W OR 36、两路 L=0、G=−1，永久不写，磁带不会翻动这些位。

位地址 6i+u 对 W[i] 异或 1 左移 u，清对应通道 L 的第 u mod 3 位，置该通道 G=−1。位翻回不复证。动作地址 2i+c 只写槽 i 的通道 c，0 为 A，1 为 B。一次动作读同一写前快照。G、L 和计分字段绝不参与物理门决策。

1. 分别收集近邻两路所有 e=0 的父字。若任一路为空，仅把被选通道 e 置 1 并清其证 L=0、G=−1。否则若任一路有分歧或两路唯一字的相位不同，不写也不改证。
2. 其余情况由两路唯一字组成候选 P。x=0 时还要求 J 中 W=P 的个数严格超过 |J|/2，未达到就不写不改证。普通段 x>0 不检查宽票。
3. 普通段写入 P 的被选路，并按近邻次序取该路第一张 G≥0 的父证，无则 G=−1。接头 x=0 取 P 的相位 q 和数据 a,b，置被选路 e=0、相位 1−q，数据在 A 时为 1−ab、在 B 时为 a。
4. 接头供证只遍历 J 中 W=P 的槽。令 low=h−2+side，从 low 和 low+1 中选与 q 同奇偶的整数 need（包括负数）。ha、hb 初始均为 −1。按 J 顺序，若 ha<0 或该槽 GA=need，则 ha 取 GA。hb 对 GB 同理。若 ha=hb=need 则结束遍历。B 写入的 G 为 ha≥0 时 ha+1，否则 −1。A 写入要求 ha≥0 且 ha=hb 且 low≤ha≤low+1，满足时 G=ha+1，否则 G=−1 并立即尝试锁存类型 1 的严格缺证，附加 [i,ha,hb,P]。
5. 步骤 3、4 的真实写入均置该路 L 为 G≥0 时 7、否则 0。同值重驱动也必须执行全部供证和缺证检查。未被选通道保持。

## 计分与终止

令初态 S(0)=s，按位将 S(h)=(a,b) 映射到 S(h+1)=(1−ab,a)。W(g)=9·(g mod 2)+2a+16b，其中 (a,b)=S(g)。截面为从某起点连续 B 个槽，面为连续 n 个槽。A=(0,7n)，D0=(3n,10n)，U=(5n,12n) 分别为入口、探针、警戒起点数组。多数一律为按原长度严格过半。双证 g 指同一槽 GA=GB=g。

初始化 side=0，h=1，K=Ke=Kq=C=0，严格缺证 E 与交付缺证 Q 均未锁存，事件列为空。锁存仅填空记录，永不覆盖。类型 1 只锁 E，类型 2…5 在 Q 为空时锁 Q 并尝试锁 E。记录当前 t,p,类型。只有 E 记录类型 1 时另存上述四个附加数。锁证不终止。

初始有 holes 时做一次完整判定。每窗批后即使 F 为空也完整判定。每次动作实际改变 W 且槽在两入口面上时只执行下列第 1 步，若在任一探针或警戒截面则完整判定，其他动作不判。每个位置至多一次，换侧后不重复。C 非零立即结束本例并保留终点。

1. 令 j=A[1−side]，i=A[side]，m=D0[side]，g=U[side]，src=h−1+side，old=W(src)，new=W(h)。j 截面 old 无多数置 C=1 并返回，随后 j 面 old 无多数置 C=2 并返回。
2. g 截面任一路的三位字等于 new 对应通道且占多数，置 C=3 并返回。
3. 依次取 z=0,1，若 z=1 且 side=0 且 h>1，则 top=h−1，否则 top=h。v0=W(top−1)，v1=W(top)。依次检查 D0[z] 和 U[z] 截面。若完整对字属于 {v0,v1} 的合计数过半，跳过该截面。否则若任一路中有单一在场字不等于 v0、v1 的对应路且自身过半，或存在单一双路均在场又同相的对字不等于 v0、v1 且自身过半，则置 C=4 并返回。
4. 若 m 截面 new 未过半，本次判定返回。若 j 截面或 j 面的双证 src 未过半，尝试锁类型 2。若 i 截面 new 未过半则置 C=5 并返回，随后若 i 面 new 未过半则置 C=6 并返回。
5. 若 m 截面没有一对双证 h，尝试锁类型 3。否则若 i 截面双证 h 未过半，尝试锁类型 4。否则若 i 面双证 h 未过半，尝试锁类型 5。
6. 追加 [t,p,side,h,new] 到事件列。若 side=1，则 side=0、h 加一。否则在 h>1 时 K 加一，且 E 未锁时 Ke 加一，Q 未锁时 Kq 加一。无论 h 取值如何，原 side=0 时最后均置 side=1。

## 帧序列和字节规范

每例按初始化判定后、每窗位置 0 判定后、该窗最后动作后或更早的终止位置输出帧。同一位置不重复，空动作窗只有位置 0。若 C 非零，输出该帧后立即停止该例，否则带耗尽停止。每例独立从帧号 0 递增。按 tapes.json 原顺序，输出每行九个字段，一个 ASCII 空格分隔，行末 LF，无标题、无空行。

id 帧号 t p C 物理摘要 掩码摘要 代数摘要 事务摘要

数字为十进制，无前导零。各摘要为 SHA-256 小写十六进制，不拼接前帧。物理字为 W 逐槽一个字节。掩码为全 A 再全 B，各自按槽号升序 L 一个字节。代数同序输出 G。代数及以下事务字段全用有符号 32 位小端补码，无填充。所有数组含永久缺席槽。

事务字节依次为 [t,p,side,h,K,Ke,Kq,C]，E 的 [窗,位置,类型]，E 的四个附加数，Q 的 [窗,位置,类型]，事件条数，再按时间顺序平铺此前全部五整数事件，含本帧追加的事件。未锁三元组和不适用附加数均填 0。无事件时正好 19 个整数。执行 python3 -B verify_blind.py frames.sha256 检查输出格式与实际行数。检查器不知道应当终止的位置。
"""
CHECKER=r'''#!/usr/bin/env python3
"""Structural checker only. No expected simulation outputs."""
import hashlib,json,re,sys
from pathlib import Path
base=Path(__file__).resolve().parent
def require(ok,why):
    if not ok:raise SystemExit(str(why))
for row in (base/'BLIND_MANIFEST.sha256').read_text().splitlines():
    digest,name=row.split('  ')
    require(name in ('SPEC.md','tapes.json','verify_blind.py') and
            hashlib.sha256((base/name).read_bytes()).hexdigest()==digest,name)
cases=json.loads((base/'tapes.json').read_bytes())
require(len(sys.argv)==2,'usage: python3 -B verify_blind.py frames.sha256')
fp=open(sys.argv[1],'rb')
total=0
for c in cases:
    i=0
    def read(t,pos,partial=False):
        global i,total
        total+=1
        line=fp.readline()
        require(line.endswith(b'\n'),total)
        f=line[:-1].split(b' ')
        require(len(f)==9 and all(re.fullmatch(b'[0-9a-f]{64}',s) for s in f[5:]),total)
        require(f[:3]==[c['id'].encode(),str(i).encode(),str(t).encode()],total)
        require(re.fullmatch(b'0|[1-9][0-9]*',f[3]) and re.fullmatch(b'[0-6]',f[4]),total)
        j,stop=int(f[3]),int(f[4])
        require((j==pos) or (partial and stop and 0<j<pos),total)
        i+=1
        return stop
    if read(0,0):continue
    steps=c['steps']
    for t in range(1,1+(steps['H'] if isinstance(steps,dict) else len(steps))):
        if read(t,0):break
        if isinstance(steps,dict):n=28*c['B']**2
        else:
            a=steps[t-1][1]
            if a and a[0]=='range':n=len(range(*a[1:]))
            elif a and a[0]=='except':n=a[1]-len(a[2:])
            else:n=len(a)
        if n and read(t,n,True):break
require(not fp.read(1),'extra output')
print('cases',len(cases),'frames',total)
'''

if __name__=='__main__':
    command=sys.argv[1] if len(sys.argv)>1 else 'all'
    if command=='all':
        sample()
        audit_run()
        verify()
        blind()
    elif command=='sample':sample()
    elif command=='audit':audit_run()
    elif command=='verify':verify()
    elif command=='blind':blind()
    elif command=='reference':replay_sample()
    elif command=='contract':print(contract())
    elif command=='one':
        B,p,r=map(int,sys.argv[2:5])
        assert (B,p,r) in tasks() and sys.argv[5] in INPUTS
        print(packed_json(trial(B,p,r,sys.argv[5],horizon(p))).decode())
    else:raise SystemExit('all | sample | audit | verify | reference | blind | contract | one B ppm r 00')

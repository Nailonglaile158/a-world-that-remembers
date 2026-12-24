#!/usr/bin/env python3
"""R50 scout. Adapted from kcap_exam.py. Fixed 25-cycle external audit. Standard Python 3.9+, optional C99."""
import argparse, base64, collections, concurrent.futures, hashlib, json, math, os
from pathlib import Path
import random, subprocess, sys, tempfile, time, zlib
ROOT=Path(__file__).resolve().parent
if Path.cwd()!=ROOT or sys.version_info<(3,9) or not __debug__:
    raise SystemExit('Use Python 3.9+ without -O from the script directory.')
RESULT=Path('r50_results.json')
PREREG="""# R50 Scout v1 固定合同
探索仅用另带小样本，正式只跑 p=12000 ppm。S 与同行消融 N(5B) 各 B=6,10,14,18，r=0..63，00,01,10,11 共享环境带前缀。双读口独立停，不增删或择优。保留所有反例。
14层开边同侧折返。每层槽原子写十位，低六位 qA,a,eA,qB,b,eB，高四位 a,a,b,b。初值同输入，q=e=0。每槽服务率1，每位独立率p，D=14B²。任一 e 为1视为整对空，否则相位不合或三线数据不合为冲突。
直接父为上一截面同行、上下邻行，边界截断。父全空则置双空，非空父中冲突或字不同则等，其余复制完整字。由末层折回首层时另查倒数第二截面同行，非空须有效且同字，再翻相并输出(1-ab,a)。5B只删普通段上下两线。
SplitMix64 同 KCAP。主种子 500000000000+10000×ppm+1000B+10r，偏移0,1,2,3依次为位号、动作、类别、时间。每事件先抽 Exp(D(1+10p))，再以 10p/(1+10p) 均匀单翻，否则均匀单槽动作。T=动作数/D，记录指数时间和。
P2s取层0,7首列，P3s取层3,10首列，逐变化只看原始低六位，前相位初始0。每路各自非空新相位达 ceil(3B/4) 时双路各表决，沿后依次判 order、tie、data。西1东1西2东2，首西启动，后续正确西沿计圈。满25即KCAP，连续1024D动作无正确沿 timeout，末判 H_safe=65536D 动作。四类故障数/总K，零分母未定义。仅 data 终点同一错误完整低六位字覆盖全宽至少75%计一致错字。
环境四输入等权。每段 Random(500000000+10×ppm+100×小B+大B)，先小后大各抽64个 int(64U)，两口共用。20000次大减小，逐项95%百分位零基[499,19499]，报K、T、满圈率。S两口三段K和满圈率下限均须严格正，故障/圈及一致错字数均严格递减。N两口全零圈，全部无安全截止。
确定性分列 R49 严格多数事务与物理吸收，不能用75%口失联等同停机。纯擦除按永久整格，纯数据按单根数据位瞬翻，另查每次实际西门是否用错数据，单独给未标记卡在场旧值的最小停机伤。验真值、任意无噪调度、逐伤撤销、B18连续八伤。另报75%口弱点与旧即时血统边界。不认有限遍超时为物理吸收。
多数事务纯擦除和纯数据最小伤须四档严格增长且末档>7，八连伤须能推进。以上确定性与全部随机目标齐备为探路PASS，卡死另列不作硬门槛。若无噪逻辑失败或无任一口K点估计三段增长，或消融未全零则FAIL，其他PARTIAL。探路不等于冻结。
"""
def sha(x):return hashlib.sha256(x).hexdigest()
LOCK="b24a9720cff28ba59017f1f4014c525722942a37537381e93de46f4c84a3f172"
assert sha(PREREG.encode())==LOCK
P=(12000,)
INPUT=('00','01','10','11')
READERS=('P2s','P3s')
def seed(group,ppm,B,r):
    return 500000000000+ppm*10000+B*1000+10*r
def bseed(group,ppm,a,b):return 500000000+ppm*10+100*a+b
def sizes(group):return (6,10,14,18)
def H(group):return 65536
def matrix(group,ppms):
    return [(group,p,b,r) for p in ppms for b in sizes(group) for r in range(64)]

# Adapted from the prior black-box simulator. Four independent arrays can
# consume a common sequence of randomly timed events in a single pass.
C=r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#include <assert.h>
typedef uint64_t U;
typedef unsigned char Byte;
static inline U mix(U x){
 x=(x^(x>>30))*UINT64_C(0xbf58476d1ce4e5b9);
 x=(x^(x>>27))*UINT64_C(0x94d049bb133111eb);
 return x^(x>>31);
}
static inline double rnd(U *x){
 *x+=UINT64_C(0x9e3779b97f4a7c15);
 return (mix(*x)>>11)*0x1p-53;
}

#define NS 2
#define CAP 52
typedef uint16_t Word;
static Word *board[4],canon[64],west[64];
static int B,M,D,(*nbr)[4],*port,start[4],end;
static Byte decode[1024],gate[1<<18];
static void gates(void){
 for(int i=0;i<64;i++){
   int a=i/2%2,b=i/16%2;
   canon[i]=i+192*a+768*b;
 }
 for(int i=0;i<64;i++){
   int a=i/2%2,b=i/16%2;
   west[i]=canon[9*(1-i%2)+2*(1-a*b)+16*a];
 }
 for(int i=0;i<1024;i++){
    int j=i&63;
    decode[i]= (i&36)?36: i!=canon[j] || ((j^(j>>3))&1)?63:j;
 }
 for(int ix=0;ix<262144;ix++){
   int v=36;
   for(int k=0;k<3;k++){
     int u=(ix>>(6*k))&63;
     if(u!=36)v=(v==36||v==u)?u:63;
   }
   gate[ix]=v;
 }
}
static void layout(int dead,int H){
 M=14*B*B;D=M;end=H*D;
 nbr=malloc(sizeof(*nbr)*M);port=malloc(sizeof(int)*M);
 for(int j=0;j<4;j++){
   start[j]=(7*(j%2)+3*(j/2))*B*B;
   board[j]=malloc(M*sizeof(Word));
 }
 for(int i=0;i<M;i++){
    int y=i%B,a=(i+M-B)%M,spread=(!dead || i<B);
    nbr[i][0]=a;nbr[i][1]=a-(spread&&y>0);nbr[i][2]=a+(spread&&y+1<B);
    nbr[i][3]=i<B?a-B:-1;
    port[i]=-1;
    for(int j=0;j<4;j++)if(i>=start[j]&&i<start[j]+B)port[i]=j;
 }
}
static inline int change(Word *w,int i){
 int *t=nbr[i],old=w[i],v=gate[(decode[w[t[0]]]<<12)|(decode[w[t[1]]]<<6)|decode[w[t[2]]]];
 if(v==63)return -1;
 if(v==36)v=old|36;
 else if(t[3]>=0){
    int u=decode[w[t[3]]];
    if(u!=36&&u!=v)return -1;
    v=west[v];
 }else v=canon[v];
 if(v==old)return -1;
 w[i]=v;return i;
}
typedef struct {int a,f,z,q,l,r,x,y,out;Byte *raw;} Event;
typedef struct {int prev[2],limit;} Reader;
typedef struct {
 int last,side,h,k,input,level,cnt,act,flips,changes;
 const char *why;double clock;Event stream[CAP];Word *final;
} Score;
static Reader readers[4][NS];
static Score scores[4][NS];
static int A,F,changes[4],left;
static double clocktime;
static inline int emit(Reader *r,const Word *row,int z,Event *e){
 int q=1-r->prev[z],l=0,b=0,x=0,y=0;
 for(int j=0;j<B;j++){
    int u=row[j];
    if((u&5)==q){l++;x+=(u>>1)&1;}
    if(((u>>3)&5)==q){b++;y+=(u>>4)&1;}
 }
 if(l<r->limit||b<r->limit)return 0;
 int tie=(x*2==l||y*2==b);

 r->prev[z]=q;
 e->q=q;e->z=z;e->l=l;e->r=b;e->x=x;e->y=y;
 e->out=tie?-1:2*(x*2>l)+(y*2>b);
 e->raw=malloc(B);for(int i=0;i<B;i++)e->raw[i]=row[i]&63;return 1;
}
static void stop(int u,Score *s,const char *why){
 s->act=A;s->flips=F;s->changes=changes[u];s->clock=clocktime;
 s->why=why;s->final=malloc(2*M);memcpy(s->final,board[u],2*M);left--;
}
static void grade(int u,Score *s,Event *e){
 e->a=A;e->f=F;
 assert(s->cnt<CAP);s->stream[s->cnt++]=*e;
 if(e->z!=s->side){stop(u,s,"order");return;}
 if(e->out<0){stop(u,s,"tie");return;}
 // The reference is computed only after emission.
 if(!s->side){
    int x=s->input>>1,y=s->input&1;
    s->level=2*(1-x*y)+x;
 }
 if(e->out!=s->level){stop(u,s,"data");return;}
 if(s->side){s->input=s->level;s->h++;}
 else if(s->h>1)s->k++;
 s->side^=1;s->last=A;
 if(s->k==25)stop(u,s,"KCAP");
}
static inline void observe(int u,int j){
 int m=j/2;Score *s=&scores[u][m];
 if(s->why)return;
 Event e={0};
 if(emit(&readers[u][m],board[u]+start[j],j&1,&e))grade(u,s,&e);
}
static void hex(const Byte *p,int n){
 static const char *digits="0123456789abcdef";
 for(int i=0;i<n;i++){putchar(digits[p[i]/16]);putchar(digits[p[i]%16]);}
}
static void report(int input){
 printf("{\"input\":\"%d%d\",\"runs\":[",input/2,input%2);
 for(int i=0;i<NS;i++){
    Score *s=scores[input]+i;
    printf("%s{\"act\":%d,\"flips\":%d,\"changes\":%d,\"clock\":%.9f,\"K\":%d,\"why\":\"%s\",\"events\":[",
      i?",":"",s->act,s->flips,s->changes,s->clock,s->k,s->why);
    for(int j=0;j<s->cnt;j++){
      Event *e=s->stream+j;
      printf("%s[%d,%d,%d,%d,%d,%d,%d,%d,%d,\"",j?",":"",e->a,e->f,e->z,e->q,e->l,e->r,e->x,e->y,e->out);
      hex(e->raw,B);printf("\"]");
    }
    printf("],\"raw\":\"");for(int n=0;n<M;n++){Byte t[2]={s->final[n]&255,s->final[n]>>8};hex(t,2);}printf("\"}");
 }
 printf("]}\n");
}
static void run(U seed,int ppm,int single,int trace){
 U flips=mix(seed),actions=mix(seed+1),choice=mix(seed+2),dt=mix(seed+3);
 double ratio=(10*ppm)/1000000.0,prob=ratio/(1+ratio),rate=D*(1+ratio);
 int first=single<0?0:single,limit=single<0?4:single+1;
 memset(readers,0,sizeof readers);memset(scores,0,sizeof scores);
 A=F=0;clocktime=0;left=NS*(limit-first);int next=1024*D;
 for(int u=first;u<limit;u++){
    for(int i=0;i<M;i++)board[u][i]=canon[2*(u>>1)+16*(u&1)];
    for(int j=0;j<NS;j++){
       scores[u][j].input=u;scores[u][j].h=1;
       readers[u][j].limit=(3*B+3)/4;
    }
 }
 while(A<end && left){
   clocktime-=log1p(-rnd(&dt))/rate;
   int hit=rnd(&choice)<prob;
   int f;
   if(hit){f=(int)(rnd(&flips)*(10*M));F++;}
   else{f=(int)(rnd(&actions)*D);A++;}
   for(int u=first;u<limit;u++){
      if(scores[u][0].why&&scores[u][1].why)continue;
      int i;
      if(hit){i=f/10;board[u][i]^=1<<(f%10);}
      else{i=change(board[u],f);changes[u]+=i>=0;}
      if(i>=0 && port[i]>=0)observe(u,port[i]);
      if(trace)printf("%d %d %d %d\n",hit,f,i,board[u][hit?f/10:f]);
   }
   if(A==next){
      next=end+1;
      for(int u=first;u<limit;u++)for(int j=0;j<NS;j++)if(!scores[u][j].why){
         int due=scores[u][j].last+1024*D;
         if(due<=A)stop(u,&scores[u][j],"timeout");else if(due<next)next=due;
      }
   }
   if(trace && A+F==trace)break;
 }
 for(int u=first;u<limit;u++){
    for(int j=0;j<NS;j++)if(!scores[u][j].why)stop(u,&scores[u][j],trace?"prefix":"H_safe");
    report(u);
 }
}
int main(int argc,char **argv){
 gates();
 if(argc==1){fwrite(gate,1,sizeof gate,stdout);fwrite(decode,1,sizeof decode,stdout);return 0;}
 assert(argc==8);
 B=atoi(argv[1]);layout(atoi(argv[5]),atoi(argv[2]));
 run(strtoull(argv[4],NULL,10),atoi(argv[3]),atoi(argv[6]),atoi(argv[7]));
 return 0;
}
"""
def traced_source():
    # Instrument the original C kernel solely at the optional trace print.
    pat=r'if(trace)printf("%d %d %d %d\n",hit,f,i,board[u][hit?f/10:f]);'
    assert C.count(pat)==1
    return C.replace(pat,r'if(trace)printf("%d %d %d %d %a\n",hit,f,i,board[u][hit?f/10:f],clocktime);')
def build(folder):
    exe=Path(folder)/'engine'
    subprocess.run(['cc','-O3','-std=c99','-Wall','-Wextra','-x','c','-','-lm','-o',str(exe)],
        input=traced_source().encode(),check=True,env=dict(os.environ,TMPDIR=str(ROOT),CLANG_MODULE_CACHE_PATH=str(Path(folder)/'cache')))
    return exe
def pack(w):return base64.b64encode(zlib.compress(w,6)).decode()
def unpack(s):return zlib.decompress(base64.b64decode(s,validate=True))
def group_info(arg):
    g,p,b,r=arg
    return dict(group=g,ppm=p,B=b,r=r,H=H(g),seed=seed(*arg))
def trace_entry(line):
    a,b,c,d,t=line.split()
    return int(a),int(b),int(c),int(d),float.fromhex(t.decode())
def fast(exe,arg,s=None,trace=0):
    g,p,b,r=arg
    params=[b,H(g),p,seed(*arg),int(g=='N'),-1 if s is None else INPUT.index(s),trace]
    assert not trace or s in INPUT
    lines=iter(subprocess.check_output([str(exe),*map(str,params)]).splitlines())
    result=[]
    for label in INPUT if s is None else (s,):
        record=[trace_entry(next(lines)) for _ in range(trace)]
        x=json.loads(next(lines))
        assert x['input']==label
        for v in x['runs']:
            v['raw']=pack(bytes.fromhex(v['raw']))
            v['T']=v['act']/(14*b*b)
        if trace:x['trace']=record
        result.append(x)
    assert not list(lines)
    return result
def simulate(job):
    arg,exe=job
    rows=fast(exe,arg) if exe else [scalar(arg,i) for i in INPUT]
    return dict(**group_info(arg),rows=rows)

FAILURES=('order','tie','data','timeout')
def wrong_word(v,B):
    if v['why']!='data':return False
    e=v['events'][-1];obs=e[8]
    code=9*e[3]+2*(obs//2)+16*(obs%2)
    return 4*bytes.fromhex(e[9]).count(code)>=3*B
def stats(gs):
    B=gs[0]['B'];out={}
    for j,m in enumerate(READERS):
        vs=[x['runs'][j] for g in gs for x in g['rows']]
        assert len(vs)==256
        counts=collections.Counter(v['why'] for v in vs)
        f=sum(counts[k] for k in FAILURES)
        n=sum(v['K'] for v in vs);acts=sum(v['act'] for v in vs)
        out[m]=dict(T=acts/(14*B*B*256),K=n/256,S=counts['KCAP']/256,totalK=n,
                failures=f,fail_per_K=f/n if n else None,
                wrong75=sum(wrong_word(v,B) for v in vs),
                why={k:counts[k] for k in ('KCAP',*FAILURES,'H_safe')},
                zero=sum(v['K']==0 for v in vs),maxK=max(v['K'] for v in vs),
                nonzero_env=sum(any(x['runs'][j]['K'] for x in g['rows']) for g in gs),
                attempts=acts,flips=sum(v['flips'] for v in vs),
                inputs={s:[sum(v['K'] for v in vs[i::4])/64,
                           sum(v['act'] for v in vs[i::4])/(64*14*B*B),
                           sum(v['why']=='KCAP' for v in vs[i::4])/64] for i,s in enumerate(INPUT)})
    return out
def CI(left,right,rs):
    unit=math.lcm(14*left[0]['B']**2,14*right[0]['B']**2)
    def enc(g):
        scale=unit//(14*g['B']**2);data=[]
        for j in range(2):
            vs=[x['runs'][j] for x in g['rows']]
            data.extend([sum(v['K'] for v in vs),sum(v['act'] for v in vs)*scale,
                         sum(v['why']=='KCAP' for v in vs)])
        assert max(data)*64<1<<47
        return sum(n<<(48*i) for i,n in enumerate(data))
    a=list(map(enc,left));b=list(map(enc,right))
    assert len(a)==len(b)==64
    bias=sum(1<<(48*i+47) for i in range(6))
    choose=random.Random(rs).choices
    draws=[bias-sum(choose(a,k=64))+sum(choose(b,k=64)) for _ in range(20000)]
    result=dict(seed=rs,unit=unit)
    for i in range(6):
        def get(v):return ((v>>(48*i))&((1<<48)-1))-(1<<47)
        vals=sorted(map(get,draws));den=256*(unit if i%3==1 else 1)
        result.setdefault(READERS[i//3],{})['KTS'[i%3]]=[v/den for v in
            (get(bias-sum(a)+sum(b)),vals[499],vals[19499])]
    return result
def summary(group,ppms,groups):
    summary={}
    for ppm in ppms:
        bs=sizes(group)
        blocks={b:[x for x in groups if x['ppm']==ppm and x['group']==group and x['B']==b] for b in bs}
        for gs in blocks.values():assert [x['r'] for x in gs]==list(range(64))
        grid={str(b):stats(v) for b,v in blocks.items()}
        ci={f'{a}-{b}':CI(blocks[a],blocks[b],bseed(group,ppm,a,b)) for a,b in zip(bs,bs[1:])}
        summary[str(ppm)]=dict(grid=grid,ci=ci)
    return summary
def verdict(scan,negative):
    tests={}
    s,n=scan['12000'],negative['12000']
    for m in READERS:
        cells=[v[m] for v in s['grid'].values()]
        def falling(key):
            return all(x[key]!=None and y[key]!=None and x[key]>y[key] for x,y in zip(cells,cells[1:]))
        tests[m]=dict(K=all(v[m]['K'][1]>0 for v in s['ci'].values()),
                      S=all(v[m]['S'][1]>0 for v in s['ci'].values()),
                      point=all(v[m]['K'][0]>0 for v in s['ci'].values()),
                      rates=falling('fail_per_K'),wrong75=falling('wrong75'),
                      N=all(v[m]['zero']==256 for v in n['grid'].values()),
                      safe=not any(v[m]['why']['H_safe'] for tab in (n,s) for v in tab['grid'].values()))
    label='PASS' if all(all(t.values()) for t in tests.values()) else 'PARTIAL'
    if not all(t['N'] for t in tests.values()) or not any(t['point'] for t in tests.values()):label='FAIL'
    return dict(label=label,outcomes=tests)

MASK=(1<<64)-1
def mix(x):
    x=((x^(x>>30))*0xbf58476d1ce4e5b9)&MASK
    x=((x^(x>>27))*0x94d049bb133111eb)&MASK
    return x^(x>>31)
def numbers(s):
    x=mix(s)
    while True:
        x=(x+0x9e3779b97f4a7c15)&MASK
        yield (mix(x)>>11)*2.0**-53
def physical_nand(w):
    a,b=w//2%2,w//16%2
    return 9*(1-w%2)+2*(1-a*b)+16*a
def encode(u):
    return u+192*(u>>1&1)+768*(u>>4&1)
def decode(u):
    if u&36:return 36
    if u!=encode(u%64) or u%2!=u//8%2:return 63
    return u%64
def agree(a,b,c):
    live={a,b,c}-{36}
    return 36 if not live else live.pop() if len(live)==1 else 63
def table():
    return bytes(agree(i//4096,i//64%64,i%64) for i in range(64**3))+bytes(map(decode,range(1024)))
def wiring(B,dead=False):
    M=14*B*B
    for i in range(M):
        x,y=divmod(i,B);base=((x-1)%(14*B))*B
        rows=(y,) if dead and x else tuple(j for j in (y,y-1,y+1) if 0<=j<B)
        yield tuple(base+j for j in rows),None if x else base-B+y
def update(w,site,pins):
    direct,guard=pins
    vals={decode(w[i]) for i in direct}-{36}
    if not vals:return w[site]|36
    if len(vals)>1 or 63 in vals:return w[site]
    v=vals.pop()
    if guard is not None:
        if decode(w[guard]) not in (36,v):return w[site]
        v=physical_nand(v)
    return encode(v)
def serialize(w):
    return b''.join(i.to_bytes(2,'little') for i in w)
def strip(raw,q):
    votes=[]
    for d in (0,3):
        participants=[(a>>d)%8 for a in raw if (a>>d)%8<4 and (a>>d)%2==q]
        votes.append((len(participants),sum(v//2 for v in participants)))
    (l,x),(b,y)=votes
    return l,b,x,y
def observe(raw,prev,z,limit):
    q=1-prev[z]
    l,b,x,y=strip(raw,q)
    if min(l,b)<limit:return None
    tie=2*x==l or 2*y==b
    prev[z]=q
    value=-1 if tie else (2*int(2*x>l)+int(2*y>b))
    return [z,q,l,b,x,y,value,raw.hex()]
def ideal(s,j):
    # Scorer only. The sample has already been emitted.
    for _ in range(j//2+1):
        s={'00':'10','01':'10','10':'11','11':'01'}[s]
    return int(s,2)
def fault(s,j,e):
    if e[2]!=j%2:return 'order'
    if e[8]<0:return 'tie'
    if e[8]!=ideal(s,j):return 'data'
def scalar(arg,s,trace=0,stream=None):
    group,ppm,B,r=arg
    D=14*B**2;M=D

    rng=[numbers(seed(*arg)+k).__next__ for k in range(4)]
    noise,action,kind,dt=rng;ratio=10*ppm/1e6
    rate=D*(1+ratio);chance=ratio/(1+ratio)
    parents=list(wiring(B,group=="N"))
    cuts=[l*B*B for l in (0,7,3,10)]
    view={i+y:j for j,i in enumerate(cuts) for y in range(B)}
    w=[encode(2*int(s[0])+16*int(s[1]))]*M
    prev=[[0,0] for _ in READERS]
    last=[0]*2
    runs=[dict(events=[],K=0) for _ in READERS]
    active={0,1};lines=[]
    A=F=changed=0;t=0.;end=H(group)*D;due=1024*D
    def stop(j,why):
        active.remove(j)
        runs[j].update(act=A,T=A/D,flips=F,changes=changed,clock=round(t,9),why=why,raw=pack(serialize(w)))
    while A<end and active:
        t-=math.log1p(-dt())/rate
        hit=kind()<chance
        if hit:
            f=int(noise()*(10*M));site,u=divmod(f,10)
            F+=1;w[site]^=1<<u;i=site
        else:
            site=f=int(action()*D);A+=1
            old=w[site];new=update(w,site,parents[site])
            i=-1
            if new!=old:
                w[site]=new;changed+=1;i=site
        if i in view:
            k=view[i];z=k%2;offset=cuts[k]
            raw=bytes(u%64 for u in w[offset:offset+B])
            j=k//2
            if j in active:
                evt=observe(raw,prev[j],z,math.ceil(.75*B))
                if evt:
                    v=runs[j];e=[A,F,*evt];idx=len(v['events']);v['events'].append(e)
                    why=fault(s,idx,e)
                    if why:stop(j,why)
                    else:
                        if idx>0 and not idx%2:v['K']+=1
                        last[j]=A
                        if v['K']==25:stop(j,'KCAP')
        if A>=due:
            for j in list(active):
                if A-last[j]>=1024*D:stop(j,'timeout')
            due=min((last[j]+1024*D for j in active),default=end+1)
        if stream is not None:
            assert trace_entry(next(stream))==(int(hit),f,i,w[site],t), (arg,s,A,F)
        if trace:
            lines.append((int(hit),f,i,w[site],t))
            if A+F==trace:break
    for j in list(active):stop(j,'prefix' if trace else 'H_safe')
    row=dict(input=s,runs=runs)
    if trace:row['trace']=lines
    return row
def same(x,y):
    assert x['input']==y['input'] and x.get('trace')==y.get('trace')
    assert len(x['runs'])==len(y['runs'])==2
    for m,a,b in zip(READERS,x['runs'],y['runs']):
        assert a.keys()==b.keys()
        for k in a:
            if k=='clock':assert abs(a[k]-b[k])<1e-6
            elif k=='raw':assert unpack(a[k])==unpack(b[k])
            else:assert a[k]==b[k],(m,k,str(a[k])[:100],str(b[k])[:100])

def full_cross(exe,arg,s):
    g,p,b,r=arg
    args=[b,H(g),p,seed(*arg),int(g=='N'),INPUT.index(s),-1]
    with subprocess.Popen([str(exe),*map(str,args)],stdout=subprocess.PIPE) as proc:
        try:
            y=scalar(arg,s,stream=proc.stdout)
            x=json.loads(next(proc.stdout))
            for v in x['runs']:
                v['raw']=pack(bytes.fromhex(v['raw']))
                v['T']=v['act']/(14*b*b)
            assert not proc.stdout.read() and proc.wait()==0
            same(x,y)
            return x
        except BaseException:
            proc.kill()
            raise
def cross(exe,groups):
    lut=table()
    assert subprocess.check_output([str(exe)])==lut
    records={}
    for arg in groups:
        if arg[-1]:continue
        dig=hashlib.sha256()
        for s in INPUT:
            x=fast(exe,arg,s,4096)[0]
            y=scalar(arg,s,trace=4096)
            same(x,y)
            dig.update(json.dumps(y['trace'],separators=(',',':')).encode())
        records['%s/%d/%d'%arg[:3]]=dig.hexdigest()
    return dict(gate=sha(lut),prefix=records,events=len(records)*4*4096)

def reference_ci(groups,group,ppm,a,b,expected):
    # Independent, non-packed computation for verify; generate explicit
    # environment indices and sum columns separately.
    lattice=math.lcm(14*a*a,14*b*b)
    def data(B):
        mat=[]
        for g in groups:
            if (g['group'],g['ppm'],g['B'])!=(group,ppm,B):continue
            line=[]
            for j in range(2):
                obs=[row['runs'][j] for row in g['rows']]
                line.extend([sum(v['K'] for v in obs),sum(v['act'] for v in obs)*(lattice//(14*B*B)),
                    sum(v['K']==25 for v in obs)])
            mat.append(line)
        return list(zip(*mat))
    u=data(a);v=data(b);dist=[[] for _ in range(6)]
    gen=random.Random(expected['seed']).random
    for _ in range(20000):
        i=[int(gen()*64) for _ in range(64)];j=[int(gen()*64) for _ in range(64)]
        for x,y,h in zip(u,v,dist):
            h.append(sum(map(y.__getitem__,j))-sum(map(x.__getitem__,i)))
    for index,h in enumerate(dist):
        h.sort()
        den=256*(lattice if index%3==1 else 1)
        vals=[(sum(v[index])-sum(u[index]))/den,h[499]/den,h[19499]/den]
        assert vals==expected[READERS[index//3]]['KTS'[index%3]]

def verify_row(g,row):
    s=row['input'];B=g['B'];D=14*B*B;end=D*g['H']
    assert len(row['runs'])==2
    done={}
    for j,v in enumerate(row['runs']):
        assert 0<=v['changes']<=v['act']<=end and v['flips']>=0 and v['clock']>0
        assert v['T']==v['act']/D and 0<=v['K']<=25
        raw=unpack(v['raw'])
        assert len(raw)==2*D and max(raw[1::2])<4
        key=v['act'],v['flips']
        assert done.setdefault(key,raw)==raw
        a=f=ok=0;bad=None
        prev=[0,0]
        for idx,e in enumerate(v['events']):
            assert bad is None and idx<51 and a<=e[0]<=v['act'] and f<=e[1]<=v['flips'] and a+f<e[0]+e[1]
            assert e[0]-a<=1024*D
            a,f=e[:2];u=bytes.fromhex(e[9])
            assert len(u)==B and max(u)<64
            assert observe(u,prev,e[2],math.ceil(.75*B))==e[2:]
            bad=fault(s,idx,e)
            if not bad:ok+=1
            if (a,f)==key:
                pos=(e[2]*7+3*j)*B*B
                assert bytes(x%64 for x in raw[2*pos:2*(pos+B):2])==u
        if bad:assert v['why']==bad and (a,f)==key
        elif ok==51:assert v['why']=='KCAP' and (a,f)==key
        elif v['why']=='timeout':assert v['act']==a+1024*D
        else:assert v['why']=='H_safe' and v['act']==end and end-a<1024*D
        assert v['K']==max(0,(ok-1)//2)
def verify(doc):
    assert doc['prereg']==PREREG and doc['lock']==LOCK and doc['readers']==list(READERS)
    args=matrix('S',P);groups=doc['groups']
    scan=summary('S',P,groups)
    args+=matrix("N",P)
    neg=summary("N",P,groups)
    assert scan==doc["S"] and neg==doc["N"] and doc["verdict"]==verdict(scan,neg)
    assert doc["engine"]==sha(C.encode())
    assert doc["deterministic"]==deterministic()
    assert len(groups)==len(args)
    for arg,g in zip(args,groups):
        assert {k:v for k,v in g.items() if k!='rows'}==group_info(arg)
        assert [x['input'] for x in g['rows']]==list(INPUT)
        for row in g['rows']:verify_row(g,row)
    if 'cross' in doc:
        assert doc['cross']['gate']==sha(table())
        assert len(doc['cross']['prefix'])==len(args)//64
        assert doc['cross']['events']==len(args)//64*4*4096
    for group in ('S','N'):
        for p,part in doc[group].items():
            for label,result in part['ci'].items():
                a,b=map(int,label.split('-'))
                reference_ci(groups,group,int(p),a,b,result)
    print('VERIFY OK',len(groups),'groups,',len(groups)*8,'outcomes,',doc['verdict']['label'],flush=True)
def batch(args,exe,jobs):
    pool=concurrent.futures.ThreadPoolExecutor if exe else concurrent.futures.ProcessPoolExecutor
    with pool(jobs) as worker:
        yield from worker.map(simulate,[(a,exe) for a in args])
def run(exe,jobs):
    args=matrix("S",P)+matrix("N",P)
    groups=[]
    for i,g in enumerate(batch(args,exe,jobs)):
        groups.append(g)
        if i%64==63:print(i+1,'groups',flush=True)
    archive(groups,exe)
def archive(groups,exe):
    args=matrix('S',P)+matrix('N',P)
    scan=summary("S",P,groups);neg=summary("N",P,groups)
    doc=dict(prereg=PREREG,lock=LOCK,engine=sha(C.encode()),readers=list(READERS),groups=groups,S=scan,
             N=neg,verdict=verdict(scan,neg),deterministic=deterministic())
    if exe:doc['cross']=cross(exe,args)
    verify(doc)
    RESULT.write_text(json.dumps(doc,ensure_ascii=False,separators=(',',':'))+'\n')
# Deterministic audit. Addresses below belong to the harness only.
def initial(s):
    return encode(2*int(s[0])+16*int(s[1]))
def step_word(w):
    return encode(physical_nand(w&63))
def coords(b,i):
    l,j=divmod(i,b*b);x,y=divmod(j,b)
    return (x if l%2==0 else b-1-x)*b+y

def small_graph():
    b=2;net=list(wiring(b));n=len(net)
    q=collections.deque([(initial(s),)*n for s in INPUT]);seen=set(q)
    arcs=0;degree=collections.Counter()
    while q:
        w=q.popleft();out=0
        for i,pins in enumerate(net):
            u=update(w,i,pins)
            if u==w[i]:continue
            v=w[:i]+(u,)+w[i+1:];out+=1
            if v not in seen:seen.add(v);q.append(v)
        degree[str(out)]+=1;arcs+=out
        assert out>0
    return dict(nodes=len(seen),arcs=arcs,degree=dict(degree))

def geometry(b,net,xy):
    # Count blocked diagonal translations per physical cell, both senses.
    radius=fan=0
    for i,(d,g) in enumerate(net):
        pins=d if g is None else d+(g,)
        fan=max(fan,len(pins))
        for p in pins:
            radius=max(radius,*(abs(a-c) for a,c in zip(divmod(xy[p],b),divmod(xy[i],b))))
        if g is not None:assert xy[i]==xy[d[0]] and xy[g]==xy[i]+b
    assert radius==1 and fan==4
    for dy in (-1,1):
        blocks=collections.Counter(xy[(x+u)*b+(u if dy==1 else b-1-u)]
                                  for x in range(2*b) for u in range(b))
        assert len(blocks)==b*b and set(blocks.values())=={2}
    # Abstract closure for <9 data flips. Only two triplets can be
    # spontaneously wrong. Enumerate every adjacent pair in a section.
    for y in range(b-1):
        src={y,y+1}
        children={z for z in range(b) if set(range(max(z-1,0),min(z+2,b)))<=src}
        assert len(children)<=1
    return dict(radius=radius,fan=fan,diagonal_translations=2*b,
                max_hit=2,live_translations_at_B_minus_1=2,
                spontaneous_pairs=math.comb(len(net),2),adjacent_patterns=b-1)

def trials(b):
    net=list(wiring(b));n=len(net);xy=[coords(b,i) for i in range(n)]
    d=b//2;east=7*b*b;limit=(3*b+3)//4
    result=dict(layout=geometry(b,net,xy),truth={},cuts={},stuck={},blackbox={})
    # A compiled version of the same local map for repeated deterministic sweeps.
    # Elide service only on erased or stuck cells. Values there are immutable.
    def board(s,holes=(),bits=(),stuck=()):
        w=[initial(s)]*n
        dead=set(holes);frozen=dead|set(stuck)
        active=[]
        for i,c in enumerate(xy):
            if c in dead:w[i]=36
            if c not in frozen:active.append(i)
        for a in bits:w[a//10]^=1<<(a%10)
        return w,active
    def sweep(w,active):
        cnt=0
        for i in active:
            v=update(w,i,net[i])
            if v!=w[i]:w[i]=v;cnt+=1
        return cnt
    def stuck_test(s,locked):
        w,active=board(s)
        active=[i for i in active if i not in locked]
        moves=sweep(w,active)
        assert moves==b*(b-1)//2 and all(update(w,i,net[i])==w[i] for i in active)
        assert w[3*b*b:4*b*b]==[initial(s)]*(b*b)
        return dict(changes=moves,scanned=len(active),final=sha(serialize(w)))
    def recover(s,holes=(),bits=(),rounds=5,strict=True):
        w,alive=board(s,holes,bits)
        expected=initial(s)
        if strict:assert w[east:east+b].count(expected)>b//2
        # After testing the first gate at t=0 separately, drive from
        # the intact column just before the injected data positions.
        if bits:
            for i in range(min(bits)//10//b*b,n):w[i]=update(w,i,net[i])
        changes=[]
        for k in range(rounds):
            expected=step_word(expected)
            changes.append(sweep(w,alive))
            # The tested erasures are straight cuts. Check four
            # sections (or the surviving rows for a B-1 cut).
            for l in (0,3,7,10):
                a=l*b*b
                vote=w[a:a+b].count(expected)
                assert vote>(b//2 if strict else 0),(b,l,k,s,holes,bits,vote)
        return changes
    def retract(s,cut,kind,strict=True):
        return [recover(s,**{kind:cut[:i]+cut[i+1:]},strict=strict) for i in range(len(cut))]
    erase=list(range(b*b-b,b*b-b+d))

    a=[10*(east+i)+1 for i in range(d)]
    c=[v+3 for v in a]
    last=[n-b,n-b+1,n-2*b]
    local=[10*i+j for i in last for j in (1,6,7)]
    cut=list(range(b))
    for s in INPUT:
        v=initial(s);stream=[s]
        for h in range(1,10):
            v=step_word(v);out=format(ideal(s,2*(h-1)),'02b')
            assert v==initial(out)+9*(h%2)
            stream.append(out)
        assert recover(s,rounds=9)==[n]*9
        result['truth'][s]=stream
        result['stuck'][s]=dict(slot=stuck_test(s,{0}),cell=stuck_test(s,{i for i in range(n) if xy[i]==0}),
                                 restored=recover(s))
        for name,x,kind in [('erase',erase,'holes'),('A',a,'bits'),('B',c,'bits')]:
            w,_=board(s,**{kind:x})
            assert w[east:east+b].count(initial(s))==b//2
            result['cuts'].setdefault(name,dict(sites=x,retract={}))['retract'][s]=retract(s,x,kind)
        # Full physical cut, enumerate all remaining individual successors.
        w,active=board(s,holes=cut)
        sweep(w,active)
        assert all(decode(u)==36 for u in w) and all(update(w,i,net[i])==w[i] for i in active)
        result['cuts'].setdefault('halt',dict(sites=cut,scanned=len(active),retract={}))['retract'][s]=retract(s,cut,'holes',False)
        for bit in local:
            z,_=board(s,bits=[u for u in local if u!=bit])
            assert update(z,0,net[0])==z[0]
        w,_=board(s,bits=local)
        wrong=update(w,0,net[0])
        assert wrong!=step_word(initial(s)) and wrong==step_word(initial(s)^194)
        result['cuts'].setdefault('west_wrong',dict(bits=local,inputs={}))['inputs'][s]=dict(
            got=wrong,expected=step_word(initial(s)),retract=retract(s,local,'bits',False))
        # 75% black box, no timeout. Prepare exactly limit-1 arrivals;
        # contaminate A, then release the last participant.
        for l in (0,3):
            start=l*b*b
            w,_=board(s)
            for i in range(start+limit-1):w[i]=update(w,i,net[i])
            bits=[10*(start+j)+1 for j in range((limit+1)//2)]
            for f in bits:w[f//10]^=1<<(f%10)
            i=start+limit-1
            assert not observe(bytes(u&63 for u in w[start:start+b]),[0,0],0,limit)
            w[i]=update(w,i,net[i])
            ev=observe(bytes(u&63 for u in w[start:start+b]),[0,0],0,limit)
            assert ev and fault(s,0,[0,0,*ev]) in ('tie','data')
            for f in bits:
                w[f//10]^=1<<(f%10)
                clean=observe(bytes(u&63 for u in w[start:start+b]),[0,0],0,limit)
                assert clean and not fault(s,0,[0,0,*clean])
                w[f//10]^=1<<(f%10)
            holes=[xy[start+u] for u in range(b-limit+1)]
            w,active=board(s,holes=holes)
            sweep(w,active)
            assert not observe(bytes(u&63 for u in w[start:start+b]),[0,0],0,limit)
            for h in holes:
                healed,_alive=board(s,holes=[x for x in holes if x!=h])
                sweep(healed,_alive)
                edge=observe(bytes(u&63 for u in healed[start:start+b]),[0,0],0,limit)
                assert edge and not fault(s,0,[0,0,*edge])
            result['blackbox'][s+':'+str(l)]=dict(bits=bits,edge=ev,holes=holes)
    # A disconnected, temporarily stale corner. Atomic activation is still
    # possible even though the surviving majority is several waves ahead.
    island=[1,b,b+1]
    w,alive=board("00",holes=island)
    held=[i for i in alive if i not in (0,n-b)]
    for _ in range(4):sweep(w,held)
    stale=update(w,0,net[0])
    assert w[n-b]==0 and stale==step_word(0)
    expected=step_word(step_word(step_word(step_word(step_word(0)))))
    assert w[n-b+2]==step_word(step_word(step_word(step_word(0)))) and (stale^expected)&18
    result['island']=dict(holes=island,held=[0,n-b],got=stale,main=expected)
    # An explicit upper bound only for physical halt by data flips.
    # Prepare a diagonal front. Leave one invalid word in each
    # homogeneous slice except the last, which has a bypass guard.
    w,alive=board("00")
    for x in range(b-1):
        for y in range(x+1,b):
            i=x*b+y;w[i]=update(w,i,net[i])
            assert w[i]==step_word(0)
    barrier=[]
    for x in range(b-1,14*b-1):
        i=x*b+max(0,2*b-2-x)
        w[i]^=2;barrier.append(10*i+1)
    assert len(barrier)==13*b and not sweep(w,alive)
    # Remove each flip. Repair the first broken link and propagate down
    # to the guard. The last two columns then form a uniform driving pair.
    for bit in barrier:
        z=w[:];z[bit//10]^=2
        for f in barrier:
            if f>bit:
                j=f//10;z[j]=update(z,j,net[j])
                assert z[j]==0
        assert not any(z[-2*b:]) and update(z,0,net[0])==step_word(0)
    result['data_stop_bound']=dict(lower=3*b,upper=len(barrier),bits=barrier,
                                    retracted_to_driver=len(barrier),scanned=n)
    # Exercise every vertical and horizontal segment of weight d-1,
    # with a side-by-side four-input run on the original western scar.
    k=d-1
    patterns=[[x*b+y+u for u in range(k)] for x in range(b) for y in range(b-k+1)]
    patterns+=[[(x+u)*b+y for u in range(k)] for x in range(b-k+1) for y in range(b)]
    # For straight horizontal cuts a vacated row fills from the side.
    # West x=0, guard x=1. All survivors in a vertical cut have
    # the same-row predecessor or a neighbor.
    digest=hashlib.sha256()
    for idx,scar in enumerate(patterns):
        moves=recover(INPUT[idx%4],holes=scar,rounds=2)
        digest.update(serialize(moves))
    result['segments']=dict(count=len(patterns),weight=k,sweep_digest=digest.hexdigest(),
        west={s:recover(s,holes=list(range(1,d))) for s in INPUT})
    return result

def deterministic():
    return dict(tiny=small_graph(),sizes={str(b):trials(b) for b in sizes("S")})

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('cmd',nargs='?',default='verify',choices=['run','one','verify','contract','test'])
    ap.add_argument('group',choices=['S','N'],nargs='?')
    ap.add_argument('ppm',type=int,nargs='?')
    ap.add_argument('B',type=int,nargs='?')
    ap.add_argument('r',type=int,nargs='?')
    ap.add_argument('input',choices=INPUT,nargs='?')
    ap.add_argument('--jobs',type=int,default=8)
    ap.add_argument('--fast',action='store_true',help='use embedded C99 with system cc')
    ap.add_argument('--cross',action='store_true',help='verify C99 and Python prefixes, or compare one complete run')
    ap.add_argument('--all',action='store_true',help='verify every complete trajectory from its seed')
    ap.add_argument('--force',action='store_true',help='run: replace existing results')
    a=ap.parse_args()
    if (ROOT/'PREREG.md').exists():assert sha((ROOT/'PREREG.md').read_bytes())==LOCK
    if a.cmd=='contract':
        print(PREREG,end='');print('SHA-256',LOCK,'C99',sha(C.encode()));return
    if a.cmd=='test':
        print(json.dumps(deterministic(),ensure_ascii=False));return
    if a.cmd=='run' and RESULT.exists() and not a.force:ap.error('existing file, use fresh directory or --force')
    if a.cmd=='verify' or (a.cmd=='one' and RESULT.exists()):doc=json.loads(RESULT.read_text())
    else:doc=None
    if a.cmd=='verify':
        verify(doc)
        if not (a.cross or a.all):return
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        exe=build(folder) if a.fast or a.cross else None
        if a.cmd=='run':run(exe,a.jobs)
        elif a.cmd=='one':
            arg=a.group,a.ppm,a.B,a.r;s=a.input
            if not s or a.ppm not in P or a.B not in sizes(a.group) or not 0<=a.r<64:ap.error('one GROUP ppm B r input')
            x=full_cross(exe,arg,s) if a.cross else fast(exe,arg,s)[0] if exe else scalar(arg,s)
            g=group_info(arg);verify_row(g,x)
            if doc:
                original=next(t for t in doc['groups'] if all(t[k]==v for k,v in g.items()))
                same(x,original['rows'][INPUT.index(s)])
            print(json.dumps(dict(**g,matched=doc is not None,readers=READERS,row=x)))
        else:
            args=[(g['group'],g['ppm'],g['B'],g['r']) for g in doc['groups']]
            if a.cross:
                trial=cross(exe,args)
                if 'cross' in doc:assert trial==doc['cross']
                print('C99/Python cross OK',trial['events'],'micro-events',flush=True)
            if a.all:
                for i,(v,orig) in enumerate(zip(batch(args,exe,a.jobs),doc['groups'])):
                    for x,y in zip(v['rows'],orig['rows']):same(x,y)
                    if i%64==63:print(i+1,'groups replayed',flush=True)
                print('ALL OK')
if __name__=='__main__':main()

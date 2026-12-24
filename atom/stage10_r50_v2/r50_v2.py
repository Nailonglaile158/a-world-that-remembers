#!/usr/bin/env python3
"""R50-v2. Adapted from the R50 scout and KCap audit. Fixed 25-cycle external audit. Standard Python 3.9+, optional C99."""
import argparse, base64, collections, concurrent.futures, hashlib, json, math, os
from pathlib import Path
import random, subprocess, sys, tempfile, time, zlib
ROOT=Path(__file__).resolve().parent
if Path.cwd()!=ROOT or sys.version_info<(3,9) or not __debug__:
    raise SystemExit('Use Python 3.9+ without -O from the script directory.')
RESULT=Path('r50_v2_results.json')
PREREG="""# R50-v2 固定合同 v1
正式唯一档 ppm=110000 。B=6,10,14,18，各64环境 r=0…63，共享前缀的00、01、10、11。S和N同带。先完成确定性红队，再锁本文，最后启动正式矩阵。禁止事后换档、筛环境、改口或增删种子。
内嵌C正文 SHA-256 f61d09a95923c1917c3d12eeeb824529ae61a15d7fe5c49e76d6c095ec98004f 。14层同侧折返，12位槽低位qA,a,eA,qB,b,eB，高位a,a,b,b,a异或b,a异或b。服务率每槽1，全12位各以p=0.11独立翻转。S单步只取上一截面同行及上下各3行，边界截断。单反应按快照写一子及至多两个父，不分批调度。
双空标记出现时沿用在场合法完整字一致、全空写空的分支。否则A非空用qA，A空用qB，各连续三元组相位多数必须相同。在胜相m票中，按00、01、10、11顺序选八位数据总汉明距离最小者，须小于5m−8。单票距胜者比该票自身最小距离多至少3者，任两张间隔须大于2。普通段复制，西门翻相写(1−ab,a)。子低相位改变才回写允许位置的相位少数；无此回写时，按上、中、下修一张同相坏字。可回写位置的每个入组三元组都须可见，具体端口由锁定源码确定。N仅普通段去掉全部跨行线，单针采用单个完整合法字直接传输、空写空、非法保持，西门不变。
D=14B²，流初值mix(seed+偏移)，SplitMix64高53位。seed=502000000000+10000×ppm+1000B+10r，偏移0/1/2/3为翻位、动作、种类、时间。每事件先抽Exp(D(1+12p))，再按12p/(1+12p)均匀单翻，否则均匀单动作。T=动作数/D，另存指数时间。
仅读原始低六位，P2s层0,7首列，P3s层3,10首列。按原子反应后快照检查受影响截面。初相0，两路各自未擦除且新相位均达ceil(3B/4)即各自多数表决。沿后依次判错序、平票、错值，西1东1西2东2，首西启动，以后每正确西沿加一，满25即停。再判连续1024D动作无正确沿超时，最后判65536D安全上限。两口独立停止。四故障数除以总K，零分母未定义。仅错值终点同一错误完整低六位字占整宽至少75%计一致错字。
四输入等权按环境重抽，Python Random(502000000+10×ppm+100×小B+大B)，每次先小后大各64个int(64U)，两口同索引。20000次大减小，排序零基499、19499，逐项报K、T、满圈率95%区间。
沿用v1严格多数物理事务及纯数据西门错算，永久擦除按格，数据位逐翻，卡值按单槽或整格固定在场合法字。物理吸收必须逐动作无改变。A冻结带外测试1/2/3行且另测仅不服务，B全地址单点与最小割逐伤恢复，C原三格孤岛偏斜暂缓。报告原始75%口与物理事务距离的区别。
按委托，B18两种事务距离>7，单点零冻死且有精确四档卡死距离，窄带无独走、四输入无噪真值与零吸收态，同一口三段K下限全正、N四档双口全零、无安全截止，全部满足判PASS。两口均无三段K点估计增长则FAIL，其余缺项PARTIAL。T、满圈率、错字单列，不拼口。
"""
def sha(x):return hashlib.sha256(x).hexdigest()
LOCK="b54cf62c1909769050880c99c59b92b24d53367b0cb96daa9eef8747020b533b"
assert sha(PREREG.encode())==LOCK
P=(110000,)
INPUT=('00','01','10','11')
READERS=('P2s','P3s')
def seed(group,ppm,B,r):
    return 502000000000+ppm*10000+B*1000+10*r
def bseed(group,ppm,a,b):return 502000000+ppm*10+100*a+b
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
typedef struct { int first,n,mid,west,allowed; } Pins;
static Word *board[4],canon[64],west[64];
static int B,M,D,*port,start[4],end;
static Pins *nbr;
static Byte decode[4096],gate[1<<18];
static Byte cost[4096][4];
static void gates(void){
 for(int i=0;i<64;i++){
   int a=i/2%2,b=i/16%2;
   canon[i]=i+192*a+768*b+3072*(a^b);
 }
 for(int i=0;i<64;i++){
   int a=i/2%2,b=i/16%2;
   west[i]=canon[9*(1-i%2)+2*(1-a*b)+16*a];
 }
 for(int i=0;i<4096;i++){
    int j=i&63;
    for(int v=0;v<4;v++)cost[i][v]=__builtin_popcount((i^canon[2*(v>>1)+16*(v&1)])&4050);
    decode[i]= (i&36)?36: i!=canon[j] || ((j^(j>>3))&1)?63:j;
 }
 for(int ix=0;ix<262144;ix++){
   int a=ix>>12,b=(ix>>6)&63,c=ix&63;
   gate[ix]=(a==b||a==c)?a:b==c?b:63;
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
    int y=i%B,a=(i+M-B)%M,r=(dead && i>=B)?0:3;
    int l=y<r?y:r,h=B-1-y<r?B-1-y:r;
    int permit=0;
    for(int k=-l;k<=h;k++)if((k-2>=-l||l<r)&&(k+2<=h||h<r))permit|=1<<(k+l);
    nbr[i]=(Pins){a-l,1+l+h,l,i<B,permit};
    port[i]=-1;
    for(int j=0;j<4;j++)if(i>=start[j]&&i<start[j]+B)port[i]=j;
 }
}

static inline int change(Word *w,int i,int *repair){
 Pins t=nbr[i];Word *q=w+t.first;int n=t.n,v,fix=-1;
 if(n==1)v=decode[*q];
 else{
    int mask=0,empty=0;
    for(int j=0;j<n;j++){
       int u=q[j];empty|=((u&36)==36);
       mask|=((u&(4|1))==1 || ((u&4)&& (u&8)))<<j;
    }
    if(empty){
        v=36;
        for(int j=0;j<n;j++){
            int u=decode[q[j]];
            if(u==36)continue;
            if(u==63 || (v!=36 && u!=v))return -1;
            v=u;
        }
    }else{
        int q1=__builtin_popcount(mask&7)>=2;
        int odd=mask^(q1?((1<<n)-1):0);
        if(odd&((odd>>1)|(odd>>2)))return -1;
        int m=n-__builtin_popcount(odd);
        int a=0,b=0,c=0,d=0;
        for(int j=0;j<n;j++)if(!((odd>>j)&1)){
            Byte *p=cost[q[j]];a+=p[0];b+=p[1];c+=p[2];d+=p[3];
        }
        int scores[4]={a,b,c,d},best=0;
        for(int k=1;k<4;k++)if(scores[k]<scores[best])best=k;
        if(scores[best]>=5*m-8)return -1;
        // Reject a local pocket of two strongly competing observations
        // inside three consecutive positions. A single dissenter is allowed.
        int bad=0;
        for(int j=0;j<n;j++)if(!((odd>>j)&1)){
            Byte *p=cost[q[j]];
            int u=p[best];
            if(u>2 && (p[0]+2<u||p[1]+2<u||p[2]+2<u||p[3]+2<u))bad|=1<<j;
        }
        if(bad&((bad>>1)|(bad>>2)))return -1;
        v=q1*9+2*(best>>1)+16*(best&1);
        int dofix=odd&t.allowed;
        // Never roll back a lone leading phase on a same-phase refresh.
        int edge=((w[i]&1)!=(q1^t.west));
        if(!edge)dofix=0;
        if(dofix){
            int at=__builtin_ctz(dofix);
            fix=t.first+at;dofix&=dofix-1;
            if(dofix){int other=t.first+__builtin_ctz(dofix);repair[1]=other;w[other]=canon[v];}
        }else for(int j=t.mid-1;j<=t.mid+1;j++)if(j>=0&&j<n&&!((odd>>j)&1)&&q[j]!=canon[v]){fix=t.first+j;break;}
    }
 }
 if(v==63)return -1;
 if(fix>=0){*repair=fix;w[fix]=canon[v];}
 Word dst=v==36?w[i]|36:t.west?west[v]:canon[v];
 if(w[i]==dst)return -1;
 w[i]=dst;return i;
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
 double ratio=(12*ppm)/1000000.0,prob=ratio/(1+ratio),rate=D*(1+ratio);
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
   if(hit){f=(int)(rnd(&flips)*(12*M));F++;}
   else{f=(int)(rnd(&actions)*D);A++;}
   for(int u=first;u<limit;u++){
      if(scores[u][0].why&&scores[u][1].why)continue;
      int i,rep[2]={-1,-1};
      if(hit){i=f/12;board[u][i]^=1<<(f%12);}
      else{i=change(board[u],f,rep);changes[u]+=(i>=0||rep[0]>=0);}
      int r=rep[0],s=rep[1];if(r>=0 && port[r]>=0)observe(u,port[r]);
      if(i>=0 && port[i]>=0)observe(u,port[i]);
      if(trace)printf("%d %d %d %d %d %d %d %d %a\n",hit,f,i,board[u][hit?f/12:f],r,r<0?-1:board[u][r],s,s<0?-1:board[u][s],clocktime);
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
def build(folder):
    exe=Path(folder)/'engine'
    subprocess.run(['cc','-O3','-std=c99','-Wall','-Wextra','-x','c','-','-lm','-o',str(exe)],
        input=C.encode(),check=True,env=dict(os.environ,TMPDIR=str(ROOT),CLANG_MODULE_CACHE_PATH=str(Path(folder)/'cache')))
    return exe
def pack(w):return base64.b64encode(zlib.compress(w,6)).decode()
def unpack(s):return zlib.decompress(base64.b64decode(s,validate=True))
def group_info(arg):
    g,p,b,r=arg
    return dict(group=g,ppm=p,B=b,r=r,H=H(g),seed=seed(*arg))
def trace_entry(line):
    *fields,t=line.split()
    return (*map(int,fields),float.fromhex(t.decode()))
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
    s,n=scan[str(P[0])],negative[str(P[0])]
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
    label='PASS' if any(t['K'] for t in tests.values()) and all(t['N'] and t['safe'] for t in tests.values()) else 'PARTIAL'
    if not any(t['point'] for t in tests.values()):label='FAIL'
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
    a,b=u//2%2,u//16%2
    return u+192*a+768*b+3072*(a^b)
def decode(u):
    if u&36:return 36
    if u!=encode(u%64) or u%2!=u//8%2:return 63
    return u%64
def agree(a,b,c):
    return a if a==b or a==c else b if b==c else 63
def table():
    return bytes(agree(i//4096,i//64%64,i%64) for i in range(64**3))+bytes(map(decode,range(4096)))
def wiring(B,dead=False):
    n=14*B*B
    for i in range(n):
        x,y=divmod(i,B);base=(i-B)%n-y
        radius=0 if x and dead else 3
        lo=max(0,y-radius);hi=min(B,y+radius+1)
        yield (tuple(range(base+lo,base+hi)),y-lo,x==0,
               tuple(j-lo for j in range(lo,hi) if (j-2>=lo or y-lo<radius) and (j+3<=hi or hi-y-1<radius)))
from functools import lru_cache
CAND=tuple(encode(i) for i in (0,16,2,18))
COST=[tuple(bin((w^v)&4050).count('1') for v in CAND) for w in range(4096)]
@lru_cache(32768)
def decide(words,mid,west,eligible,oldphase=0):
    fixes=()
    if len(words)==1:
        v=decode(words[0])
    elif any(w&36==36 for w in words):
        live={decode(w) for w in words}-{36}
        v=36 if not live else live.pop() if len(live)==1 else 63
    else:
        phases=[w>>3&1 if w&4 else w&1 for w in words]
        med={int(sum(phases[k:k+3])>=2) for k in range(len(words)-2)}
        if len(med)!=1:return None,()
        q=med.pop()
        sample=[w for w,t in zip(words,phases) if t==q]
        cost,index=min((sum(COST[w][j] for w in sample),j) for j in range(4))
        if cost>=5*len(sample)-8:return None,()
        bad=[j for j,w in enumerate(words) if phases[j]==q and COST[w][index]-min(COST[w])>2]
        if any(a+3>b for a,b in zip(bad,bad[1:])):return None,()
        v=CAND[index]%64+9*q
        fixes=tuple(j for j in eligible if phases[j]!=q)
        if oldphase==int(west)^q:fixes=()
        if not fixes:
            fixes=tuple(j for j,w in enumerate(words) if abs(j-mid)<=1 and phases[j]==q and w!=encode(v))[:1]
    if v==63:return None,()
    if v==36:return -1,()
    return encode(physical_nand(v) if west else v),tuple((j,encode(v)) for j in fixes)
def react(w,i,pins,locked=()):
    src,mid,west,allowed=pins
    dst,fix=decide(tuple(w[j] for j in src),mid,west,allowed,w[i]&1)
    if dst is None:return -1,()
    if dst<0:dst=w[i]|36
    repairs=[]
    for j,u in fix:
        k=src[j]
        if k not in locked:
            w[k]=u;repairs.append(k)
    if w[i]==dst or i in locked:return -1,tuple(repairs)
    w[i]=dst
    return i,tuple(repairs)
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
    noise,action,kind,dt=rng;ratio=12*ppm/1e6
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
            f=int(noise()*(12*M));site,u=divmod(f,12)
            F+=1;w[site]^=1<<u;i=site
        else:
            site=f=int(action()*D);A+=1
            i,repairs=react(w,site,parents[site])
            changed+=int(i>=0 or bool(repairs))
        if hit:repairs=()
        idx0=i
        for i in ((repairs[:1])+(i,)):
            if i not in view:continue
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
        if stream is not None or trace:
            fixes=[(j,w[j]) for j in repairs]+[(-1,-1)]*2
            entry=(int(hit),f,idx0,w[site],*fixes[0],*fixes[1],t)
            if stream is not None:assert trace_entry(next(stream))==entry,(arg,s,A,F)
        if trace:
            lines.append(entry)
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
        assert len(raw)==2*D and max(raw[1::2])<16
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

def test_size(b):
    n=14*b*b;net=list(wiring(b));xy=[coords(b,i) for i in range(n)]
    by_cell=[[] for _ in range(b*b)]
    incoming=[[] for _ in range(n)]
    radius=fan=0
    for i,(src,mid,west,eligible) in enumerate(net):
        by_cell[xy[i]].append(i)
        assert len({xy[j] for j in src})==len(src)
        for k,j in enumerate(src):
            incoming[j].append((i,k))
            radius=max(radius,*(abs(u-v) for u,v in zip(divmod(xy[j],b),divmod(xy[i],b))))
        fan=max(fan,len(src))
        assert all(k in eligible for k in range(len(src)) if abs(k-mid)<=1)
    assert radius==3 and fan==min(b,7)
    def sweep(w,locked=(),active=None):
        total=0
        for i in range(n) if active is None else active:
            if i in locked:continue
            j,r=react(w,i,net[i],locked)
            total+=int(j>=0)+len(r)
        return total
    def fixed(w,locked):
        z=w[:]
        for i in range(n):
            if react(z,i,net[i],locked)!=(-1,()):return False
        return True
    def board(s,holes):
        locked={i for h in holes for i in by_cell[h]}
        w=[initial(s)]*n
        for i in locked:w[i]=36
        return w,locked
    # Full address sweep by exact common-subexpression elimination.
    # During a forward pass all unaffected parents have one common word.
    # Cache all possible one-fault responses. Enumerate every address and
    # check its entire downstream incidence list against that certificate.
    codes=[initial(s)+9*q for q in (0,1) for s in INPUT]
    types=set()
    for i,(src,m,w,e) in enumerate(net):
        for j in range(-1,len(src)):types.add((len(src),m,w,e,j))
    checked=0
    for count,m,west,e,j in sorted(types):
        for parent in codes:
            for stuck in codes:
                words=[parent]*count
                if j>=0:words[j]=stuck
                dst,fix=decide(tuple(words),m,west,e,1-((parent&1)^west))
                assert dst==(step_word(parent) if west else parent)
                assert all(k==j and u==parent for k,u in fix)
                checked+=1
    address_hash=hashlib.sha256()
    for ix in range(n+b*b):
        locations=[ix] if ix<n else by_cell[ix-n]
        depend=set()
        for h in locations:
            for i,k in incoming[h]:
                src,m,west,e=net[i]
                assert i not in depend and (len(src),m,west,e,k) in types
                depend.add(i)
        address_hash.update(serialize([ix,len(locations),len(depend)]))
    # Explicit multi-generation full-array trials in addition to the certificate.
    full=0
    for mode in ('slot','cell'):
        if b==6:
            indices=range(n if mode=='slot' else b*b)
        elif mode=='slot':
            indices=sorted({l*b*b+x*b+y for l in (0,3,7,10,13)
                            for x in (0,b//2,b-1) for y in (0,1,b//2,b-1)})
        else:
            indices=[x*b+y for x in (0,1,b//2,b-1) for y in (0,1,b//2,b-1)]
        for ix in indices:
            frozen={ix} if mode=='slot' else set(by_cell[ix])
            s=INPUT[ix%4];v=initial(s)
            for stuck in (v,initial(INPUT[(ix+1)%4])+9):
                z=[v]*n
                for k in frozen:z[k]=stuck
                cur=v
                for _ in range(4):
                    cur=step_word(cur)
                    assert sweep(z,frozen)==n-len(frozen)
                    assert z.count(cur)>=n-len(frozen)
                    assert all(z[k]==stuck for k in frozen)
                full+=1
    Btest=dict(slots=n,cells=b*b,classes=len(types),checked=checked,legal_pairs=64,
               certified=(n+b*b)*32,address_hash=address_hash.hexdigest(),explicit=full,cut={})
    truth={};A=0;islands={};loss={};d=b//2
    def heal(s,holes=(),bits=(),rounds=4,strict=True):
        w,frozen=board(s,holes);cur=initial(s)
        for a in bits:w[a//12]^=1<<(a%12)
        if strict:assert w[7*b*b:7*b*b+b].count(cur)>b//2
        if bits:sweep(w,frozen,range(min(bits)//12//b*b,n))
        counts=[]
        for _ in range(rounds):
            cur=step_word(cur)
            counts.append(sweep(w,frozen))
            for l in (0,3,7,10):
                assert w[l*b*b:l*b*b+b].count(cur)>(d if strict else 0)
        return counts
    for s in INPUT:
        z=[initial(s)]*n;cur=initial(s)
        seq=[]
        for h in range(1,10):
            cur=step_word(cur);out=format(ideal(s,2*h-2),'02b')
            assert cur==initial(out)+9*(h%2)
            assert sweep(z)==n and z.count(cur)==n
            seq.append(out)
        truth[s]=seq
        for mode,pair in [('slot',[0,1]),('cell',[0,1])]:
            def freeze(indices):
                return set(indices) if mode=='slot' else {i for c in indices for i in by_cell[c]}
            frozen=freeze(pair);w=[initial(s)]*n
            moves=[]
            for _ in range(8):
                moves.append(sweep(w,frozen))
                if not moves[-1]:break
            assert fixed(w,frozen)
            assert w[3*b*b:4*b*b]==[initial(s)]*(b*b)
            recover=[]
            for k in pair:
                z=[initial(s)]*n;one=freeze([k])
                recover.append([sweep(z,one) for _ in range(5)])
                assert recover[-1]==[n-len(one)]*5
            Btest['cut'][mode+s]=dict(locked=sorted(frozen),moves=moves,scanned=n,
              raw_sha=sha(serialize(w)),recover=recover)
        for width in range(1,4):
            for y in range(b-width+1):
                act=[i for i in range(n) if y<=i%b<y+width]
                w=[initial(s)]*n
                inactive={i for i in range(n) if not y<=i%b<y+width}
                first=sweep(w,inactive,act)
                for _ in range(6):assert not sweep(w,inactive,act)
                assert all(w[i]==initial(s) for i in range(n) if not y<=i%b<y+width)
                assert w[b*b:]==[initial(s)]*(n-b*b)
                assert all(u in (initial(s),step_word(initial(s))) for u in w)
                assert first>0;A+=1
                z=[initial(s)]*n
                sweep(z,(),act)
                for _ in range(6):assert not sweep(z,(),act)
                assert z[b*b:]==[initial(s)]*(n-b*b)
        holes=[1,b,b+1];w,absent=board(s,holes)
        allowed=[i for i in range(n) if i not in (0,n-b)]
        changes=[sweep(w,absent,allowed) for _ in range(4)]
        probe=w[:];r=react(probe,0,net[0],absent)
        release=[sweep(w,absent) for _ in range(8)]
        assert min(release[-4:])>0
        islands[s]=dict(holes=holes,held=[0,n-b],moves=changes,attempt=r[0],got=probe[0],
                         last=probe[n-b:n-b+4],release=release)
        for name,sites in [('erase',list(range(b*b-b,b*b-b+d))),
            ('a',[12*(7*b*b+y)+1 for y in range(d)]),('b',[12*(7*b*b+y)+4 for y in range(d)])]:
            z,f=board(s,sites if name=='erase' else [])
            if name!='erase':
                for k in sites:z[k//12]^=1<<(k%12)
            assert z[7*b*b:7*b*b+b].count(initial(s))==d
            loss.setdefault(name,dict(sites=sites,restore={}))['restore'][s]=[
                heal(s,**{('holes' if name=='erase' else 'bits'):sites[:i]+sites[i+1:]}) for i in range(d)]
        z,f=board(s,list(range(b)))
        sweep(z,f)
        assert all(w&36==36 for w in z) and fixed(z,f)
        loss.setdefault('column',{})[s]=[heal(s,holes=[h for h in range(b) if h!=i],strict=False) for i in range(b)]
    segments=[]
    for stride in (1,b):
        for j in range(b):
            for k in range(b-d+2):
                ids=[(j*b+k+i if stride==1 else (k+i)*b+j) for i in range(d-1)]
                segments.extend(heal(INPUT[len(segments)//2%4],holes=ids,rounds=2))
    scars={s:heal(s,holes=list(range(1,d)),rounds=5) for s in INPUT}
    return dict(radius=radius,fan=fan,truth=truth,A=A,B=Btest,C=islands,cuts=loss,
            segments=len(segments)//2,segment_hash=sha(serialize(segments)),west=scars)
def deterministic():
    assert min(bin(x^y).count("1") for x in CAND for y in CAND if x!=y)==5
    return {str(b):test_size(b) for b in sizes('S')}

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

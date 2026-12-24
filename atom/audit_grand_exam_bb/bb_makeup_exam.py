#!/usr/bin/env python3
"""Round 49 black-box re-examination. Python 3.9+, optional C99 accelerator."""
import argparse, base64, collections, concurrent.futures, hashlib, json, math, os
from pathlib import Path
import random, subprocess, sys, tempfile, time, zlib
ROOT=Path(__file__).resolve().parent
if Path.cwd()!=ROOT or sys.version_info<(3,9) or not __debug__:
    raise SystemExit('Use Python 3.9+ without -O from the script directory.')
RESULT=Path('bb_makeup_results.json')
PREREG="""Round 49 BB / 1
物理沿用 core49.py 788e8cbf9f85803cbb85ddbfea33dbe8ae4800ccd2282350812cfa17a7414496。
旧带按 grand_exam.py 2285f0cb77156df09ff70634740d2e9a6489ce8531632bb5dffae43c4788f611。
S 主扫 10500,15000,20000,25000,30000 ppm × B=6,10,14 × r=0..63 × 00,01,10,11，H=4096。
每环境四输入各自初始化，共用事件带前缀。六读口并行旁听同一物理轨迹，独立结束。
D=28B²。每微事件独立抽 Exp(D(1+3p))，再以 3p/(1+3p) 单翻，否则单动作，p=ppm/10^6。
均匀有放回。T=累计动作/D，到 HD 次动作截止。记录实际指数时间，无窗。每 1024D 动作无正确沿则超时。
种子 980000000000+F*1000000000+ppm*10000+B*1000+10r。S,F=1；L,F=2；N,F=1 与 S 配对。
主种子+0,+1,+2,+3 对应翻位、动作、事件类别、驻留时间，沿用上次 SplitMix64 高53位。
旧例 O=970001014040，10500 ppm，B=14，00，H=4096。单独记录动作7629782、翻位240306时快照，不入样本。
只读六位字。前相位两侧各自初始为0。P1/P2 读层0,7首列，P3 读层3,10首列。
按路分开，e=0 且相位与前相反才参与。每路至少 B//2+1 (P1) 或 ceil(3B/4) (P2,P3) 才能发沿。
数据只在各路参与者内多数。任一路平票 strict 发不可读，wait 保持旧相位等下一次满足条件且不平的观测。
每次改变即读，含翻位。只在输出后外部计分，先错序再平票再错值，正确沿重置超时。同动作先处理沿再超时再截止。
理想为西1东1西2东2…，每代 (1-ab,a)，首西启动，之后每个正确西沿一圈。故障永久截断该读口。
环境四输入等权。每段 Python Random(990000000+F*1000000+ppm*10+100*小B+大B)，先小再大各64个 int(64U)。
六口共用索引，重复20000次，按大减小，逐项95%升序零基[499,19499]，不作家族校正。
S 两段 T、K 四个下限全正为入围。所有 strict 入围者均追击。若仅 wait 入围，追击最强 wait 一组。
最强按两段 K 下限的最小值从大到小，再按两段 T 下限的最小值从大到小，再低 ppm、低协议号优先。
每个入选档一次跑全六口。L=同档新带14,18，H=6144。N=同档5B普通段只取本行，西门不变，B=6,10,14，H=4096。
两组各格64环境×4输入。未入选口在追击中仅描述，不替换。若均未入围则不追击。
严判 5B 任一记圈均列作疑似假圈，入选口三尺度须全零才放行，另列实际均值，不推断偶合必是物理假圈。
L 按题意 T 点差>0 且 K 上限>=0；另报 T 下限是否>0。存在 strict 入围且同口通过 N,L 则 PASS。
未获 PASS 时，入围口全部在 N 泄漏则 FAIL。仅 wait 合格而且无泄漏至多 PARTIAL；局部外推失守为 PARTIAL。
若无入围且所有 strict 均无双段显著正 K 则按明确 FAIL 条款判 FAIL，其余为 PARTIAL。保留相交条款的分项证据。
固定校验为 C99 与独立 Python 枚举门表、每格 r=0 四输入前4096微事件逐步对照，旧例完整重放。
"""
P=(10500,15000,20000,25000,30000)
INPUT=('00','01','10','11')
READERS=('P1s','P1w','P2s','P2w','P3s','P3w')
def sha(x):return hashlib.sha256(x).hexdigest()
def seed(group,ppm,B,r):
    if group=='O':return 970001014040
    return 980000000000+(2 if group=='L' else 1)*1000000000+ppm*10000+B*1000+10*r
def bseed(group,ppm,a,b):return 990000000+(2 if group=='L' else 1)*1000000+ppm*10+100*a+b
def sizes(group):return (14,18) if group=='L' else (6,10,14)
def H(group):return 6144 if group=='L' else 4096
LOCK='46cdd6a9afb8092ce1a32d13b91e0e6be0ee26070efc5e8a90927d45e9e9ef30'
assert sha(PREREG.encode())==LOCK
# C99 physical simulator and six passive instruments. There is no feedback
# from a reader or scorer to the simulation. Only the driver can stop work.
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
#define MAXM 4536
#define NS 6
#define CAP 512
static Byte gate[262144],west[64],w[MAXM];
static int B,M,D,nbr[MAXM][3],port[MAXM],start[4],lo[18],width,end;
static void gates(void){
 for(int i=0;i<64;i++){
   int a=i/2%2,b=i/16%2;
   west[i]=9*(1-i%2)+2*(1-a*b)+16*a;
 }
 for(int ix=0;ix<262144;ix++){
   int v[2]={0,0},ok=1,present=1;
   for(int ch=0;ch<2;ch++){
     int mask=0;
     for(int k=0;k<3;k++){
       int u=(ix>>(6*k+3*ch))&7;
       if(u<4){mask|=1<<u;v[ch]=u;}
     }
     if(!mask)present=0;
     if(mask&(mask-1))ok=0;
   }
   gate[ix]=!present?65:(!ok||((v[0]^v[1])&1))?64:v[0]+8*v[1];
 }
}
static void layout(int dead,int H){
 M=14*B*B;D=2*M;end=H*D;width=B<13?B:13;
 for(int j=0;j<4;j++)start[j]=(7*(j%2)+3*(j/2))*B*B;
 for(int i=0;i<M;i++){
    int y=i%B,a=(i+M-B)%M,spread=(!dead || i<B);
    nbr[i][0]=a;nbr[i][1]=a-(spread&&y>0);nbr[i][2]=a+(spread&&y+1<B);
    port[i]=-1;
    for(int j=0;j<4;j++)if(i>=start[j]&&i<start[j]+B)port[i]=j;
    if(i<B){
       int l=y-6;
       if(l<0)l=0;
       if(l+width>B)l=B-width;
       lo[y]=M-B+l;
    }
 }
}
static inline int change(int f){
 int i=f>>1,ch=f&1,*t=nbr[i],old=w[i],v=gate[(w[t[0]]<<12)|(w[t[1]]<<6)|w[t[2]]];
 if(v==64)return -1;
 if(v==65)v=old|(4<<(3*ch));
 else{
    if(i<B){
       int matches=0;
       for(int j=lo[i];j<lo[i]+width;j++)matches+=w[j]==v;
       if(matches*2<=width)return -1;
       v=west[v];
    }
    v=ch?((v&56)|(old&7)):((v&7)|(old&56));
 }
 if(v==old)return -1;
 w[i]=v;return i;
}
typedef struct {int a,f,z,q,l,r,x,y,out;Byte raw[18];} Event;
typedef struct {int prev[2],wait,limit,delays;} Reader;
typedef struct {
 int last,side,h,k,input,level,cnt,act,flips,changes;
 const char *why;double clock;Event stream[CAP];Byte final[MAXM];
} Score;
static Reader readers[NS];
static Score scores[NS];
static int A,F,changes,left;
static double clocktime;
static Byte snap[4][18];static int snapped;
static inline int emit(Reader *r,const Byte *row,int z,Event *e){
 int q=1-r->prev[z],l=0,b=0,x=0,y=0;
 for(int j=0;j<B;j++){
    int u=row[j];
    if((u&5)==q){l++;x+=(u>>1)&1;}
    if(((u>>3)&5)==q){b++;y+=(u>>4)&1;}
 }
 if(l<r->limit||b<r->limit)return 0;
 int tie=(x*2==l||y*2==b);
 if(tie&&r->wait){r->delays++;return 0;}
 r->prev[z]=q;
 e->q=q;e->z=z;e->l=l;e->r=b;e->x=x;e->y=y;
 e->out=tie?-1:2*(x*2>l)+(y*2>b);
 memcpy(e->raw,row,B);return 1;
}
static void stop(Score *s,const char *why){
 s->act=A;s->flips=F;s->changes=changes;s->clock=clocktime;
 s->why=why;memcpy(s->final,w,M);left--;
}
static void grade(Score *s,Event *e){
 e->a=A;e->f=F;
 assert(s->cnt<CAP);s->stream[s->cnt++]=*e;
 if(e->z!=s->side){stop(s,"order");return;}
 if(e->out<0){stop(s,"tie");return;}
 // The reference is computed only after emission.
 if(!s->side){
    int x=s->input>>1,y=s->input&1;
    s->level=2*(1-x*y)+x;
 }
 if(e->out!=s->level){stop(s,"data");return;}
 if(s->side){s->input=s->level;s->h++;}
 else if(s->h>1)s->k++;
 s->side^=1;s->last=A;
}
static void observe(int j){
 for(int m=j<2?0:4;m<(j<2?4:6);m++){
   Score *s=&scores[m];if(s->why)continue;
   Event e={0};
   if(emit(&readers[m],w+start[j],j&1,&e))grade(s,&e);
 }
}
static void hex(const Byte *p,int n){
 static const char *digits="0123456789abcdef";
 for(int i=0;i<n;i++){putchar(digits[p[i]/16]);putchar(digits[p[i]%16]);}
}
static void report(int input){
 printf("{\"input\":\"%d%d\",\"runs\":[",input/2,input%2);
 for(int i=0;i<NS;i++){
    Score *s=scores+i;
    printf("%s{\"act\":%d,\"flips\":%d,\"changes\":%d,\"clock\":%.9f,\"K\":%d,\"why\":\"%s\",\"delays\":%d,\"events\":[",
      i?",":"",s->act,s->flips,s->changes,s->clock,s->k,s->why,readers[i].delays);
    for(int j=0;j<s->cnt;j++){
      Event *e=s->stream+j;
      printf("%s[%d,%d,%d,%d,%d,%d,%d,%d,%d,\"",j?",":"",e->a,e->f,e->z,e->q,e->l,e->r,e->x,e->y,e->out);
      hex(e->raw,B);printf("\"]");
    }
    printf("],\"raw\":\"");hex(s->final,M);printf("\"}");
 }
 printf("],\"probe\":[");
 if(snapped)for(int j=0;j<4;j++){printf("%s\"",j?",":"");hex(snap[j],B);printf("\"");}
 printf("]}\n");
}
static void run(U seed,int ppm,int input,int probe,int trace){
 U flips=mix(seed),actions=mix(seed+1),choice=mix(seed+2),dt=mix(seed+3);
 double ratio=(3*ppm)/1000000.0,prob=ratio/(1+ratio),rate=D*(1+ratio);
 memset(w,2*(input>>1)+16*(input&1),M);
 memset(readers,0,sizeof readers);memset(scores,0,sizeof scores);
 A=F=changes=snapped=0;clocktime=0;left=NS;int next=1024*D;
 for(int i=0;i<NS;i++){
    scores[i].input=input;scores[i].h=1;
    readers[i].wait=i%2;readers[i].limit=i<2?B/2+1:(3*B+3)/4;
 }
 while(A<end && (left || (probe&&!snapped))){
   clocktime-=log1p(-rnd(&dt))/rate;
   int hit=rnd(&choice)<prob;
   int f,i;
   if(hit){f=(int)(rnd(&flips)*(6*M));i=f/6;F++;w[i]^=1<<(f%6);}
   else{f=(int)(rnd(&actions)*D);A++;i=change(f);changes+=i>=0;}
   if(i>=0 && port[i]>=0)observe(port[i]);
   if(probe&&A==7629782&&F==240306){
     for(int j=0;j<4;j++)memcpy(snap[j],w+start[j],B);
     snapped=1;
   }
   if(A==next){
      next=end+1;
      for(int j=0;j<NS;j++)if(!scores[j].why){
         int due=scores[j].last+1024*D;
         if(due<=A)stop(&scores[j],"timeout");else if(due<next)next=due;
      }
   }
   if(trace){
     printf("%d %d %d %d\n",hit,f,i,w[hit?f/6:f/2]);
     if(A+F==trace)break;
   }
 }
 for(int j=0;j<NS;j++)if(!scores[j].why)stop(&scores[j],trace?"prefix":"H");
 if(probe&&!trace)assert(snapped);
 report(input);
}
int main(int argc,char **argv){
 gates();
 if(argc==1){fwrite(gate,1,sizeof gate,stdout);fwrite(west,1,sizeof west,stdout);return 0;}
 assert(argc==9);
 B=atoi(argv[1]);layout(atoi(argv[5]),atoi(argv[2]));
 int s=atoi(argv[6]);
 for(int i=0;i<4;i++)if(i==s||s<0)
    run(strtoull(argv[4],NULL,10),atoi(argv[3]),i,atoi(argv[7]),atoi(argv[8]));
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
def fast(exe,arg,s=None,trace=0):
    g,p,b,r=arg
    params=[b,H(g),p,seed(*arg),int(g=='N'),-1 if s is None else INPUT.index(s),int(g=='O'),trace]
    lines=iter(subprocess.check_output([str(exe),*map(str,params)]).splitlines())
    result=[]
    for label in INPUT if s is None else (s,):
        record=[tuple(map(int,next(lines).split())) for _ in range(trace)]
        x=json.loads(next(lines))
        assert x['input']==label
        for v in x['runs']:v['raw']=pack(bytes.fromhex(v['raw']))
        if trace:x['trace']=record
        result.append(x)
    assert not list(lines)
    return result
def matrix(group,ppms):
    return [(group,p,b,r) for p in ppms for b in sizes(group) for r in range(64)]
OLD=('O',10500,14,4)
def simulate(job):
    arg,exe=job
    s='00' if arg==OLD else None
    x=fast(exe,arg,s) if exe else [scalar(arg,i) for i in (INPUT if not s else (s,))]
    return dict(**group_info(arg),rows=x)

# Scalar implementation: independent parent construction, set intersection
# of live words by unanimity, and a Python-only sampling/score path.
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
def agree(a,b,c):
    left={u%8 for u in (a,b,c) if u%8<4}
    right={u//8 for u in (a,b,c) if u//8<4}
    if not left or not right:return 65
    if len(left)!=1 or len(right)!=1:return 64
    l,r=left.pop(),right.pop()
    if l%2!=r%2:return 64
    return l+8*r
def table():
    return bytes(agree(i//4096,i//64%64,i%64) for i in range(64**3))+bytes(map(physical_nand,range(64)))
def strip(raw,q):
    votes=[]
    for d in (0,3):
        participants=[(a>>d)%8 for a in raw if (a>>d)%8<4 and (a>>d)%2==q]
        votes.append((len(participants),sum(v//2 for v in participants)))
    (l,x),(b,y)=votes
    return l,b,x,y
def observe(raw,prev,z,limit,wait):
    q=1-prev[z]
    l,b,x,y=strip(raw,q)
    if min(l,b)<limit:return None
    tie=2*x==l or 2*y==b
    if tie and wait:return False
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
def scalar(arg,s,trace=0,lut=None):
    group,ppm,B,r=arg
    D=28*B**2;M=D//2
    assert arg!=OLD or s=='00'
    if lut is None:lut=table()
    rng=[numbers(seed(*arg)+k).__next__ for k in range(4)]
    noise,action,kind,dt=rng;ratio=3*ppm/1e6
    rate=D*(1+ratio);chance=ratio/(1+ratio)
    parents=[];wide=[]
    cuts=[l*B*B for l in (0,7,3,10)]
    view={i+y:j for j,i in enumerate(cuts) for y in range(B)}
    for i in range(M):
        x,y=divmod(i,B);base=(x-1)%(14*B)*B
        rows=(y,y,y) if group=='N' and x else (y,max(0,y-1),min(B-1,y+1))
        parents.append(tuple(base+j for j in rows))
        if x==0:
            wide.append([base+j for j in sorted(range(B),key=lambda t:(abs(t-y),t))[:13]])
    w=bytearray([2*int(s[0])+16*int(s[1])])*M
    prev=[[0,0] for _ in READERS]
    last=[0]*6
    runs=[dict(events=[],delays=0,K=0) for _ in READERS]
    active=set(range(6));probe=[];lines=[]
    A=F=changed=0;t=0.;end=H(group)*D;due=1024*D
    def stop(j,why):
        active.remove(j)
        runs[j].update(act=A,flips=F,changes=changed,clock=round(t,9),why=why,raw=pack(w))
    while A<end and (active or (group=='O' and not probe)):
        t-=math.log1p(-dt())/rate
        hit=kind()<chance
        if hit:
            f=int(noise()*(6*M));site,u=divmod(f,6)
            F+=1;w[site]^=1<<u;i=site
        else:
            f=int(action()*D);site,c=divmod(f,2);A+=1
            a,b,d=parents[site]
            v=lut[4096*w[a]+64*w[b]+w[d]]
            old=w[site];new=old
            if v==65:new=old|(32 if c else 4)
            elif v<64:
                if site<B:
                    pins=wide[site]
                    if 2*sum(w[p]==v for p in pins)>len(pins):v=physical_nand(v)
                    else:v=64
                if v!=64:new=(old%8+8*(v//8)) if c else ((old//8)*8+v%8)
            i=-1
            if new!=old:
                w[site]=new;changed+=1;i=site
        if i in view:
            k=view[i];z=k%2;offset=cuts[k]
            raw=w[offset:offset+B]
            for j in (range(4) if k<2 else (4,5)):
                if j not in active:continue
                limit=B//2+1 if j<2 else math.ceil(.75*B)
                evt=observe(raw,prev[j],z,limit,j%2)
                v=runs[j]
                if evt is False:v['delays']+=1
                if not evt:continue
                e=[A,F,*evt];idx=len(v['events']);v['events'].append(e)
                why=fault(s,idx,e)
                if why:stop(j,why)
                else:
                    if idx>0 and not idx%2:v['K']+=1
                    last[j]=A
        if group=='O' and A==7629782 and F==240306:
            probe=[w[u:u+B].hex() for u in cuts]
        if A>=due:
            for j in list(active):
                if A-last[j]>=1024*D:stop(j,'timeout')
            due=min((last[j]+1024*D for j in active),default=end+1)
        if trace:
            lines.append((int(hit),f,i,w[site]))
            if A+F==trace:break
    for j in list(active):stop(j,'prefix' if trace else 'H')
    row=dict(input=s,runs=runs,probe=probe)
    if trace:row['trace']=lines
    return row
def same(x,y):
    assert x['input']==y['input'] and x['probe']==y['probe'] and x.get('trace')==y.get('trace')
    assert len(x['runs'])==len(y['runs'])==6
    for m,a,b in zip(READERS,x['runs'],y['runs']):
        assert a.keys()==b.keys()
        for k in a:
            if k=='clock':assert abs(a[k]-b[k])<1e-6
            elif k=='raw':assert unpack(a[k])==unpack(b[k])
            else:assert a[k]==b[k],(m,k,str(a[k])[:100],str(b[k])[:100])

def CI(left,right,rs):
    # 12 fields, two per passive reader. A common integer time lattice
    # prevents quantile rounding from changing a sign or a zero.
    unit=math.lcm(28*left[0]['B']**2,28*right[0]['B']**2)
    def enc(g):
        scale=unit//(28*g['B']**2)
        data=[]
        for j in range(6):
            data.extend((sum(x['runs'][j]['act'] for x in g['rows'])*scale,
                         sum(x['runs'][j]['K'] for x in g['rows'])))
        assert max(data)*64<1<<47
        return sum(n<<(48*i) for i,n in enumerate(data))
    a=list(map(enc,left));b=list(map(enc,right))
    assert len(a)==len(b)==64
    bias=sum(1<<(48*i+47) for i in range(12))
    choose=random.Random(rs).choices
    draws=[bias-sum(choose(a,k=64))+sum(choose(b,k=64)) for _ in range(20000)]
    result=dict(seed=rs,unit=unit)
    for i in range(12):
        def get(v):return ((v>>(48*i))&((1<<48)-1))-(1<<47)
        vals=sorted(map(get,draws));den=256*(unit if i%2==0 else 1)
        result.setdefault(READERS[i//2],{})['TK'[i%2]]=[v/den for v in
            (get(bias-sum(a)+sum(b)),vals[499],vals[19499])]
    return result
def stats(gs):
    assert len(gs)==64
    B=gs[0]['B'];D=28*B**2
    out={}
    for j,name in enumerate(READERS):
        runs=[x['runs'][j] for g in gs for x in g['rows']]
        acts=sum(v['act'] for v in runs);count=sum(v['K'] for v in runs)
        causes=collections.Counter(v['why'] for v in runs)
        out[name]=dict(T=acts/(D*256),K=count/256,totalK=count,
            positive_env=sum(any(x['runs'][j]['K']>0 for x in g['rows']) for g in gs),
            zero=sum(v['K']==0 for v in runs),maxK=max(v['K'] for v in runs),
            why={k:causes[k] for k in ('H','timeout','order','tie','data')},
            delayed=sum(v['delays']>0 for v in runs),act=acts,flips=sum(v['flips'] for v in runs),
            per1000=1000*D*count/acts,
            inputs={s:[sum(v['act'] for v in runs[i::4])/(D*64),sum(v['K'] for v in runs[i::4])/64]
                for i,s in enumerate(INPUT)})
    return out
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
def select(scan):
    rank={}
    for mode in ('s','w'):
        passing=[]
        for p in P:
            ci=scan[str(p)]['ci']
            for m in READERS:
                if m[-1]!=mode:continue
                k,t=[min(c[m][f][1] for c in ci.values()) for f in ('K','T')]
                if k>0 and t>0:passing.append([p,m,k,t])
        rank[mode]=sorted(passing,key=lambda x:(-x[2],-x[3],x[0],x[1]))
    chosen=rank['s'] or rank['w'][:1]
    return dict(rank=rank,chosen=chosen,ppms=sorted(set(x[0] for x in chosen)))
def verdict(scan,selection,other):
    outcomes=[]
    for p,m,_,_ in selection['chosen']:
        ci=other['L'][str(p)]['ci']['14-18'][m]
        neg=other['N'][str(p)]['grid']
        counts=[neg[str(b)][m]['totalK'] for b in (6,10,14)]
        outcomes.append(dict(ppm=p,reader=m,negative_K=counts,negative_ok=sum(counts)==0,
           local_ok=ci['T'][0]>0 and ci['K'][2]>=0,local_T_lower_positive=ci['T'][1]>0))
    kpass=[[p,m] for p in P for m in READERS[::2]
           if all(v[m]['K'][1]>0 for v in scan[str(p)]['ci'].values())]
    if any(v['reader'][-1]=='s' and v['negative_ok'] and v['local_ok'] for v in outcomes):label='PASS'
    elif outcomes and not any(v['negative_ok'] for v in outcomes):label='FAIL'
    elif not outcomes and not kpass:label='FAIL'
    else:label='PARTIAL'
    return dict(label=label,outcomes=outcomes,strict_both_K=kpass)

def cross(exe,doc,old_full=True):
    # A trace records each random choice, site actually changed (or -1)
    # and its resulting 6-bit word. Single-site changes + initial state
    # suffice to check the entire lattice after each event by induction.
    lut=table()
    assert subprocess.check_output([str(exe)])==lut
    records={}
    for g in doc['groups']:
        if g['r']:continue
        arg=g['group'],g['ppm'],g['B'],0
        batch=fast(exe,arg,trace=4096)
        dig=hashlib.sha256()
        for x in batch:
            y=scalar(arg,x['input'],trace=4096,lut=lut)
            same(x,y)
            dig.update(json.dumps(y['trace'],separators=(',',':')).encode())
        records['%s/%d/%d'%arg[:3]]=dig.hexdigest()
    if old_full:
        x=doc['old']['rows'][0]
        same(x,fast(exe,OLD,'00')[0])
        same(x,scalar(OLD,'00',lut=lut))
    return dict(gate=sha(lut),prefix=records,events=len(records)*4*4096,old_full=old_full)

def verify_row(g,row):
    s=row['input'];B=g['B'];D=28*B*B;end=D*g['H']
    assert len(row['runs'])==6
    if g['group']=='O':
        west=list(bytes.fromhex(row['probe'][0]))
        assert west==[39,19,19,23,18,26,25,27,25,25,18,26,25,25]
        assert strip(west,1)==(8,8,3,8)
    else:assert row['probe']==[]
    done={}
    for j,v in enumerate(row['runs']):
        assert 0<=v['changes']<=v['act']<=end and v['flips']>=0 and v['clock']>0
        raw=unpack(v['raw'])
        assert len(raw)==D//2 and max(raw)<64
        key=v['act'],v['flips']
        assert done.setdefault(key,raw)==raw
        a=f=ok=0;bad=None
        prev=[0,0]
        threshold=B//2+1 if j<2 else math.ceil(.75*B)
        for idx,e in enumerate(v['events']):
            assert bad is None and a<=e[0]<=v['act'] and f<=e[1]<=v['flips'] and a+f<e[0]+e[1]
            assert e[0]-a<=1024*D
            a,f=e[:2];u=bytes.fromhex(e[9])
            assert len(u)==B and max(u)<64
            assert observe(u,prev,e[2],threshold,j%2)==e[2:]
            bad=fault(s,idx,e)
            if not bad:ok+=1
            if (a,f)==key:
                pos=(e[2]*7+(3 if j>=4 else 0))*B*B
                assert raw[pos:pos+B]==u
        if bad:assert v['why']==bad and (a,f)==key
        elif v['why']=='timeout':assert v['act']==a+1024*D
        else:assert v['why']=='H' and v['act']==end and end-a<1024*D
        assert v['K']==max(0,(ok-1)//2)
        if j%2==0:assert v['delays']==0
        else:
            strict=row['runs'][j-1];events=strict['events']
            if events and events[-1][8]==-1:
                assert v['delays']>=1 and events[:-1]==v['events'][:len(events)-1]
            else:assert v==strict
def verify(doc):
    assert doc['prereg']==PREREG and doc['lock']==LOCK and doc['readers']==list(READERS)
    args=matrix('S',P);groups=doc['groups']
    scan=summary('S',P,groups)
    sel=select(scan)
    assert scan==doc['S'] and doc['selection']==sel
    other={}
    for g in ('L','N'):
        args+=matrix(g,sel['ppms'])
        other[g]=summary(g,sel['ppms'],groups)
        assert other[g]==doc[g]
    assert doc['verdict']==verdict(scan,sel,other)
    assert len(groups)==len(args)
    for arg,g in zip([OLD]+args,[doc['old']]+groups):
        assert {k:v for k,v in g.items() if k!='rows'}==group_info(arg)
        assert [x['input'] for x in g['rows']]==(['00'] if arg==OLD else list(INPUT))
        for row in g['rows']:verify_row(g,row)
    if 'cross' in doc:
        assert doc['cross']['gate']==sha(table())
        assert len(doc['cross']['prefix'])==len(args)//64
        assert doc['cross']['events']==len(args)//64*4*4096 and doc['cross']['old_full']
    print('VERIFY OK',len(groups),'groups,',len(groups)*24,'reader outcomes + old case,',doc['verdict']['label'],flush=True)
def batch(args,exe,jobs):
    pool=concurrent.futures.ThreadPoolExecutor if exe else concurrent.futures.ProcessPoolExecutor
    with pool(jobs) as worker:
        yield from worker.map(simulate,[(a,exe) for a in args])
def run(exe,jobs):
    old=simulate((OLD,exe))
    groups=list(batch(matrix('S',P),exe,jobs))
    scan=summary('S',P,groups);sel=select(scan);other={}
    for g in ('L','N'):
        groups.extend(batch(matrix(g,sel['ppms']),exe,jobs))
        other[g]=summary(g,sel['ppms'],groups)
    doc=dict(prereg=PREREG,lock=LOCK,readers=list(READERS),old=old,groups=groups,S=scan,
             selection=sel,**other,verdict=verdict(scan,sel,other))
    if exe:doc['cross']=cross(exe,doc)
    verify(doc)
    RESULT.write_text(json.dumps(doc,ensure_ascii=False,separators=(',',':'))+'\n')
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('cmd',choices=['run','one','verify'])
    ap.add_argument('group',choices=['S','L','N','O'],nargs='?')
    ap.add_argument('ppm',type=int,nargs='?')
    ap.add_argument('B',type=int,nargs='?')
    ap.add_argument('r',type=int,nargs='?')
    ap.add_argument('input',choices=INPUT,nargs='?')
    ap.add_argument('--jobs',type=int,default=7)
    ap.add_argument('--fast',action='store_true',help='use embedded C99 with system cc')
    ap.add_argument('--cross',action='store_true',help='verify cross-implementation checks or compare one complete run')
    ap.add_argument('--all',action='store_true',help='verify every complete trajectory from its seed')
    ap.add_argument('--force',action='store_true',help='run: replace existing results')
    a=ap.parse_args()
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
            if a.group=='O':
                if any(i is not None for i in (a.ppm,a.B,a.r,a.input)):ap.error('use one O')
                arg=OLD;s='00'
            else:
                arg=a.group,a.ppm,a.B,a.r;s=a.input
                if not s or a.ppm not in P or a.B not in sizes(a.group) or not 0<=a.r<64:ap.error('one S ppm B r input, or one O')
                if a.group!='S' and (not doc or a.ppm not in doc['selection']['ppms']):ap.error('not selected')
            x=fast(exe,arg,s)[0] if exe else scalar(arg,s)
            if a.cross:same(x,scalar(arg,s))
            g=group_info(arg);verify_row(g,x)
            if doc:
                original=doc['old'] if arg==OLD else next(t for t in doc['groups'] if all(t[k]==v for k,v in g.items()))
                same(x,original['rows'][INPUT.index(s)])
            print(json.dumps(dict(**g,matched=doc is not None,readers=READERS,row=x)))
        else:
            if a.cross:
                trial=cross(exe,doc)
                if 'cross' in doc:assert trial==doc['cross']
                print('C99/Python cross OK',trial['events'],'micro-events and old case',flush=True)
            if a.all:
                args=[OLD]+[(g['group'],g['ppm'],g['B'],g['r']) for g in doc['groups']]
                for i,(v,orig) in enumerate(zip(batch(args,exe,a.jobs),[doc['old']]+doc['groups'])):
                    for x,y in zip(v['rows'],orig['rows']):same(x,y)
                    if i%64==0:print(i,'groups replayed',flush=True)
                print('ALL OK')
if __name__=='__main__':main()

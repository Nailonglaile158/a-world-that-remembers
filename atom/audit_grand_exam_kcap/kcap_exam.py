#!/usr/bin/env python3
"""Round 49 fixed 25-cycle external audit. Standard Python 3.9+, optional C99."""
import argparse, base64, collections, concurrent.futures, hashlib, json, math, os
from pathlib import Path
import random, subprocess, sys, tempfile, time, zlib
ROOT=Path(__file__).resolve().parent
if Path.cwd()!=ROOT or sys.version_info<(3,9) or not __debug__:
    raise SystemExit('Use Python 3.9+ without -O from the script directory.')
RESULT=Path('kcap_results.json')
PREREG="""R49 KCAP v1
S 仅 15000、17000 ppm，B=6,10,14，H_safe=32768。每格 r=0..63，00,01,10,11 独立初态共享事件带前缀，双口独立停止。
沿用 core49 原门和前轮 SplitMix64。D=28B²，p=ppm/10⁶。每事件先抽 Exp(D(1+3p))，以 3p/(1+3p) 均匀单翻，否则均匀单动作。T=动作数/D。
种子 990000000000+F×10⁹+10000×ppm+1000B+10r，S,N 的 F=1，L 的 F=2。偏移 0,1,2,3 为翻位、动作、事件类别、驻留时间。
只读原始字。P2s 取层 0,7 首列，P3s 取层 3,10 首列。两侧前相位初始 0。两路各自未擦除且新相位槽数均达 ceil(3B/4) 即在各自合格槽表决。
输出后才判 order、tie、data。西1东1西2东2依次核对 (1-ab,a)，首西启动，此后每正确西沿计一圈。满25即 KCAP。再判连续1024D动作无正确沿 timeout，最后判 H_safe。
单圈失效率=四类故障数/总K，零分母记未定义。H_safe 另列。仅 data 终点中同一错误完整字覆盖至少75%全宽才计一致错字。
四输入等权。每段 Random(990000000+F×10⁶+10×ppm+100×小B+大B)，先小后大各抽64个 int(64U)，两口共用。20000次大减小，逐项95%零基[499,19499]，报 K、T、KCAP 比例。同带4096前缀仅诊断。
双段 K 下限均正才入围。按两段 K 下限的最小值最大选档，同分优先低 ppm 再 P2s。胜档立即追击 L=14,18 同取49152，N=6,10,14 同取32768，样本同 S。N 仅普通段取消横向冗余，西门不动。
胜档两口分别核查，不能拼接。N 各尺度平均 K≤0.05 且无 KCAP 算塌缩。L 要求 ΔK 上限≥0 且 18 完整存活率不低于14或单圈失效率不高于14，后两项括为一组。
胜档存在同口 S 两段 K、T 下限全正且 N、L 通过则 PASS。无入围或胜档入围口全部未通过 N 则 FAIL。其余 PARTIAL。
"""
def sha(x):return hashlib.sha256(x).hexdigest()
LOCK='eeb9028a220de61c0eb5e3409e476a0b09874ef94a608fbb457cf76013d3eea8'
assert sha(PREREG.encode())==LOCK
P=(15000,17000)
INPUT=('00','01','10','11')
READERS=('P2s','P3s')
def seed(group,ppm,B,r):
    return 990000000000+(2 if group=='L' else 1)*1000000000+ppm*10000+B*1000+10*r
def bseed(group,ppm,a,b):return 990000000+(2 if group=='L' else 1)*1000000+ppm*10+100*a+b
def sizes(group):return (14,18) if group=='L' else (6,10,14)
def H(group):return 49152 if group=='L' else 32768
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
#define MAXM 4536
#define NS 2
#define CAP 52
static Byte gate[262144],west[64],board[4][MAXM];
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
static inline int change(Byte *w,int f){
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
typedef struct {int prev[2],limit;} Reader;
typedef struct {
 int last,side,h,k,input,level,cnt,act,flips,changes;
 const char *why;double clock;Event stream[CAP];Byte final[MAXM];
} Score;
static Reader readers[4][NS];
static Score scores[4][NS];
static int A,F,changes[4],left;
static double clocktime;
static inline int emit(Reader *r,const Byte *row,int z,Event *e){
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
 memcpy(e->raw,row,B);return 1;
}
static void stop(int u,Score *s,const char *why){
 s->act=A;s->flips=F;s->changes=changes[u];s->clock=clocktime;
 s->why=why;memcpy(s->final,board[u],M);left--;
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
    printf("],\"raw\":\"");hex(s->final,M);printf("\"}");
 }
 printf("]}\n");
}
static void run(U seed,int ppm,int single,int trace){
 U flips=mix(seed),actions=mix(seed+1),choice=mix(seed+2),dt=mix(seed+3);
 double ratio=(3*ppm)/1000000.0,prob=ratio/(1+ratio),rate=D*(1+ratio);
 int first=single<0?0:single,limit=single<0?4:single+1;
 memset(readers,0,sizeof readers);memset(scores,0,sizeof scores);
 A=F=0;clocktime=0;left=NS*(limit-first);int next=1024*D;
 for(int u=first;u<limit;u++){
    memset(board[u],2*(u>>1)+16*(u&1),M);
    for(int j=0;j<NS;j++){
       scores[u][j].input=u;scores[u][j].h=1;
       readers[u][j].limit=(3*B+3)/4;
    }
 }
 while(A<end && left){
   clocktime-=log1p(-rnd(&dt))/rate;
   int hit=rnd(&choice)<prob;
   int f;
   if(hit){f=(int)(rnd(&flips)*(6*M));F++;}
   else{f=(int)(rnd(&actions)*D);A++;}
   for(int u=first;u<limit;u++){
      if(scores[u][0].why&&scores[u][1].why)continue;
      int i;
      if(hit){i=f/6;board[u][i]^=1<<(f%6);}
      else{i=change(board[u],f);changes[u]+=i>=0;}
      if(i>=0 && port[i]>=0)observe(u,port[i]);
      if(trace)printf("%d %d %d %d\n",hit,f,i,board[u][hit?f/6:f/2]);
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
 if(argc==1){fwrite(gate,1,sizeof gate,stdout);fwrite(west,1,sizeof west,stdout);return 0;}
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
def fast(exe,arg,s=None,trace=0):
    g,p,b,r=arg
    params=[b,H(g),p,seed(*arg),int(g=='N'),-1 if s is None else INPUT.index(s),trace]
    assert not trace or s in INPUT
    lines=iter(subprocess.check_output([str(exe),*map(str,params)]).splitlines())
    result=[]
    for label in INPUT if s is None else (s,):
        record=[tuple(map(int,next(lines).split())) for _ in range(trace)]
        x=json.loads(next(lines))
        assert x['input']==label
        for v in x['runs']:
            v['raw']=pack(bytes.fromhex(v['raw']))
            v['T']=v['act']/(28*b*b)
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
def short(v,B):
    # No action at the diagnostic cut may be confused with a subsequent
    # flip having the very same action counter. Detect any ambiguous case.
    end=4096*28*B*B
    if v['act']<end:return v['K'],v['T'],v['why']
    assert v['act']!=end and all(e[0]!=end for e in v['events'])
    return max(0,(sum(e[0]<end for e in v['events'])-1)//2),4096,'H4096'
def stats(gs):
    B=gs[0]['B'];out={}
    for j,m in enumerate(READERS):
        vs=[x['runs'][j] for g in gs for x in g['rows']]
        assert len(vs)==256
        counts=collections.Counter(v['why'] for v in vs)
        f=sum(counts[k] for k in FAILURES)
        n=sum(v['K'] for v in vs);acts=sum(v['act'] for v in vs)
        out[m]=dict(T=acts/(28*B*B*256),K=n/256,S=counts['KCAP']/256,totalK=n,
                failures=f,fail_per_K=f/n if n else None,
                wrong75=sum(wrong_word(v,B) for v in vs),
                why={k:counts[k] for k in ('KCAP',*FAILURES,'H_safe')},
                zero=sum(v['K']==0 for v in vs),maxK=max(v['K'] for v in vs),
                nonzero_env=sum(any(x['runs'][j]['K'] for x in g['rows']) for g in gs),
                attempts=acts,flips=sum(v['flips'] for v in vs),
                inputs={s:[sum(v['K'] for v in vs[i::4])/64,
                           sum(v['act'] for v in vs[i::4])/(64*28*B*B),
                           sum(v['why']=='KCAP' for v in vs[i::4])/64] for i,s in enumerate(INPUT)})
        if gs[0]['group']=='S':
            pref=[short(v,B) for v in vs]
            out[m]['prefix4096']=dict(K=sum(x[0] for x in pref)/256,
               T=math.fsum(x[1] for x in pref)/256,why=dict(collections.Counter(x[2] for x in pref)))
    return out
def CI(left,right,rs):
    unit=math.lcm(28*left[0]['B']**2,28*right[0]['B']**2)
    def enc(g):
        scale=unit//(28*g['B']**2);data=[]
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
def select(scan):
    ranked=[]
    for p in P:
        ci=scan[str(p)]['ci']
        for m in READERS:
            low=min(c[m]['K'][1] for c in ci.values())
            if low>0:ranked.append([p,m,low])
    ranked.sort(key=lambda x:(-x[2],x[0],x[1]))
    return dict(rank=ranked,ppms=[ranked[0][0]] if ranked else [])
def verdict(scan,sel,other):
    outcomes=[]
    for ppm,m,score in sel['rank']:
        if ppm!=sel['ppms'][0]:continue
        p=str(ppm)
        a,b=[other['L'][p]['grid'][str(w)][m] for w in (14,18)]
        n=[z[m] for z in other['N'][p]['grid'].values()]
        rates=[z['fail_per_K'] for z in (a,b)]
        condition=b['S']>=a['S'] or (None not in rates and rates[1]<=rates[0])
        outcomes.append(dict(ppm=ppm,reader=m,
           T_ok=all(c[m]['T'][1]>0 for c in scan[p]['ci'].values()),
           N_ok=all(v['K']<=.05 and v['S']==0 for v in n),
           L_ok=other['L'][p]['ci']['14-18'][m]['K'][2]>=0 and condition))
    if any(v['T_ok'] and v['N_ok'] and v['L_ok'] for v in outcomes):label='PASS'
    elif not any(v['N_ok'] for v in outcomes):label='FAIL'
    else:label='PARTIAL'
    return dict(label=label,outcomes=outcomes)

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
def scalar(arg,s,trace=0,lut=None):
    group,ppm,B,r=arg
    D=28*B**2;M=D//2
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
    last=[0]*2
    runs=[dict(events=[],K=0) for _ in READERS]
    active={0,1};lines=[]
    A=F=changed=0;t=0.;end=H(group)*D;due=1024*D
    def stop(j,why):
        active.remove(j)
        runs[j].update(act=A,T=A/D,flips=F,changes=changed,clock=round(t,9),why=why,raw=pack(w))
    while A<end and active:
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
        if trace:
            lines.append((int(hit),f,i,w[site]))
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

def cross(exe,groups):
    lut=table()
    assert subprocess.check_output([str(exe)])==lut
    records={}
    for arg in groups:
        if arg[-1]:continue
        dig=hashlib.sha256()
        for s in INPUT:
            x=fast(exe,arg,s,4096)[0]
            y=scalar(arg,s,trace=4096,lut=lut)
            same(x,y)
            dig.update(json.dumps(y['trace'],separators=(',',':')).encode())
        records['%s/%d/%d'%arg[:3]]=dig.hexdigest()
    return dict(gate=sha(lut),prefix=records,events=len(records)*4*4096)

def reference_ci(groups,group,ppm,a,b,expected):
    # Independent, non-packed computation for verify; generate explicit
    # environment indices and sum columns separately.
    lattice=math.lcm(28*a*a,28*b*b)
    def data(B):
        mat=[]
        for g in groups:
            if (g['group'],g['ppm'],g['B'])!=(group,ppm,B):continue
            line=[]
            for j in range(2):
                obs=[row['runs'][j] for row in g['rows']]
                line.extend([sum(v['K'] for v in obs),sum(v['act'] for v in obs)*(lattice//(28*B*B)),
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
    s=row['input'];B=g['B'];D=28*B*B;end=D*g['H']
    assert len(row['runs'])==2
    done={}
    for j,v in enumerate(row['runs']):
        assert 0<=v['changes']<=v['act']<=end and v['flips']>=0 and v['clock']>0
        assert v['T']==v['act']/D and 0<=v['K']<=25
        raw=unpack(v['raw'])
        assert len(raw)==D//2 and max(raw)<64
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
                assert raw[pos:pos+B]==u
        if bad:assert v['why']==bad and (a,f)==key
        elif ok==51:assert v['why']=='KCAP' and (a,f)==key
        elif v['why']=='timeout':assert v['act']==a+1024*D
        else:assert v['why']=='H_safe' and v['act']==end and end-a<1024*D
        assert v['K']==max(0,(ok-1)//2)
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
    for arg,g in zip(args,groups):
        assert {k:v for k,v in g.items() if k!='rows'}==group_info(arg)
        assert [x['input'] for x in g['rows']]==list(INPUT)
        for row in g['rows']:verify_row(g,row)
    if 'cross' in doc:
        assert doc['cross']['gate']==sha(table())
        assert len(doc['cross']['prefix'])==len(args)//64
        assert doc['cross']['events']==len(args)//64*4*4096
    for group in ('S','L','N'):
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
    args=matrix('S',P)
    groups=list(batch(args,exe,jobs))
    scan=summary('S',P,groups);sel=select(scan);other={}
    print('Selection',sel,flush=True)
    for g in ('L','N'):
        new=matrix(g,sel['ppms']);args.extend(new)
        groups.extend(batch(new,exe,jobs))
        other[g]=summary(g,sel['ppms'],groups)
    doc=dict(prereg=PREREG,lock=LOCK,readers=list(READERS),groups=groups,S=scan,
             selection=sel,**other,verdict=verdict(scan,sel,other))
    if exe:doc['cross']=cross(exe,args)
    verify(doc)
    RESULT.write_text(json.dumps(doc,ensure_ascii=False,separators=(',',':'))+'\n')
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('cmd',choices=['run','one','verify'])
    ap.add_argument('group',choices=['S','L','N'],nargs='?')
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
            if doc and a.group!='S' and a.ppm not in doc['selection']['ppms']:ap.error('not selected')
            x=fast(exe,arg,s)[0] if exe else scalar(arg,s)
            if a.cross:same(x,scalar(arg,s))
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

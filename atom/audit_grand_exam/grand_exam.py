#!/usr/bin/env python3
"""独立复现实验。Python 3.9+ 标准库。默认标量；--fast 可选本地 C99 加速。
在本文件所在工作目录执行。one / verify / run 的参数见 --help。
"""
import argparse, base64, collections, concurrent.futures, hashlib, json, math, os
from pathlib import Path
import random, subprocess, tempfile, time, zlib, sys
ROOT=Path(__file__).resolve().parent
if Path.cwd()!=ROOT or not __debug__ or sys.version_info<(3,9):
    raise SystemExit("Use Python 3.9+, no -O, in script directory")
FILE=Path('grand_exam_results.json')
INPUTS=('00','01','10','11')
# model id, independent tape family, ppm background, sizes
S=(6,10,14)
PLAN={'CT':(1,1,10500,S),'L':(0,2,10500,(14,18)),
      'W':(0,3,10500,S),'4A':(2,4,5250,S),'I':(0,5,8500,S),
      '4B':(3,5,8500,S),'5A':(4,3,10500,S),'5B':(5,3,10500,S),'E':(6,6,8500,S)}
def params(case,B,r):
    model,fam,ppm,sizes=PLAN[case]
    assert B in sizes and 0<=r<64
    return model,B,6144 if case=='L' else 4096,ppm,970000000000+fam*1000000+B*1000+10*r
def boots(case,a,b):
    return 981000000+PLAN[case][1]*10000+a*100+b
def sha(data):
    return hashlib.sha256(data).hexdigest()
def pack(raw):
    return base64.b64encode(zlib.compress(raw,6)).decode()
def unpack(s):
    return zlib.decompress(base64.b64decode(s))

# Optional second implementation. Compile separate binaries. The BB binary
# has neither access to stamps nor any calls to the transaction monitor.
C=r"""
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <math.h>
#include <time.h>
#include <stdlib.h>
#include <assert.h>
typedef uint64_t U;
typedef unsigned char byte;
static inline U mix(U v){
 v=(v^(v>>30))*UINT64_C(0xbf58476d1ce4e5b9);
 v=(v^(v>>27))*UINT64_C(0x94d049bb133111eb);
 return v^(v>>31);
}
static inline double sample(U *p){
 *p+=UINT64_C(0x9e3779b97f4a7c15);
 return (mix(*p)>>11)*0x1p-53;
}
#define DRAW(p,n) ((int)(sample(&(p))*(n)))
#define MAX 4536
static int B,n,M,D,H,model,ppm,side,h,k,act,flips,joins,bursts,win,hole,when,changes;
static byte w[MAX],blocked[MAX],truth[2048],lut[262144],out[64];
static int pins[18][13],np[18],parent[MAX][3],zone[MAX],cell[MAX];
static double elapsed;
static char *reason;
static int ne,events[2048][10],bad[4];
static void build(){
 for(int a=0;a<64;a++){
   int q=1-(a&1),x=a/2%2,y=a/16%2;
   out[a]=9*q+2*(1-x*y)+16*x;
   for(int b=0;b<64;b++)for(int c=0;c<64;c++){
     int s[3]={a,b,c},v[2]={-1,-1},conflict=0;
     for(int j=0;j<3;j++)for(int u=0;u<2;u++){
       int t=(s[j]>>(3*u))&7;
       if(t&4)continue;
       if(v[u]!=-1 && v[u]!=t)conflict=1;
       v[u]=t;
     }
     lut[(a<<12)+(b<<6)+c]=(v[0]<0||v[1]<0)?65:
       (conflict||((v[0]^v[1])&1))?64:v[0]+8*v[1];
   }
 }
}
static void setup(){
 n=B*B;M=14*n;D=M*2;
 for(int i=0;i<M;i++){
   int j=(i+M-B)%M,y=i%B,l=i/n,c=(i/B)%B;
   parent[i][0]=j;
   parent[i][1]=j-(y>0 && (model!=5||i<B));
   parent[i][2]=j+(y<B-1 && (model!=5||i<B));
   cell[i]=(l%2?B-1-c:c)*B+y;
   zone[i]=(l==0||l==7)?1:(!c&&(l==3||l==5||l==10||l==12))?2:0;
   if(i>=B)continue;
   np[i]=0;
   for(int d=0;d<=(model==4?1:12);d++)for(int t=-d;t<=d;t+=2*d+1-(d>0)){
     if(y+t>=0&&y+t<B&&np[i]<13)pins[i][np[i]++]=j+t;
   }
 }
}
static void logedge(int z,int a,int b,int c,int d,int e,int f){
 assert(ne<2048);
 int row[10]={win,act,flips,z,a,b,c,d,e,f};
 memcpy(events[ne++],row,sizeof row);
}
#if STRICT
static int tag[2][MAX];
static inline int count(int i,int len,int v){
 int x=0;for(int j=i;j<i+len;j++)x+=w[j]==v;return x;
}
static int evidence(int i,int len,int g){
 int x=0;for(int j=i;j<i+len;j++)x+=(tag[0][j]==g && tag[1][j]==g);return x;
}
static char *audit(int markers){
 int i=7*n*side,j=7*n-i,m=i+3*n,g=i+5*n,src=h-1+side;
 int old=truth[src],now=truth[h];
 if(count(j,B,old)<=B/2)return "static_edge";
 if(count(j,n,old)<=n/2)return "static_plane";
 if(!markers)return NULL;
 for(int shift=0;shift<=3;shift+=3){
   int ct=0;for(int x=g;x<g+B;x++)ct+=((w[x]>>shift)&7)==((now>>shift)&3);
   if(ct>B/2)return "premature";
 }
 for(int z=0;z<2;z++){
   int t=h-(z&&!side&&h>1),a=truth[t-1],b=truth[t];
   for(int p=(3+7*z)*n;p<=(5+7*z)*n;p+=2*n){
     if(count(p,B,a)+count(p,B,b)>B/2)continue;
     int full[64]={0},left[8]={0},right[8]={0};
     for(int x=p;x<p+B;x++){
       int v=w[x];left[v&7]++;right[v>>3]++;
       if(++full[v]>B/2 && !(v&36)&&!((v^(v>>3))&1)&&v!=a&&v!=b)return "alien_marker";
     }
     if(left[(a&3)^2]>B/2||left[(b&3)^2]>B/2||
        right[(a>>3)^2]>B/2||right[(b>>3)^2]>B/2)return "alien_marker";
   }
 }
 if(count(m,B,now)<=B/2)return NULL;
 if(evidence(j,B,src)<=B/2||evidence(j,n,src)<=n/2)return "source";
 if(count(i,B,now)<=B/2)return "delivery_edge";
 if(count(i,n,now)<=n/2)return "delivery_plane";
 if(!evidence(m,B,h))return "marker";
 if(evidence(i,B,h)<=B/2)return "edge";
 if(evidence(i,n,h)<=n/2)return "plane";
 logedge(side,h,now,count(m,B,now),count(i,B,now),count(i,n,now),evidence(i,n,h));
 if(side)h++;else if(h>1)k++;
 side^=1;return NULL;
}
#else
static int prev[2],last;
static inline char *readout(int z){
 int j=z*7*n,l=0,r=0,x=0,y=0;
 for(int i=j;i<j+B;i++){
   l+=w[i]&1;r+=(w[i]>>3)&1;x+=(w[i]>>1)&1;y+=(w[i]>>4)&1;
 }
 int q=1-prev[z];
 if((q?l:B-l)<=B/2||(q?r:B-r)<=B/2)return NULL;
#if WAIT_TIE
 if(x==B/2||y==B/2)return NULL;
#endif
 prev[z]=q;
 int obs=(x==B/2||y==B/2)?-1:2*(x>B/2)+(y>B/2);
 int ideal=((truth[h]>>1)&1)*2+((truth[h]>>4)&1);
 logedge(z,l,r,x,y,obs,ideal);
 if(z!=side)return "order";
 if(obs<0)return "tie";
 if(obs!=ideal)return "data";
 if(side)h++;else if(h>1)k++;
 side^=1;last=act;return NULL;
}
#endif
static inline void flip(int f){
 int i=f/6,u=f%6;
 if(blocked[i])return;
 w[i]^=1<<u;flips++;
#if STRICT
 tag[u/3][i]=-1;
#endif
}
static inline char *moveone(int f){
 int i=f>>1,c=f&1;
 if(blocked[i])return NULL;
 int *p=parent[i],a=p[0],b=p[1],d=p[2];
 int v=lut[(w[a]<<12)+(w[b]<<6)+w[d]],old=w[i],value;
 if(v==64)return NULL;
 if(v==65){
   value=old|(4<<(3*c));
#if STRICT
   tag[c][i]=-1;
#endif
 }else{
   if(i<B){
     int ct=0;
     for(int u=0;u<np[i];u++)ct+=w[pins[i][u]]==v;
     if(2*ct<=np[i])return NULL;
     joins+=!c;
#if STRICT
     int low=h-2+side,need=low+((v^low)&1),t[2]={-1,-1};
     for(int u=0;u<np[i];u++){
       int ix=pins[i][u];if(w[ix]!=v)continue;
       for(int m=0;m<2;m++)if(t[m]<0||tag[m][ix]==need)t[m]=tag[m][ix];
     }
     if(!c && (t[0]<0||t[0]!=t[1]||t[0]<low||t[0]>low+1)){
       bad[0]=i;bad[1]=t[0];bad[2]=t[1];bad[3]=v;
       tag[c][i]=-1;reason="parent";
     }else tag[c][i]=t[0]<0?-1:t[0]+1;
#endif
     v=out[v];
   }
#if STRICT
   else{
     int *t=tag[c];t[i]=t[a]>=0?t[a]:t[b]>=0?t[b]:t[d];
   }
#endif
   value=c?((old&7)|(v&56)):((old&56)|(v&7));
 }
 if(value!=old){
   w[i]=value;changes++;
#if STRICT
   if(reason)return reason;
   if(zone[i])return audit(zone[i]==2);
#else
   if(i<B)return readout(0);
   if(i>=7*n&&i<7*n+B)return readout(1);
#endif
 }
 return reason;
}
static void run(U seed,int input){
 U noise=mix(seed),action=mix(seed+1),kind=mix(seed+2),clockrng=mix(seed+3),extra=mix(seed+4);
 double den=log1p(-ppm/1e6),db=log1p(-0.11025);
 int end=H*D;
 h=1;side=k=win=flips=act=joins=ne=changes=bursts=0;elapsed=0;
 hole=when=-1;reason=NULL;
 memset(bad,0,sizeof bad);memset(blocked,0,M);
#if STRICT
 memset(tag,0,sizeof tag);
#else
 prev[0]=prev[1]=last=0;
#endif
 truth[0]=2*(input/2)+16*(input%2);
 for(int i=1;i<2048;i++)truth[i]=out[truth[i-1]];
 memset(w,truth[0],M);
 if(model==6){when=1;hole=DRAW(extra,n);}
 if(model==3){when=2+DRAW(extra,31);hole=DRAW(extra,n);}
 while(act<end){
   if(model==1){
     elapsed-=log1p(-sample(&clockrng))/(D*1.0315);
     if(sample(&kind)<0.0315/1.0315){
       int f=DRAW(noise,6*M);flip(f);
#if STRICT
       if(zone[f/6])reason=audit(zone[f/6]==2);
#else
       int i=f/6;
       if(i<B)reason=readout(0);
       else if(i>=7*n&&i<7*n+B)reason=readout(1);
#endif
       if(reason)return;
       continue;
     }
   }else if(act%D==(model==6?D/2:0)){
     win=act/D+1;
     if(win==when)for(int i=0;i<M;i++)if(cell[i]==hole){
       blocked[i]=1;w[i]|=36;
#if STRICT
       tag[0][i]=tag[1][i]=-1;
#endif
     }
     for(int f=-1;;){
       f+=1+(int)(log1p(-sample(&noise))/den);
       if(f>=6*M)break;
       flip(f);
     }
     if(model==2)for(int j=-1;;){
       j+=1+(int)(log1p(-sample(&extra))/db);
       if(j>=n)break;
       bursts++;
       int chosen[4];
       for(int m=0;m<4;m++){
         int u,ok;
         do{u=DRAW(extra,84);ok=1;for(int t=0;t<m;t++)if(chosen[t]==u)ok=0;}while(!ok);
         chosen[m]=u;
         int l=u/6,x=j/B;
         flip(6*(l*n+(l%2?B-1-x:x)*B+j%B)+u%6);
       }
     }
#if STRICT
     reason=audit(1);
#else
     reason=readout(0);if(!reason)reason=readout(1);
#endif
     if(reason)return;
   }
   if(model==6)win=act/D+1;
   act++;
   reason=moveone(DRAW(action,D));if(reason)return;
#if !STRICT
   if(act-last>=1024*D){reason="timeout";return;}
#endif
 }
 reason="H";
}
static void emit(int input,double seconds){
 printf("{\"input\":\"%d%d\",\"win\":%d,\"act\":%d,\"flips\":%d,\"bursts\":%d,\"changes\":%d,\"joins\":%d,\"K\":%d,\"why\":\"%s\",\"time\":%.6f,\"hole\":[%d,%d],\"bad\":[%d,%d,%d,%d],\"events\":[",
 input/2,input%2,win,act,flips,bursts,changes,joins,k,reason,elapsed,when,hole,bad[0],bad[1],bad[2],bad[3]);
 for(int j=0;j<ne;j++){
   printf("%s[",j?",":"");for(int a=0;a<10;a++)printf("%s%d",a?",":"",events[j][a]);printf("]");
 }
 printf("],\"raw\":\"");
 for(int i=0;i<M;i++)printf("%02x",w[i]);
#if STRICT
 printf("\",\"stamps\":\"");
 for(int c=0;c<2;c++)for(int i=0;i<M;i++){
   int t=tag[c][i];assert(t>=-1&&t<65535);printf("%02x%02x",t&255,(t>>8)&255);
 }
#endif
 printf("\",\"cpu\":%.6f}\n",seconds);
}
int main(int argc,char **argv){
 assert(argc==7);model=atoi(argv[1]);B=atoi(argv[2]);H=atoi(argv[3]);ppm=atoi(argv[4]);
 U seed=strtoull(argv[5],0,10);int s=atoi(argv[6]);
 build();setup();
 for(int i=0;i<4;i++)if(s<0||s==i){
   clock_t begin=clock();run(seed,i);emit(i,(clock()-begin)/(double)CLOCKS_PER_SEC);
 }
 return 0;
}
"""

# Scalar reference. Physical states are arrays of 6-bit integers.
MASK=(1<<64)-1
def mix(x):
    x=((x^(x>>30))*0xbf58476d1ce4e5b9)&MASK
    x=((x^(x>>27))*0x94d049bb133111eb)&MASK
    return x^(x>>31)
def draws(seed):
    state=mix(seed)
    while True:
        state=(state+0x9e3779b97f4a7c15)&MASK
        yield (mix(state)>>11)/9007199254740992
def target(a):
    x,y=a//2%2,a//16%2
    return 9*(1-a%2)+2*int(not(x and y))+16*x
def board(B,model):
    M=14*B*B
    pr=[];wide=[];xy=[];zone=[]
    for i in range(M):
        x,y=divmod(i,B);l,c=divmod(x,B);j=(x-1)%(14*B)*B
        xy.append((B-1-c if l%2 else c)*B+y)
        pr.append(tuple(j+u for u in (y,y-1,y+1) if 0<=u<B and (model!=5 or x==0 or u==y)))
        if x==0:
            wide.append(tuple(j+u for u in sorted(range(B),key=lambda u:(abs(u-y),u))
                              if model!=4 or abs(y-u)<=1)[:13])
        zone.append(1 if l in (0,7) else 2 if c==0 and l in (3,5,10,12) else 0)
    return pr,wide,xy,zone
def candidate(w,p):
    if len(p)==1 or (w[p[0]]==w[p[1]]==w[p[-1]]):
        a=w[p[0]]
        return 65 if a&36 else 64 if (a^a//8)&1 else a
    l={w[j]%8 for j in p if not w[j]&4}
    r={w[j]//8 for j in p if not w[j]&32}
    if not l or not r:return 65
    if len(l)>1 or len(r)>1:return 64
    a,b=l.pop(),r.pop()
    return 64 if (a+b)%2 else a+8*b
def write(w,p,wide,B,i,c):
    # Return actual physical result and the candidate before NAND.
    v=candidate(w,p)
    if v==65:return w[i]|(4<<(3*c)),65
    if v==64:return w[i],64
    if i<B:
        if sum(w[j]==v for j in wide[i])*2<=len(wide[i]):return w[i],64
        u=target(v)
    else:u=v
    return (8*(u//8)+w[i]%8 if c else w[i]//8*8+u%8),v

def scalar(case,B,r,s,mode):
    start=time.process_time()
    model,B,H,ppm,seed=params(case,B,r)
    noise,action,kind,clockrng,extra=[draws(seed+i).__next__ for i in range(5)]
    den=math.log1p(-ppm/1e6);db=math.log1p(-.11025)
    n=B*B;M=14*n;D=2*M
    pr,wide,xy,zone=board(B,model)
    strict=mode=='strict'
    truth=[2*int(s[0])+16*int(s[1])]
    for _ in range(2047):truth.append(target(truth[-1]))
    w=bytearray([truth[0]])*M
    if strict:tags=[[0]*M for _ in range(2)]
    blocked=bytearray(M)
    h=1;side=k=win=act=changes=flips=joins=bursts=last=0
    prev=[0,0];elapsed=0.;why=None;events=[];bad=[0]*4
    when,hole=(2+int(extra()*31),int(extra()*n)) if model==3 else (-1,-1)
    if model==6:when,hole=1,int(extra()*n)
    def tick():
        nonlocal h,side,k
        if side:h+=1
        elif h>1:k+=1
        side^=1
    def bb(z):
        nonlocal last
        i=z*7*n;buf=w[i:i+B]
        l,u,x,y=[sum(v>>d&1 for v in buf) for d in (0,3,1,4)]
        if not (max(l,u)<B//2 if prev[z] else min(l,u)>B//2):return
        obs=-1 if B//2 in (x,y) else 2*(x>B//2)+(y>B//2)
        if mode=='wait' and obs<0:return
        prev[z]^=1
        a=truth[h];ideal=(a//2%2)*2+a//16%2
        events.append([win,act,flips,z,l,u,x,y,obs,ideal])
        if z!=side:return 'order'
        if obs<0:return 'tie'
        if obs!=ideal:return 'data'
        tick();last=act
    def ev(i,d,t):
        return sum(tags[0][j]==tags[1][j]==t for j in range(i,i+d))
    def check(markers):
        i=7*n*side;j=7*n-i;m=i+3*n;g=i+5*n;src=h-1+side
        old,now=truth[src],truth[h]
        if w[j:j+B].count(old)<=B//2:return 'static_edge'
        if w[j:j+n].count(old)<=n//2:return 'static_plane'
        if not markers:return
        for d in (0,3):
            if sum((a>>d)&7==(now>>d)&3 for a in w[g:g+B])>B//2:return 'premature'
        for z in (0,1):
            t=h-int(z and not side and h>1)
            recent=truth[t-1:t+1]
            for p in ((7*z+3)*n,(7*z+5)*n):
                seg=w[p:p+B]
                if sum(seg.count(a) for a in recent)>B//2:continue
                for d in (0,3):
                    channel=[(a>>d)&7 for a in seg]
                    if any(channel.count(((a>>d)&3)^2)>B//2 for a in recent):return 'alien_marker'
                if any(a not in recent and not a&36 and a%2==a//8%2 and seg.count(a)>B//2
                       for a in set(seg)):return 'alien_marker'
        if w[m:m+B].count(now)<=B//2:return
        if ev(j,B,src)<=B//2 or ev(j,n,src)<=n//2:return 'source'
        if w[i:i+B].count(now)<=B//2:return 'delivery_edge'
        if w[i:i+n].count(now)<=n//2:return 'delivery_plane'
        if ev(m,B,h)==0:return 'marker'
        if ev(i,B,h)<=B//2:return 'edge'
        if ev(i,n,h)<=n//2:return 'plane'
        events.append([win,act,flips,side,h,now,w[m:m+B].count(now),w[i:i+B].count(now),
                       w[i:i+n].count(now),ev(i,n,h)])
        tick()
    def monitor(i):
        if strict:
            if zone[i]:return check(zone[i]==2)
        elif i<B:return bb(0)
        elif 7*n<=i<7*n+B:return bb(1)
    def flip(f):
        nonlocal flips
        i,u=divmod(f,6)
        if blocked[i]:return
        w[i]^=1<<u;flips+=1
        if strict:tags[u//3][i]=-1
    while act<D*H and not why:
        if model==1:
            elapsed-=math.log1p(-clockrng())/(D*1.0315)
            if kind()<.0315/1.0315:
                f=int(noise()*(6*M));flip(f);why=monitor(f//6)
                continue
        elif act%D==(D//2 if model==6 else 0):
            win=act//D+1
            if win==when:
                for i,cell in enumerate(xy):
                    if cell==hole:
                        blocked[i]=1;w[i]|=36
                        if strict:tags[0][i]=tags[1][i]=-1
            f=-1
            while True:
                f+=1+int(math.log1p(-noise())/den)
                if f>=6*M:break
                flip(f)
            if model==2:
                j=-1
                while True:
                    j+=1+int(math.log1p(-extra())/db)
                    if j>=n:break
                    bursts+=1;chosen=set()
                    while len(chosen)<4:
                        u=int(extra()*84)
                        if u in chosen:continue
                        chosen.add(u);l,b=divmod(u,6);x,y=divmod(j,B)
                        flip(6*(l*n+(B-1-x if l%2 else x)*B+y)+b)
            why=check(True) if strict else bb(0) or bb(1)
            if why:break
        if model==6:win=act//D+1
        act+=1
        i,c=divmod(int(action()*D),2)
        if not blocked[i]:
            new,v=write(w,pr[i],wide,B,i,c)
            if v<64 and i<B and not c:joins+=1
            if strict and v!=64:
                if v==65:t=-1
                elif i>=B:t=next((tags[c][j] for j in pr[i] if tags[c][j]>=0),-1)
                else:
                    low=h-2+side;need=low+((v-low)%2)
                    a,b=-1,-1
                    for j in wide[i]:
                        if w[j]==v:
                            if a<0 or tags[0][j]==need:a=tags[0][j]
                            if b<0 or tags[1][j]==need:b=tags[1][j]
                    t=a+1 if a>=0 else -1
                    if not c and (a<0 or a!=b or a not in (low,low+1)):
                        t=-1;why='parent';bad=[i,a,b,v]
                tags[c][i]=t
            if w[i]!=new:
                changes+=1;w[i]=new;why=why or monitor(i)
        if not strict and not why and act-last>=1024*D:why='timeout'
    row=dict(input=s,win=win,act=act,flips=flips,bursts=bursts,changes=changes,joins=joins,
             K=k,why=why or 'H',time=round(elapsed,6),hole=[when,hole],bad=bad,events=events,
             raw=pack(w),cpu=round(time.process_time()-start,6))
    if strict:row['stamps']=pack(b''.join((t&65535).to_bytes(2,'little') for ch in tags for t in ch))
    return row

MODES=('strict','bb','wait')
NAMES=('Te','Ke','Tbb','Kbb','Tw','Kw')
def tasks():
    return [(c,b,r) for c,v in PLAN.items() for b in v[-1] for r in range(64)]
def compile_fast(folder):
    env=dict(os.environ,TMPDIR=str(ROOT),CLANG_MODULE_CACHE_PATH=str(ROOT/folder/'cache'))
    for m in MODES:
        subprocess.run(['cc','-O3','-std=c99','-DSTRICT='+str(int(m=='strict')),
            '-DWAIT_TIE='+str(int(m=='wait')),'-x','c','-','-o',str(ROOT/folder/m),'-lm'],
            input=C.encode(),env=env,check=True)
def run_rows(arg,mode,s,folder):
    if not folder:
        return [scalar(*arg,x,mode) for x in INPUTS if s is None or x==s]
    proc=subprocess.check_output([str(ROOT/folder/mode),*map(str,params(*arg)),
                                  str(-1 if s is None else INPUTS.index(s))])
    rows=list(map(json.loads,proc.splitlines()))
    for row in rows:
        for key in ('raw','stamps'):
            if key in row:row[key]=pack(bytes.fromhex(row[key]))
    return rows
def run_group(job):
    arg,folder=job
    c,b,r=arg
    g=dict(case=c,B=b,r=r,seed=params(*arg)[-1],start=time.time())
    for m in MODES:
        g[m]=run_rows(arg,m,None,folder)
        if m=='bb':g['end']=time.time()
    return g

def value(g,v):
    return v['act']/(28*g['B']**2) if g['case']=='CT' else v['win']
def test_fan():
    # Extra physical counterexamples, independent of any random generator.
    rows=[]
    for B in (14,18):
        M=14*B*B
        pr,wide,xy,_=board(B,0)
        for s in INPUTS:
            base=2*int(s[0])+16*int(s[1])
            for holes in (False,True):
                for num in (6,7):
                    w=bytearray([base])*M
                    gone=set(range(1,num+1)) if holes else set()
                    if holes:
                        for i,cell in enumerate(xy):
                            if cell in gone:w[i]|=36
                    else:
                        for j in range(M-B,M-B+num):w[j]^=2
                    new,v=write(w,pr[0],wide,B,0,0)
                    valid=[j-(M-B) for j in wide[0] if w[j]==v and (holes or j>=M-B+num)]
                    w[0]=new
                    hist=[]
                    for z in range(6):
                        changed=0
                        for i in range(M):
                            if xy[i] in gone:continue
                            for c in (0,1):
                                u,_=write(w,pr[i],wide,B,i,c)
                                changed+=u!=w[i];w[i]=u
                        hist.append(changed)
                    active=sum(write(w,pr[i],wide,B,i,c)[0]!=w[i] for i in range(M)
                               if xy[i] not in gone for c in (0,1))
                    rows.append(dict(B=B,input=s,holes=holes,num=num,first=v,validA=valid,
                                     changed=hist,enabled=active,sha=sha(w)))
    return rows
def grid(gs,m):
    rows=[v for g in gs for v in g[m]]
    t=[value(g,v) for g in gs for v in g[m]]
    k=[v['K'] for v in rows];cens=sum(v['why']=='H' for v in rows)
    return dict(T=math.fsum(t)/256,K=sum(k)/256,totalK=sum(k),zero=k.count(0),cens=cens,
                cens_env=sum(any(v['why']=='H' for v in g[m]) for g in gs),
                why=dict(collections.Counter(v['why'] for v in rows)),
                cpu=round(math.fsum(v['cpu'] for v in rows),6),
                attempts=sum(v['act'] for v in rows),flips=sum(v['flips'] for v in rows),
                bursts=sum(v['bursts'] for v in rows),
                reached=sum(v['win']>=v['hole'][0]>0 for v in rows),
                by_input={s:[math.fsum(t[i::4])/64,sum(k[i::4])/64] for i,s in enumerate(INPUTS)})
def resample(left,right,seed,paired=False):
    # Exact integer arithmetic. Six 48-bit fields including CT on a common lattice.
    def units(g):
        return 28*g['B']**2 if g['case']=='CT' else 1
    scale=math.lcm(units(left[0]),units(right[0]))
    radix=1<<48
    def encode(g):
        data=[]
        for m in MODES:
            t=sum(v['act'] if g['case']=='CT' else v['win'] for v in g[m])
            data.extend([t*(scale//units(g)),sum(v['K'] for v in g[m])])
        assert max(data)*64<radix
        return sum(x<<(48*i) for i,x in enumerate(data))
    u,v=list(map(encode,left)),list(map(encode,right))
    choose=random.Random(seed).choices
    # Half-field bias prevents borrowing between fields on subtraction.
    bias=sum((radix//2)<<(48*i) for i in range(6))
    assert 6144*256*scale<radix//2
    if paired:
        delta=[b-a for a,b in zip(u,v)]
        rep=[bias+sum(choose(delta,k=64)) for _ in range(20000)]
    else:
        rep=[bias-sum(choose(u,k=64))+sum(choose(v,k=64)) for _ in range(20000)]
    out=dict(seed=seed,paired=paired)
    for i,name in enumerate(NAMES):
        def field(x):
            return ((x>>(48*i))&(radix-1))-radix//2
        vals=sorted(map(field,rep))
        den=256*(1 if i%2 else scale)
        out[name]=[q/den for q in (field(bias+sum(v)-sum(u)),vals[499],vals[19499])]
    return out
def summarize(groups):
    blocks=collections.defaultdict(list)
    for g in groups:blocks[g['case'],g['B']].append(g)
    table={};ci={};effects={}
    for (case,b),gs in blocks.items():
        key=case+'_'+str(b)
        table[key]={m:grid(gs,m) for m in MODES}
        table[key]['span_seconds']=round(max(g['end'] for g in gs)-min(g['start'] for g in gs),6)
    for case,(_,_,_,bs) in PLAN.items():
        for a,b in zip(bs,bs[1:]):
            ci['%s_%d_%d'%(case,a,b)]=resample(blocks[case,a],blocks[case,b],boots(case,a,b))
    for j,(c,ref) in enumerate([('4B','I'),('5A','W'),('5B','W')],1):
        for b in S:
            effects[c+'_'+str(b)]=resample(blocks[ref,b],blocks[c,b],982000000+j*100+b,True)
    return dict(grid=table,ci=ci,effects=effects)
def assemble(groups):
    return dict(contract=dict(python='3.9+',plan=PLAN,order=INPUTS,bootstrap=20000,
                    indices=[499,19499],timeout=1024,
                    source49='788e8cbf9f85803cbb85ddbfea33dbe8ae4800ccd2282350812cfa17a7414496',
                    report49='4e6fbf1669da1361a8e9086c2947318e896ef973edf10a4edb71e5d16743c7b1'),
                groups=groups,fan=test_fan(),**summarize(groups))
def save(doc):
    FILE.write_text(json.dumps(doc,separators=(',',':'))+'\n')

def checkrow(g,m,v):
    b=g['B'];n=b*b;D=28*n;M=D//2
    case=g['case'];H=params(case,b,g['r'])[2]
    w=unpack(v['raw']);assert len(w)==M and max(w)<64
    assert 0<=v['changes']<=v['act']<=D*H and v['joins']<=v['act']
    assert v['why']!='H' or v['act']==D*H
    if case=='CT':assert v['win']==0 and v['time']>0
    else:assert 1<=v['win']<=H and 0<=v['win']*D-v['act']<=D and v['time']==0
    if case in ('4B','E'):
        when,hole=v['hole']
        assert (when==1 and v['act']>=D//2 if case=='E' else 2<=when<=32) and 0<=hole<n
        if when<=v['win']:
            x,y=divmod(hole,b)
            assert all((w[l*n+(b-1-x if l%2 else x)*b+y]&36)==36 for l in range(14))
    else:assert v['hole']==[-1,-1]
    assert (case=='4A' or v['bursts']==0) and v['flips']>=4*v['bursts']
    t=2*int(v['input'][0])+16*int(v['input'][1])
    words=[t]
    for _ in range(128):words.append(target(words[-1]))
    if m=='strict':
        data=unpack(v['stamps'])
        assert len(data)==4*M
        import struct
        stamp=struct.unpack('<%dh'%D,data)
        for c in range(2):
            for ix,a in enumerate(stamp[M*c:M*(c+1)]):
                if a==-1:continue
                assert 0<=a<128 and ((words[a]^w[ix])>>(3*c))&7==0
        if v['why']=='parent':
            i,a,d,u=v['bad']
            assert 0<=i<b and 0<=u<64
    else:assert 'stamps' not in v
    seq=v['events'];last=-1;ok=0
    for j,(win,act,f,z,a,u,x,y,p,q) in enumerate(seq):
        assert last<=act<=v['act'] and f<=v['flips'] and win<=v['win']
        last=act;ideal=words[j//2+1]
        if m=='strict':
            assert z==j%2 and a==j//2+1 and u==ideal
            assert min(x,y)>b//2 and min(p,q)>n//2
        else:
            assert all(0<=i<=b for i in (a,u,x,y))
            assert p==(-1 if b//2 in (x,y) else 2*(x>b//2)+(y>b//2))
            assert q==2*(ideal//2%2)+ideal//16%2
            fault='order' if z!=j%2 else 'tie' if p<0 else 'data' if p!=q else None
            if fault:
                assert j+1==len(seq) and v['why']==fault and act==v['act']
                break
            assert min(a,u)>b//2 if (j//2)%2==0 else max(a,u)<b//2
        ok+=1
    assert v['K']==max(0,(ok-1)//2)
    if m!='strict':
        assert (ok<len(seq))==(v['why'] in ('data','tie','order'))
        assert m!='wait' or v['why']!='tie'
        if v['why']=='timeout':assert v['act']-max(last,0)==1024*D
def equal(v,w):
    assert set(v)==set(w)
    for k in v:
        if k=='cpu':continue
        if k in ('raw','stamps'):assert unpack(v[k])==unpack(w[k]),k
        elif k=='time':assert abs(v[k]-w[k])<2e-6
        else:assert v[k]==w[k],(k,v[k],w[k])
def verify(doc):
    groups=doc['groups']
    assert len(groups)==len(tasks())
    for arg,g in zip(tasks(),groups):
        assert arg==(g['case'],g['B'],g['r']) and params(*arg)[-1]==g['seed']
        for m in MODES:
            assert tuple(v['input'] for v in g[m])==INPUTS
            for v in g[m]:checkrow(g,m,v)
        for a,b in zip(g['bb'],g['wait']):
            if not a['events'] or a['events'][-1][-2]!=-1:equal(a,b)
            else:assert a['events'][:-1]==b['events'][:len(a['events'])-1]
    check=assemble(groups)
    assert json.loads(json.dumps(check['contract']))==doc['contract']
    for key in ('grid','ci','effects','fan'):assert check[key]==doc[key],key
    print('OK',len(groups),'groups,',12*len(groups),'runs,',len(doc['ci'])+len(doc['effects']),'bootstrap contrasts')
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('cmd',choices=['one','run','verify'])
    p.add_argument('case',nargs='?',choices=list(PLAN))
    p.add_argument('B',nargs='?',type=int)
    p.add_argument('r',nargs='?',type=int)
    p.add_argument('input',nargs='?',choices=INPUTS)
    p.add_argument('mode',nargs='?',choices=MODES,default='strict')
    p.add_argument('--fast',action='store_true',help='compile optional C99 in a private subdirectory')
    p.add_argument('--jobs',type=int,default=5)
    p.add_argument('--all',action='store_true',help='verify: also regenerate every trajectory')
    p.add_argument('--force',action='store_true',help='run: replace existing result file')
    a=p.parse_args()
    if a.cmd=='verify':
        doc=json.loads(FILE.read_text());verify(doc)
        if not a.all:return
    if a.cmd=='run' and FILE.exists() and not a.force:p.error('results exist; use a new copy or --force')
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        folder=Path(temp) if a.fast else None
        if folder:compile_fast(folder)
        if a.cmd=='one':
            if a.input is None:p.error('one CASE B r INPUT [strict|bb|wait]')
            arg=(a.case,a.B,a.r)
            v=run_rows(arg,a.mode,a.input,folder)[0]
            info=dict(case=a.case,B=a.B,r=a.r,seed=params(*arg)[-1])
            checkrow(info,a.mode,v)
            if FILE.exists():
                orig=json.loads(FILE.read_text())['groups'][tasks().index(arg)][a.mode][INPUTS.index(a.input)]
                equal(v,orig);info['matches']=True
            print(json.dumps(dict(**info,T=value(info,v),**v),ensure_ascii=False))
            return
        pool=concurrent.futures.ThreadPoolExecutor if folder else concurrent.futures.ProcessPoolExecutor
        with pool(a.jobs) as workers:
            groups=[]
            for i,g in enumerate(workers.map(run_group,[(x,folder) for x in tasks()])):
                if a.cmd=='verify':
                    for m in MODES:
                        for v,w in zip(g[m],doc['groups'][i][m]):equal(v,w)
                else:groups.append(g)
                if i%64==63:print(i+1,'groups completed',flush=True)
        if a.cmd=='run':save(assemble(groups))
        else:print('OK all replays')
if __name__=='__main__':main()

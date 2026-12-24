#!/usr/bin/env python3
"""R50-v3 dual-reader experiment, standard Python >=3.9 with embedded C99."""
import argparse,base64,collections,concurrent.futures,hashlib,itertools,json,math,os,random
import struct,subprocess,sys,tempfile,time,zlib
from pathlib import Path
from functools import lru_cache
ROOT=Path(__file__).resolve().parent
if not __debug__ or sys.version_info<(3,9) or Path.cwd()!=ROOT:raise SystemExit('Use Python 3.9+ without -O in script directory')
def sha(x):return hashlib.sha256(x).hexdigest()

LOCK="9e18e92e72fd03b582260c14eda50d9617945212fb49b7b609570356cbf6d043"
RESULT=Path("r50_v3_results.json")
SS=(6,10,14,18)
INPUT=('00','01','10','11')
MODELS=('S','A','B','N','X')
LABELS=('S','U','V','A','B','N','X')
READERS=('P2s','P3s','P2m','P3m')
H=65536

def seed(g,b,r):return (761000000000 if g=='X' else 760000000000)+1000*b+10*r
def args():return [(g,b,r) for g in MODELS for b in SS for r in range(64)]
def pack(x):return base64.b64encode(zlib.compress(x)).decode()
def unpack(x):return zlib.decompress(base64.b64decode(x,validate=True))
def binary(w):return struct.pack('<%dH'%len(w),*w)

V2_C=r"""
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

KERNEL=V2_C[:V2_C.index("typedef struct {int a,f")]
assert sha(V2_C.encode())=="f61d09a95923c1917c3d12eeeb824529ae61a15d7fe5c49e76d6c095ec98004f"
assert sha(KERNEL.encode())=="5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642"
assert sha(Path("PREREG.md").read_bytes())==LOCK
C=KERNEL+r"""
typedef Word W;
#define MAX 4536
typedef struct{int k,r[3];W v[3];} Plan;
typedef struct{int a,f,z,q,l,r,x,y,out,stage;W raw[18];} Event;
typedef struct{int prev[2],last,n,k,level,src,a,f,bursts; double t;
 const char*why;Event e[52];W final[MAX];} Score;

static int model,ns,A,F,bursts,left,bitcnt[12],remaining[4];
static W base[4],nandw[4];
static Score scores[4][12];static double elapsed;
static void init(void){
 gates();
 for(int i=0;i<4;i++){
   base[i]=canon[2*(i/2)+16*(i%2)];
   nandw[i]=west[base[i]&63]-9;
 }
}
static void setup(void){
 free(nbr);free(port);for(int i=0;i<4;i++)free(board[i]);
 layout(model==2||model==3,65536);
 ns=model==0?12:4;
}
static inline void add(Plan *p,int site,W v){assert(p->k<3);p->r[p->k]=site;p->v[p->k++]=v;}

// Execute the locked kernel speculatively, collect the complete write set,
// and roll it back before the atomic or microstep observer commits it.
static inline void plan(W*w,int i,Plan*p){
 p->k=0;
 if(model==2&&!nbr[i].west){
    W a=w[nbr[i].first],t=w[i];
    if(a&36)t|=36;
    else if(!((a^(a>>3))&1)){
      for(int h=0;h<4;h++)if(cost[a][h]<=2){t=base[h]+9*(a&1);break;}
    }
    if(t!=w[i])add(p,i,t);
    return;
 }
 Pins t=nbr[i];W old[7],child=w[i];int fix[2]={-1,-1};
 memcpy(old,w+t.first,t.n*sizeof(W));
 if(change(w,i,fix)>=0){add(p,i,w[i]);w[i]=child;}
 for(int k=0;k<2;k++)if(fix[k]>=0){
   int j=fix[k];if(model!=1)add(p,j,w[j]);
   w[j]=old[j-t.first];
 }
}
static int emit(const W*w,int z,int *prev,Event*e,int strict){
 int q=1-prev[z];
 if(strict){
    int freq[4]={0};
    for(int i=0;i<B;i++){
       int h=decode[w[i]];
       if(h!=36&&h!=63&&(h&1)==q)freq[(h&2)+((h>>4)&1)]++;
    }
    int d=0;while(d<4&&2*freq[d]<=B)d++;
    if(d==4)return 0;
    prev[z]=q;e->z=z;e->q=q;e->out=d;
    e->l=e->r=freq[d];e->x=(d/2)*freq[d];e->y=(d%2)*freq[d];
    memcpy(e->raw,w,B*sizeof(W));return 1;
 }
 int l=0,r=0,x=0,y=0;
 for(int j=0;j<B;j++){
    int v=w[j];if((v&5)==q){l++;x+=(v>>1)&1;}
    if(((v>>3)&5)==q){r++;y+=(v>>4)&1;}
 }
 if(4*l<3*B||4*r<3*B)return 0;
 prev[z]=q;e->q=q;e->z=z;e->l=l;e->r=r;e->x=x;e->y=y;
 e->out=2*x==l||2*y==r?-1:2*(2*x>l)+(2*y>r);
 for(int j=0;j<B;j++)e->raw[j]=w[j];
 return 1;
}
static void finish(int u,Score*s,const char*why){
 s->why=why;s->a=A;s->f=F;s->bursts=bursts;s->t=elapsed;
 memcpy(s->final,board[u],D*2);left--;remaining[u]--;
}
static void sample_port(int u,int v,int j,int step,int strict){
 Score*s=&scores[u][v*4+2*strict+j/2];if(s->why)return;
 Event e;
 if(!emit(board[u]+start[j],j%2,s->prev,&e,strict))return;
 e.a=A;e.f=F;e.stage=step;
 assert(s->n<51);
 int idx=s->n;s->e[s->n++]=e;
 if(e.z!=idx%2){finish(u,s,"order");return;}
 if(e.out<0){finish(u,s,"tie");return;}
 if(!e.z){int x=s->src>>1,y=s->src&1;s->level=2*(1-x*y)+x;}
 if(e.out!=s->level){finish(u,s,"data");return;}
 if(e.z)s->src=s->level;else if(idx)s->k++;
 s->last=A;if(s->k==25)finish(u,s,"KCAP");
}

static inline void look(int u,int v,int j,int step){
 sample_port(u,v,j,step,0);sample_port(u,v,j,step,1);
}
static inline void notify_all(int u,int j){
 for(int v=0;v<ns/4;v++)look(u,v,j,0);
}
static inline void commit(int u,Plan*p){
 W*w=board[u];unsigned observed=0;W old[3];
 for(int j=0;j<p->k;j++){
   int i=p->r[j];old[j]=w[i];w[i]=p->v[j];
   if(port[i]>=0)observed|=1u<<port[i];
 }
 if(!observed)return;
 if(model!=0||p->k==1){
    for(unsigned t=observed;t;t&=t-1)notify_all(u,__builtin_ctz(t));
    return;
 }
 for(unsigned t=observed;t;t&=t-1)look(u,0,__builtin_ctz(t),0);
 for(int v=1;v<=2;v++){
    for(int j=0;j<p->k;j++)w[p->r[j]]=old[j];
    for(int k=0;k<p->k;k++){
       int j=v==1?k:p->k-1-k,i=p->r[j];w[i]=p->v[j];
       if(port[i]>=0)look(u,v,port[i],k+1);
    }
 }
}
static void hex(int v){static const char digits[]="0123456789abcdef";putchar(digits[(v>>4)&15]);putchar(digits[v&15]);}
static void report(int u){
 printf("{\"input\":\"%d%d\",\"runs\":[",u/2,u%2);
 for(int j=0;j<ns;j++){
   Score*s=&scores[u][j];
   printf("%s{\"act\":%d,\"flips\":%d,\"bursts\":%d,\"K\":%d,\"clock\":%.9f,\"why\":\"%s\",\"events\":[",j?",":"",s->a,s->f,s->bursts,s->k,s->t,s->why);
   for(int k=0;k<s->n;k++){
      Event*e=s->e+k;
      printf("%s[%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,\"",k?",":"",e->a,e->f,e->z,e->q,e->l,e->r,e->x,e->y,e->out,e->stage);
      for(int t=0;t<B;t++){hex(e->raw[t]);hex(e->raw[t]>>8);}printf("\"]");
   }
   printf("],\"raw\":\"");for(int t=0;t<D;t++){hex(s->final[t]);hex(s->final[t]>>8);}printf("\"}");
 }
 printf("]}\n");
}
static void run(U seed,int input,int trace){
 U bit=mix(seed),act=mix(seed+1),kind=mix(seed+2),dt=mix(seed+3),extra=mix(seed+4);
 int begin=input<0?0:input,end=input<0?4:input+1;
 int deadline=D*1024,cap=D*65536;left=ns*(end-begin);
 double rate=model==4?1.825:2.32,lim=(model==4?.66:1.32)/rate,lim2=model==4?.825/rate:lim;
 for(int u=begin;u<end;u++){
    for(int j=0;j<D;j++)board[u][j]=base[u];
    for(int j=0;j<ns;j++)scores[u][j].src=u;
    remaining[u]=ns;
 }
 while(left&&A<cap){
   elapsed-=log1p(-rnd(&dt))/(rate*D);double y=rnd(&kind);
   int n=0,f[4]={-1,-1,-1,-1};
   if(y<lim){n=1;f[0]=(int)(rnd(&bit)*(12*D));}
   else if(y<lim2){
      int g=(int)(rnd(&extra)*(B*B)),x=g/B,r=g%B;
      while(n<4){
         int t=(int)(rnd(&extra)*168),l=t/12;
         int a=12*((l*B+(l%2?B-1-x:x))*B+r)+t%12;
         int dup=0;for(int j=0;j<n;j++)dup|=f[j]==a;
         if(!dup)f[n++]=a;
      }
      bursts++;
   }else{A++;f[0]=(int)(rnd(&act)*D);}
   F+=n;
   for(int j=0;j<n;j++)bitcnt[f[j]%12]++;
   for(int u=begin;u<end;u++){
      if(!remaining[u])continue;
      W*w=board[u];Plan p={0};
      if(n){
         unsigned ports=0;
         for(int j=0;j<n;j++){
            int i=f[j]/12;w[i]^=1<<(f[j]%12);
            if(port[i]>=0)ports|=1u<<port[i];
         }
         for(unsigned t=ports;t;t&=t-1)notify_all(u,__builtin_ctz(t));
      }else{plan(w,f[0],&p);if(p.k)commit(u,&p);}
      if(trace){
        printf("%d %d %d %d %d %d",n,f[0],f[1],f[2],f[3],p.k);
        for(int j=0;j<p.k;j++)printf(" %d %d",p.r[j],p.v[j]);
        printf(" %a\n",elapsed);
      }
   }
   if(A==deadline){
      deadline=cap+1;
      for(int u=begin;u<end;u++)for(int j=0;j<ns;j++){
         Score*s=&scores[u][j];if(s->why)continue;
         int d=s->last+1024*D;if(d<=A)finish(u,s,"timeout");else if(d<deadline)deadline=d;
      }
   }
   if(trace&&A+F-3*bursts==trace)break;
 }
 for(int u=begin;u<end;u++){
   for(int j=0;j<ns;j++)if(!scores[u][j].why)finish(u,&scores[u][j],trace?"prefix":"H_safe");
   report(u);
 }
 for(int j=0;j<12;j++)printf("%d ",bitcnt[j]);puts("");
}
int main(int argc,char**argv){
 assert(argc==6);B=atoi(argv[1]);model=atoi(argv[2]);init();setup();
 run(strtoull(argv[3],NULL,10),atoi(argv[4]),atoi(argv[5]));return 0;
}
"""
def build(folder):
    exe=Path(folder)/'engine'
    subprocess.run(['cc','-O3','-std=c99','-Wall','-Wextra','-x','c','-','-lm','-o',str(exe)],
        input=C.encode(),check=True,env=dict(os.environ,TMPDIR=str(ROOT),CLANG_MODULE_CACHE_PATH=str(Path(folder)/'cache')))
    return exe
def fast(exe,arg,s=None,trace=0,custom=None):
    g,b,r=arg;rs=seed(*arg) if custom is None else custom
    assert not trace or s in INPUT
    lines=iter(subprocess.check_output([str(exe),str(b),str(MODELS.index(g)),str(rs),str(INPUT.index(s) if s else -1),str(trace)]).splitlines())
    events=[]
    if trace:
        for line in lines:
            if line.startswith(b'{'):
                lines=itertools.chain([line],lines);break
            *z,t=line.split();events.append((*map(int,z),float.fromhex(t.decode())))
    rows=[]
    for i in ((s,) if s else INPUT):
        x=json.loads(next(lines));assert x['input']==i
        for v in x['runs']:
            v['raw']=pack(bytes.fromhex(v['raw']));v['T']=v['act']/(14*b*b)
        rows.append(x)
    bits=list(map(int,next(lines).split()));assert not list(lines)
    return dict(group=g,B=b,r=r,seed=rs,rows=rows,bits=bits),events

MASK=(1<<64)-1
def mix(x):
    x=((x^(x>>30))*0xbf58476d1ce4e5b9)&MASK
    x=((x^(x>>27))*0x94d049bb133111eb)&MASK
    return x^(x>>31)
def stream(seed):
    state=mix(seed)
    while True:
        state=(state+0x9e3779b97f4a7c15)&MASK
        yield (mix(state)>>11)*2.0**-53
def code(x,q=0):
    a,b=divmod(x,2)
    return sum(v<<i for i,v in enumerate((q,a,0,q,b,0,a,a,b,b,a^b,a^b)))
def nxt(x):return (2,2,3,1)[x]
CODE=tuple(code(i) for i in range(4))
DATA=tuple(tuple(sum((v^c)>>k&1 for k in (1,4,6,7,8,9,10,11)) for c in CODE) for v in range(4096))
LEGAL={code(v,q):(v,q) for v in range(4) for q in (0,1)}
@lru_cache(None)
def wiring(b):
    out=[]
    for i in range(14*b*b):
        x,y=divmod(i,b);j=(x-1)%(14*b)*b
        rows=range(max(y-3,0),min(y+4,b));pins=tuple(j+t for t in rows)
        permit=tuple(k for k,t in enumerate(rows) if (t>=y-1 or y<3) and (t<=y+1 or b-1-y<3))
        out.append((pins,rows.index(y),x==0,permit))
    return out
def cell(b,i):
    l,r=divmod(i,b*b);c,y=divmod(r,b)
    return ((b-1-c) if l%2 else c)*b+y
@lru_cache(65536)
def select(words,mid,west,permit,old,mode):
    fix=[]
    if mode in ('B','N') and not west:
        v=words[mid]
        if v&36:return old|36,()
        if mode=='N':return (v if v in LEGAL else old),()
        if v%2!=v//8%2 or min(DATA[v])>2:return old,()
        return code(DATA[v].index(min(DATA[v])),v%2),()
    if any((v&36)==36 for v in words):
        live={v for v in words if not v&36}
        if not live:return old|36,()
        if len(live)!=1 or next(iter(live)) not in LEGAL:return old,()
        h,q=LEGAL[next(iter(live))]
    else:
        phases=[(v//8 if v&4 else v)%2 for v in words]
        major={int(sum(phases[k:k+3])>=2) for k in range(len(words)-2)}
        if len(major)!=1:return old,()
        q=major.pop()
        chosen=[t for t,p in enumerate(phases) if p==q]
        dist,h=min((sum(DATA[words[t]][v] for t in chosen),v) for v in range(4))
        if dist>=5*len(chosen)-8:return old,()
        bad=[t for t in chosen if DATA[words[t]][h]-min(DATA[words[t]])>=3]
        if any(j-i<3 for i,j in zip(bad,bad[1:])):return old,()
        if mode!='A':
            if old%2!=(q^west):fix=[t for t in permit if t not in chosen]
            if not fix:fix=[t for t in chosen if abs(t-mid)<=1 and words[t]!=code(h,q)][:1]
    return code(nxt(h),1-q) if west else code(h,q),tuple((t,code(h,q)) for t in fix)
def moves(w,i,net,mode='S'):
    src,mid,west,permit=net[i]
    target,fix=select(tuple(w[t] for t in src),mid,west,permit,w[i],mode)
    return ([(i,target)] if target!=w[i] else [])+[(src[t],v) for t,v in fix]

def emit(buf,z,prev,strict=False):
    if strict:
        q=1-prev[z]
        for d in range(4):
            n=buf.count(code(d,q))
            if n*2>len(buf):
                prev[z]=q
                return [z,q,n,n,n*(d//2),n*(d%2),d]
        return
    q=1-prev[z];a,b=([v>>(d+1)&1 for v in buf if (v>>d)&5==q] for d in (0,3))
    l,r,x,y=len(a),len(b),sum(a),sum(b)
    if min(l,r)*4<3*len(buf):return
    prev[z]=q
    return [z,q,l,r,x,y,-1 if 2*x==l or 2*y==r else 2*int(2*x>l)+int(2*y>r)]
def expected(s,k):
    v=int(s,2)
    for _ in range(k//2+1):v=nxt(v)
    return v
def fault(s,k,e):
    if e[2]!=k%2:return 'order'
    if e[8]<0:return 'tie'
    if e[8]!=expected(s,k):return 'data'
def scalar(arg,s,trace=0,custom=None):
    g,b,r=arg;D=14*b*b
    rs=seed(*arg) if custom is None else custom
    bit,act,kind,dt,extra=[stream(rs+j).__next__ for j in range(5)]
    total=1.825 if g=='X' else 2.32
    cut=(.66 if g=='X' else 1.32)/total;cut2=.825/total if g=='X' else cut
    net=wiring(b);w=[code(int(s,2))]*D
    cols=[t*b*b for t in (0,7,3,10)]
    port={x+i:j for j,x in enumerate(cols) for i in range(b)}
    n=12 if g=='S' else 4
    runs=[dict(events=[],K=0) for _ in range(n)]
    prev=[[0,0] for _ in runs];last=[0]*n
    active=set(range(n));deadline=1024*D
    A=F=burst=step=0;t=0.;log=[];bits=[0]*12
    def stop(j,why):
        runs[j].update(why=why,act=A,T=A/D,flips=F,bursts=burst,clock=round(t,9),raw=pack(binary(w)))
        active.remove(j)
    def look(v,j,stage):
        for h in (0,1):sample_port(v,j,stage,h)
    def sample_port(v,j,stage,h):
        m=4*v+2*h+j//2
        if m not in active:return
        u=cols[j];buf=w[u:u+b];val=emit(buf,j%2,prev[m],h)
        if not val:return
        e=[A,F,*val,stage,binary(buf).hex()];row=runs[m];k=len(row['events'])
        row['events'].append(e);why=fault(s,k,e)
        if why:stop(m,why);return
        last[m]=A
        if k and k%2==0:row['K']+=1
        if row['K']==25:stop(m,'KCAP')
    while active and A<D*H:
        step+=1;t-=math.log1p(-dt())/(D*total)
        h=kind();fl=[];writes=[]
        if h<cut:fl=[int(bit()*(12*D))]
        elif h<cut2:
            x,y=divmod(int(extra()*(b*b)),b);burst+=1
            while len(fl)<4:
                l,k=divmod(int(extra()*168),12)
                a=12*(l*b*b+(b-1-x if l%2 else x)*b+y)+k
                if a not in fl:fl.append(a)
        else:
            A+=1;i=int(act()*D);writes=moves(w,i,net,g)
        if trace:
            ff=fl if fl else [i]
            log.append((len(fl),*ff,*([-1]*(4-len(ff))),len(writes),*(x for pair in writes for x in pair),t))
        if fl:
            F+=len(fl)
            for x in fl:
                u,k=divmod(x,12);w[u]^=1<<k;bits[k]+=1
            for j in sorted({port[x//12] for x in fl if x//12 in port}):
                for v in range(n//4):look(v,j,0)
        elif writes:
            original=[(u,w[u]) for u,val in writes]
            for u,val in writes:w[u]=val
            watched=sorted({port[u] for u,val in writes if u in port})
            for j in watched:look(0,j,0)
            if watched and g=='S':
                for v,order in enumerate((writes,writes[::-1]),1):
                    for u,val in original:w[u]=val
                    for pos,(u,val) in enumerate(order,1):
                        w[u]=val
                        if u in port:look(v,port[u],pos if len(writes)>1 else 0)
        if A>=deadline:
            for j in list(active):
                if A-last[j]>=1024*D:stop(j,'timeout')
            deadline=min((last[j]+1024*D for j in active),default=H*D+1)
        if step==trace:break
    for j in list(active):stop(j,'prefix' if trace else 'H_safe')
    return dict(group=g,B=b,r=r,seed=rs,bits=bits,rows=[dict(input=s,runs=runs)]),log
def same(a,b):
    assert a['input']==b['input'] and len(a['runs'])==len(b['runs'])
    for x,y in zip(a['runs'],b['runs']):
        assert x.keys()==y.keys()
        for k in x:
            if k=='clock':assert abs(x[k]-y[k])<2e-6
            elif k=='raw':assert unpack(x[k])==unpack(y[k])
            else:assert x[k]==y[k],(k,str(x[k])[:160],str(y[k])[:160])
def cross(exe):
    rec={}
    for g in MODELS:
        for b in SS:
            dig=hashlib.sha256()
            for s in INPUT:
                arg=(g,b,0);a,log=fast(exe,arg,s,4096);x,ref=scalar(arg,s,4096)
                assert a['bits']==x['bits'] and len(log)==len(ref)==4096
                for i,(j,k) in enumerate(zip(log,ref)):
                    assert j[:-1]==k[:-1] and abs(j[-1]-k[-1])<1e-10,(arg,s,i,j,k)
                    dig.update(str(j[:-1]).encode())
                same(a['rows'][0],x['rows'][0])
            rec[f'{g}/{b}']=dig.hexdigest()
    return rec

# Each group holds four initial words with a common random tape.
def group_runs(data):
    tab={g:{b:[] for b in SS} for g in LABELS}
    for d in data:
        keys=('S','U','V') if d['group']=='S' else (d['group'],)
        for j,k in enumerate(keys):
            tab[k][d['B']].append([v['runs'][4*j:4*j+4] for v in d['rows']])
    return tab

def measures(vec):
    return [tuple(sum(v[j][key] if key!='cap' else int(v[j]['why']=='KCAP') for v in row) for j in range(4) for key in ('K','act','cap')) for row in vec]
def resample(a,b,L,R,rs,paired):
    # Parallel exact integer sums in twelve disjoint fields. Offset only once per replicate.
    u=14*a*a;v=14*b*b;unit=math.lcm(u,v)
    def fields(rows,d):
        return [sum((n*(unit//d if j%3==1 else 1))<<(48*j) for j,n in enumerate(val)) for val in rows]
    assert 256*unit*H < 2**47 and len(L)==len(R)==64
    left,right=fields(L,u),fields(R,v)
    bias=sum(1<<(48*j+47) for j in range(12))
    dif=[r-l for r,l in zip(right,left)]
    choose=random.Random(rs).choices
    def sample():
        if paired:return sum(choose(dif,k=64))
        x=sum(choose(left,k=64))
        return sum(choose(right,k=64))-x
    obs=sum(dif)+bias
    draw=[sample()+bias for _ in range(20000)]
    out={'seed':rs}
    for j in range(12):
        def read(x):return (((x>>(48*j))&((1<<48)-1))-(1<<47))
        vals=sorted(map(read,draw))
        d=256*(unit if j%3==1 else 1)
        numbers=[read(obs),vals[499],vals[19499]]
        out.setdefault(READERS[j//3],{})[('K','T','cap')[j%3]]=[n/d for n in numbers]
    return out

def stats(groups):
    t=group_runs(groups);summary={};edges={};paired={};delta={}
    z={key:{b:measures(t[key][b]) for b in SS} for key in LABELS}
    for g in LABELS:
        summary[g]={};edges[g]={}
        for b in SS:
            for j,name in enumerate(READERS):
                row=[v[j] for e in t[g][b] for v in e]
                assert len(row)==256
                cnt=collections.Counter(v['why'] for v in row)
                k=sum(x['K'] for x in row)
                summary[g].setdefault(str(b),{})[name]=dict(K=k/256,T=sum(x['act'] for x in row)/(14*b*b*256),cap=cnt['KCAP']/256,why=dict(cnt),positive=sum(x["K"]>0 for x in row))
        for a,b in zip(SS,SS[1:]):
            rs=(761000000 if g=='X' else 760000000)+100*a+b
            edges[g][f'{a}-{b}']=resample(a,b,z[g][a],z[g][b],rs,False)
    for g,h in (('U','S'),('V','S'),('A','S'),('B','S'),('N','S'),('B','N')):
        paired[g+'-'+h]={}
        for b in SS:
            paired[g+'-'+h][str(b)]=resample(b,b,z[h][b],z[g][b],762000000+b,True)
            if g in ('U','V'):
                for j,p in enumerate(READERS):
                    c=collections.Counter()
                    for e,f in zip(t[g][b],t[h][b]):
                        for a,v in zip(e,f):
                            x,y=a[j],v[j]
                            c['end']+=any(x[k]!=y[k] for k in ('K','act','why','flips'))
                            c['board']+=x['raw']!=y['raw']
                            c['count']+=len(x['events'])
                            c['length']+=len(x['events'])!=len(y['events'])
                            for i,l in zip(x['events'],y['events']):
                                c['logic']+=i[:4]+[i[8]]!=l[:4]+[l[8]]
                                c['votes']+=i[4:8]!=l[4:8]
                                c['raw']+=i[-1]!=l[-1]
                    delta[f'{g}/{b}/{p}']=dict(c)
    return dict(summary=summary,edges=edges,paired=paired,micro=delta)

def runmatrix(exe,jobs):
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        return list(pool.map(lambda a:fast(exe,a)[0],args()))

# Deterministic attack driver, separate from the physics.
RED=r"""
static W snap[6][MAX];
static int banned[MAX],hold[MAX],lastword[4],live[MAX];
static int nextside[2];
static int lag,err,when,which,trouble[4],tc[4],hits[4],majority[2],nmove[16],fixed,enabled,idx;
static int prevp[4][2],expect[4],want[4],sidep[4];
static int successor(int v){
 int k=(v&2)+((v>>4)&1);
 return nandw[k]+9*(1-(v&1));
}
static void inspect(int j){
 W*buf=board[0]+start[j];
 int v=0,count=0;
 for(int i=0;i<B;i++){if(!count)v=buf[i];count+=buf[i]==v?1:-1;}
 count=0;
 for(int i=0;i<B;i++)count+=buf[i]==v;
 if(!(v&36)&&2*count>B&&v!=lastword[j]){
    if((v!=successor(lastword[j])||nextside[j/2]!=j%2)&&!err){err=1;which=j;when=idx;memcpy(snap[2],board[0],2*D);}
    majority[j/2]++;lastword[j]=v;nextside[j/2]^=1;
 }
 for(int m=j/2;m<4;m+=2){
 if(!trouble[m]){
   Event e;
   if(emit(buf,j%2,prevp[m],&e,m>=2)){
      hits[m]++;
      if(e.z!=sidep[m])trouble[m]=1;
      else if(e.out<0)trouble[m]=2;
      else{
         if(!e.z)want[m]=successor(expect[m]);
         W a=want[m];
         if(e.out!=((a&2)+((a>>4)&1)))trouble[m]=3;
         else{if(e.z)expect[m]=a;sidep[m]^=1;}
      }
      if(trouble[m]){tc[m]=idx;memcpy(snap[m<2?m:m+2],board[0],2*D);}
   }
 }
}
}
static int apply(int i){
 if(banned[i])return 0;
 Plan p;plan(board[0],i,&p);unsigned m=0;int changed=0;
 for(int j=0;j<p.k;j++){
    int z=p.r[j];if(banned[z])continue;
    board[0][z]=p.v[j];changed++;
    if(port[z]>=0)m|=1u<<port[z];
 }
 for(unsigned a=m;a;a&=a-1)inspect(__builtin_ctz(a));
 return changed;
}
static int scan(void){
 int c=0;Plan p;
 for(int i=0;i<D;i++)if(!banned[i]){
    plan(board[0],i,&p);
    for(int j=0;j<p.k;j++)if(!banned[p.r[j]]){c++;break;}
 }
 return c;
}
static int stale(void){
 int c=0;
 for(int k=0;k<D;k+=B){
   int v=0,t=0,ct=0;
   for(int i=k;i<k+B;i++){if(!t)v=board[0][i];t+=board[0][i]==v?1:-1;}
   for(int i=k;i<k+B;i++)ct+=board[0][i]==v;
   if((v&36)||2*ct<=B)continue;
   for(int i=k;i<k+B;i++){
      int z=board[0][i];
      c+=!(z&36)&&z!=v&&!((z^v)&1);
   }
 }
 return c;
}
static int physic(int i){
 int l=i/(B*B),c=i/B%B;return (l%2?B-1-c:c)*B+i%B;
}
int main(void){
 int input,nh,ns0,style;unsigned long long seed;
 init();model=0;
 while(scanf("%d %d %d %d %d %llu",&B,&input,&nh,&ns0,&style,&seed)==6){
   setup();U stream=mix(seed);
   memset(banned,0,sizeof banned);memset(hold,0,sizeof hold);
   memset(prevp,0,sizeof prevp);memset(sidep,0,sizeof sidep);memset(trouble,0,sizeof trouble);
   memset(tc,0,sizeof tc);memset(nmove,0,sizeof nmove);
   for(int k=0;k<nh;k++){int cell;assert(scanf("%d",&cell)==1);for(int i=0;i<D;i++)if(physic(i)==cell)banned[i]=1;}
   for(int k=0;k<ns0;k++){int i;assert(scanf("%d",&i)==1);hold[i]=1;}
   for(int i=0;i<D;i++)board[0][i]=banned[i]?36:base[input];
   for(int k=0;k<4;k++)lastword[k]=base[input];
   nextside[0]=nextside[1]=0;for(int i=0;i<4;i++)expect[i]=base[input];
   memset(hits,0,sizeof hits);memset(majority,0,sizeof majority);
   idx=lag=err=when=which=fixed=0;int firstlag=0;
   for(int pass=0;pass<16;pass++){
      int shift=0;
      if(pass<8&&style>=2)shift=(int)(rnd(&stream)*(14*B));
      for(int t=0;t<14*B;t++){
         int x=(t+shift)%(14*B),ys[18];
         for(int k=0;k<B;k++)ys[k]=k;
         if(pass<8&&style>=1)for(int k=B-1;k>0;k--){
            int q=(int)(rnd(&stream)*(k+1)),a=ys[k];ys[k]=ys[q];ys[q]=a;
         }
         for(int k=0;k<B;k++){
            int i=x*B+ys[k];
            if(pass<8){
               if(hold[i]&&(style<3||pass<5||rnd(&stream)<.85))continue;
               if(style>=2&&rnd(&stream)<(style==2?.07:.19))continue;
            }
            if(banned[i])continue;
            idx++;nmove[pass]+=apply(i);
         }
      }
      int z=stale();if(z>lag){lag=z;firstlag=pass+1;memcpy(snap[3],board[0],2*D);}
      if(!nmove[pass]&&!scan()){fixed=pass+1;break;}
   }
   enabled=scan();
   printf("%d %d %d %d %d %d %d %d %d %d %d %d %d",idx,lag,firstlag,err,which,when,trouble[0],tc[0],trouble[1],tc[1],fixed,enabled,stale());
   for(int j=0;j<16;j++)printf(" %d",nmove[j]);
   printf(" %d %d %d %d %d %d %d %d %d %d ",trouble[2],tc[2],trouble[3],tc[3],hits[0],hits[1],hits[2],hits[3],majority[0],majority[1]);for(int j=0;j<D;j++){hex(board[0][j]);hex(board[0][j]>>8);}
   int available[]={trouble[0],trouble[1],err,lag,trouble[2],trouble[3]};
   for(int k=0;k<6;k++){
      putchar(' ');
      if(!available[k])putchar('-');
      else for(int j=0;j<D;j++){hex(snap[k][j]);hex(snap[k][j]>>8);}
   }puts("");
 }
 return 0;
}
"""
def redbuild(folder):
    exe=Path(folder)/'attack'
    subprocess.run(['cc','-O3','-std=c99','-x','c','-','-lm','-o',str(exe)],
        input=(C.split('int main(')[0]+RED).encode(),check=True,env=dict(os.environ,TMPDIR=str(ROOT)))
    return exe
def case(b,r):
    # Cross product of directed corners, off-axis gaps, and stochastic cuts.
    seed0=501730000+1000*b+r;rng=random.Random(seed0)
    bound=b//2-1;typ=r%8;style=(r//8)%4
    y=rng.choice([0,b-1]);x=rng.choice([0,3*b,7*b,10*b,rng.randrange(14*b)])
    def pos(j,t):return ((x+j)%(14*b))*b+(y-t if y else t)
    def xy(j,t):return cell(b,pos(j,t))
    loc=sorted({xy(j,t) for j in range(-4,5) for t in range(min(b,7))})
    holes=[];held=[pos(0,0)]
    if typ==0:
        holes=[xy(1,t) for t in range(min(3,bound))]
    elif typ==1:
        holes=[xy(0,1),xy(1,0),xy(1,1)][:bound];held.append(pos(-1,0))
    elif typ==2:
        holes=[xy(0,t) for t in range(1,bound+1)]
        held.extend(pos(-1,t) for t in range(rng.randint(1,3)))
    elif typ==3:
        holes=[xy(1,t) for t in range(bound)]
        held.extend(pos(0,t) for t in range(1,max(1,bound-2)))
    elif typ==4:
        holes=rng.sample(range(b*b),rng.randint(1,bound))
        held.extend(rng.sample(range(14*b*b),rng.randint(1,b*2)))
    elif typ==5:
        holes=rng.sample(loc,bound)
        held.extend(pos(rng.randint(-2,2),rng.randrange(min(7,b))) for _ in range(rng.randint(1,7)))
    elif typ==6:
        holes=[xy(1,t) for t in range(min(3,bound))]+[xy(0,b-1-k) for k in range(max(0,bound-3))]
        held.extend(pos(0,t) for t in range(1,min(b,bound//3)))
    else:
        holes=[xy(1,t) for t in range(min(3,bound))]
        held.extend(pos(j,0) for j in range(-rng.randint(1,5),0))
    holes=set(holes)
    if typ not in (4,5):
        choices=sorted(set(loc)-holes-{xy(0,0)})
        holes.update(rng.sample(choices,min(bound-len(holes),len(choices))))
    return dict(B=b,r=r,s=INPUT[(r//32)%4],seed=seed0,style=style,holes=sorted(holes),held=sorted(set(held)))
def red_input(c):
    return ' '.join(map(str,(c['B'],int(c['s'],2),len(c['holes']),len(c['held']),c['style'],c['seed'],*c['holes'],*c['held'])))+'\n'
def image(raw):return dict(raw=pack(raw),sha256=sha(raw))
def redbatch(exe,cases):
    output=subprocess.check_output([str(exe)],input=''.join(map(red_input,cases)).encode()).splitlines()
    assert len(output)==len(cases)
    results=[]
    for c,line in zip(cases,output):
        *nums,raw,s0,s1,s2,s3,s4,s5=line.split()
        row=list(map(int,nums));assert len(row)==39
        shots={k:image(bytes.fromhex(a.decode())) for k,a in zip(('end','P2s','P3s','major','lag','P2m','P3m'),(raw,s0,s1,s2,s3,s4,s5)) if a!=b'-'}
        results.append([*row[:29],shots,c,*row[29:]])
    return results
def redsearch(exe,total=2048,jobs=5):
    out={}
    for b in SS:
        blocks=[[case(b,r) for r in range(i,i+32)] for i in range(0,total,32)]
        with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
            rows=sum(pool.map(lambda cases:redbatch(exe,cases),blocks),[])
        out[str(b)]=rows
    return out

def scheduled(c):
    b=c['B'];u=stream(c['seed']).__next__;style=c['style']
    for p in range(16):
        shift=int(u()*(14*b)) if style>=2 and p<8 else 0
        for t in range(14*b):
            x=(t+shift)%(14*b);ys=list(range(b))
            if style and p<8:
                for k in range(b-1,0,-1):
                    j=int(u()*(k+1));ys[k],ys[j]=ys[j],ys[k]
            for y in ys:
                i=x*b+y
                if p<8:
                    if i in c['held'] and (style<3 or p<5 or u()<.85):continue
                    if style>=2 and u()<(.07 if style==2 else .19):continue
                if cell(b,i) not in c['holes']:yield p,i
        yield p,-1

def replay(c):
    b=c['B'];d=14*b*b;net=wiring(b);orig=code(int(c['s'],2))
    dead={i for i in range(d) if cell(b,i) in c['holes']}
    w=[36 if i in dead else orig for i in range(d)]
    starts=[l*b*b for l in (0,7,3,10)]
    ports={i+j:k for k,i in enumerate(starts) for j in range(b)}
    obs=[[] for _ in READERS];prev=[[0,0] for _ in READERS];stop=[0]*4;tc=[0]*4;maj=[0,0];last=[orig]*4;side=[0,0]
    shots={};writes=[0]*16;detail=[];count=lag=lp=err=which=when=fixed=0
    def save(name):shots[name]=image(binary(w))
    def enabled():return sum(any(j not in dead for j,v in moves(w,i,net)) for i in range(d) if i not in dead)
    for p,i in scheduled(c):
        if i<0:
            stale=[]
            for f in range(0,d,b):
                col=w[f:f+b];h,n=collections.Counter(col).most_common(1)[0]
                if h&36 or n*2<=b:continue
                stale.extend([f+j,v,h] for j,v in enumerate(col) if not v&36 and v!=h and not ((v^h)&1))
            if len(stale)>lag:lag=len(stale);lp=p+1;save('lag')
            detail.append([count,[w[k] for k in c['held']],stale])
            if not writes[p] and not enabled():fixed=p+1;break
            continue
        count+=1;watch=set()
        for j,v in moves(w,i,net):
            if j in dead:continue
            w[j]=v;writes[p]+=1
            if j in ports:watch.add(ports[j])
        for t in sorted(watch):
            buf=w[starts[t]:starts[t]+b];v,n=collections.Counter(buf).most_common(1)[0]
            if not v&36 and n*2>b and last[t]!=v:
                h,q=LEGAL[last[t]]
                if (v!=code(nxt(h),1-q) or side[t//2]!=t%2) and not err:err=1;when=count;which=t;save('major')
                maj[t//2]+=1;last[t]=v;side[t//2]^=1
            for m in (t//2,t//2+2):
                if stop[m]:continue
                out=emit(buf,t%2,prev[m],m>=2)
                if out:
                    e=[count,i,*out];why=fault(c['s'],len(obs[m]),e);obs[m].append(e)
                    if why:stop[m]=[None,'order','tie','data'].index(why);tc[m]=count;save(READERS[m])
    save('end')
    row=[count,lag,lp,err,which,when,stop[0],tc[0],stop[1],tc[1],fixed,enabled(),len(stale),*writes,shots,c,stop[2],tc[2],stop[3],tc[3],*map(len,obs),*maj]
    return dict(row=row,passes=detail,observations=obs)

def hands():
    ret={}
    for b in SS:
        for j in (0,1):
            x=3*b*j
            def add(name,holes,held):
                assert len(holes)<b//2
                ret[f'{b}/{READERS[j]}/{name}']=dict(B=b,r=-1,s='00',seed=501730000+1000*b,
                     style=0,holes=sorted(cell(b,x*b+k) for k in holes),held=[x*b+t for t in held])
            bound=b//2-1
            add('island',[1,b,b+1][:bound],[0,(14*b*b-b) if not j else -b])
            add('cluster',list(range(1,b//2)),[0])
            add('shadow',[b+t for t in range(bound)],list(range(max(1,bound-2))))
            add('free',[b+t for t in range(bound)],[])
            if b>=14:
                holes=[b,b+1,b+2]+list(range(b-b//4,b))
                add('edge',holes,[0]);add('control',holes,[])
                for k in holes:add('minus'+str(k),[i for i in holes if i!=k],[0])
    return ret

def directed(exe):
    cases=hands()
    result={}
    for (name,c),r in zip(cases.items(),redbatch(exe,list(cases.values()))):
        rec=replay(c);assert rec['row']==r,name
        result[name]=rec
    return result

# Compact deterministic action tape. A negative entry -1-k flips physical bit k.
TAPE=r"""
int main(void){
 int u,f,k;init();
 while(scanf("%d%d%d",&B,&u,&f)==3){
   model=0;setup();int dead[MAX]={0};
   while(f--){int at;assert(scanf("%d",&at)==1);
      for(int i=0;i<D;i++){int x=i/B%B;if((i/(B*B))%2)x=B-1-x;if(x*B+i%B==at)dead[i]=1;}
   }
   for(int i=0;i<D;i++)board[0][i]=dead[i]?36:base[u];
   while(scanf("%d",&k)==1&&k<D){
     Plan p={0};
     if(k<0){int t=-1-k;add(&p,t/12,board[0][t/12]^(1<<(t%12)));}
     else if(!dead[k])plan(board[0],k,&p);
     for(int j=0;j<p.k;j++)if(!dead[p.r[j]]){
        printf("%d %d ",p.r[j],p.v[j]);board[0][p.r[j]]=p.v[j];
     }
     puts("");
   }
 }
 return 0;
}
"""
def tapebuild(folder):
    exe=Path(folder)/'tape'
    subprocess.run(['cc','-O3','-std=c99','-x','c','-','-lm','-o',str(exe)],
        input=(C.split('int main(')[0]+TAPE).encode(),check=True,env=dict(os.environ,TMPDIR=str(ROOT)))
    return exe
def plans(exe,b,holes,tape):
    d=14*b*b;net=wiring(b);dead={i for i in range(d) if cell(b,i) in holes}
    w=[36 if i in dead else 0 for i in range(d)]
    msg=' '.join(map(str,[b,0,len(holes),*holes,*tape,d]))+'\n'
    lines=subprocess.check_output([str(exe)],input=msg.encode()).splitlines()
    assert len(lines)==len(tape)
    for t,line in zip(tape,lines):
        if t<0:
            a,k=divmod(-t-1,12);p=[(a,w[a]^(1<<k))]
        else:p=[(i,h) for i,h in moves(w,t,net) if i not in dead]
        assert list(map(int,line.split()))==[a for pair in p for a in pair]
        yield w,p
        for i,h in p:w[i]=h

def dual(exe,b,extra=0):
    d=14*b*b;holes=list(range(b,b+b//4+3+extra))
    held=[t*b*b+y for t in (0,10) for y in range(b//4+1+extra)]
    live=[i for i in range(d) if cell(b,i) not in holes]
    blocks=[[i for i in live if t%2==0 or i not in held] for t in range(1,15)]
    tape=sum(blocks,[]);stops=list(itertools.accumulate(map(len,blocks)))
    col=[t*b*b for t in (0,7,3,10)]
    watch={i+y:j for j,i in enumerate(col) for y in range(b)}
    prev=[[0,0] for _ in READERS];events=[[] for _ in READERS];major=[[],[]];last=[0]*4;shots={};peak=[0]*4
    for a,(w,p) in enumerate(plans(exe,b,holes,tape),1):
        for i,h in p:w[i]=h
        for j in sorted({watch[i] for i,h in p if i in watch}):
            m,z=divmod(j,2);buf=w[col[j]:col[j]+b]
            peak[j]=max(peak[j],sum((h&5)==1 for h in buf))
            v,n=collections.Counter(buf).most_common(1)[0]
            if n*2>b and last[j]!=v:
                assert v in LEGAL
                val,q=LEGAL[v];assert q!=last[j]%2 and val==expected('00',len(major[m])) and z==len(major[m])%2
                last[j]=v;major[m].append([a,z,v])
            for k in (m,m+2):
                e=emit(buf,z,prev[k],k>=2)
                if e:
                    r=[a,tape[a-1],*e,binary(buf).hex()]
                    if READERS[k] not in shots and fault('00',len(events[k]),r):
                        shots[READERS[k]]=image(binary(w))
                    events[k].append(r)
        if a in (stops[1],stops[7],stops[13]):shots[str(1+stops.index(a))]=image(binary(w))
    assert shots['2']==shots['8']==shots['14'] and set(tape[stops[1]:stops[7]])==set(live)
    assert all(len(v)==28 for v in major)
    assert all(len(v)==28 for v in events[2:]) and not set(READERS[2:]).intersection(shots)
    return dict(B=b,holes=holes,held=held,input='00',stops=stops,events=events,peak=peak,major=major,
        snap=shots,cycle=stops[7]-stops[1])

def checkgroups(groups):
    assert len(groups)==len(args())
    for g,(model,b,r) in zip(groups,args()):
        d=14*b*b
        assert (g['group'],g['B'],g['r'],g['seed'])==(model,b,r,seed(model,b,r))
        assert [x['input'] for x in g['rows']]==list(INPUT)
        assert len(g['bits'])==12 and min(g['bits'])>0
        assert sum(g['bits'])==max(v['flips'] for row in g['rows'] for v in row['runs'])
        for row in g['rows']:
            assert len(row['runs'])==(12 if model=='S' else 4)
            for j,v in enumerate(row['runs']):
                assert v['act']/d==v['T']<=H and v['clock']>0
                assert 0<=4*v['bursts']<=v['flips'] and (model=='X' or not v['bursts'])
                board=struct.unpack('<%dH'%d,unpack(v['raw']))
                assert max(board)<4096
                prev=[0,0];k=last=f=0;why=None
                for i,e in enumerate(v['events']):
                    assert not why and last<=e[0]<=v['act'] and f<=e[1]<=v['flips']
                    assert e[0]-last<=1024*d
                    raw=struct.unpack('<%dH'%b,bytes.fromhex(e[-1]));assert max(raw)<4096
                    assert e[2:9]==emit(raw,e[2],prev,j%4>=2) and 0<=e[9]<=(3 if j>=4 else 0)
                    why=fault(row['input'],i,e);last,f=e[:2]
                    if not why:
                        if i>0 and i%2==0:k+=1
                        if k==25:why='KCAP'
                if why:
                    assert (v['act'],v['flips'])==(last,f)
                    start=(7*e[2]+3*(j%2))*b*b
                    assert raw==board[start:start+b]
                elif v['act']-last==1024*d:why='timeout'
                elif v['act']==H*d:why='H_safe'
                assert v['why']==why and k==v['K']
def attack_summary(red):
    result={}
    for b in SS:
        rows=red[str(b)];assert len(rows)==2048
        capacity=[];clean=[]
        for i,row in enumerate(rows):
            c=row[30];assert c==case(b,i) and len(c['holes'])<b//2
            for obj in row[29].values():
                w=unpack(obj['raw']);assert len(w)==28*b*b and sha(w)==obj['sha256']
            lost=max(sum(k//b==x for k in c['holes']) for x in (0,b-1))
            if lost<=b//4:capacity.append(row)
            if not lost:clean.append(row)
        result[str(b)]=dict(services=sum(x[0] for x in rows),lagged=sum(x[1]>0 for x in rows),
            maxlag=max(x[1] for x in rows),remaining=sum(x[12]>0 for x in rows),major=sum(x[3] for x in rows),
            fixed=sum(x[10]>0 or not x[11] for x in rows),min_enabled=min(x[11] for x in rows),
            m_errors=[sum(t[j]!=0 for t in rows) for j in (31,33)],
            edges=[sum(t[j] for t in rows) for j in range(35,41)],
            mismatch=sum(t[37:39]!=t[39:41] for t in rows),
            faults=[[len(ls),*[sum(t[j]==1 for t in ls) for j in (6,8)],sum(t[6]==t[8]==1 for t in ls),
                     sum(t[6]>1 or t[8]>1 for t in ls)] for ls in (rows,capacity,clean)])
    return result

def experiments(folder,jobs):
    x=redbuild(folder);y=tapebuild(folder)
    red=redsearch(x,jobs=jobs)
    for b in SS:
        for r in (0,11,19,29):
            assert replay(case(b,r))['row']==red[str(b)][r]
    return dict(search=red,attacks=attack_summary(red),hand=directed(x),
                dual=[dual(y,14),dual(y,18),dual(y,18,1)])

# Unmodified v2 deterministic tests with a private wiring function.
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
def wiring2(B,dead=False):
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
def ideal(s,j):
    # Scorer only. The sample has already been emitted.
    for _ in range(j//2+1):
        s={'00':'10','01':'10','10':'11','11':'01'}[s]
    return int(s,2)
def initial(s):
    return encode(2*int(s[0])+16*int(s[1]))
def step_word(w):
    return encode(physical_nand(w&63))
def coords(b,i):
    l,j=divmod(i,b*b);x,y=divmod(j,b)
    return (x if l%2==0 else b-1-x)*b+y

def test_size(b):
    n=14*b*b;net=list(wiring2(b));xy=[coords(b,i) for i in range(n)]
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
    return {str(b):test_size(b) for b in SS}

def micro_witness(exe):
    # Supplemental diagnostic, independent of the randomized primary tests.
    ret={}
    for name,tape in [('m',[1,2,4,5,6,12]),('s',[1,2,4,5,6,7,8,-14,-74,-86,-98,12])]:
        for j,(w,p) in enumerate(plans(exe,10,[],tape)):
            if j==len(tape)-1:break
            for i,h in p:w[i]=h
            assert not emit(w[:10],0,[0,0],name=='m')
        assert p==[(12,3275),(0,3275),(3,3275)]
        z=ret[name]=dict(tape=tape,plan=list(map(list,p)),before=w[:10])
        for mode in 'SUV':
            u=w[:];prev=[0,0];z[mode]=[]
            for j,(i,h) in enumerate(p[::-1] if mode=='V' else p):
                u[i]=h
                if mode=='S' and j<2:continue
                val=emit(u[:10],0,prev,name=='m')
                if val:z[mode].append([j+1,val,u[:10]])
        assert [z[k][0][1][-1] for k in 'SUV']==([2,2,2] if name=='m' else [2,-1,-1])
    return ret

def red_checks(red):
    assert red['attacks']==attack_summary(red['search']) and len(red['hand'])==66
    rows=[x['row'] for x in red['hand'].values()]+sum(red['search'].values(),[])
    physical=sum(int(r[3]!=0 or r[10]!=0 or r[11]==0) for r in rows)
    wrong=sum(int(r[31]!=0 or r[33]!=0 or r[37:39]!=r[39:41]) for r in rows)
    assert len(red['dual'])==3
    for z in red['dual']:
        assert z['snap']['2']==z['snap']['8']==z['snap']['14']
        for j in (0,1):
            hits=z['events'][j+2]
            assert len(hits)==28
            assert [[e[0],e[2],code(e[8],e[3])] for e in hits]==z['major'][j]
            wrong+=sum(bool(fault('00',i,e)) for i,e in enumerate(hits))
    return dict(physical=physical,wrong=wrong,services=sum(r[0] for r in rows))

def judge(x,red):
    tests=red_checks(red)
    tests['lower']={g:{p:[e[p]['K'][1] for e in x['edges'][g].values()] for p in READERS[2:]} for g in ('S','X')}
    tests['control_positive']=sum(y[p]['positive'] for g in 'BN' for y in x['summary'][g].values() for p in READERS[2:])
    tests['A_upper']=[x['paired']['A-S']['18'][p]['K'][2] for p in READERS[2:]]
    tests['safety']=sum(z['why'].get('H_safe',0) for y in x['summary'].values() for p in y.values() for z in p.values())
    ok=all(min(y)>0 for x0 in tests['lower'].values() for y in x0.values()) and max(tests['A_upper'])<0
    ok=ok and not any(tests[k] for k in ('wrong','control_positive','safety'))
    tests['grade']='FAIL' if tests['physical'] else 'PASS' if ok else 'PARTIAL'
    return tests

def assemble(groups,red,det,folder,exe):
    checkgroups(groups)
    x=stats(groups)
    obj=dict(prereg=LOCK,kernel=sha(KERNEL.encode()),engine=sha(C.encode()),source=sha(Path(__file__).read_bytes()),
        readers=list(READERS),cross=cross(exe),adversarial=red,deterministic=det,
        diagnostic=micro_witness(tapebuild(folder)),stats=x,decision=judge(x,red),groups=groups)
    with RESULT.open('w') as f:
        json.dump(obj,f,separators=(',',':'));f.write('\n')
    print(json.dumps(obj['decision'],indent=2))

def verify(folder,exe,jobs,full):
    doc=json.loads(RESULT.read_bytes())
    assert (doc['prereg'],doc['kernel'],doc['source'],doc['readers'])==(LOCK,sha(KERNEL.encode()),sha(Path(__file__).read_bytes()),list(READERS))
    assert doc['engine']==sha(C.encode())
    groups=doc['groups'];checkgroups(groups)
    print('raw events, end boards, scoring OK',flush=True)
    assert cross(exe)==doc['cross']
    assert micro_witness(tapebuild(folder))==doc['diagnostic']
    print('C99 x scalar and microsteps OK',flush=True)
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        def rerun(g):
            arg=g['group'],g['B'],g['r']
            x=fast(exe,arg)[0]
            assert x['bits']==g['bits']
            for u,v in zip(x['rows'],g['rows']):same(u,v)
        subset=[g for g in groups if full or g['r']==0]
        list(pool.map(rerun,subset))
    print('complete environment replays OK',len(subset),flush=True)
    assert experiments(folder,jobs)==doc['adversarial']
    print('adversarial replays OK',flush=True)
    assert deterministic()==doc['deterministic']
    print('distance tests OK',flush=True)
    assert stats(groups)==doc['stats']
    assert judge(doc['stats'],doc['adversarial'])==doc['decision']
    print('verify OK',doc['decision']['grade'])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('cmd',nargs='?',choices=('verify','test','contract','one','run','cross'))
    p.add_argument('rest',nargs='*',help='dual 14 | dual 18 | dual18_8 | attack B r | micro | S/A/B/N/X B r 00/01/10/11')
    p.add_argument('--jobs',type=int,default=8)
    p.add_argument('--full',action='store_true',help='verify by replaying all random environments')
    p.add_argument('--cross',action='store_true')
    x=p.parse_args()
    if x.cmd=='contract':
        print(LOCK,Path('PREREG.md').read_text());return
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        exe=build(folder)
        if x.cmd=='cross' or x.cross:print(json.dumps(cross(exe),indent=2))
        if x.cmd=='one':
            a=x.rest
            if a in (['dual','14'],['dual','18'],['dual18_8']):
                out=dual(tapebuild(folder),int(a[1]) if len(a)==2 else 18,int(len(a)==1))
            elif a==['micro']:out=micro_witness(tapebuild(folder))
            elif len(a)==3 and a[0]=='attack' and int(a[1]) in SS and 0<=int(a[2])<2048:
                c=case(int(a[1]),int(a[2]));out=replay(c)
                assert out['row']==redbatch(redbuild(folder),[c])[0]
            elif len(a)==4 and a[0] in MODELS and int(a[1]) in SS and a[3] in INPUT:
                out=fast(exe,(a[0],int(a[1]),int(a[2])),a[3])[0]
                out['order']=[g+'/'+r for g in ('SUV' if a[0]=='S' else a[0]) for r in READERS]
            else:p.error('use one dual 14, one dual18_8, one attack 18 0, one micro or one S 18 0 00')
            print(json.dumps(out,indent=2))
        elif x.cmd=='test':
            print(red_checks(experiments(folder,x.jobs)))
            print('deterministic OK',list(deterministic()))
        elif x.cmd=='run':
            red=experiments(folder,x.jobs);det=deterministic()
            assemble(runmatrix(exe,x.jobs),red,det,folder,exe)
        elif x.cmd=='verify':verify(folder,exe,x.jobs,x.full)
        elif x.cmd is None and not x.cross:p.print_help()
if __name__=='__main__':main()

#!/usr/bin/env python3
"""R50-v3 torture contract, standard Python >=3.9 with embedded C99."""
import argparse,base64,collections,concurrent.futures,hashlib,itertools,json,math,os,random
import struct,subprocess,sys,tempfile,time,zlib
from pathlib import Path
from functools import lru_cache
ROOT=Path(__file__).resolve().parent
if not __debug__ or sys.version_info<(3,9) or Path.cwd()!=ROOT:raise SystemExit('Use Python 3.9+ without -O in script directory')
def sha(x):return hashlib.sha256(x).hexdigest()


LOCK="ffdc1fba494fff35982eea5f988435dc4cceb5e5b6358bf2c1ee27b2d2388f10"
PHY="5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642"
SOURCE="7a4b45ddb4115e42d95ff0d1b790358af5b8fb159f2b2515832b149c2b3460af"
RESULT=Path("torture_r50_v3_results.json")
SS=(6,10,14,18)
INPUT=('00','01','10','11')
MODELS=('S','X','H1','H2','M1','M2','J','C1','C2')
READERS=('P2s','P3s','P2m','P3m')
def sizes(g):return SS[2:] if g=='X' else SS
def seed(g,b,r):return 870000000000+(0 if g=='M2' else MODELS.index(g))*10**9+1000*b+10*r
def cap(g,b):return 100 if g in ('S','X') and b>=14 else 25
def args():return [(g,b,r) for g in MODELS for b in sizes(g) for r in range(64)]
def pack(x):return base64.b64encode(zlib.compress(x)).decode()
def unpack(x):return zlib.decompress(base64.b64decode(x,validate=True))
def binary(w):return struct.pack('<%dH'%len(w),*w)
KERNEL=r"""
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
"""
assert sha(KERNEL.encode())==PHY and sha(Path("PREREG.md").read_bytes())==LOCK
source=ROOT.parent/'round50'/'r50_v3.py'
if source.exists():assert sha(source.read_bytes())==SOURCE
C=KERNEL+r"""
typedef Word W;
#define MAX 4536
typedef struct{int k,r[3];W v[3];} Plan;
typedef struct{int a,f,z,q,l,r,x,y,out,stage;W raw[18];} Event;
typedef struct{int prev[2],last,n,k,level,src,a,f,bursts; double t;int effective;
 const char*why;Event e[202];W final[MAX];} Score;

static int model,ns,A,F,bursts,left,bitcnt[12],remaining[4];
static W base[4],nandw[4];
static Score scores[4][4];static double elapsed;
static void init(void){
 gates();
 for(int i=0;i<4;i++){
   base[i]=canon[2*(i/2)+16*(i%2)];
   nandw[i]=west[base[i]&63]-9;
 }
}

static int eff,target;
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
 s->why=why;s->a=A;s->f=F;s->bursts=bursts;s->t=elapsed;s->effective=eff;
 memcpy(s->final,board[u],D*2);left--;remaining[u]--;
}
static void sample_port(int u,int v,int j,int step,int strict){
 Score*s=&scores[u][v*4+2*strict+j/2];if(s->why)return;
 Event e;
 if(!emit(board[u]+start[j],j%2,s->prev,&e,strict))return;
 e.a=A;e.f=F;e.stage=step;
 assert(s->n<2*target+1);
 int idx=s->n;s->e[s->n++]=e;
 if(e.z!=idx%2){finish(u,s,"order");return;}
 if(e.out<0){finish(u,s,"tie");return;}
 if(!e.z){int x=s->src>>1,y=s->src&1;s->level=2*(1-x*y)+x;}
 if(e.out!=s->level){finish(u,s,"data");return;}
 if(e.z)s->src=s->level;else if(idx)s->k++;
 s->last=A;if(s->k==target)finish(u,s,"KCAP");
}

static int locksite[MAX],alias[MAX],badcell=-1,badword=-1,holes[4],nh,stuck=-1,inject[4],injK[4][4];
static double cuts[MAX],weights[324],rowcdf[18];
static W locked[4][14];
static inline int address(int cell,int l){
 int c=cell/B;return (l*B+(l%2?B-1-c:c))*B+cell%B;
}
static inline int phys(int i){
 int l=i/(B*B),c=i/B%B;return (l%2?B-1-c:c)*B+i%B;
}
static void environment(U seed){
 U env=mix(seed+5);int cells=B*B;
 if(model==2||model==3){
    double sum=0;int lo[MAX],hi[MAX],n=0,m=0;
    for(int i=0;i<cells;i++){
       weights[i]=model==2?exp(log(16.)*rnd(&env))*.25:(i<B||i%B==0||i%B==B-1?.2:1.);
       sum+=weights[i];
    }
    for(int i=0;i<cells;i++)weights[i]*=cells/sum;
    for(int i=0;i<D;i++){
       cuts[i]=weights[phys(i)];alias[i]=i;
       if(cuts[i]<1)lo[n++]=i;else hi[m++]=i;
    }
    while(n&&m){
       int a=lo[--n],b=hi[--m];alias[a]=b;cuts[b]-=1-cuts[a];
       if(cuts[b]<1)lo[n++]=b;else hi[m++]=b;
    }
    while(n)cuts[lo[--n]]=1;
    while(m)cuts[hi[--m]]=1;
 }else if(model==4||model==5||model==6){
    if(model==6){int col=(int)(rnd(&env)*14*B);stuck=col*B+(int)(rnd(&env)*(B-1));}
    else badcell=(int)(rnd(&env)*cells);
    if(model!=5){
       do badword=(int)(rnd(&env)*4096);while(decode[badword]!=63);
       if(model==4){
          for(int l=0;l<14;l++)locksite[address(badcell,l)]=1;
          while(nh<B/6){
             int h=(int)(rnd(&env)*cells);if(locksite[address(h,0)])continue;
             holes[nh++]=h;for(int l=0;l<14;l++)locksite[address(h,l)]=2;
          }
       }else locksite[stuck]=locksite[stuck+1]=1;
    }
 }else if(model==8){
    double sum=0;
    for(int i=0;i<B;i++){
       int n=0;for(int k=0;k<B-2;k++)n+=(i>=k&&i<=k+2);
       sum+=2.-B*n/(3.*(B-2));rowcdf[i]=sum;
    }
    assert(fabs(sum-B)<1e-10);
 }
}
static inline void watch(int u,unsigned touched){
 for(unsigned t=touched;t;t&=t-1){
   int j=__builtin_ctz(t);sample_port(u,0,j,0,0);sample_port(u,0,j,0,1);
 }
}
static inline unsigned mark(int i){return port[i]<0?0:1u<<port[i];}
static inline void serve(int u,int i){
 if(locksite[i])return;
 W*w=board[u];int fix[2]={-1,-1};
 int child=change(w,i,fix);unsigned mask=child<0?0:mark(i);
 for(int k=0;k<2&&fix[k]>=0;k++){
    int j=fix[k];
    if(locksite[j])w[j]=model==5?locked[u][j/(B*B)]:(locksite[j]==2?36:badword);
    else mask|=mark(j);
 }
 if(mask)watch(u,mask);
}
static inline int single(U *bit){
 double p=rnd(bit);
 if(model!=8)return (int)(p*(12*D));
 double f=p*B;int col=(int)f;f=(f-col)*B;
 int y=0;while(y+1<B&&rowcdf[y]<=f)y++;
 double v=y?rowcdf[y-1]:0;
 int t=(int)(168*((f-v)/(rowcdf[y]-v)));if(t>167)t=167;
 return 12*address(col*B+y,t/12)+t%12;
}
static inline int crater(U *rng,int*f){
 int cells[4],cnt=0;
 if(model==8){
    int x=(int)(rnd(rng)*B),y=(int)(rnd(rng)*(B-2));
    for(int k=0;k<3;k++)cells[cnt++]=x*B+y+k;
 }else{
    int c=(int)(rnd(rng)*(B*B));
    if(model==1)cells[cnt++]=c;
    else{
       int corner=(int)(rnd(rng)*4);
       int x=c/B-corner/2,y=c%B-corner%2;
       for(int i=x;i<x+2;i++)for(int j=y;j<y+2;j++)if(i>=0&&j>=0&&i<B&&j<B)cells[cnt++]=i*B+j;
    }
 }
 int n=0;
 while(n<(model==1?4:12)){
   int t=(int)(rnd(rng)*(168*cnt));
   int h=12*address(cells[t/168],t%168/12)+t%12;
   int dup=0;for(int j=0;j<n;j++)dup|=f[j]==h;
   if(!dup)f[n++]=h;
 }
 return n;
}
static void dump(W*w,int n){
 for(int i=0;i<n;i++)printf("%02x%02x",w[i]&255,w[i]>>8);
}
int main(int argc,char**argv){
 assert(argc==5);model=atoi(argv[1]);B=atoi(argv[2]);U seed=strtoull(argv[3],NULL,10);target=atoi(argv[4]);
 init();layout(0,65536*(target/25));environment(seed);
 U bit=mix(seed),act=mix(seed+1),kind=mix(seed+2),dt=mix(seed+3),extra=mix(seed+4);
 double total=model==1?1.825:model>=7?1.715:2.32;
 double cut=(model==1||model>=7?.66:1.32)/total,lim=(model==1?.825:model>=7?.715:1.32)/total;
 for(int u=0;u<4;u++){
   for(int i=0;i<D;i++)board[u][i]=locksite[i]==2?36:locksite[i]?badword:base[u];
   for(int j=0;j<4;j++)scores[u][j].src=u;
   remaining[u]=4;
 }
 left=16;int check=1024*D,inj=300*D;
 while(left&&A<end){
    elapsed-=log1p(-rnd(&dt))/(total*D);
    double h=rnd(&kind);
    if(h<lim){
      int f[12],n=1;
      if(h<cut)f[0]=single(&bit);
      else{n=crater(&extra,f);bursts++;}
      F+=n;
      if(n==1){
        int i=f[0]/12;W mask=1u<<(f[0]%12);
        if(locksite[i])continue;
        eff++;
        for(int u=0;u<4;u++)if(remaining[u]){
          board[u][i]^=mask;if(port[i]>=0)watch(u,mark(i));
        }
      }else{
        eff+=n;unsigned touch=0;
        for(int k=0;k<n;k++){
           int i=f[k]/12;W mask=1u<<(f[k]%12);touch|=mark(i);
           for(int u=0;u<4;u++)if(remaining[u])board[u][i]^=mask;
        }
        if(touch)for(int u=0;u<4;u++)if(remaining[u])watch(u,touch);
      }
    }else{
      A++;double q=rnd(&act)*D;int i=(int)q;
      if((model==2||model==3)&&q-i>=cuts[i])i=alias[i];
      for(int u=0;u<4;u++)if(remaining[u])serve(u,i);
      if(model==5&&A==inj){
        for(int l=0;l<14;l++){
           int j=address(badcell,l);locksite[j]=1;
           for(int u=0;u<4;u++)locked[u][l]=board[u][j];
        }
        for(int u=0;u<4;u++)if(remaining[u]){
           inject[u]=1;for(int j=0;j<4;j++)injK[u][j]=scores[u][j].why?-1:scores[u][j].k;
        }
      }
      if(A==check){
        check=end+1;
        for(int u=0;u<4;u++)for(int j=0;j<4;j++){
          Score*s=&scores[u][j];if(s->why)continue;
          int next=s->last+1024*D;
          if(next<=A)finish(u,s,"timeout");else if(next<check)check=next;
        }
      }
    }
 }
 printf("%d %d %d %d",badcell,badword,stuck,nh);
 for(int i=0;i<nh;i++)printf(" %d",holes[i]);puts("");
 if(model==2||model==3){for(int i=0;i<B*B;i++)printf("%.17g ",weights[i]);puts("");}
 for(int u=0;u<4;u++){
    if(inject[u]){
       for(int j=0;j<4;j++)printf("%d ",injK[u][j]);
       for(int l=0;l<14;l++)printf("%d ",locked[u][l]);
    }puts("");
    for(int j=0;j<4;j++){
       Score*s=&scores[u][j];if(!s->why)finish(u,s,"H_safe");
       printf("%d %d %d %d %d %.12g %s %d ",s->a,s->f,s->effective,s->bursts,s->k,s->t,s->why,s->n);
       dump(s->final,D);puts("");
       for(int k=0;k<s->n;k++){
          Event*e=s->e+k;
          printf("%d %d %d %d %d %d %d %d %d ",e->a,e->f,e->z,e->q,e->l,e->r,e->x,e->y,e->out);
          dump(e->raw,B);puts("");
       }
    }
 }
 return 0;
}
"""
def build(folder,src=C,name='torture'):
    exe=Path(folder)/name
    subprocess.run(['cc','-std=c99','-O3','-x','c','-','-lm','-o',str(exe)],input=src.encode(),check=True,
        env=dict(os.environ,TMPDIR=str(ROOT),CLANG_MODULE_CACHE_PATH=str(Path(folder)/'cache')))
    return exe
def simulate(exe,arg):
    g,b,r=arg;rs=seed(*arg)
    lines=iter(subprocess.check_output([str(exe),str(MODELS.index(g)),str(b),str(rs),str(cap(g,b))]).decode().splitlines())
    cell,word,pin,nh,*holes=map(int,next(lines).split());assert len(holes)==nh
    w=list(map(float,next(lines).split())) if g in ('H1','H2') else []
    rows=[]
    for s in INPUT:
        info=list(map(int,next(lines).split()));runs=[]
        for p in READERS:
            a,f,eff,n,k,t,why,m,raw=next(lines).split()
            ev=[]
            for i in range(int(m)):
                *x,buf=next(lines).split();ev.append([*map(int,x),buf])
            runs.append(dict(K=int(k),T=int(a)/(14*b*b),act=int(a),attempts=int(f),flips=int(eff),bursts=int(n),clock=float(t),
                why=why,events=ev,raw=pack(bytes.fromhex(raw))))
        rows.append(dict(input=s,inject=info,runs=runs))
    assert not list(lines)
    return dict(group=g,B=b,r=r,seed=rs,weights=w,cell=cell,word=word,pin=pin,holes=holes,rows=rows)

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

def attack(b,r):
    seed0=901000000+10000*b+r;rg=random.Random(seed0)
    style=(r//16)%4;t=r%8;n=b//2-1
    x=rg.choice([0,3*b,7*b,10*b,rg.randrange(14*b)])
    flip=rg.randrange(2)
    def pos(j,y):return ((x+j)%(14*b))*b+(b-1-y if flip else y)
    def ph(j,y):return cell(b,pos(j,y))
    span=sorted({ph(j,y) for j in range(-3,4) for y in range(b)})
    held={pos(0,0)};second=set();holes=[]
    if t==0:
        holes=[ph(1,k) for k in range(n)]
        held.update(pos(0,k) for k in range(max(1,n-2)))
    if t==1:
        holes=[ph(0,1),ph(1,0),ph(1,1)][:n]
        held.add(pos(-1,0))
    if t==2:
        k=rg.randint(1,n)
        holes=[ph(0,j+1) for j in range(k)]+[ph(1,j) for j in range(n-k)]
        held.update(pos(-1,j) for j in range(rg.randrange(1,4)))
    if t==3:
        x=rg.choice((0,7*b))
        holes=[ph(1,j) for j in range(n)]
        k=max(n-2,1)
        held={pos(0,j) for j in range(k)}|{pos(10*b if not x else -4*b,j) for j in range(k)}
    if t==4:
        holes=rg.sample(range(b*b),rg.randint(1,n))
        held.update(rg.sample(range(14*b*b),rg.randint(1,3*b)))
    if t==5:
        holes=rg.sample(span,n)
        held.update(pos(rg.randint(-3,2),rg.randrange(b)) for k in range(2*b))
    if t==6:
        k=min(3,n)
        holes=[ph(1,j) for j in range(k)]+[ph(0,b-1-j) for j in range(n-k)]
        held.update(pos(0,j) for j in range(0,b,3))
    if t==7:
        holes=[ph(1,j) for j in range(min(3,n))]
        held.update(pos(-j,0) for j in range(1,rg.randint(3,b+1)))
    holes=set(holes)
    if t in (2,6,7) and len(holes)<n:
        holes.update(rg.sample(sorted(set(span)-holes-{ph(0,0)}),n-len(holes)))
    second.update((i+(1 if flip else -1)*b)%(14*b*b) for i in held)
    second.update((i//b)*b+b-1-i%b for i in held)
    return dict(B=b,r=r,seed=seed0,s=INPUT[(r//32)%4],kind=t,style=style,length=15+r%16,
       holes=sorted(holes),held=sorted(held),second=sorted(second))

# Controller, majority oracle and liveness checks are external to the frozen kernel.
RED=C.split('static void finish(')[0]+r"""
static W snaps[7][MAX];
static int banned[MAX],holds[2][MAX],lastw[252],gens[252],prevs[4][2],hits[4],err[4],when[4];
static int idx,wrong,where,first,missing,phaseLag,peak,peakpass,enabled,absorbed,src;
static int nxt(int a){return 2*(1-(a/2)*(a%2))+a/2;}
static void inspect(int x){
 W*buf=board[0]+x*B;int c=0,v=0;
 for(int i=0;i<B;i++){if(!c)v=buf[i];c+=buf[i]==v?1:-1;}
 if(c&&!(v&36)&&v!=lastw[x]){
    c=0;for(int j=0;j<B;j++)c+=buf[j]==v;
    if(c*2>B){
       int last=lastw[x];int next=west[last&63];
       if(!wrong&&v!=next){
          wrong=1;where=x;first=idx;memcpy(snaps[4],board[0],2*D);
       }
       gens[x]++;lastw[x]=v;
    }
 }
 int j=port[x*B];if(j<0)return;
 for(int m=j/2;m<4;m+=2)if(!err[m]){
    Event e;if(!emit(buf,j%2,prevs[m],&e,m>=2))continue;
    int i=hits[m]++,a=src;
    for(int h=0;h<=i/2;h++)a=nxt(a);
    if(e.z!=i%2)err[m]=1;
    else if(e.out<0)err[m]=2;
    else if(e.out!=a)err[m]=3;
    if(err[m]){when[m]=idx;memcpy(snaps[m],board[0],2*D);}
 }
}
static int apply(int i){
 int fix[2]={-1,-1};W*w=board[0];
 int child=change(w,i,fix);int count=0,par=-1;
 for(int j=0;j<2&&fix[j]>=0;j++){
    int t=fix[j];if(banned[t])w[t]=36;else{par=t/B;count++;}
 }
 if(par>=0)inspect(par);
 if(child>=0){inspect(i/B);count++;}
 return count;
}
static int scan(void){
 W*w=board[0];int total=0;
 for(int i=0;i<D;i++)if(!banned[i]){
    int fix[2]={-1,-1};W old[7],child=w[i];Pins n=nbr[i];
    memcpy(old,w+n.first,2*n.n);int live=change(w,i,fix)>=0;w[i]=child;
    for(int j=0;j<2&&fix[j]>=0;j++){
       int t=fix[j];live|=!banned[t];w[t]=old[t-n.first];
    }
    total+=live;
 }
 return total;
}
static int passcheck(int p){
 int lag=0,lo=100000,hi=0;
 for(int x=0;x<14*B;x++){
    W*buf=board[0]+x*B;int v=lastw[x],c=0,k=0;
    for(int y=0;y<B;y++){int h=buf[y];c+=h==v;k+=!(h&36)&&h!=v&&!((h^v)&1);}
    if(2*c>B)lag+=k;
    if(gens[x]<lo)lo=gens[x];if(gens[x]>hi)hi=gens[x];
 }
 if(hi-lo>1&&!missing){missing=p+1;memcpy(snaps[5],board[0],2*D);}
 if(lag>peak){peak=lag;peakpass=p+1;memcpy(snaps[6],board[0],2*D);}
 return lag;
}
static void hexrow(W*w){for(int k=0;k<D;k++)printf("%02x%02x",w[k]&255,w[k]>>8);}
int main(void){
 int nh,na,nb,style,L;unsigned long long seed;
 init();
 while(scanf("%d%d%d%d%d%d%d%llu",&B,&src,&nh,&na,&nb,&style,&L,&seed)==8){
   free(nbr);free(port);for(int j=0;j<4;j++)free(board[j]);layout(0,1);
   U rng=mix(seed);
   memset(banned,0,sizeof banned);memset(holds,0,sizeof holds);memset(gens,0,sizeof gens);
   memset(prevs,0,sizeof prevs);memset(hits,0,sizeof hits);memset(err,0,sizeof err);memset(when,0,sizeof when);
   idx=wrong=where=first=missing=peak=peakpass=absorbed=0;
   for(int k=0;k<nh;k++){
       int h;assert(scanf("%d",&h)==1);for(int l=0;l<14;l++)banned[(l*B+(l%2?B-1-h/B:h/B))*B+h%B]=1;
   }
   for(int j=0;j<2;j++)for(int k=0;k<(j?nb:na);k++){int t;assert(scanf("%d",&t)==1);holds[j][t]=1;}
   for(int i=0;i<D;i++)board[0][i]=banned[i]?36:base[src];
   for(int i=0;i<14*B;i++)lastw[i]=base[src];
   for(int p=0;p<2*L+12;p++){
      int shift=0,count=0,skew=p<2*L;
      if(skew&&style==2)shift=(int)(rnd(&rng)*(14*B));
      for(int t=0;t<14*B;t++){
         int x=(t+shift)%(14*B),ys[18];for(int j=0;j<B;j++)ys[j]=j;
         if(skew&&(style==2||style==1))for(int j=B-1;j>0;j--){
            int k=(int)(rnd(&rng)*(j+1)),tmp=ys[j];ys[j]=ys[k];ys[k]=tmp;
         }
         for(int j=0;j<B;j++){
            int i=x*B+ys[j];if(banned[i])continue;
            if(skew){
               if(style==0&&holds[0][i])continue;
               if(style==1&&holds[p>=L][i])continue;
               if(style==2&&(holds[p>=L][i]||rnd(&rng)<.16))continue;
               if(style==3&&holds[0][i]){
                  int l=x?x-1:14*B-1;
                  int q=gens[l]+(!x);
                  if(p<L||q<2||q%2!=0)continue;
               }
            }
            idx++;count+=apply(i);
         }
      }
      if(!count&&!absorbed&&!scan())absorbed=p+1;
      int lag=passcheck(p);
      printf("%d %d %d",idx,count,lag);for(int j=0;j<4;j++)printf(" %d",gens[start[j]/B]);
      puts("");
   }
   enabled=scan();
   printf("%d %d %d %d %d %d %d %d %d",idx,peak,peakpass,absorbed,enabled,wrong,where,first,missing);
   for(int j=0;j<4;j++)printf(" %d %d %d",hits[j],err[j],when[j]);
   for(int j=0;j<14*B;j++)printf(" %d",gens[j]);
   printf(" ");hexrow(board[0]);
   for(int j=0;j<7;j++){
      putchar(' ');if(j<4?err[j]:j==4?wrong:j==5?missing:peak)hexrow(snaps[j]);else putchar('-');
   }
   puts("");
 }
 return 0;
}
"""
def shot(v):
    raw=bytes.fromhex(v)
    return dict(raw=pack(raw),sha256=sha(raw))
def redbatch(exe,cases):
    msg=''
    for x in cases:
        a,b,h=x['held'],x['second'],x['holes']
        msg+=' '.join(map(str,[x['B'],int(x['s'],2),len(h),len(a),len(b),x['style'],x['length'],x['seed'],*h,*a,*b]))+'\n'
    lines=iter(subprocess.check_output([str(exe)],input=msg.encode()).decode().splitlines())
    results=[]
    for case in cases:
        passes=[list(map(int,next(lines).split())) for _ in range(2*case['length']+12)]
        vals=next(lines).split();nums=list(map(int,vals[:-8]));assert len(nums)==21+14*case['B']
        x=dict(case=case,passes=passes,gens=nums[21:],ports=[nums[j:j+3] for j in range(9,21,3)],
               shots={k:shot(v) for k,v in zip(('end',*READERS,'wrong','gap','lag'),vals[-8:]) if v!='-'})
        x.update(zip(('steps','peak','peakpass','absorbed','enabled','wrong','where','first','gap'),nums[:9]))
        results.append(x)
    assert not list(lines)
    return results
def redsearch(exe,jobs):
    blocks=[[attack(b,r+j) for j in range(16)] for b in SS for r in range(0,1024,16)]
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:return list(itertools.chain.from_iterable(pool.map(lambda c:redbatch(exe,c),blocks)))

def replay_red(rec,save=None):
    # Independent Python schedule plus scalar majority oracle. Optionally
    # materialise the exact service tape as little endian uint16 indices.
    c=rec['case'];b=c['B'];n=14*b;d=n*b;net=wiring(b);live=[cell(b,i) not in c['holes'] for i in range(d)]
    orig=code(int(c['s'],2));w=[orig if l else 36 for l in live]
    last=[orig]*n;gen=[0]*n;starts=[l*b for l in (0,7,3,10)]
    prev=[[0,0] for j in READERS];events=[[] for j in READERS];ports=[[0,0,0] for j in READERS]
    style=c['style'];L=c['length'];rng=stream(c['seed']).__next__;steps=0
    gaps=[];tape=[];delay=None;first=None;details=[];catch={}
    for p,ref in enumerate(rec['passes']):
        skew=p<2*L;shift=int(rng()*n) if skew and style==2 else 0;writes=0
        for t in range(n):
            x=(t+shift)%n;ys=list(range(b))
            if skew and style in (1,2):
                for k in range(b-1,0,-1):
                    j=int(rng()*(k+1));ys[k],ys[j]=ys[j],ys[k]
            for y in ys:
                i=x*b+y
                if not live[i]:continue
                if skew:
                    if style==0 and i in c['held']:continue
                    if style in (1,2) and i in c['held' if p<L else 'second']:continue
                    if style==2 and rng()<.16:continue
                    if style==3 and i in c['held']:
                        q=gen[x-1]+int(not x)
                        if p<L or q<2 or q%2:continue
                steps+=1;tape.append(i)
                plan=[(j,v) for j,v in moves(w,i,net) if live[j]]
                if not plan:continue
                if gaps and not catch:prior=w.copy()
                for j,v in plan:w[j]=v
                writes+=len(plan)
                for u in sorted({j//b for j,v in plan}):
                    buf=w[u*b:(u+1)*b]
                    for v in set(buf):
                        if v!=last[u] and v in LEGAL and 2*buf.count(v)>b:
                            a,q=LEGAL[last[u]]
                            if v!=code(nxt(a),1-q) and first is None:first=(steps,u)
                            if gaps and u in gaps[0][3] and gen[u]==gaps[0][1] and not catch:
                                catch=dict(step=steps,site=i,column=u,after=shot(binary(w).hex()),before=shot(binary(prior).hex()))
                            last[u]=v;gen[u]+=1
                            if rec['gap'] and rec['gap']-2<=p+1<=2*L+3:
                                if u in (0,1,n-1,n-2):details.append([p+1,steps,i,u,gen[u],v])
                            break
                    if u not in starts:continue
                    j=starts.index(u)
                    for m in (j//2,j//2+2):
                        if ports[m][1]:continue
                        e=emit(buf,j%2,prev[m],m>=2)
                        if e:
                            val=[steps,i,*e];why=fault(c['s'],ports[m][0],val)
                            events[m].append(val);ports[m][0]+=1
                            if why:
                                ports[m][1:]=[['','order','tie','data'].index(why),steps]
                                assert binary(w)==unpack(rec['shots'][READERS[m]]['raw'])
        lag=0
        for x,v in enumerate(last):
            buf=w[x*b:(x+1)*b]
            if buf.count(v)*2>b:lag+=sum(h in LEGAL and (h^v)%2==0 and h!=v for h in buf)
        assert [steps,writes,lag,*[gen[k] for k in starts]]==ref
        if max(gen)-min(gen)>1:
            if not gaps:assert binary(w)==unpack(rec['shots']['gap']['raw'])
            gaps.append([p+1,min(gen),max(gen),[i for i,h in enumerate(gen) if h==min(gen)],[i for i,h in enumerate(gen) if h==max(gen)]])
    assert gen==rec['gens'] and ports==rec['ports'] and bool(first)==bool(rec['wrong'])
    assert binary(w)==unpack(rec['shots']['end']['raw'])
    assert sum(any(live[j] for j,v in moves(w,i,net)) for i in range(d) if live[i])==rec['enabled']
    buf=binary(tape)
    if save:Path(save).write_bytes(buf)
    return dict(events=events,catch=catch,gaps=gaps,transitions=details,tape_sha256=sha(buf),first=first)

# Bootstrap integer totals in disjoint bit fields. No event or input is
# resampled separately from the other trajectories of its environment.
def join(fields,bits):
    assert all(0<=v<1<<bits for v in fields)
    return sum(x<<(bits*j) for j,x in enumerate(fields))
def quant(values):
    n=len(values)
    if n<19000:return [None,None]
    values.sort()
    return [values[(n+39)//40-1],values[(39*n+39)//40-1]]
def interval(est,values):
    return dict(point=est,ci=quant(values),valid=len(values))
def boards(data):
    t={g:{b:[] for b in sizes(g)} for g in MODELS}
    for x in data:t[x['group']][x['B']].append([s['runs'] for s in x['rows']])
    return t
def vals(rows,j):
    return [row[j] for env in rows for row in env]
def edge(g,a,b,tab):
    unit=math.lcm(14*a*a,14*b*b)
    assert 256*unit*262144<2**47
    def vec(w):
        def one(env):
            numbers=[]
            for j in range(4):
                lst=[u[j] for u in env]
                numbers.extend([sum(v['K'] for v in lst),sum(v['act'] for v in lst)*(unit//(14*w*w)),sum(v['why']=='KCAP' for v in lst)])
            return join(numbers,48)
        return [one(e) for e in tab[g][w]]
    lo,hi=vec(a),vec(b);bias=sum(1<<(48*j+47) for j in range(12))
    rs=870000000+10000*MODELS.index(g)+100*a+b;draw=random.Random(rs).choices
    def pair():
        l=sum(draw(lo,k=64));return sum(draw(hi,k=64))-l+bias
    diffs=[pair() for _ in range(20000)];est=sum(hi)-sum(lo)+bias
    out={'seed':rs}
    for i in range(12):
        def read(v):return ((v>>(48*i))&((1<<48)-1))-(1<<47)
        d=256*(unit if i%3==1 else 1)
        out.setdefault(READERS[i//3],{})[('K','T','cap')[i%3]]=[x/d for x in [read(est),*quant([read(v) for v in diffs])]]
    return out
BANDS=((1,25),(26,50),(51,75),(76,100),(1,1))
def risk(v,l,h):
    death=v['why'] not in ('KCAP','H_safe')
    n=v['K']+int(death)
    return [int(death and l<=n<=h),max(0,min(h,n)-l+1)]
def rate(f,n):return f/n if n else None
def boardstats(g,b,rows):
    marathon=cap(g,b)==100
    def one(env):
        cells=[]
        for j in range(4):
            ls=[x[j] for x in env]
            cells.append(sum(v['why']=='KCAP' for v in ls))
            if marathon:
                for l,h in BANDS:
                    cells.extend(map(sum,zip(*(risk(v,l,h) for v in ls))))
        return join(cells,16)
    rs=880000000+10000*MODELS.index(g)+b
    vec=list(map(one,rows));assert len(vec)==64
    draw=random.Random(rs).choices;raw=[sum(draw(vec,k=64)) for _ in range(20000)]
    obs=sum(vec);out=dict(seed=rs)
    for j,p in enumerate(READERS):
        k=j*(11 if marathon else 1)*16
        series=vals(rows,j);count=collections.Counter(v['why'] for v in series)
        assert len(series)==256
        item=out[p]=dict(K=sum(v['K'] for v in series)/256,T=sum(v['act'] for v in series)/(256*14*b*b),
            why=dict(count),full=interval(count['KCAP']/256,[((v>>k)&65535)/256 for v in raw]))
        if not marathon:continue
        def take(v):
            y=v>>(k+16)
            return [(y>>(16*i))&65535 for i in range(10)]
        def metrics(t):
            f1,n1,f2,n2,f3,n3,f4,n4,ff,nn=t
            early=rate(f1+f2,n1+n2);late=rate(f3+f4,n3+n4)
            adj=rate(f1+f2-ff,n1+n2-nn)
            return [rate(t[i],t[i+1]) for i in range(0,8,2)]+[early,late,
                    late-early if late is not None and early is not None else None,
                    late-adj if late is not None and adj is not None else None]
        actual=take(obs);met=metrics(actual)
        bins=[[] for _ in met]
        for v in raw:
            for ls,h in zip(bins,metrics(take(v))):
                if h is not None:ls.append(h)
        item['exposure']=[actual[i:i+2] for i in range(0,10,2)]
        item['rate']={key:interval(mt,vs) for key,mt,vs in zip(('Q1','Q2','Q3','Q4','early','late','diff','omit1'),met,bins)}
    return out
def paired(b,tab):
    rs=890000000+b;draw=random.Random(rs).choices
    out=dict(seed=rs);a=tab['S'][b];z=tab['M2'][b];tick=300*14*b*b
    masks=[];vec=[]
    for e,f in zip(a,z):
        vals0=[]
        for j in range(4):
            pairs=[(u[j],v[j]) for u,v in zip(e,f)]
            for u,v in pairs:
                assert (u['act']>tick)==(v['act']>tick)
                assert [x for x in u['events'] if x[0]<=tick]==[x for x in v['events'] if x[0]<=tick]
                if v['act']<=tick:
                    assert u==v
            ok=[(u,v) for u,v in pairs if v['act']>tick]
            vals0+=[len(ok),sum(min(25,u['K']) for u,v in pairs),sum(v['K'] for u,v in pairs),
                    sum(min(25,u['K']) for u,v in ok),sum(v['K'] for u,v in ok)]
        vec.append(join(vals0,16))
    obs=sum(vec);boot=[sum(draw(vec,k=64)) for _ in range(20000)]
    for j,p in enumerate(READERS):
        def split(v):return tuple((v>>(16*(j*5+i)))&65535 for i in range(5))
        t,h,k,x,y=split(obs);q=[split(v) for v in boot]
        eligible=[v for v in vals(z,j) if v['act']>tick]
        out[p]=dict(n=t,early=256-t,S25=h/256,M2=k/256,S_cond=rate(x,t),M_cond=rate(y,t),
            why_cond=dict(collections.Counter(v['why'] for v in eligible)),
            delta=interval((k-h)/256,[(c-a)/256 for n,a,c,aa,cc in q]),
            delta_cond=interval(rate(y-x,t),[(cc-aa)/n for n,a,c,aa,cc in q if n]))
    return out
def summary(data):
    t=boards(data);out={'boards':{},'edges':{},'paired':{}}
    for g in MODELS:
        for b in sizes(g):
            out['boards'][f'{g}/{b}']=boardstats(g,b,t[g][b])
        for a,b in zip(sizes(g),sizes(g)[1:]):
            if cap(g,a)!=cap(g,b):continue
            out['edges'][f'{g}/{a}-{b}']=edge(g,a,b,t)
    out['paired']={str(b):paired(b,t) for b in SS}
    return out

def address(b,c,l):
    x,y=divmod(c,b)
    return (l*b+(b-1-x if l%2 else x))*b+y
def config(g,b,rs):
    u=stream(rs+5).__next__;n=b*b;w=[];bad=word=pin=-1;holes=[]
    if g in ('H1','H2'):
        for i in range(n):
            w.append(math.exp(math.log(16)*u())/4 if g=='H1' else .2 if i<b or i%b in (0,b-1) else 1.)
        total=0.
        for h in w:total+=h
        w=[h*(n/total) for h in w]
    if g in ('M1','M2','J'):
        if g=='J':pin=int(u()*14*b)*b+int(u()*(b-1))
        else:bad=int(u()*n)
        if g!='M2':
            word=int(u()*4096)
            while word&36 or word in LEGAL:word=int(u()*4096)
        if g=='M1':
            while len(holes)<b//6:
                h=int(u()*n)
                if h!=bad and h not in holes:holes.append(h)
    return dict(cell=bad,word=word,pin=pin,holes=holes,weights=w)
def alias_table(b,w):
    d=b*b*14;alias=list(range(d));lo=[];hi=[]
    cuts=[w[cell(b,i)] for i in range(d)]
    for i,v in enumerate(cuts):(lo if v<1 else hi).append(i)
    while lo and hi:
        a=lo.pop();j=hi.pop();alias[a]=j;cuts[j]-=1-cuts[a]
        (lo if cuts[j]<1 else hi).append(j)
    for i in lo+hi:cuts[i]=1
    check=cuts[:]
    for i,t in enumerate(alias):check[t]+=1-cuts[i]
    assert max(abs(h-w[cell(b,i)]) for i,h in enumerate(check))<1e-8
    return cuts,alias
def closed_form(b):
    # Exact inclusion weights, in units of 1/(4 B^2), ordered corner proposals.
    from fractions import Fraction
    inc=[Fraction(0)]*(b*b);size=collections.Counter()
    for x in range(-1,b):
        for y in range(-1,b):
            inside=[i*b+j for i in (x,x+1) for j in (y,y+1) if 0<=i<b and 0<=j<b]
            size[len(inside)]+=len(inside)
            for i in inside:inc[i]+=Fraction(len(inside),4*b*b)*Fraction(12,168*len(inside))
    assert len(set(inc))==1 and inc[0]==Fraction(12,168*b*b)
    t=[Fraction(b*sum(i<=j<i+3 for i in range(b-2)),3*(b-2)) for j in range(b)]
    assert sum(t)==b and min(2-x for x in t)>0
    return dict(C1_regions={str(k):v for k,v in sorted(size.items())},C1_den=4*b*b,
        C2_burst=[str(x) for x in t],C2_single=[str(2-x) for x in t])
def draws(g,b,rs,cfg):
    d=14*b*b
    bit,act,kind,dt,extra=[stream(rs+k).__next__ for k in range(5)]
    total=1.825 if g=='X' else 1.715 if g in ('C1','C2') else 2.32
    cut=(.66 if g in ('C1','C2','X') else 1.32)/total
    lim=(.825 if g=='X' else .715 if g in ('C1','C2') else 1.32)/total
    if cfg['weights']:cuts,alias=alias_table(b,cfg['weights'])
    if g=='C2':
        cdf=list(itertools.accumulate(2.-b*sum(k<=y<k+3 for k in range(b-2))/(3.*(b-2)) for y in range(b)))
    elapsed=0.
    while True:
        elapsed-=math.log1p(-dt())/(d*total);q=kind()
        if q>=lim:
            r=act()*d;i=int(r)
            if cfg['weights'] and r-i>=cuts[i]:i=alias[i]
            yield i,(),elapsed
        elif q<cut:
            if g=='C2':
                x=bit()*b;u=int(x);r=(x-u)*b;y=next((j for j,h in enumerate(cdf) if h>r),b-1)
                bot=cdf[y-1] if y else 0
                t=min(167,int(((r-bot)/(cdf[y]-bot))*168));i=12*address(b,u*b+y,t//12)+t%12
            else:i=int(bit()*(12*d))
            yield -1,(i,),elapsed
        else:
            if g=='C2':
                u=int(extra()*b);y=int(extra()*(b-2));cells=[u*b+y+k for k in range(3)]
            else:
                c=int(extra()*(b*b))
                if g=='X':cells=[c]
                else:
                    corner=int(extra()*4);x=c//b-corner//2;y=c%b-corner%2
                    cells=[u*b+v for u in (x,x+1) for v in (y,y+1) if 0<=u<b and 0<=v<b]
            flip=[]
            while len(flip)<(4 if g=='X' else 12):
                t=int(extra()*(168*len(cells)));i=12*address(b,cells[t//168],t%168//12)+t%12
                if i not in flip:flip.append(i)
            yield -1,tuple(flip),elapsed

def diagnostic_c():
    # Only instrument the event generator, keeping the locked prefix literal.
    head,tail=C.split(' while(left&&A<end){')
    tail=tail.replace('F+=n;', '''F+=n;
      printf("%a -1",elapsed);for(int k=0;k<n;k++)printf(" %d",f[k]);puts("");''')
    tail=tail.replace('for(int u=0;u<4;u++)if(remaining[u])serve(u,i);','''printf("%a %d\\n",elapsed,i);
      for(int u=0;u<4;u++)if(remaining[u])serve(u,i);''')
    return head+' int events=0;while(left&&A<end&&events++<2048){'+tail
def diagnostic(folder):
    exe=build(folder,diagnostic_c(),'diagnostic');out={}
    for g,b,r in args():
        if r:continue
        rs=seed(g,b,r);cfg=config(g,b,rs);d=14*b*b
        tape=subprocess.check_output([str(exe),str(MODELS.index(g)),str(b),str(rs),str(cap(g,b))]).decode().splitlines()
        rng=draws(g,b,rs,cfg);p=0;w=[0]*d;net=wiring(b);blocked=set()
        if g=='M1':
            for c in [cfg['cell'],*cfg['holes']]:
                for l in range(14):
                    i=address(b,c,l);blocked.add(i);w[i]=36 if c in cfg['holes'] else cfg['word']
        if g=='J':
            for i in (cfg['pin'],cfg['pin']+1):blocked.add(i);w[i]=cfg['word']
        digest=hashlib.sha256();pv=[[0,0] for a in READERS];cols=[l*b*b for l in (0,7,3,10)]
        events=[[] for a in READERS];done=set();A=F=0
        for h in range(2048):
            i,fl,tm=next(rng);t,*v=tape[p].split();p+=1
            assert abs(float.fromhex(t)-tm)<1e-10 and list(map(int,v))==[i,*fl],(g,b,h)
            digest.update(str((i,fl)).encode())
            if fl:
                F+=len(fl);changes=[(k//12,1<<(k%12)) for k in fl if k//12 not in blocked]
                for j,val in changes:w[j]^=val
            else:
                A+=1;changes=[] if i in blocked else [(j,val) for j,val in moves(w,i,net) if j not in blocked]
                for j,val in changes:w[j]=val
            for j,off in enumerate(cols):
                if not any(off<=q<off+b for q,val in changes):continue
                buf=w[off:off+b]
                for k in (j//2,2+j//2):
                    if k in done:continue
                    z=emit(buf,j%2,pv[k],k>=2)
                    if z:
                        e=[A,F,*z,binary(buf).hex()]
                        if fault('00',len(events[k]),e):done.add(k)
                        events[k].append(e)
        p+=1+int(bool(cfg['weights']))+1
        for j in range(4):
            *_,n,raw=tape[p].split();p+=1
            assert len(events[j])==int(n)
            for e in events[j]:
                *v,buf=tape[p].split();p+=1
                assert [*map(int,v),buf]==e
            if j not in done:assert bytes.fromhex(raw)==binary(w),(g,b,j)
        out[f'{g}/{b}']=digest.hexdigest()
    return out

def gap_probe(rec,trace):
    # Follow up exactly the two-generation spreads, enumerating reachable
    # boards until the lagging column delivers the next strict majority.
    c=rec['case'];b=c['B'];d=14*b*b;net=wiring(b)
    orig=struct.unpack('<%dH'%d,unpack(rec['shots']['gap']['raw']))
    dead={i for i in range(d) if cell(b,i) in c['holes']}
    _,g,_,cols,_=trace['gaps'][0];assert len(cols)==1
    x=cols[0];target=code(expected(c['s'],2*g),(g+1)%2)
    w=list(orig)
    def enabled(i):
        return [] if i in dead else [(h,v) for h,v in moves(w,i,net) if h not in dead]
    start=tuple(i for i in range(d) if enabled(i))
    queue=collections.deque([((),start,())]);seen={()};edges=exits=0;deadend=None;sample=None;depth=0
    while queue and len(seen)<50000:
        pos,todo,tape=queue.popleft()
        for j,v in pos:w[j]=v
        if not todo:deadend=list(tape);break
        for i in todo:
            p=enabled(i);assert p;edges+=1
            old=[(j,w[j]) for j,v in p]
            for j,v in p:w[j]=v
            if w[b*x:b*(x+1)].count(target)*2>b:
                exits+=1
                if sample is None:sample=list(tape+(i,))
            else:
                state=dict(pos)
                for j,v in p:
                    if v==orig[j]:state.pop(j,None)
                    else:state[j]=v
                key=tuple(sorted(state.items()))
                if key not in seen:
                    seen.add(key);depth=max(depth,len(tape)+1)
                    touched=set(todo)
                    for j,v in p:
                        touched.add(j)
                        touched.update(((j//b+1)*b+y)%d for y in range(max(j%b-3,0),min(j%b+4,b)))
                    queue.append((key,tuple(sorted(i0 for i0 in touched if enabled(i0))),tape+(i,)))
            for j,v in old:w[j]=v
        for j,v in pos:w[j]=orig[j]
    return dict(start=list(start),column=x,target=target,states=len(seen),arcs=edges,exits=exits,
                shortest=sample,depth=depth,deadend=deadend,remaining=len(queue))

def audit_groups(groups):
    assert len(groups)==len(args())
    for arg,x in zip(args(),groups):
        g,b,r=arg;D=14*b*b;limit=cap(g,b);rs=seed(*arg)
        assert (x['group'],x['B'],x['r'],x['seed'])==(*arg,rs)
        cfg=config(g,b,rs)
        for k,v in cfg.items():
            if k=='weights':
                assert len(v)==len(x[k]) and all(abs(a-t)<1e-12 for a,t in zip(v,x[k]))
                if v:assert abs(sum(v)-b*b)<1e-9
            else:assert x[k]==v,(arg,k,x[k],v)
        assert [v['input'] for v in x['rows']]==list(INPUT)
        for row in x['rows']:
            s=row['input'];inj=row['inject'];assert len(row['runs'])==4
            if inj:
                assert g=='M2' and len(inj)==18 and max(inj[:4])>=0
            for j,v in enumerate(row['runs']):
                board=struct.unpack('<%dH'%D,unpack(v['raw']))
                assert max(board)<4096 and 0<v['act']<=D*65536*(limit//25) and v['clock']>0
                assert v['T']==v['act']/D and 0<=v['flips']<=v['attempts']
                if g not in ('M1','M2','J'):assert v['flips']==v['attempts']
                if g not in ('X','C1','C2'):assert not v['bursts']
                else:assert v['bursts']*(4 if g=='X' else 12)<=v['flips']
                if g=='M1':
                    for l in range(14):
                        assert board[address(b,x['cell'],l)]==x['word']
                        for h in x['holes']:assert board[address(b,h,l)]==36
                if g=='J':assert list(board[x['pin']:x['pin']+2])==[x['word']]*2
                if g=='M2':
                    hit=v['act']>300*D
                    assert hit==bool(inj and inj[j]>=0)
                    if hit:
                        assert all(board[address(b,x['cell'],l)]==inj[4+l] for l in range(14))
                        assert inj[j]==sum(i>0 and not i%2 and e[0]<=300*D for i,e in enumerate(v['events']))
                k=a=f=0;prev=[0,0];why=None
                for h,e in enumerate(v['events']):
                    assert not why and a<=e[0]<=v['act'] and f<=e[1]<=v['attempts'] and e[0]-a<=1024*D
                    a,f=e[:2];buf=struct.unpack('<%dH'%b,bytes.fromhex(e[-1]))
                    assert max(buf)<4096 and emit(buf,e[2],prev,j>=2)==e[2:9]
                    why=fault(s,h,e)
                    if not why and h>0 and h%2==0:
                        k+=1
                        if k==limit:why='KCAP'
                if why:
                    assert (a,f)==(v['act'],v['attempts'])
                    off=(7*e[2]+3*(j%2))*b*b
                    assert board[off:off+b]==buf
                elif v['act']-a==1024*D:why='timeout'
                elif v['act']==D*65536*(limit//25) and v['act']-a<1024*D:why='H_safe'
                assert k==v['K'] and why==v['why'] and why is not None
def red_summary(records):
    assert len(records)==4096
    out={}
    for h,b in enumerate(SS):
        z=records[h*1024:(h+1)*1024]
        for r,x in enumerate(z):
            c=x['case'];assert c==attack(b,r) and len(set(c['holes']))<b//2
            assert x['steps']==x['passes'][-1][0] and len(x['passes'])==2*c['length']+12
            assert max(v[2] for v in x['passes'])==x['peak']
            for v in x['shots'].values():
                buf=unpack(v['raw']);assert sha(buf)==v['sha256'] and len(buf)==28*b*b
            if not x['wrong'] and not any(v[1] for v in x['ports'][2:]):
                assert all(x['ports'][m+2][0]==sum(x['passes'][-1][3+2*m:5+2*m]) for m in (0,1))
        most=max(z,key=lambda x:x['peak'])
        out[str(b)]=dict(steps=sum(x['steps'] for x in z),peak=most['peak'],seed=most['case']['seed'],
            holesets=len({tuple(x['case']['holes']) for x in z}),positive=sum(x['peak']>0 for x in z),
            lingering=sum(bool(x['passes'][-1][2]) for x in z),
            min_enabled=min(x['enabled'] for x in z),absorbed=sum(bool(x['absorbed']) or not x['enabled'] for x in z),
            wrong=sum(bool(x['wrong']) for x in z),gaps=sum(bool(x['gap']) for x in z),
            min_release=min(min(a-y for a,y in zip(x['passes'][-1][3:],x['passes'][-13][3:])) for x in z),
            faults=[[sum(x['ports'][j][1]==i for x in z) for i in (1,2,3)] for j in range(4)])
    return out

def verdict(stats,red,probes):
    grades={};rank=['SURVIVED','DEGRADED','BROKEN']
    m=READERS[2:]
    for g in ('H1','H2','M1','M2','J','C1','C2'):
        es=[stats['edges'][f'{g}/{a}-{b}'] for a,b in zip(SS,SS[1:])]
        allpos=all(e[p]['K'][1]>0 for e in es for p in m)
        broken=any(all(e[p]['K'][2]<0 for p in m) for e in es) or any(all(stats['boards'][f'{g}/{b}'][p]['K']==0 for p in m) for b in SS)
        grades[g]=rank[2 if broken else 0 if allpos else 1]
    for j,a,b in (('1','H1','H2'),('2','M1','M2'),('3','C1','C2')):
        grades[j]=max((grades[a],grades[b]),key=rank.index)
    long=0
    for g in ('S','X'):
        e=stats['edges'][g+'/14-18']
        if any(e[p]['K'][1]<=0 for p in m):long=max(long,1)
        if all(e[p]['K'][2]<0 for p in m):long=2
        for b in (14,18):
            ps=[stats['boards'][f'{g}/{b}'][p]['rate']['diff']['ci'][0] for p in m]
            if any(v is None or v>0 for v in ps):long=max(long,1)
            if all(v is not None and v>0 for v in ps):long=2
    grades['4']=rank[long]
    severe=any(x['absorbed'] or x['wrong'] or any(sum(a) for a in x['faults'][2:]) for x in red.values())
    unresolved=any(x['min_release']<=0 or x['lingering'] for x in red.values()) or any(not x['trace']['catch'] for x in probes.values())
    grades['5']=rank[2 if severe else int(unresolved)]
    return grades
def gap_details(red):
    d={}
    for rec in red:
        if rec['gap']:
            t=replay_red(rec);d[str(rec['case']['seed'])]=dict(trace=t,search=gap_probe(rec,t))
    return d
def signature():
    return dict(contract=LOCK,source=SOURCE,kernel=PHY,driver=sha(C.encode()),adversary=sha(RED.encode()),
        readers=list(READERS),models=list(MODELS),rates={str(b):closed_form(b) for b in SS})
def assemble(data,red,folder,stats=None):
    audit_groups(data)
    desc=red_summary(red);probes=gap_details(red)
    stats=summary(data) if stats is None else stats
    doc=dict(meta=signature(),cross=diagnostic(folder),twin=twin(data),verdict=verdict(stats,desc,probes),
        stats=stats,red_stats=desc,probes=probes,groups=data,red=red)
    tmp=RESULT.with_suffix('.tmp')
    with tmp.open('w') as f:json.dump(doc,f,separators=(',',':'),allow_nan=False)
    tmp.replace(RESULT);print('run OK',doc['verdict'],sha(RESULT.read_bytes()))
def verify(folder,jobs,full):
    d=json.loads(RESULT.read_bytes())
    assert d['meta']==signature()
    # The independent scalar replay uses only two groups and runs alongside
    # the other integrity checks. No source files/off-directory scratch needed.
    pair=[x for x in d['groups'] if x['B']==18 and x['r']==9 and x['group'] in ('S','M2')]
    def redo():
        program="from torture_r50_v3 import *;print(json.dumps(twin(json.load(sys.stdin))))"
        return json.loads(subprocess.check_output([sys.executable,'-B','-c',program],input=json.dumps(pair).encode()))
    worker=concurrent.futures.ThreadPoolExecutor(1)
    future=worker.submit(redo)
    audit_groups(d['groups']);print('raw OK',len(d['groups']),flush=True)
    assert red_summary(d['red'])==d['red_stats']
    assert gap_details(d['red'])==d['probes']
    assert d['verdict']==verdict(d['stats'],d['red_stats'],d['probes'])
    assert diagnostic(folder)==d['cross']

    print('C/scalar OK',len(d['cross'])*2048,flush=True)
    assert redsearch(build(folder,RED,'attack'),jobs)==d['red']
    print('red OK',len(d['red']),flush=True)
    assert summary(d['groups'])==d['stats']
    print('bootstrap OK',flush=True)
    assert future.result()==d['twin']
    worker.shutdown();print('scalar paired witness OK',flush=True)
    if full:
        exe=build(folder)
        with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
            for a,b in zip(pool.map(lambda z:simulate(exe,z),args()),d['groups']):assert a==b
    print('verify OK',sha(RESULT.read_bytes()))


def twin(groups):
    # Pure replay of a recorded within-tape discordance, selected after
    # seeing the results. No new physical treatment and no inferential test.
    a,h=[next(v for v in groups if v['group']==g and v['B']==18 and v['r']==9) for g in ('S','M2')]
    b=18;d=14*b*b;cols=[l*b*b for l in (0,7,3,10)];net=wiring(b)
    mark={x+j:k for k,x in enumerate(cols) for j in range(b)}
    rows=[x['rows'][0] for x in (a,h)]
    goal={(e[0],e[1]):p for p,e in [('M2_m',rows[1]['runs'][2]['events'][2]),
          ('S_m',rows[0]['runs'][2]['events'][2]),('M2_s',rows[1]['runs'][0]['events'][2])]}
    cfg=config('M2',b,h['seed']);W=[[0]*d,[0]*d];A=F=0;frozen=set()
    snapshots={};first=None;correct=None;wrong=None;entered=False;maxdiff=0;different=set()
    def record(at):
        snapshots[at]=dict(act=A,attempts=F,different=len(different),
            boards=[shot(binary(w).hex()) for w in W],west=[w[:b] for w in W])
    for i,fl,tm in draws('M2',b,h['seed'],cfg):
        if fl:F+=1
        else:A+=1
        changed=set()
        for j in range(2):
            w=W[j]
            if fl:
                k,l=divmod(fl[0],12)
                if not j or k not in frozen:w[k]^=1<<l;changed.add(k)
            elif not j or i not in frozen:
                for k,t in moves(w,i,net):
                    if not j or k not in frozen:w[k]=t;changed.add(k)
            if not frozen:break
        if not fl and A==300*d:
            W[1]=W[0].copy();frozen={address(b,cfg['cell'],l) for l in range(14)}
            assert [W[1][address(b,cfg['cell'],l)] for l in range(14)]==rows[1]['inject'][4:]
            record('injury')
        if not frozen:continue
        for k in changed:
            if W[0][k]!=W[1][k]:different.add(k)
            else:different.discard(k)
        if different and not first:first=[A,F,i,list(fl),sorted(different)]
        maxdiff=max(maxdiff,len(different))
        if (A,F) in goal:
            name=goal[(A,F)];record(name)
            snapshots[name].update(service=i,flip=list(fl))
            if name=='M2_m':
                assert binary(W[1])==unpack(rows[1]['runs'][2]['raw'])
                entered=True
            if name=='S_m':assert W[0][:b].count(code(3))>b//2
            if name=='M2_s':break
        if entered and any(k<b for k in changed):
            if wrong is None and W[1][:b].count(code(2))<=b//2:
                wrong=[A,F,i,list(fl)];record('wrong_lost')
            if correct is None and W[1][:b].count(code(3))>b//2:
                correct=[A,F,i,list(fl)];record('correct_west')
    return dict(seed=h['seed'],input='00',cell=h['cell'],snapshots=snapshots,first=first,wrong_lost=wrong,
                correct_west=correct,max_different=maxdiff)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('command',choices=('contract','one','verify','run'))
    ap.add_argument('model',nargs='?',choices=(*MODELS,'red'))
    ap.add_argument('B',type=int,nargs='?',choices=SS)
    ap.add_argument('r',type=int,nargs='?')
    ap.add_argument('initial',nargs='?',choices=INPUT)
    ap.add_argument('--tape',help='red: save uint16 LE service indices in this directory')
    ap.add_argument('--full',action='store_true',help='also rerun all physical random tapes in verify')
    ap.add_argument('--jobs',type=int,default=min(9,os.cpu_count() or 1))
    ns=ap.parse_args()
    if ns.command=='contract':
        print(Path('PREREG.md').read_text(),json.dumps(signature(),indent=2));return
    with tempfile.TemporaryDirectory(dir=ROOT) as d:
        if ns.command=='verify':return verify(d,ns.jobs,ns.full)
        if ns.command=='run':
            exe=build(d)
            with concurrent.futures.ThreadPoolExecutor(ns.jobs) as pool:
                data=list(pool.map(lambda arg:simulate(exe,arg),args()))
            return assemble(data,redsearch(build(d,RED,'red'),ns.jobs),d)
        g,b,r=ns.model,ns.B,ns.r
        if g=='red':
            assert b in SS and r is not None and 0<=r<1024
            if ns.tape:assert Path(ns.tape).resolve().parent==ROOT and not Path(ns.tape).exists()
            rec=redbatch(build(d,RED,'red'),[attack(b,r)])[0]
            trace=replay_red(rec,ns.tape)
            out=dict(record=rec,trace=trace)
            if rec['gap']:out['search']=gap_probe(rec,trace)
        else:
            assert (g,b,r) in args()
            out=simulate(build(d),(g,b,r))
            if ns.initial:out['rows']=[out['rows'][INPUT.index(ns.initial)]]
        print(json.dumps(out,indent=2))
if __name__=='__main__':main()

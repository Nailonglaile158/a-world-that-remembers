#!/usr/bin/env python3
"""R50-v2 external audit, standard Python >=3.9 with optional C99."""
import argparse,base64,collections,concurrent.futures,hashlib,itertools,json,math,os,random
import struct,subprocess,sys,tempfile,time,zlib
from pathlib import Path
from functools import lru_cache
ROOT=Path(__file__).resolve().parent
if not __debug__ or sys.version_info<(3,9) or Path.cwd()!=ROOT:raise SystemExit('Use Python 3.9+ without -O in script directory')
BASE=dict(zip(('PREREG.md','r50_v2.py','r50_v2_results.json','R50_V2_REPORT.md','SHA256SUMS.txt'),(
'b54cf62c1909769050880c99c59b92b24d53367b0cb96daa9eef8747020b533b',
'64b1aa5d19e1eead2fca735b1f0fda11117956bc1f67bf88a307cf02c3d7cdb2',
'818ea5a3461dd782bb1fb12e1c95022db5b3d1cf20497cb46c02ed58034ff431',
'8678db0b398191f72cf47d52615fea0914b4c546ffa53a4c8828109a1ef825e5',
'c8eafad902eadd6404679cd0338fef5304e860df6d5c6a960f9b0c35abfde377')))
def sha(x):return hashlib.sha256(x).hexdigest()
LOCK='7b1efef80c83b9f694de38f76f7889c1c38ab6817432ef07d91d9c03eaa50aa3'
assert sha(Path('PREREG.md').read_bytes())==LOCK
RESULT=Path('audit_r50_v2_results.json')
SS=(6,10,14,18)
INPUT=('00','01','10','11')
MODELS=('S','A','B','N','X')
LABELS=('S','U','V','A','B','N','X')
READERS=('P2s','P3s')
H=65536
def seed(g,b,r):return 751000000000+(2 if g=='X' else 1)*10**9+1000*b+10*r
def args():return [(g,b,r) for g in MODELS for b in SS for r in range(64)]
def pack(x):return base64.b64encode(zlib.compress(x)).decode()
def unpack(x):return zlib.decompress(base64.b64decode(x,validate=True))
def binary(w):return struct.pack('<%dH'%len(w),*w)
# The service law is implemented independently using a read-only plan.
# The uniform tape and external scoring conventions follow the candidate.
C=r"""
#include <stdint.h>
#include <stdio.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <assert.h>
typedef uint64_t U;
typedef uint16_t W;
static inline U mix(U x){
 x=(x^(x>>30))*UINT64_C(0xbf58476d1ce4e5b9);
 x=(x^(x>>27))*UINT64_C(0x94d049bb133111eb);
 return x^(x>>31);
}
static inline double rnd(U *p){
 *p+=UINT64_C(0x9e3779b97f4a7c15);
 return (mix(*p)>>11)*0x1p-53;
}
#define MAX 4536
typedef struct{int lo,n,mid;unsigned allow;} Pin;
typedef struct{int k,r[3];W v[3];} Plan;
typedef struct{int a,f,z,q,l,r,x,y,out,stage;unsigned char raw[18];} Event;
typedef struct{int prev[2],last,n,k,level,src,a,f,bursts; double t;
 const char*why;Event e[52];W final[MAX];} Score;
static int B,D,model,ns,port[MAX],start[4],A,F,bursts,left,bitcnt[12];
static Pin pin[MAX];static W board[4][MAX],base[4],nandw[4];
static Score scores[4][6];static double elapsed;
typedef struct{uint32_t dist;int phase,leg,single;unsigned bad;} Info;
static Info map[4096];
static void init(void){
 for(int h=0;h<4;h++){
    int a=h/2,b=h%2;base[h]=194*a+784*b+3072*(a^b);
 }
 for(int h=0;h<4;h++)nandw[h]=base[2*(1-(h/2)*(h%2))+h/2];
 for(int i=0;i<4096;i++){
    Info *p=&map[i];int c[4],best=0;
    for(int h=0;h<4;h++){
       c[h]=__builtin_popcount((i^base[h])&4050);
       p->dist|=(uint32_t)c[h]<<(8*h);
       if(c[h]<c[best])best=h;
    }
    for(int h=0;h<4;h++)if(c[h]-c[best]>=3)p->bad|=1u<<h;
    p->phase=(i&4)?(i>>3)&1:i&1;
    p->leg=(i&36)?-2:(i==base[best]+9*p->phase?i:-1);
    p->single=(i&36)?-2:(((i^(i>>3))&1)||c[best]>2?-1:base[best]+9*p->phase);
 }
}
static void setup(void){
 D=14*B*B;ns=model==0?6:2;
 for(int j=0;j<4;j++)start[j]=(7*(j%2)+3*(j/2))*B*B;
 for(int i=0;i<D;i++){
    int y=i%B,o=(i+D-B)%D-y,l=y>3?y-3:0,h=y+3<B?y+3:B-1;
    unsigned allow=0;
    for(int t=l;t<=h;t++)if((y<3||t-l>=2)&&(B-1-y<3||h-t>=2))allow|=1u<<(t-l);
    pin[i]=(Pin){o+l,h-l+1,y-l,allow};
    port[i]=-1;
    for(int j=0;j<4;j++)if(i>=start[j]&&i<start[j]+B)port[i]=j;
 }
}
static inline void add(Plan *p,int site,W v){assert(p->k<3);p->r[p->k]=site;p->v[p->k++]=v;}
static inline void plan(const W*w,int i,Plan*p){
 p->k=0;
 if((model==2||model==3)&&i>=B){
    Info u=map[w[i-B]];
    int t=model==2?u.single:u.leg;
    if(t==-2)t=w[i]|36;
    if(t>=0&&t!=w[i])add(p,i,t);
    return;
 }
 Pin d=pin[i];const W*src=w+d.lo;
 unsigned phase=0;int empty=0;
 for(int j=0;j<d.n;j++){
    empty|=(src[j]&36)==36;phase|=map[src[j]].phase<<j;
 }
 int code,q;unsigned minority=0;
 if(empty){
    int a=-2;
    for(int j=0;j<d.n;j++){
       int t=map[src[j]].leg;
       if(t==-2)continue;
       if(t<0||(a>=0&&t!=a))return;
       a=t;
    }
    if(a==-2){if((w[i]&36)!=36)add(p,i,w[i]|36);return;}
    q=a&1;code=(a&2)+((a>>4)&1);
 }else{
    q=((phase&1)+((phase>>1)&1)+((phase>>2)&1))>=2;
    unsigned all=(1u<<d.n)-1;
    minority=q?all^phase:phase;
    if(minority&((minority<<1)|(minority<<2)))return;
    unsigned active=all^minority,dist=0;
    for(unsigned t=active;t;t&=t-1)dist+=map[src[__builtin_ctz(t)]].dist;
    int best=dist&255;code=0;
    for(int h=1;h<4;h++){int a=(dist>>(8*h))&255;if(a<best){best=a;code=h;}}
    if(best>=5*__builtin_popcount(active)-8)return;
    int prev=-4;
    for(unsigned t=active;t;t&=t-1){
       int a=__builtin_ctz(t);
       if(map[src[a]].bad&(1u<<code)){if(a-prev<3)return;prev=a;}
    }
 }
 W par=base[code]+9*q,newval=i<B?nandw[code]+9*(1-q):par;
 if(w[i]!=newval)add(p,i,newval);
 if(empty||model==1)return;
 unsigned repairs=((w[i]^newval)&1)?minority&d.allow:0;
 if(repairs){
    for(unsigned t=repairs;t;t&=t-1)add(p,d.lo+__builtin_ctz(t),par);
 }else{
    for(int j=d.mid-1;j<=d.mid+1;j++)if(j>=0&&j<d.n&&!(minority&(1u<<j))&&src[j]!=par){
       add(p,d.lo+j,par);break;
    }
 }
}
static int emit(const W*w,int z,int *prev,Event*e){
 int q=1-prev[z],l=0,r=0,x=0,y=0;
 for(int j=0;j<B;j++){
    int v=w[j];if((v&5)==q){l++;x+=(v>>1)&1;}
    if(((v>>3)&5)==q){r++;y+=(v>>4)&1;}
 }
 if(4*l<3*B||4*r<3*B)return 0;
 prev[z]=q;e->q=q;e->z=z;e->l=l;e->r=r;e->x=x;e->y=y;
 e->out=2*x==l||2*y==r?-1:2*(2*x>l)+(2*y>r);
 for(int j=0;j<B;j++)e->raw[j]=w[j]&63;
 return 1;
}
static void finish(int u,Score*s,const char*why){
 s->why=why;s->a=A;s->f=F;s->bursts=bursts;s->t=elapsed;
 memcpy(s->final,board[u],D*2);left--;
}
static void look(int u,int v,int j,int step){
 Score*s=&scores[u][v*2+j/2];if(s->why)return;
 Event e;
 if(!emit(board[u]+start[j],j%2,s->prev,&e))return;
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
static inline void notify_all(int u,int j){
 for(int v=0;v<ns/2;v++)look(u,v,j,0);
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
      for(int t=0;t<B;t++)hex(e->raw[t]);printf("\"]");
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
      if(scores[u][0].why&&scores[u][1].why&&(ns==2||(scores[u][2].why&&scores[u][3].why&&scores[u][4].why&&scores[u][5].why)))continue;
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
def emit(buf,z,prev):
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
    n=6 if g=='S' else 2
    runs=[dict(events=[],K=0) for _ in range(n)]
    prev=[[0,0] for _ in runs];last=[0]*n
    active=set(range(n));deadline=1024*D
    A=F=burst=step=0;t=0.;log=[];bits=[0]*12
    def stop(j,why):
        runs[j].update(why=why,act=A,T=A/D,flips=F,bursts=burst,clock=round(t,9),raw=pack(binary(w)))
        active.remove(j)
    def look(v,j,stage):
        m=2*v+j//2
        if m not in active:return
        u=cols[j];buf=bytes(h&63 for h in w[u:u+b]);val=emit(buf,j%2,prev[m])
        if not val:return
        e=[A,F,*val,stage,buf.hex()];row=runs[m];k=len(row['events'])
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
                for v in range(n//2):look(v,j,0)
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

# Independent diagnostic harness. C law above also used for bulk attacks.
# Search controller outside the law. No randomness is used by the law.
RED=r"""
static W snap[4][MAX];
static int banned[MAX],hold[MAX],lastword[4],live[MAX];
static int nextside[2];
static int lag,err,when,which,trouble[2],tc[2],nmove[16],fixed,enabled,idx;
static int prevp[2][2],expect[2],want[2],sidep[2];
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
    lastword[j]=v;nextside[j/2]^=1;
 }
 int m=j/2;
 if(!trouble[m]){
   Event e;
   if(emit(buf,j%2,prevp[m],&e)){
      if(e.z!=sidep[m])trouble[m]=1;
      else if(e.out<0)trouble[m]=2;
      else{
         if(!e.z)want[m]=successor(expect[m]);
         W a=want[m];
         if(e.out!=((a&2)+((a>>4)&1)))trouble[m]=3;
         else{if(e.z)expect[m]=a;sidep[m]^=1;}
      }
      if(trouble[m]){tc[m]=idx;memcpy(snap[m],board[0],2*D);}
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
   nextside[0]=nextside[1]=0;expect[0]=expect[1]=base[input];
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
   printf(" ");for(int j=0;j<D;j++){hex(board[0][j]);hex(board[0][j]>>8);}
   int available[]={trouble[0],trouble[1],err,lag};
   for(int k=0;k<4;k++){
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
        *nums,raw,s0,s1,s2,s3=line.split()
        row=list(map(int,nums));assert len(row)==29
        shots={k:image(bytes.fromhex(a.decode())) for k,a in zip(('end','P2s','P3s','major','lag'),(raw,s0,s1,s2,s3)) if a!=b'-'}
        results.append([*row,shots,c])
    return results
def redsearch(exe,total=2048,jobs=5):
    out={}
    for b in SS:
        blocks=[[case(b,r) for r in range(i,i+32)] for i in range(0,total,32)]
        with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
            rows=sum(pool.map(lambda cases:redbatch(exe,cases),blocks),[])
        out[str(b)]=rows
    return out

def group_runs(data):
    tab={g:{b:[] for b in SS} for g in LABELS}
    for d in data:
        keys=('S','U','V') if d['group']=='S' else (d['group'],)
        for j,k in enumerate(keys):
            tab[k][d['B']].append([v['runs'][2*j:2*j+2] for v in d['rows']])
    return tab

def measures(vec):
    return [tuple(sum(v[j][key] if key!='cap' else int(v[j]['why']=='KCAP') for v in row) for j in range(2) for key in ('K','act','cap')) for row in vec]
def resample(a,b,L,R,rs,paired):
    # Parallel exact integer sums in six disjoint fields. Offset only once per replicate.
    u=14*a*a;v=14*b*b;unit=math.lcm(u,v)
    def fields(rows,d):
        return [sum((n*(unit//d if j%3==1 else 1))<<(48*j) for j,n in enumerate(val)) for val in rows]
    assert 256*unit*H < 2**47 and len(L)==len(R)==64
    left,right=fields(L,u),fields(R,v)
    bias=sum(1<<(48*j+47) for j in range(6))
    dif=[r-l for r,l in zip(right,left)]
    choose=random.Random(rs).choices
    def sample():
        if paired:return sum(choose(dif,k=64))
        x=sum(choose(left,k=64))
        return sum(choose(right,k=64))-x
    obs=sum(dif)+bias
    draw=[sample()+bias for _ in range(20000)]
    out={'seed':rs}
    for j in range(6):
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
                summary[g].setdefault(str(b),{})[name]=dict(K=k/256,T=sum(x['act'] for x in row)/(14*b*b*256),cap=cnt['KCAP']/256,why=dict(cnt))
        for a,b in zip(SS,SS[1:]):
            rs=(753000000 if g=='X' else 752000000)+100*a+b
            edges[g][f'{a}-{b}']=resample(a,b,z[g][a],z[g][b],rs,False)
    for g,h in (('U','S'),('V','S'),('A','S'),('B','S'),('N','S'),('B','N')):
        paired[g+'-'+h]={}
        for b in SS:
            paired[g+'-'+h][str(b)]=resample(b,b,z[h][b],z[g][b],754000000+b,True)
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
    obs=[[],[]];prev=[[0,0],[0,0]];stop=[0,0];tc=[0,0];last=[orig]*4;side=[0,0]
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
                last[t]=v;side[t//2]^=1
            m=t//2
            if stop[m]:continue
            out=emit(bytes(x&63 for x in buf),t%2,prev[m])
            if out:
                e=[count,i,*out];why=fault(c['s'],len(obs[m]),e);obs[m].append(e)
                if why:stop[m]=[None,'order','tie','data'].index(why);tc[m]=count;save(READERS[m])
    save('end')
    row=[count,lag,lp,err,which,when,stop[0],tc[0],stop[1],tc[1],fixed,enabled(),len(stale),*writes,shots,c]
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

def c_micro(exe,obj):
    binary_path=exe.parent/'micro'
    driver=r"""
int main(void){
 B=10;model=0;init();setup();left=6;
 for(int j=0;j<12;j++){
    int k;assert(scanf("%d",&k)==1);
    if(k<0){int t=-1-k;F++;board[0][t/12]^=1<<(t%12);notify_all(0,0);}
    else{Plan p;A++;plan(board[0],k,&p);commit(0,&p);}
 }
 for(int j=0;j<6;j++)if(!scores[0][j].why)finish(0,&scores[0][j],"prefix");
 report(0);return 0;
}
"""
    subprocess.run(['cc','-O3','-std=c99','-x','c','-','-lm','-o',str(binary_path)],
        input=(C.split('int main(')[0]+driver).encode(),check=True,env=dict(os.environ,TMPDIR=str(ROOT)))
    out=json.loads(subprocess.check_output([str(binary_path)],input=' '.join(map(str,obj['tape'])).encode()))
    for j,m in enumerate('SUV'):
        row=out['runs'][j*2];stage=next(t for t in obj[m] if t[1])
        assert row['why']==('prefix' if not j else 'tie') and row['events'][0][2:9]==stage[1]
        assert sha(bytes.fromhex(row['raw']))==stage[2]['sha256']

def microcase(exe):
    tape=[1,2,4,5,6,7,8,-14,-74,-86,-98,12]
    for j,(w,plan) in enumerate(plans(exe,10,[],tape)):
        if j<11:
            for i,h in plan:w[i]=h
            assert not emit(w[:10],0,[0,0])
    assert plan==[(12,3275),(0,3275),(3,3275)]
    before=w.copy()
    for i in (0,3,12):before[i]=0
    obj=dict(tape=tape,plan=[list(z) for z in plan],before=image(binary(before)))
    for mode in 'SUV':
        stages=[];u=before.copy();prev=[0,0]
        for j,(i,h) in enumerate(plan[::-1] if mode=='V' else plan):
            u[i]=h
            if mode=='S' and j<2:continue
            val=emit(u[:10],0,prev)
            stages.append([i,val,image(binary(u))])
        obj[mode]=stages
    assert [next(t[1][-1] for t in obj[k] if t[1]) for k in 'SUV']==[2,-1,-1]
    c_micro(exe,obj)
    return obj

def lasso(exe,b,m,loss):
    # Serve the delayed sites on even passes, everything else on every pass.
    d=14*b*b;off=3*m*b*b
    holes=[cell(b,off+b+y) for y in range(loss)]
    held=list(range(off,off+loss-2));live=[i for i in range(d) if cell(b,i) not in holes]
    blocks=[[i for i in live if t%2==0 or i not in held] for t in range(1,15)]
    tape=sum(blocks,[]);stops=list(itertools.accumulate(map(len,blocks)))
    counter=0;events=[];prev=[0,0];p2=[off,off+7*b*b]
    snap={};evol=[];first=None;maxwest=0
    for a,(w,p) in enumerate(plans(exe,b,holes,tape),1):
        for i,h in p:w[i]=h
        for z,left in enumerate(p2):
            if not any(left<=i<left+b for i,h in p):continue
            buf=w[left:left+b]
            if not z:maxwest=max(maxwest,sum((h&5)==1 for h in buf))
            val=emit(buf,z,prev)
            if val:
                if first is None:first=image(binary(w))
                events.append([a,tape[a-1],*val])
        if a==stops[counter]:
            counter+=1
            if counter in (2,8,14):snap[str(counter)]=image(binary(w))
            evol.append([w[t:t+b] for t in p2])
    assert snap['2']==snap['8']==snap['14']
    assert all(e[2]==1 for e in events) and len(events)==14 and 4*maxwest<3*b
    assert set(tape[stops[1]:stops[7]])==set(live)
    return dict(B=b,reader=READERS[m],holes=holes,held=held,input='00',stops=stops,
       events=events,maxwest=maxwest,first=first,snap=snap,evol=evol,cycle=stops[7]-stops[1])
def special(exe):
    return dict(tie_case=microcase(exe),fair=[lasso(exe,b,m,b//4+3) for b in (14,18) for m in (0,1)])

def dual(exe,b):
    d=14*b*b;holes=list(range(b,b+b//4+3))
    held=[t*b*b+y for t in (0,10) for y in range(b//4+1)]
    live=[i for i in range(d) if cell(b,i) not in holes]
    blocks=[[i for i in live if t%2==0 or i not in held] for t in range(1,15)]
    tape=sum(blocks,[]);stops=list(itertools.accumulate(map(len,blocks)))
    col=[t*b*b for t in (0,7,3,10)]
    watch={i+y:j for j,i in enumerate(col) for y in range(b)}
    prev=[[0,0],[0,0]];events=[[],[]];major=[[],[]];last=[0]*4;shots={};peak=[0]*4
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
            e=emit(buf,z,prev[m])
            if e:
                r=[a,tape[a-1],*e]
                if READERS[m] not in shots and fault('00',len(events[m]),r):
                    assert fault('00',len(events[m]),r)=='order'
                    shots[READERS[m]]=image(binary(w))
                events[m].append(r)
        if a in (stops[1],stops[7],stops[13]):shots[str(1+stops.index(a))]=image(binary(w))
    assert shots['2']==shots['8']==shots['14'] and set(tape[stops[1]:stops[7]])==set(live)
    assert all(len(v)==28 for v in major) and all(len(v)==14 for v in events)
    assert all(e[2]==1-j for j,row in enumerate(events) for e in row) and len(shots)==5
    return dict(B=b,holes=holes,held=held,input='00',stops=stops,events=events,peak=peak,major=major,
        snap=shots,cycle=stops[7]-stops[1])

def geometry():
    records={}
    for b in SS:
        pairs=span=write=parents=wid=0;types=set()
        for i,(pins,mid,west,allowed) in enumerate(wiring(b)):
            assert len({cell(b,t) for t in pins})==len(pins)
            x,y=divmod(cell(b,i),b);wid=max(wid,len(pins))
            for k,t in enumerate(pins):
                u,v=divmod(cell(b,t),b);d=max(abs(u-x),abs(v-y));span=max(span,d)
                if k in allowed:write=max(write,d)
                pairs+=1
            types.add((len(pins),mid,allowed))
        for n,mid,ok in types:
            for bits in itertools.product((0,1),repeat=n):
                qs={int(sum(bits[j:j+3])>=2) for j in range(n-2)}
                if len(qs)>1:continue
                q=qs.pop();odd=[k for k in ok if bits[k]!=q]
                parents=max(parents,len(odd))
                for k in odd:
                    assert (k>=2 or mid<3) and (k<n-2 or n-1-mid<3)
        assert span==3 and write==2 and parents==2
        records[str(b)]=dict(pins=pairs,radius=span,writeradius=write,maxparents=parents,width=wid)
    return records
def contract():
    root=ROOT.parent/'stage10_r50_v2'
    if root.exists():
        assert {k:sha((root/k).read_bytes()) for k in BASE}==BASE
    return dict(lock=LOCK,base=BASE,geometry=geometry(),engine=sha(C.encode()),attack=sha(RED.encode()),tape=sha(TAPE.encode()))
def historical(exe):
    path=ROOT.parent/'stage10_r50_v2'/'r50_v2_results.json'
    if not path.exists():return
    n=0
    for g in json.loads(path.read_bytes())['groups']:
        if g['r'] or g['B']>10:continue
        a=fast(exe,(g['group'],g['B'],0),custom=g['seed'])[0]
        for x,y in zip(a['rows'],g['rows']):
            for u,v in zip(x['runs'][:2],y['runs']):
                assert unpack(u['raw'])==unpack(v['raw'])
                assert [e[:9]+[e[-1]] for e in u['events']]==v['events']
                assert all(u[k]==v[k] for k in ('act','flips','K','why','T'))
                n+=1
    assert n==32
def checkgroups(groups):
    assert len(groups)==len(args())
    for g,(model,b,r) in zip(groups,args()):
        d=14*b*b
        assert (g['group'],g['B'],g['r'],g['seed'])==(model,b,r,seed(model,b,r))
        assert [x['input'] for x in g['rows']]==list(INPUT)
        assert len(g['bits'])==12 and min(g['bits'])>0
        assert sum(g['bits'])==max(v['flips'] for row in g['rows'] for v in row['runs'])
        for row in g['rows']:
            assert len(row['runs'])==(6 if model=='S' else 2)
            for j,v in enumerate(row['runs']):
                assert v['act']/d==v['T']<=H and v['clock']>0
                assert 0<=4*v['bursts']<=v['flips'] and (model=='X' or not v['bursts'])
                board=struct.unpack('<%dH'%d,unpack(v['raw']))
                assert max(board)<4096
                prev=[0,0];k=last=f=0;why=None
                for i,e in enumerate(v['events']):
                    assert not why and last<=e[0]<=v['act'] and f<=e[1]<=v['flips']
                    assert e[0]-last<=1024*d
                    raw=bytes.fromhex(e[-1]);assert len(raw)==b and max(raw)<64
                    assert e[2:9]==emit(raw,e[2],prev) and 0<=e[9]<=(3 if j>=2 else 0)
                    why=fault(row['input'],i,e);last,f=e[:2]
                    if not why:
                        if i>0 and i%2==0:k+=1
                        if k==25:why='KCAP'
                if why:
                    assert (v['act'],v['flips'])==(last,f)
                    start=(7*e[2]+3*(j%2))*b*b
                    assert raw==bytes(vv&63 for vv in board[start:start+b])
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
                dual=[dual(y,b) for b in (14,18)],**special(y))

def runmatrix(exe,jobs):
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        return list(pool.map(lambda a:fast(exe,a)[0],args()))
def assemble(groups,folder,jobs):
    checkgroups(groups)
    exe=build(folder);historical(exe)
    doc=dict(contract=contract(),cross=cross(exe),groups=groups,**experiments(folder,jobs),**stats(groups))
    tmp=RESULT.with_suffix('.tmp');tmp.write_text(json.dumps(doc,ensure_ascii=False,separators=(',',':')),encoding='utf8')
    tmp.replace(RESULT)
    print('run OK',sha(RESULT.read_bytes()))
def verify(folder,jobs,compare,full):
    d=json.loads(RESULT.read_bytes());assert d['contract']==contract()
    checkgroups(d['groups'])
    for k,v in stats(d['groups']).items():assert d[k]==v,k
    assert attack_summary(d['search'])==d['attacks']
    for rec in d['dual']:
        assert rec['snap']['2']==rec['snap']['8']==rec['snap']['14']
    if compare or full:
        exe=build(folder);historical(exe)
        assert cross(exe)==d['cross']
        for k,v in experiments(folder,jobs).items():assert d[k]==v,k
        for a,g in zip(args(),d['groups']):
            if full or a[-1]==0:
                val=fast(exe,a)[0]
                assert val['bits']==g['bits']
                for x,y in zip(val['rows'],g['rows']):same(x,y)
        print('cross OK: 327680 events, deterministic tapes, adversarial search, full endpoints',len(args()) if full else 20,'groups')
    print('verify OK',len(d['groups']),'groups',sha(RESULT.read_bytes()))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('command',choices=('contract','one','run','verify'),nargs='?',default='verify')
    ap.add_argument('model',choices=(*MODELS,'red','dual','tie','hand'),nargs='?',default='S')
    ap.add_argument('B',type=int,choices=SS,nargs='?',default=14)
    ap.add_argument('r',type=int,nargs='?',default=0)
    ap.add_argument('initial',choices=INPUT,nargs='?',default='00')
    ap.add_argument('--name',default='P2s/shadow',help='hand name, e.g. P3s/island')
    ap.add_argument('--jobs',type=int,default=min(8,os.cpu_count() or 1))
    ap.add_argument('--cross',action='store_true',help='C and Python event cross-check')
    ap.add_argument('--full',action='store_true',help='verify by rerunning all environments')
    ap.add_argument('--prefix',type=int,default=0,help='one: compare this many events before first stop of all readers')
    ap.add_argument('--scalar',action='store_true',help='one: Python only')
    ap.add_argument('--fast',action='store_true',help='C is already default')
    opt=ap.parse_args()
    if opt.command=='contract':
        print(Path('PREREG.md').read_text(encoding='utf8'),json.dumps(contract(),indent=2));return
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        if opt.command=='verify':return verify(folder,opt.jobs,opt.cross,opt.full)
        if opt.command=='run':
            contract()
            assemble(runmatrix(build(folder),opt.jobs),folder,opt.jobs)
            return
        g,b,r,s=opt.model,opt.B,opt.r,opt.initial
        if g in ('red','hand'):
            c=case(b,r) if g=='red' else hands()[f'{b}/{opt.name}']
            x=replay(c)
            if opt.cross:assert x['row']==redbatch(redbuild(folder),[c])[0]
        elif g=='dual':
            assert b in (14,18);x=dual(tapebuild(folder),b)
        elif g=='tie':x=microcase(tapebuild(folder))
        else:
            assert 0<=r<64 and 0<=opt.prefix<=1000000
            arg=g,b,r
            if opt.scalar and not opt.cross:x,_=scalar(arg,s,opt.prefix)
            else:
                x,log=fast(build(folder),arg,s,opt.prefix)
                if opt.cross:
                    y,ref=scalar(arg,s,opt.prefix)
                    same(x['rows'][0],y['rows'][0])
                    assert x['bits']==y['bits'] and len(log)==len(ref)
                    for i,j in zip(log,ref):assert i[:-1]==j[:-1] and abs(i[-1]-j[-1])<1e-8
        print(json.dumps(x,indent=2))
if __name__=='__main__':main()

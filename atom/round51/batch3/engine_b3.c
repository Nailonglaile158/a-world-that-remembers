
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
// The builder prepends the frozen C99 kernel verbatim.
#include <inttypes.h>
#define MAX 4536
typedef Word W;
typedef struct {
 int a,f,z,q,l,r,x,y,out,serial,slot,kind,n,ix[4],old[4],val[4],expect;
 W raw[18];
} Event;
typedef struct {int a,f,e,src;double t;} Point;
typedef struct {
 int prev[2],src,level,last,k,why,n,act,flips,eff,bursts,serial;
 double clock;
 Event ev[202]; W final[MAX];
 int post,wrong,goal,slice,before,after,undo,residue,illegal,erased;
 Point lost,recover;
} Score;
typedef struct {
 int first[324],a[324],f[324],last[324],gap[324],child[4][324],parent[4][324];
 double clock;
} Counts;
typedef struct {
 int modelId,width,cap,A,F,E,eff,burst,deadline,live,remain[4],pending[4],inj[4],injK[4][4];
 int lock[MAX],ali[MAX],cell,word,holes[4],nh,pin;
 double elapsed,cut[MAX],weight[324],cdf[18];
 U rng[6],seed,tries,hits;
 W boards[4][MAX],locked[4][14];
 Score sc[4][4]; Counts bins[3],ends[4][4][3];
} JobState;
static JobState J,Snap,Full;
static int testmode,windowed,detail,mech,record,uniformOnly;
static FILE *trace;
static W base[4];
#define model J.modelId
#define locksite J.lock
#define alias J.ali
#define badcell J.cell
#define badword J.word
#define holes J.holes
#define nh J.nh
#define stuck J.pin
#define cuts J.cut
#define weights J.weight
#define rowcdf J.cdf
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

static inline int address(int cell,int l){
 int c=cell/B;return (l*B+(l%2?B-1-c:c))*B+cell%B;
}
static inline int phys(int i){
 int l=i/(B*B),c=i/B%B;return (l%2?B-1-c:c)*B+i%B;
}
static int pattern,finiteWindow,walks;
static double factor;
static double slow_weight(int i){
 int h=B/2,u=i/B,y=i%B;
 int slow=pattern==1?(u==h&&y==h):pattern==2?((u==h||u==h-1)&&(y==h||y==h-1)):pattern==3?u==0:(u==0||y==0||y==B-1);
 return slow?1./factor:1.;
}
static void environment(U seed){
 U env=mix(seed+5);int cells=B*B;
 if(model==2||model==3){
    double sum=0;int lo[MAX],hi[MAX],n=0,m=0;
    for(int i=0;i<cells;i++){
       weights[i]=model==2?exp(log(16.)*rnd(&env))*.25:slow_weight(i);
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
 J.rng[5]=env;
}

typedef struct {int kind,i,n,ix[4],old[4],val[4],res,ill,erase;} Action;
static inline unsigned mark(int i){return port[i]<0?0:1u<<port[i];}
static inline int plan(W*w,int i,int *fix){
 Pins t=nbr[i];
 if(!detail && t.n>=4){
  W*q=w+t.first,u=q[0];
  if(decode[u]<36 && w[i]==(t.west?west[u&63]:u)){
   int k=1;while(k<t.n&&q[k]==u)k++;
   if(k==t.n){J.hits++;return -1;}
  }
 }
 return change(w,i,fix);
}
static void attach(void){for(int u=0;u<4;u++)board[u]=J.boards[u];}
static void initjob(int b,int g,U seed,int cap,int arm){
 memset(&J,0,sizeof J);
 free(nbr);free(port);
 for(int u=0;u<4;u++)board[u]=NULL;
 B=b;model=g;J.width=B;J.cap=cap;J.seed=seed;
 layout(0,65536*(cap/25));
 for(int u=0;u<4;u++)free(board[u]);
 attach();
 badcell=badword=stuck=-1;
 for(int k=0;k<6;k++)J.rng[k]=mix(seed+k);
 environment(seed);
 if(g==4)for(int i=0;i<D;i++)if(!(arm&locksite[i]))locksite[i]=0;
 for(int u=0;u<4;u++){
  for(int i=0;i<D;i++)board[u][i]=locksite[i]==2?36:locksite[i]?badword:base[u];
  for(int j=0;j<4;j++)J.sc[u][j].src=u;
  J.remain[u]=4;
 }
 J.live=16;J.deadline=1024*D;
}
static inline void delta(Action*a,int i,int old,int val){
 int n=a->n++;a->ix[n]=i;a->old[n]=old;a->val[n]=val;
}
static void capture(int u,int j,Score*s,int why){
 s->why=why;s->act=J.A;s->flips=J.F;s->eff=J.eff;s->serial=J.E;s->clock=J.elapsed;s->bursts=J.burst;
 memcpy(s->final,board[u],D*2);
 J.remain[u]--;J.live--;
 if(windowed)memcpy(J.ends[u][j],J.bins,sizeof J.bins);
}
static inline int countword(const W*w,int word){
 int a=0;for(int y=0;y<B;y++)a+=w[y]==word;return a;
}
static inline Point now(int action){return (Point){J.A,J.F,J.E,action,J.elapsed};}
static inline void exposure(Score*s,int v){
 s->residue|=decode[v]==63;s->erased|=decode[v]==36;
}
static void sample(int u,int j,int h,Action*a){
 Score*s=&J.sc[u][h];if(s->why)return;
 W*w=board[u]+start[j];
 Event*e=&s->ev[s->n];
 if(!emit(w,j%2,s->prev,e,h>=2))return;
 e->a=J.A;e->f=J.F;e->serial=J.E;e->kind=a->kind;e->slot=a->i;e->n=a->n;
 for(int k=0;k<a->n;k++){e->ix[k]=a->ix[k];e->old[k]=a->old[k];e->val[k]=a->val[k];}
 int idx=s->n++,x=s->src>>1,y=s->src&1;
 e->expect=idx%2?s->level:2*(1-x*y)+x;
 if(e->z!=idx%2){capture(u,h,s,1);return;}
 if(e->out<0){capture(u,h,s,2);return;}
 if(!e->z)s->level=e->expect;
 if(e->out!=s->level){
  capture(u,h,s,3);
  if(mech&&h>=2){
   s->wrong=base[e->out]+9*e->q;s->goal=base[e->expect]+9*e->q;
   s->slice=j;s->post=1;J.pending[u]++;
   s->before=s->undo=s->after=countword(w,s->wrong);
   for(int y=0;y<B;y++){
    int pos=start[j]+y,v=w[y];
    for(int k=0;k<a->n;k++)if(a->ix[k]==pos){
     v=a->old[k];int diff=(v==s->wrong)-(w[y]==s->wrong);
     s->before+=diff;if(!a->kind&&a->i!=pos)s->undo+=diff;
    }
    exposure(s,v);
   }
   if(!a->kind){
    Pins t=nbr[a->i];
    for(int k=t.first;k<t.first+t.n;k++){
     int v=board[u][k];
     for(int r=0;r<a->n;r++)if(a->ix[r]==k)v=a->old[r];
     exposure(s,v);s->illegal|=model==4&&locksite[k]==1;
    }
   }
  }
  return;
 }
 if(e->z)s->src=s->level;else if(idx)s->k++;
 s->last=J.A;if(s->k==J.cap)capture(u,h,s,4);
}
static void watch(int u,unsigned mask,Action*a){
 for(unsigned t=mask;t;t&=t-1){
  int j=__builtin_ctz(t);sample(u,j,j/2,a);sample(u,j,2+j/2,a);
 }
 if(J.pending[u])for(int h=2;h<4;h++){
  Score*s=&J.sc[u][h];if(!s->post||!(mask&(1u<<s->slice)))continue;
  W*w=board[u]+start[s->slice];
  if(!s->lost.e&&2*countword(w,s->wrong)<=B)s->lost=now(a->kind);
  if(!s->recover.e&&2*countword(w,s->goal)>B)s->recover=now(a->kind);
 }
}
static inline unsigned serve(int u,int i,Action*a,Counts*c){
 if(locksite[i])return 0;
 W*w=board[u],old=w[i],save[7],ref[7];Pins t=nbr[i];
 int f[2]={-1,-1};
 // Only observed parents or diagnostic events need their previous words.
 int saveit=port[i]>=0||port[t.first]>=0||record||testmode==1||windowed;
 if(saveit)memcpy(save,w+t.first,t.n*2);
 int ch=plan(w,i,f);
 if(testmode==1){
  J.tries++;
  W result=w[i];memcpy(ref,w+t.first,t.n*2);
  w[i]=old;memcpy(w+t.first,save,t.n*2);
  int r[2]={-1,-1};int orig=change(w,i,r);
  assert(ch==orig&&r[0]==f[0]&&r[1]==f[1]&&result==w[i]&&!memcmp(ref,w+t.first,t.n*2));
 }
 unsigned mask=0;
 if(ch>=0){
  delta(a,i,old,w[i]);mask=mark(i);
  if(windowed)c->child[u][phys(i)]++;
 }
 for(int k=0;k<2&&f[k]>=0;k++){
  int p=f[k];
  if(locksite[p])w[p]=model==5?J.locked[u][p/(B*B)]:(locksite[p]==2?36:badword);
  else{
   if(saveit)delta(a,p,save[p-t.first],w[p]);
   mask|=mark(p);if(windowed)c->parent[u][phys(p)]++;
  }
 }
 return mask;
}

static inline int active(void){
 return J.live||J.pending[0]||J.pending[1]||J.pending[2]||J.pending[3];
}
static void run(int bound){
 double total=model==1?1.825:2.32,cut=(model==1?.66:1.32)/total,lim=(model==1?.825:1.32)/total;
 while((active()||testmode==1)&&J.A<bound){
  J.elapsed-=log1p(-rnd(J.rng+3))/(total*D);J.E++;
  double h=rnd(J.rng+2);
  int n=0,f[4],i=-1;
  int phase=J.A<300*D?0:J.A<600*D?1:2;
  Counts*c=&J.bins[phase];
  if(h<lim){
   if(h<cut){f[0]=(int)(rnd(J.rng)*(12*D));n=1;}
   else{
    int cell=(int)(rnd(J.rng+4)*(B*B));
    while(n<4){
     int t=(int)(rnd(J.rng+4)*168);
     int bit=12*address(cell,t/12)+t%12,dup=0;
     for(int k=0;k<n;k++)dup|=bit==f[k];
     if(!dup)f[n++]=bit;
    }
    J.burst++;
   }
   J.F+=n;
   if(windowed)c->f[phys(f[0]/12)]++;
   if(!locksite[f[0]/12])J.eff+=n;
  }else{
   J.A++;double q=rnd(J.rng+1)*D;i=(int)q;
   if(model&&(!finiteWindow||phase==1)){if(testmode==1)walks++;if(q-i>=cuts[i])i=alias[i];}
   if(windowed){
    int p=phys(i);c->a[p]++;
    if(!c->last[p])c->first[p]=J.A;
    int gap=J.A-(c->last[p]?c->last[p]:phase*300*D)-1;
    if(gap>c->gap[p])c->gap[p]=gap;
    c->last[p]=J.A;
   }
  }
  if(windowed)c->clock=J.elapsed;
  for(int u=0;u<4;u++){
   if(!J.remain[u]&&!J.pending[u]&&testmode!=1)continue;
   Action a;a.kind=n;a.i=n?f[0]:i;a.n=0;
   unsigned mask=0;
   if(n){
    W*w=board[u];
    for(int k=0;k<n;k++){
     int p=f[k]/12;if(locksite[p])continue;
     W old=w[p];w[p]^=1u<<(f[k]%12);delta(&a,p,old,w[p]);mask|=mark(p);
    }
   }else mask=serve(u,i,&a,c);
   if(mask)watch(u,mask,&a);
   if(record&&u==0){
    // Variable length uint16-LE: action, count, (index,old,new)*.
    W line[14]={(W)(n?f[0]+MAX:i),a.n};
    for(int k=0;k<a.n;k++){
     line[2+3*k]=a.ix[k];line[3+3*k]=a.old[k];line[4+3*k]=a.val[k];
    }
    fwrite(line,2,2+3*a.n,trace);
   }
   if(!n&&J.pending[u])for(int j=2;j<4;j++){
    Score*s=&J.sc[u][j];
    if(s->post&&J.A>=s->act+D){J.pending[u]--;s->post=0;}
   }
  }
  if(!n){
   if(model==5&&J.A==300*D){
    for(int l=0;l<14;l++){
     int p=address(badcell,l);locksite[p]=1;
     for(int u=0;u<4;u++)J.locked[u][l]=board[u][p];
    }
    for(int u=0;u<4;u++)if(J.remain[u]){
     J.inj[u]=1;
     for(int j=0;j<4;j++)J.injK[u][j]=J.sc[u][j].why?-1:J.sc[u][j].k;
    }
   }
   if(J.A==J.deadline){
    J.deadline=end+1;
    for(int u=0;u<4;u++)for(int j=0;j<4;j++){
     Score*s=&J.sc[u][j];if(s->why)continue;
     int next=s->last+1024*D;
     if(next<=J.A)capture(u,j,s,5);else if(next<J.deadline)J.deadline=next;
    }
   }
  }
 }
 if(J.A==end)for(int u=0;u<4;u++)for(int j=0;j<4;j++)if(!J.sc[u][j].why)capture(u,j,&J.sc[u][j],6);
}
static void hex(W*w,int n){
 static const char d[]="0123456789abcdef";
 for(int k=0;k<n;k++){int x=w[k];putchar(d[(x>>4)&15]);putchar(d[x&15]);putchar(d[x>>12]);putchar(d[(x>>8)&15]);}
}
static void point(Point p){printf(" %d %d %d %d %a",p.a,p.f,p.e,p.src,p.t);}
static void report(void){
 printf("%llu %d %d %d %d %d %d %llu",J.seed,J.A,J.F,J.E,badcell,badword,nh,J.hits);
 for(int k=0;k<nh;k++)printf(" %d",holes[k]);puts("");
 if(model==2||model==3)for(int k=0;k<B*B;k++)printf(" %a",weights[k]);puts("");
 for(int u=0;u<4;u++){
  if(J.inj[u]){
   for(int k=0;k<4;k++)printf(" %d",J.injK[u][k]);
   for(int l=0;l<14;l++)printf(" %d",J.locked[u][l]);
  }puts("");
  for(int j=0;j<4;j++){
   Score*s=&J.sc[u][j];
   printf("%d %d %d %d %d %d %d %d %a %d %d %d %d %d %d %d %d %d %d",s->act,s->flips,s->eff,s->bursts,s->serial,s->k,s->why,s->last,s->clock,s->n,s->wrong,s->goal,s->slice,s->before,s->after,s->undo,s->residue,s->illegal,s->erased);
   point(s->lost);point(s->recover);putchar(' ');hex(s->final,D);puts("");
   for(int k=0;k<s->n;k++){
    Event*e=&s->ev[k];
    printf("%d %d %d %d %d %d %d %d %d %d %d %d %d %d ",e->a,e->f,e->z,e->q,e->l,e->r,e->x,e->y,e->out,e->serial,e->expect,e->kind,e->slot,e->n);
    hex(e->raw,B);
    for(int l=0;l<e->n;l++)printf(" %d %d %d",e->ix[l],e->old[l],e->val[l]);puts("");
   }
  }
 }
 puts("DONE");
}
// Only S, all 16 readouts share exogenous randomness; no diagnostics after the last stop.
static void configure(int id) {
 pattern=id==0||id==31?0:id<=20?(id-1)/5+1:id<=25?2:4;
 double levels[5]={1.5,2,2.5,3,5};
 factor=pattern?levels[(id-1)%5]:1.;
 finiteWindow=id>=21&&id<=30;
 model=id==31?2:id?3:0;
}
static void startcase(int b,int id,U seed){
 configure(id);initjob(b,model,seed,25,0);
 if(id){double sum=0;for(int i=0;i<b*b;i++)sum+=weights[i];assert(fabs(sum-b*b)<1e-9);}
}
static void saveprefix(int b,U seed){
 startcase(b,0,seed);run(300*D);memcpy(&Snap,&J,sizeof J);
}
static void resume(int id){
 assert(id>=21&&id<=30);
 memset(&J,0,sizeof J);memcpy(&J,&Snap,sizeof J);attach();
 configure(id);environment(J.seed);
 if(active())run(end);
}
static void block(const void*p,size_t len){assert(fwrite(p,1,len,stdout)==len);}
static void extra(int id){
 int offset=finiteWindow?Snap.E:0,cells=B*B;
 printf("BIN %d %d %d %d %d %d %d\n",id,offset,finiteWindow&&!Snap.live,J.A,J.F,J.E,D*12+48*9+48*cells*28);
 block(J.ali,D*4);block(J.cut,D*8);block(J.rng,48);
 for(int u=0;u<4;u++)for(int h=0;h<4;h++)for(int t=0;t<3;t++){
  Counts*c=&J.ends[u][h][t];
  block(&c->clock,8);
  block(c->f,cells*4);block(c->a,cells*4);
  block(c->child[u],cells*4);block(c->parent[u],cells*4);
  block(c->first,cells*4);block(c->last,cells*4);block(c->gap,cells*4);
 }
}
int main(void){
 gates();for(int u=0;u<4;u++)base[u]=canon[2*(u/2)+16*(u%2)];
 int b,id;U seed;windowed=1;
 while(scanf("%d%d%d%llu",&testmode,&b,&id,&seed)==4){
  assert(b==6||b==10||b==14||b==18);
  if(testmode==2){
   startcase(b,id,seed);run(end);memcpy(&Full,&J,sizeof J);
   saveprefix(b,seed);resume(id);
   assert(!active()&&!memcmp(&Full,&J,sizeof J));
   printf("SNAP %d %d %llu %d %d %d %zu %a\n",id,b,seed,Snap.A,!Snap.live,J.E,sizeof J,J.elapsed);
  }else if(testmode==1){
   startcase(b,id,seed);run(1000000);assert(J.tries==4000000&&J.hits&&walks==1000000);
   printf("FAST %d %d %llu %llu %llu %d %d\n",id,b,seed,J.tries,J.hits,J.E,walks);
   walks=0;
  }else{
   if(id==0){saveprefix(b,seed);if(active())run(end);}
   else if(id>=21&&id<=30){assert(Snap.seed==seed&&Snap.width==b);resume(id);}
   else{startcase(b,id,seed);run(end);}
   assert(!active());report();extra(id);
  }
  fflush(stdout);
 }
 return 0;
}

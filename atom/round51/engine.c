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
 int a[324],f[324],last[324],gap[324],child[4][324],parent[4][324];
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
/*EMIT*/
/*ENV*/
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
   if((model==2||model==3)&&(!windowed||(!uniformOnly&&phase==1))&&q-i>=cuts[i])i=alias[i];
   if(windowed){
    int p=phys(i);c->a[p]++;
    int gap=J.A-(c->last[p]?c->last[p]:phase*300*D);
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
int main(void){
 gates();for(int u=0;u<4;u++)base[u]=canon[2*(u/2)+16*(u%2)];
 int b,g,cap,arm;U seed;
 while(scanf("%d%d%d%llu%d%d%d",&testmode,&b,&g,&seed,&cap,&arm,&record)==7){
  assert(b==6||b==10||b==14||b==18);
  windowed=testmode==2;detail=record!=0;mech=!testmode&&(g==4||g==5||g==0&&seed>=870000000000ULL&&seed<871000000000ULL);
  initjob(b,g,seed,cap,arm);
  if(testmode==1){
   run(1000000);assert(J.tries==4000000&&J.hits);
   printf("FAST %d %llu %llu %llu %d\n",b,seed,J.tries,J.hits,J.E);
  }else if(testmode==2){
   uniformOnly=0;run(end);Full=J;
   initjob(b,g,seed,cap,arm);uniformOnly=1;run(300*D);
   int stopped=!active();Snap=J;
   memset(&J,0,sizeof J);J=Snap;attach();uniformOnly=0;
   if(!stopped)run(end);
   assert(!memcmp(&J,&Full,sizeof J));
   printf("SNAP %d %llu %d %d %d %zu %a\n",b,seed,Snap.A,stopped,J.E,sizeof J,J.elapsed);
  }else{
   if(record){
    char name[128];snprintf(name,sizeof name,"work/trace_%d.bin",record);
    trace=fopen(name,"wb");assert(trace);
   }
   run(end);assert(!active());report();
   if(record)assert(!fclose(trace));
  }
  fflush(stdout);
 }
 return 0;
}

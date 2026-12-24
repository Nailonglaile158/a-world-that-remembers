#include "atom.h"
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <time.h>
typedef uint64_t U;
void prepareR(int);int rball(int);int rclass(int);
int rstep(Word*,int,int,const Word*,int*);
enum {MAX=4536,CELLS=324,MAXJ=8};
enum {S,X,ER,IE,W3,H3,P,PNB,NB,NN,W2,H2,W5,H5,LS,LE,LW3,LH3,NB0};
enum {ORDER=1,TIE,DATA,CAP,TIMEOUT,SAFE};
enum {AOK,LOCKED,EDGE_L,EDGE_R,EDGE_OLD,EDGE_NEW,EDGE_LOCK,EDGE_MIX,EDGE_NO,
      EMPTY_OLD,EMPTY_NEW,C1,C2,C12,BYPASS,MCLEAR,MKEEP,FLIP_IN,FLIP_OUT,M2E,E2M,
      X_IN,X_OUT,XM2E,XE2M,NOISE,XNOISE,MSINGLE,ESINGLE,MX,EX,REJECT,SAME,MVIS,
      MAXREJ,MAXSAME,MAXM,MCOL,MBRD,NM,NF,NACT,PEAK,MSPAN,NEG_IN,NEG_OLD,INIT,FIN,LEFT_OLD,RIGHT_OLD,PHY,
      SPECIAL,ALLOW,ADJ,BROKEN,NOMAJ,TIED,WEAK,ANCHOR,SET,WIN,NCOUNTS=WIN+20};
enum {NBUCKET=96}; // completed length 1..64, 65..127, 128..255 etc.
typedef struct {U a,f,gap,occ,streak,reject,idle;} Cell;
typedef struct {U v[NCOUNTS],hist[3][NBUCKET];Cell cell[CELLS];} Meter;
typedef struct {U e,a,f,bursts;double clock;U rng[6],raw,actual;} Sig;
typedef struct {int parent[7],up[7],side[2],gate,port,cell,base;} Link;
typedef struct {U e,a,f;int z,q,l,r,x,y,out,kind,target,m,d,one,two;Word raw[18];U origins;} Edge;
typedef struct {U e,a,f,bursts;double time;U k,why,n;} Stop;
typedef struct {U e,nm,totalReject,maxReject,maxIdle;U run[36];uint8_t origin[36];} Window;
typedef struct {Stop end;int prev[2],src;U last;Edge log[201];Word raw[MAX];Window snap[2];} Score;
typedef struct {Word w[MAX];Score sc[6];int alive;
    U rej[MAX],idle[MAX],mseq[MAX],birth[MAX];uint8_t origin[MAX];
    U nmark[252],nm;int phys[4];U div[2][4];Word sides[2][36];Meter full,common;Sig final,shared;
} Board;
typedef struct {int arm,cond,neg,slow,scale,alive;U cap,safe,seed;Sig sig,group;double rate,lo,hi;
    int wound[5];Word lock[MAX];double wt[CELLS],cut[MAX];int alias[MAX];
    U last[CELLS],gap[CELLS],ac[CELLS],fc[CELLS],deadline;
    Board board[4];} JobState;
typedef struct {int kind,t[4];U base;} Action;
static JobState jobs[MAXJ];
static int b,D,C;
static Link net[MAX];
static const Word R[8]={0,3856,3266,978,9,3865,3275,987};
static unsigned char lookup[2][4096];
static U mix64(U x){
    x=(x^(x>>30))*UINT64_C(0xbf58476d1ce4e5b9);
    x=(x^(x>>27))*UINT64_C(0x94d049bb133111eb);
    return x^(x>>31);
}
static inline U bits(U *r){return mix64(*r+=UINT64_C(0x9e3779b97f4a7c15))>>11;}
static inline double draw(U *r){return bits(r)*0x1p-53;}
static inline U maxu(U x,U y){return x>y?x:y;}
static inline int loc(int c,int y){return (y<0||y>=b)?-1:((c+14*b)%(14*b))*b+y;}
static void setup(int width){
    assert(width==6||width==10||width==14||width==18);
    if(width==b)return;
    b=width;C=b*b;D=14*C;prepareR(b);
    for(int x=0;x<4096;x++){lookup[0][x]=rball(x);lookup[1][x]=decode_b(x);}
    for(int i=0;i<D;i++){
        int x=i/b,y=i%b,c=x%b;
        Link *l=&net[i];l->port=-1;l->gate=!x;l->base=x*b;
        for(int k=0;k<4;k++)if(x==((int[]){0,7,3,10})[k]*b)l->port=k;
        l->cell=((x/b)%2?b-1-c:c)*b+y;
        for(int k=0;k<7;k++){l->parent[k]=loc(x-1,y+k-3);l->up[k]=loc(x-2,y+k-3);}
        l->side[0]=loc(x,y-2);l->side[1]=loc(x,y+2);
    }
}
static inline Word slot_word(const Word *w,int i){return i<0?NONE:w[i];}
static inline View loadview(const Word *w,Link *l,int strip){
    View v;v.gate=l->gate;
    for(int k=0;k<7;k++){
        v.p[k]=slot_word(w,l->parent[k]);v.u[k]=strip?NONE:slot_word(w,l->up[k]);
    }
    for(int k=0;k<2;k++)v.h[k]=strip?NONE:slot_word(w,l->side[k]);
    return v;
}
static void init(JobState *j,int arm,int cond,U seed){
    memset(j,0,sizeof *j);
    j->arm=arm;j->cond=cond;j->seed=seed;
    for(int k=0;k<6;k++)j->sig.rng[k]=mix64(seed+k);
    j->cap=cond>=LS&&cond<=LH3?100:25;
    j->safe=(j->cap==100?262144ULL:65536ULL)*D;
    if(j->cap==100)cond=((int[]){S,ER,W3,H3})[cond-LS];
    j->neg=cond==NB||cond==PNB?1:cond==NN?2:cond==NB0?3:0;
    j->scale=cond==H3||cond==W3?3:cond==H2||cond==W2?2:cond==H5||cond==W5?5:1;
    j->slow=j->scale>1?(cond==H3||cond==H2||cond==H5?2:1):0;
    double noise=(cond==P||cond==PNB)?(12*400000)/1e6:1.32;
    j->rate=cond==X?1.825:noise==1.32?2.32:1+noise;
    j->lo=(cond==X?.66:noise)/j->rate;j->hi=cond==X?.825/1.825:j->lo;
    for(int i=0;i<D;i++)j->lock[i]=NONE;
    int *a=j->wound;
    for(int i=0;i<5;i++)a[i]=-1;
    if(cond==IE||cond==ER){
        U *r=j->sig.rng+5;
        a[0]=(int)(draw(r)*C);
        do a[1]=(int)(draw(r)*4096);while(rclass(a[1])!=63);
        for(int k=2;k<=4;k++){
            int y,dup;
            do{y=(int)(draw(r)*C);dup=y==a[0];for(int h=2;h<k;h++)dup|=y==a[h];}while(dup);
            a[k]=y;
        }
        for(int i=0;i<D;i++){
            int t=net[i].cell;
            if(t==a[2]||t==a[3]||t==a[4])j->lock[i]=arm?HOLE:36;
            if(cond==IE&&t==a[0])j->lock[i]=a[1];
        }
    }
    double sum=0;
    for(int i=0;i<C;i++){
        int slow=j->slow&&(i<b||(j->slow==2&&(i%b==0||i%b==b-1)));
        sum+=(j->wt[i]=slow?1./j->scale:1.);
    }
    int low[MAX],high[MAX],n=0,m=0;
    for(int i=0;i<C;i++)j->wt[i]*=C/sum;
    for(int i=0;i<D;i++){
        j->alias[i]=i;j->cut[i]=j->wt[net[i].cell];
        if(j->cut[i]<1)low[n++]=i;else high[m++]=i;
    }
    while(n&&m){
        int i=low[--n],k=high[--m];j->alias[i]=k;j->cut[k]-=1-j->cut[i];
        if(j->cut[k]<1)low[n++]=k;else high[m++]=k;
    }
    while(n)j->cut[low[--n]]=1;
    while(m)j->cut[high[--m]]=1;
    for(int u=0;u<4;u++){
        Board *q=&j->board[u];q->alive=6;for(int z=0;z<4;z++)q->phys[z]=u;
        for(int i=0;i<D;i++)q->w[i]=j->lock[i]!=NONE?j->lock[i]:(arm?L:R)[u];
        for(int k=0;k<6;k++)q->sc[k].src=u;
    }
    j->alive=24;j->deadline=1024ULL*D;
}
static inline Action advance(JobState *j){
    Sig *s=&j->sig;U *r=s->rng;
    U dt=bits(r+3),kind=bits(r+2);
    s->clock-=log1p(-(dt*0x1p-53))/(j->rate*D);
    double v=kind*0x1p-53;
    Action z={0};
    if(v<j->lo){
        z.kind=1;z.t[0]=(int)(draw(r)*(12*D));z.base=z.t[0];
    }else if(v<j->hi){
        int g=(int)(draw(r+4)*C),x=g/b,y=g%b;
        while(z.kind<4){
            int k=(int)(draw(r+4)*168),l=k/12;
            int pos=12*((l*b+(l%2?b-1-x:x))*b+y)+k%12,dup=0;
            for(int t=0;t<z.kind;t++)dup|=pos==z.t[t];
            if(!dup)z.t[z.kind++]=pos;
        }
        s->bursts++;for(int k=0;k<4;k++)z.base=z.base*65537+z.t[k];
    }else{
        z.base=bits(r+1);
        double a=D*(z.base*0x1p-53);int i=(int)a;
        z.t[0]=(j->slow&&a-i>=j->cut[i])?j->alias[i]:i;
        s->a++;
        int g=net[z.t[0]].cell;
        j->gap[g]=maxu(j->gap[g],s->a-j->last[g]-1);
        j->last[g]=s->a;j->ac[g]++;
    }
    s->f+=z.kind;s->e++;
    for(int t=0;t<z.kind;t++)j->fc[net[z.t[t]/12].cell]++;
    // Rolling 64-bit checksums; matching jobs also compare raw fields at each step.
    U key=dt^(kind<<7)^((U)z.kind<<60);
    s->raw=(s->raw^key^z.base)*UINT64_C(1099511628211);
    s->actual=(s->actual+key+(z.kind?z.base:z.t[0]))*UINT64_C(11400714819323198485);
    return z;
}


static inline void finishrun(U *n,U *hist){
    if(*n){
        int ix=*n<=64?*n-1:64+63-__builtin_clzll(*n)-6;
        assert(ix<NBUCKET);hist[ix]++;*n=0;
    }
}
static inline void mark(Board *q,int i,Word old,Word next,int src,U a){
    U *v=q->full.v;int c=i/b;
    if(old==MARK&&next!=MARK){
        --q->nmark[c];--q->nm;v[MSPAN]=maxu(v[MSPAN],a-q->birth[i]);
        finishrun(q->mseq+i,q->full.hist[2]);
    }else if(old!=MARK&&next==MARK){
        q->origin[i]=src;q->birth[i]=a;v[MCOL]+=(++q->nmark[c]==b);v[MBRD]+=(++q->nm==D);
        v[PEAK]=maxu(v[PEAK],q->nm);
    }
}
// Return a mask of committed cross-sections. Physics only sees values.
static inline int touch(int i){return net[i].port<0?0:1<<net[i].port;}
#include "detail.inc"
static int slow_ref;
static inline int service(JobState *j,Board *q,int i){
    U *v=q->full.v;
    if(j->lock[i]!=NONE){v[LOCKED]++;return 0;}
    v[AOK]++;
    if(!j->arm){
        int addr[3],n=rstep(q->w,i,j->neg,j->lock,addr),mask=0;
        for(int k=0;k<n;k++)mask|=touch(addr[k]);
        return mask;
    }
    Link *l=net+i;int strip=j->arm==2;
    Word old=q->w[i],next;int hold=0,src=0;
    if(j->neg&&(!l->gate||j->neg==3)){v[NACT]++;
        Word p=q->w[l->parent[3]];
        next=ctrl(old,p,j->neg,l->gate);
        if(p==HOLE||p==MARK){v[p==MARK?NM:NF]++;v[old==MARK?NEG_OLD:NEG_IN]++;src=6;}
        else hold=decode_b(p)>=(j->neg==2?8:24);
    }else{
        View view=loadview(q->w,l,strip);
        Check verdict=slow_ref?reference(old,view,0):production(old,view);
        next=verdict.value;int why=verdict.why;
        if(why==HARD)v[SPECIAL]++;
        if(why==FULL)v[ALLOW]++;
        if(why==SOFT)v[SET]++;
        if(why!=HARD)detail(v,view,why,next);
        switch(why){
        case EDGE:{
            int d=view.p[0]==HOLE?-1:1,s=0;
            for(int k=2;k<=3;k++){
                int h=3+k*d;s+=(j->lock[l->parent[h]]==HOLE)+(j->lock[l->up[h]]==HOLE);
            }
            v[d<0?EDGE_L:EDGE_R]++;v[old==MARK?EDGE_OLD:EDGE_NEW]++;
            if(old==MARK)v[d<0?LEFT_OLD:RIGHT_OLD]++;
            v[s==4?EDGE_LOCK:s?EDGE_MIX:EDGE_NO]++;src=d<0?1:2;
            break;}
        case EMPTY:v[old==MARK?EMPTY_OLD:EMPTY_NEW]++;src=3;break;
        case CROSS1:case CROSS2:case BOTH:{
            v[why==CROSS1?C1:why==CROSS2?C2:C12]++;
            int h=reason(old,view,1,1);v[BYPASS]+=h==FULL||h==HARD||h==SOFT;
            hold=1;break;}
        case SPLIT:case HARDMIX:case REFUSE:hold=1;break;
        default:assert(why==FULL||why==HARD||why==SOFT);
        }
    }
    Cell *g=q->full.cell+l->cell;
    if(old==MARK){
        v[MVIS]++;g->occ++;
        U t=++q->mseq[i];v[MAXM]=maxu(v[MAXM],t);g->streak=maxu(g->streak,t);
        if(next==MARK)v[MKEEP]++;else {assert(decode_b(next)<8);v[MCLEAR]++;}
    }
    if(hold){v[REJECT]++;U t=++q->rej[i];v[MAXREJ]=maxu(v[MAXREJ],t);g->reject=maxu(g->reject,t);}
    else finishrun(q->rej+i,q->full.hist[0]);
    if(old==next){
        v[SAME]++;U t=++q->idle[i];v[MAXSAME]=maxu(v[MAXSAME],t);g->idle=maxu(g->idle,t);
        return 0;
    }
    finishrun(q->idle+i,q->full.hist[1]);
    if(old==MARK||next==MARK)mark(q,i,old,next,src,j->sig.a);
    q->w[i]=next;return touch(i);
}
static inline int noise(JobState *j,Board *q,Action z){
    int mask=0,x=z.kind==4;U *v=q->full.v;
    for(int k=0;k<z.kind;k++){
        int i=z.t[k]/12,skip=0,flip=1<<(z.t[k]%12);
        if(j->lock[i]!=NONE)continue;
        if(x){
            for(int t=0;t<k;t++)skip|=z.t[t]/12==i;
            if(skip)continue;
            for(int t=k+1;t<4;t++)if(z.t[t]/12==i)flip|=1<<(z.t[t]%12);
        }
        Word old=q->w[i],next=old^flip;
        if(j->arm){
            v[x?XNOISE:NOISE]++;
            if(old==MARK)v[x?MX:MSINGLE]++;
            if(old==HOLE)v[x?EX:ESINGLE]++;
            if(old==MARK||next==MARK){
                v[x?(old==MARK?X_OUT:X_IN):(old==MARK?FLIP_OUT:FLIP_IN)]++;
                if(old==MARK&&next==HOLE){assert(flip==16);v[x?XM2E:M2E]++;}
                if(old==HOLE&&next==MARK){assert(flip==16);v[x?XE2M:E2M]++;}
                mark(q,i,old,next,x?5:4,j->sig.a);
            }
        }
        q->w[i]=next;mask|=touch(i);
    }
    return mask;
}
static int startrow(int watch){return ((int[]){0,7,3,10})[watch]*C;}
static int emit(Word *row,int arm,int type,int z,int *prev,Edge *e){
    int p=1-prev[z],l=0,r=0,x=0,y=0,out=-1;
    if(!type){
        for(int i=0;i<b;i++){
            Word a=row[i];if((a&5)==p){l++;x+=a>>1&1;}
            if((a>>3&5)==p){r++;y+=a>>4&1;}
        }
        if(4*l<3*b||4*r<3*b)return 0;
        if(2*x!=l&&2*y!=r)out=2*(2*x>l)+(2*y>r);
    }else{
        int f[4]={0};
        for(int i=0;i<b;i++){
            int a=lookup[arm][row[i]];if(a<(type==1?8:24)&&(a&4)==4*p)f[a&3]++;
        }
        for(int d=0;d<4;d++)if(2*f[d]>b)out=d;
        if(out<0)return 0;
        l=r=f[out];x=(out/2)*l;y=(out%2)*l;
    }
    prev[z]=p;e->z=z;e->q=p;e->l=l;e->r=r;e->x=x;e->y=y;e->out=out;
    e->target=out<0?-1:4*p+out;
    if(out>=0)for(int i=0;i<b;i++){
        int a=lookup[arm][row[i]];
        e->m+=a==e->target;e->one+=a==8+e->target;e->two+=a==16+e->target;
    }
    e->d=e->m+e->one+e->two;memcpy(e->raw,row,2*b);return 1;
}
static void window(JobState *j,Board *q,int k,Window *w){
    U *v=q->full.v;
    w->e=j->sig.e;w->nm=q->nm;w->totalReject=v[REJECT];w->maxReject=v[MAXREJ];w->maxIdle=v[MAXSAME];
    for(int t=0;t<2;t++){
        int addr=startrow(2*(k%2)+t);
        memcpy(w->run+18*t,q->rej+addr,b*8);memcpy(w->origin+18*t,q->origin+addr,b);
    }
}
static void stop(JobState *j,Board *q,int k,int why){
    Score *s=&q->sc[k];Stop *f=&s->end;Sig *a=&j->sig;
    f->why=why;f->a=a->a;f->e=a->e;f->f=a->f;f->bursts=a->bursts;f->time=a->clock;
    memcpy(s->raw,q->w,2*D);window(j,q,k,s->snap+1);
    --q->alive;--j->alive;
}
static int majority(Word *row,int arm){
    int f[8]={0};for(int i=0;i<b;i++){
        int a=lookup[arm][row[i]];if(a<8&&++f[a]>b/2)return a;
    }return -1;
}
static inline void observe(JobState *j,Board *q,int mask,int kind){
    Sig *a=&j->sig;
    while(mask){
        int w=__builtin_ctz(mask);mask&=mask-1;
        Word *row=q->w+startrow(w);int arm=!!j->arm;
        U mn=q->sc[2+w/2].end.n,dn=q->sc[4+w/2].end.n;
        int h=majority(row,arm);
        if(h>=0&&h!=q->phys[w]){q->phys[w]=h;q->full.v[PHY]++;}
        for(int k=w/2;k<6;k+=2){
            Score *s=q->sc+k;Stop *f=&s->end;if(f->why)continue;
            int n=f->n;assert(n<2*j->cap+1);
            Edge *e=s->log+n;
            if(!emit(row,arm,k/2,w%2,s->prev,e))continue;
            e->e=a->e;e->a=a->a;e->f=a->f;e->kind=kind;
            for(int l=0;l<b;l++)if(arm&&row[l]==MARK)e->origins|=(U)q->origin[startrow(w)+l]<<(3*l);
            if(!n)window(j,q,k,s->snap);
            f->n++;
            int expected=((int[]){2,2,3,1})[s->src];
            if(e->z!=n%2)stop(j,q,k,ORDER);
            else if(e->out<0)stop(j,q,k,TIE);
            else if(e->out!=expected)stop(j,q,k,DATA);
            else{
                if(e->z)s->src=expected;else if(n)f->k++;
                s->last=a->a;if(f->k==j->cap)stop(j,q,k,CAP);
            }
        }
        int p=w/2;U m=q->sc[2+p].end.n-mn,d=q->sc[4+p].end.n-dn;
        if(m!=d&&!q->div[p][0]){
            U *v=q->div[p];v[0]=a->e;v[1]=w;v[2]=m;v[3]=d;
            for(int l=0;l<2;l++)memcpy(q->sides[p]+18*l,q->w+startrow(2*p+l),2*b);
        }
    }
}

static void save(JobState *j,Board *q,int common){
    Meter *m=&q->full;
    if(common){q->shared=j->sig;q->common=*m;m=&q->common;}else q->final=j->sig;
    for(int i=0;i<C;i++){
        Cell *c=m->cell+i;c->a=j->ac[i];c->f=j->fc[i];c->gap=maxu(j->gap[i],j->sig.a-j->last[i]);
    }
    U *v=m->v;v[FIN]=q->nm;
    if(j->arm){
        int n=0;for(int i=0;i<D;i++)n+=q->w[i]==MARK;
        assert(n==q->nm&&v[FIN]+v[MCLEAR]+v[FLIP_OUT]+v[X_OUT]==v[INIT]+v[EDGE_NEW]+v[EMPTY_NEW]+v[NEG_IN]+v[FLIP_IN]+v[X_IN]);
    }
}
static int tick(JobState *j,Action z){
    int ends=0,check=j->sig.a>=j->deadline||j->sig.a>=j->safe;
    if(check)j->deadline=j->safe+1;
    for(int u=0;u<4;u++){
        Board *q=j->board+u;if(!q->alive)continue;
        int mask=z.kind?noise(j,q,z):service(j,q,z.t[0]);
        if(mask)observe(j,q,mask,z.kind);
        if(check)for(int k=0;k<6;k++)if(!q->sc[k].end.why){
            U due=q->sc[k].last+1024ULL*D;
            if(j->sig.a>=due)stop(j,q,k,TIMEOUT);
            else if(j->sig.a>=j->safe)stop(j,q,k,SAFE);
            else if(due<j->deadline)j->deadline=due;
        }
        if(!q->alive){save(j,q,0);ends|=1<<u;}
    }return ends;
}
static unsigned char buf[1216*1024];static int used;
static void add(const void *p,int len){
    assert(used+len<=sizeof buf);memcpy(buf+used,p,len);used+=len;
}
#define WRITE(x) add(&(x),sizeof(x))
static void flushbuf(void){
    fwrite(&used,4,1,stdout);fwrite(buf,1,used,stdout);fflush(stdout);used=0;
}
static void packet(JobState *j){
    WRITE(j->seed);WRITE(b);WRITE(j->cond);WRITE(j->arm);WRITE(j->wound);
    WRITE(j->sig);WRITE(j->group);add(j->wt,8*C);
    for(int u=0;u<4;u++){
        Board *q=j->board+u;
        WRITE(q->div);WRITE(q->sides);WRITE(q->shared);WRITE(q->final);
        int len=sizeof(Meter)-(CELLS-C)*sizeof(Cell);
        add(&q->common,len);add(&q->full,len);
        for(int k=0;k<6;k++){
            Score *s=q->sc+k;
            WRITE(s->end);add(s->log,sizeof(Edge)*s->end.n);WRITE(s->snap);add(s->raw,2*D);
        }
    }assert(used<=(j->cap==25?640:1216)*1024);flushbuf();
}
#include "trace.inc"
static void block(int n){
    int remain=n;
    while(remain){
        int first=-1,done=0,ended[MAXJ]={0};
        Action ref[MAXJ];
        for(int k=0;k<n;k++){
            JobState *j=jobs+k;if(!j->alive)continue;
            Action z=ref[k]=advance(j);
            if(first<0)first=k;
            else{
                assert(z.kind==ref[first].kind&&z.base==ref[first].base);
                assert(!memcmp(&j->sig,&jobs[first].sig,sizeof(Sig)-24)&&j->sig.raw==jobs[first].sig.raw);
                if(j->cond!=LE&&jobs[first].cond!=LE)assert(j->sig.rng[5]==jobs[first].sig.rng[5]);
                if(z.kind)assert(!memcmp(z.t,ref[first].t,16));
                for(int t=k-1;t>=0&&jobs[t].cond==j->cond;t--)
                    if(jobs[t].sig.e==j->sig.e)assert(z.t[0]==ref[t].t[0]&&j->sig.actual==jobs[t].sig.actual);
            }
            ended[k]=audit[k].id&&j->board[audit[k].u].alive?traced_tick(j,z,&audit[k]):tick(j,z);done|=ended[k];
            if(!j->alive)remain--;
        }
        if(done)for(int k=0;k<n;k++)if(ended[k]){
            if(!jobs[k].alive&&!jobs[k].group.e)for(int l=0;l<n;l++)jobs[l].group=jobs[l].sig;
            for(int u=0;u<4;u++)if((ended[k]>>u&1)&&!jobs[k].board[u].shared.e)
                for(int l=0;l<n;l++)if(jobs[k].cond==jobs[l].cond)save(jobs+l,jobs[l].board+u,1);
        }
    }
    for(int k=0;k<n;k++)packet(jobs+k);
}
static int readi(void){int x;assert(fread(&x,4,1,stdin)==1);return x;}
static void sample(int u,int h,int n){
    JobState *j=jobs;init(j,1,S,0);Board *q=j->board+u;
    for(int l=0;l<h;l++){
        int g=readi();
        for(int i=0;i<D;i++)if(net[i].cell==g)q->w[i]=j->lock[i]=HOLE;
    }
    int sweep=0,pos=0;
    for(int l=0;l<n;l++){
        int i=readi();if(i<0){sweep++;continue;}
        assert(i<D&&j->lock[i]==NONE);
        pos++;int mask=service(j,q,i);if(!mask)continue;
        int w=__builtin_ctz(mask);Word *row=q->w+startrow(w);
        for(int a=0;a<4;a++){
            int id,ls,rs,x,y;
            if(!a){
                id=majority(row,1);if(id<0||id==q->phys[w])continue;
                q->phys[w]=id;ls=0;for(int t=0;t<b;t++)ls+=row[t]==L[id];
                rs=ls;x=ls*(id>>1&1);y=ls*(id&1);
            }else{
                int t=a%3;Edge e={0};
                if(!emit(row,1,t,w%2,q->sc[2*t+w/2].prev,&e))continue;
                id=e.target;ls=e.l;rs=e.r;x=e.x;y=e.y;
            }
            int cols[]={pos,sweep,i,w,a,id,ls,rs,x,y};WRITE(cols);add(row,2*b);
        }
    }
    WRITE(pos);add(q->w,D*2);flushbuf();
}
#include "selfcheck.inc"
int main(void){
    assert(sizeof(Sig)==104&&sizeof(Edge)==120&&sizeof(Window)==368&&sizeof(Stop)==64);
    int width,g,r;char mode;
    while(scanf(" %c %d %d %d",&mode,&width,&g,&r)==4){
        assert(getchar()=='\n');setup(width);
        if(mode=='G'){sample(g,r,readi());continue;}
        if(mode=='Z'){selfcheck(g);continue;}
        if(mode=='R'||mode=='F'){
            assert((g==S||g==X||g==NB||g==NN)&&r>=0&&r<2);
            init(jobs,0,g,(g==X?761000000000ULL:760000000000ULL)+b*1000+r*10);
            if(mode=='F'){
                jobs->alive=16;
                for(int u=0;u<4;u++){Board *q=jobs->board+u;q->alive=4;q->sc[4].end.why=q->sc[5].end.why=7;}
            }
            block(1);continue;
        }
        assert(mode=='U'&&g>=0&&g<9&&r>=0&&r<256);
        int n=matrix(2,g,r);assert(n>0&&n<=MAXJ);
        for(int i=0;i<n;i++){
            int c=readi(),a=readi(),id=readi(),u=readi();
            assert(c==jobs[i].cond&&a==jobs[i].arm&&id>=0&&id<=68&&u>=0&&u<4);
            Track *t=audit+i;t->id=id;t->u=u;t->events=t->fill=0;
            if(id)assert(CC_SHA256_Init(&t->sha));
        }
        block(n);complete_traces(n);
    }
    return 0;
}

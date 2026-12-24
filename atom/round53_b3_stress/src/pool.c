// Round 53 stress. 5330 ledger only. Derived from R52 observer.
#include "atom.h"
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <time.h>
typedef uint64_t U;
void prepareR(int);int rball(int);int rclass(int);

int rstep(Word*,int,const Word*,int*,int*);
Check production(Word,View);
static int cap;
static double began;
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+1e-9*t.tv_nsec;}
enum {MAX=4536,CELLS=324,MAXJ=2};
enum {S,ER,W3,H3,W5,H5,Q135,Q150,Q165,Q180,Q200};
enum {ORDER=1,TIE,DATA,CAP,TIMEOUT,SAFE};
enum {AOK,LOCKED,HOLD,NOWRITE,CHANGED,PARENTS,NBINS=18};
typedef struct {U v[NBINS];} Meter;
typedef struct {U e,a,f,bursts;double clock;U rng[6],raw,actual;} Sig;
typedef struct {int parent[7],up[7],side[2],gate,port,cell,base;} Link;
typedef struct {U e,a,f;int z,q,l,r,x,y,out,kind,target,m,d,one,two;Word raw[18];} Edge;
typedef struct {U e,a,f,bursts;double time;int k,why,n;} Stop;

typedef struct {Stop end;int prev[2],src;U last;Edge log[201];Word raw[MAX];Meter at;double elapsed;} Score;
typedef struct {Word w[MAX];Score sc[6];int alive;Meter full,common;Sig final,shared;} Board;
typedef struct {int arm,cond,slow,scale,alive;U seed;Sig sig,group;double rate,lo;
    int wound[5];Word lock[MAX];double wt[CELLS],cut[MAX];int alias[MAX];U deadline;
    Board board[4];} JobState;
typedef struct {int kind,i;U base;} Action;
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

    j->scale=(cond==W3||cond==H3)?3:(cond==W5||cond==H5)?5:1;
    j->slow=j->scale>1?((cond==H3||cond==H5)?2:1):0;
    int ppm=((int[]){110000,110000,110000,110000,110000,110000,135000,150000,165000,180000,200000})[cond];
    double noise=ppm==110000?1.32:(12*ppm)/1e6;
    j->rate=ppm==110000?2.32:1.+noise;j->lo=noise/j->rate;
    for(int i=0;i<D;i++)j->lock[i]=NONE;
    int *a=j->wound;
    for(int i=0;i<5;i++)a[i]=-1;
    if(cond==ER){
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
        Board *q=&j->board[u];q->alive=6;
        for(int i=0;i<D;i++)q->w[i]=j->lock[i]!=NONE?j->lock[i]:(arm?L:R)[u];
        for(int k=0;k<6;k++)q->sc[k].src=u;
    }
    j->alive=24;j->deadline=1024*D;
}

static inline Action advance(JobState *j){
    Sig *s=&j->sig;U *r=s->rng;
    U dt=bits(r+3),kind=bits(r+2);
    s->clock-=log1p(-(dt*0x1p-53))/(j->rate*D);
    Action z;z.kind=(kind*0x1p-53)<j->lo;
    z.base=bits(r+!z.kind);double a=(z.kind?12*D:D)*(z.base*0x1p-53);
    z.i=(int)a;
    if(z.kind)s->f++;
    else{
        if(j->slow&&a-z.i>=j->cut[z.i])z.i=j->alias[z.i];
        s->a++;
    }
    s->e++;
    U key=dt^(kind<<7)^((U)z.kind<<60);
    s->raw=(s->raw^key^z.base)*UINT64_C(1099511628211);
    s->actual=(s->actual+key+z.i)*UINT64_C(11400714819323198485);
    return z;
}
static inline int touch(int i){return net[i].port<0?0:1<<net[i].port;}
static inline int service(JobState *j,Board *q,int i){
    U *v=q->full.v;
    if(j->lock[i]!=NONE){v[LOCKED]++;return 0;}
    v[AOK]++;
    if(!j->arm){
        int addr[3],hold=0,n=rstep(q->w,i,j->lock,addr,&hold),mask=0;
        for(int k=0;k<n;k++){mask|=touch(addr[k]);v[PARENTS]+=addr[k]!=i;}
        v[HOLD]+=hold;v[NOWRITE]+=!n;v[CHANGED]+=n;
        return mask;
    }
    Word old=q->w[i];Check c=production(old,loadview(q->w,net+i,0));
    assert(c.value<4096&&c.why>0&&c.why<=REFUSE);
    v[5+c.why]++;
    v[HOLD]+=c.why==CROSS1||c.why==CROSS2||c.why==BOTH||c.why==SPLIT||c.why==REFUSE;
    if(old==c.value){v[NOWRITE]++;return 0;}
    assert(c.value==MARK||decode_b(c.value)<8);
    q->w[i]=c.value;v[CHANGED]++;return touch(i);
}
static inline int noise(JobState *j,Board *q,Action z){
    int i=z.i/12;if(j->lock[i]!=NONE)return 0;
    q->w[i]^=1<<(z.i%12);return touch(i);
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
static void stop(JobState *j,Board *q,int k,int why){
    Score *s=&q->sc[k];Stop *f=&s->end;Sig *a=&j->sig;
    f->why=why;f->a=a->a;f->e=a->e;f->f=a->f;f->bursts=a->bursts;f->time=a->clock;
    memcpy(s->raw,q->w,2*D);s->at=q->full;s->elapsed=now()-began;
    --q->alive;--j->alive;
}
static inline void observe(JobState *j,Board *q,int mask,int kind){
    Sig *a=&j->sig;
    while(mask){
        int w=__builtin_ctz(mask);mask&=mask-1;
        Word *row=q->w+startrow(w);int arm=!!j->arm;
        for(int k=w/2;k<6;k+=2){
            Score *s=q->sc+k;Stop *f=&s->end;if(f->why)continue;
            int n=f->n;assert(n<201);
            Edge *e=s->log+n;
            if(!emit(row,arm,k/2,w%2,s->prev,e))continue;
            e->e=a->e;e->a=a->a;e->f=a->f;e->kind=kind;
            
            f->n++;
            int expected=((int[]){2,2,3,1})[s->src];
            if(e->z!=n%2)stop(j,q,k,ORDER);
            else if(e->out<0)stop(j,q,k,TIE);
            else if(e->out!=expected)stop(j,q,k,DATA);
            else{
                if(e->z)s->src=expected;else if(n)f->k++;
                s->last=a->a;if(f->k==cap)stop(j,q,k,CAP);
            }
        }
    }
}



static void save(JobState *j,Board *q,int common){
    if(common){q->shared=j->sig;q->common=q->full;}
    else q->final=j->sig;
}
static int tick(JobState *j,Action z){
    int ends=0,check=j->sig.a>=j->deadline||j->sig.a>=65536*D;
    if(check)j->deadline=65536*D+1;
    for(int u=0;u<4;u++){
        Board *q=j->board+u;if(!q->alive)continue;
        int mask=z.kind?noise(j,q,z):service(j,q,z.i);
        if(mask)observe(j,q,mask,z.kind);
        if(check)for(int k=0;k<6;k++)if(!q->sc[k].end.why){
            U due=q->sc[k].last+1024*D;
            if(j->sig.a>=due)stop(j,q,k,TIMEOUT);
            else if(j->sig.a>=65536*D)stop(j,q,k,SAFE);
            else if(due<j->deadline)j->deadline=due;
        }
        if(!q->alive){save(j,q,0);ends|=1<<u;}
    }return ends;
}
static unsigned char buf[1024*1024];static int used;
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
        WRITE(q->shared);WRITE(q->final);

        WRITE(q->common);WRITE(q->full);
        for(int k=0;k<6;k++){
            Score *s=q->sc+k;
            WRITE(s->end);add(s->log,sizeof(Edge)*s->end.n);WRITE(s->at);WRITE(s->elapsed);add(s->raw,2*D);
        }
    }flushbuf();
}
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
                assert(!memcmp(&j->sig,&jobs[first].sig,sizeof(Sig)-8));
                assert(z.i==ref[first].i);
                for(int t=k-1;t>=0&&jobs[t].cond==j->cond;t--)
                    if(jobs[t].sig.e==j->sig.e)assert(z.i==ref[t].i&&j->sig.actual==jobs[t].sig.actual);
            }
            ended[k]=tick(j,z);done|=ended[k];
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

int main(void){
    assert(sizeof(Sig)==104&&sizeof(Edge)==112&&sizeof(Stop)==56);
    int g,width,r;
    while(scanf("%d %d %d",&g,&width,&r)==3){
        assert(g>=0&&g<=10&&(width==18||g>=6)&&r>=0&&r<4);
        setup(width);cap=g<4?100:25;
        U seed=5330000000000ULL+10000000ULL*g+10000*width+10*r;
        began=now();init(jobs,0,g,seed);init(jobs+1,1,g,seed);block(2);
    }
    return 0;
}

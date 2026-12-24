// Local adaptation of the verified R52 pool. One worker per resident process.
#include <stdint.h>
#include <assert.h>
#include <string.h>
typedef uint16_t Word;
enum {NONE=4096};
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <time.h>
typedef uint64_t U;
void prepareR(int);int rball(int);int rclass(int);
int step(Word*,int,int,const Word*,int*,int,U*);
enum {MAX=4536,CELLS=324,MAXJ=8};
enum {S,X,ER,IE,W3,H3,Q135,Q150,NB,NN,W2,H2,W5,H5};
enum {ORDER=1,TIE,DATA,CAP,TIMEOUT,SAFE};
enum {AOK,LOCKED,NCOUNTS=13};
typedef struct {U v[NCOUNTS];} Meter;
typedef struct {U e,a,f,bursts;double clock;U rng[6],raw,actual;} Sig;
typedef struct {int port,cell;} Link;
typedef struct {U e,a,f;int z,q,l,r,x,y,out,kind,target,m,d,one,two;Word raw[18];} Edge;
typedef struct {U e,a,f,bursts;double time;int k,why,n;} Stop;

typedef struct {Stop end;int prev[2],src;U last;Edge log[51];Word raw[MAX];} Score;
typedef struct {Word w[MAX];Score sc[6];int alive;Meter full,common;Sig final,shared;} Board;
typedef struct {int arm,cond,neg,slow,scale,alive;U seed;Sig sig,group;double rate,lo,hi;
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
static void setup(int width){
    assert(width==6||width==10||width==14||width==18);
    if(width==b)return;
    b=width;C=b*b;D=14*C;prepareR(b);
    for(int x=0;x<4096;x++){lookup[0][x]=rball(x);lookup[1][x]=rball(x);}
    for(int i=0;i<D;i++){
        int x=i/b,y=i%b,c=x%b;

        Link *l=&net[i];l->port=-1;
        for(int k=0;k<4;k++)if(x==((int[]){0,7,3,10})[k]*b)l->port=k;
        l->cell=((x/b)%2?b-1-c:c)*b+y;
    }
}
static void init(JobState *j,int arm,int cond,U seed){
    memset(j,0,sizeof *j);
    j->arm=arm;j->cond=cond;j->seed=seed;
    for(int k=0;k<6;k++)j->sig.rng[k]=mix64(seed+k);
    j->neg=cond==NB?1:cond==NN?2:0;
    j->scale=cond==H3||cond==W3?3:cond==H2||cond==W2?2:cond==H5||cond==W5?5:1;
    j->slow=j->scale>1?(cond==H3||cond==H2||cond==H5?2:1):0;
    double noise=cond==Q135?(12*135000)/1e6:cond==Q150?(12*150000)/1e6:1.32;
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
            if(t==a[2]||t==a[3]||t==a[4])j->lock[i]=36;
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
        Board *q=&j->board[u];q->alive=6;
        for(int i=0;i<D;i++)q->w[i]=j->lock[i]!=NONE?j->lock[i]:R[u];
        for(int k=0;k<6;k++)q->sc[k].src=u;
    }
    j->alive=24;j->deadline=1024*D;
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


static inline int touch(int i){return net[i].port<0?0:1<<net[i].port;}
static inline int service(JobState *j,Board *q,int i){
    U *v=q->full.v;
    if(j->lock[i]!=NONE){v[LOCKED]++;return 0;}
    v[AOK]++;

    int addr[3],n=step(q->w,i,j->neg,j->lock,addr,j->arm,v),mask=0;
    for(int k=0;k<n;k++)mask|=touch(addr[k]);
    return mask;
}
static inline int noise(JobState *j,Board *q,Action z){
    int mask=0,x=z.kind==4;
    for(int k=0;k<z.kind;k++){
        int i=z.t[k]/12,skip=0,flip=1<<(z.t[k]%12);
        if(j->lock[i]!=NONE)continue;
        if(x){
            for(int t=0;t<k;t++)skip|=z.t[t]/12==i;
            if(skip)continue;
            for(int t=k+1;t<4;t++)if(z.t[t]/12==i)flip|=1<<(z.t[t]%12);
        }
        Word old=q->w[i],next=old^flip;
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
static void stop(JobState *j,Board *q,int k,int why){
    Score *s=&q->sc[k];Stop *f=&s->end;Sig *a=&j->sig;
    f->why=why;f->a=a->a;f->e=a->e;f->f=a->f;f->bursts=a->bursts;f->time=a->clock;
    memcpy(s->raw,q->w,2*D);
    --q->alive;--j->alive;
}
static inline void observe(JobState *j,Board *q,int mask,int kind){
    Sig *a=&j->sig;
    while(mask){
        int w=__builtin_ctz(mask);mask&=mask-1;
        Word *row=q->w+startrow(w);int arm=!!j->arm;
        for(int k=w/2;k<6;k+=2){
            Score *s=q->sc+k;Stop *f=&s->end;if(f->why)continue;
            int n=f->n;assert(n<51);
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
                s->last=a->a;if(f->k==25)stop(j,q,k,CAP);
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
        int mask=z.kind?noise(j,q,z):service(j,q,z.t[0]);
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
static unsigned char buf[640*1024];static int used;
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
            WRITE(s->end);add(s->log,sizeof(Edge)*s->end.n);add(s->raw,2*D);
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
                if(z.kind)assert(!memcmp(z.t,ref[first].t,16));
                for(int t=k-1;t>=0&&jobs[t].cond==j->cond;t--)
                    if(jobs[t].sig.e==j->sig.e)assert(z.t[0]==ref[t].t[0]&&j->sig.actual==jobs[t].sig.actual);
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

static U seedof(int g,int r){return 5310000000000ULL+10000000ULL*g+10000*b+10*r;}
static void gate(void){
    // No event draws. For E and IE only the static damage stream is consumed.
    int failed=0;
    for(int arm=0;arm<3;arm++)for(int wi=0;wi<4;wi++){
        setup(((int[]){6,10,14,18})[wi]);
        int last=b==18?14:3;
        for(int test=0;test<=last;test++)for(int dir=0;dir<2;dir++){
            int fault=test>=7?((test-7)%2?IE:ER):S;
            JobState *j=jobs;
            init(j,arm,fault,seedof(2,test>=7?(test-7)/2:0));
            for(int i=0;i<D;i++){
                int g=net[i].cell;
                if(test==3&&g==0)j->lock[i]=36;
                if(test==4&&g<3)j->lock[i]=36;
                if(test==5||test==6){
                    if(g==135||g==111||g==247)j->lock[i]=36;
                    if(test==6&&g==91)j->lock[i]=1691;
                }
                if(j->lock[i]!=NONE)for(int u=0;u<4;u++)j->board[u].w[i]=j->lock[i];
            }
            for(int u=0;u<4;u++){
                Board *q=&j->board[u];
                if(test==1)q->w[5*C+b/2]=36;
                if(test==2)for(int y=0;y<3;y++)q->w[3*C+y]=36;
                int good=1,active=0;
                j->sig.a=j->sig.e=0;
                for(int sweep=0;sweep<8;sweep++){
                    int changed=0;
                    for(int x=0;x<14*b;x++)for(int z=0;z<b;z++){
                        int i=x*b+(dir?b-1-z:z);
                        j->sig.a++;j->sig.e++;
                        int addr[3];if(j->lock[i]!=NONE)continue;
                        int n=step(q->w,i,0,j->lock,addr,arm,q->full.v),mask=0;
                        for(int k=0;k<n;k++)mask|=touch(addr[k]);
                        changed+=n;
                        if(mask)observe(j,q,mask,0);
                    }
                    active+=!!changed;
                    int h=u;
                    for(int l=0;l<=sweep;l++)h=((int[]){2,2,3,1})[h];
                    Word expected=R[h+4*((sweep+1)%2)];
                    for(int i=0;i<D;i++)if(q->w[i]!=(j->lock[i]==NONE?expected:j->lock[i]))good=0;
                    for(int k=2;k<6;k++){
                        Score *s=&q->sc[k];if(s->end.why||s->end.n!=2*(sweep+1)||s->end.k!=sweep)good=0;
                    }
                }
                if(active!=8)good=0;
                printf("%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n",arm,b,test,dir,u,good,active,
                    q->sc[2].end.k,q->sc[3].end.k,q->sc[4].end.k,q->sc[5].end.k);
                failed+=!good&&arm!=0;
            }
        }
    }
    if(failed)exit(3);
}
int main(int argc,char **argv){
    assert(sizeof(Sig)==104&&sizeof(Edge)==112&&sizeof(Stop)==56);
    if(argc==2&&!strcmp(argv[1],"gate")){gate();return 0;}
    int g,width,r;
    while(scanf("%d %d %d",&g,&width,&r)==3){
        setup(width);assert(r>=0&&r<4&&g>=0&&g<6);
        assert(b==18||g==5||(g==0&&b!=6));
        int first[]={S,X,ER,W2,W3,NB},n=0;
        for(int c=first[g];c<=first[g]+(g>=2);c++)
            for(int k=0;k<3;k++)init(jobs+n++,k,c,seedof(g,r));
        block(n);
    }
    return 0;
}

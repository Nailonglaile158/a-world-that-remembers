#include "atom.h"
#include <stdio.h>
enum {MAX=4536, LOG=8192};
typedef struct {int p[7],u[7],h[2],g;} Wire;
typedef struct {int pos,pass,addr,watch,kind,id,left,right,x,y; Word raw[18];} Edge;
typedef struct {int target;Word after;} Commit;
typedef struct {
    int b,d,step,pass,ne,failed,last,at,active,stale;
    int seen[4][4],cnt[4][2],src[4][2],bins[16],locked,same,changed,attempts;
    int ports[MAX],ban[MAX],passwrites,strip;
    Word w[MAX],ref[MAX]; Wire net[MAX]; Edge log[LOG];
} Job;
// Only the acceptance harness owns state. Each library instance runs one fixture.
static Job q;
static int index_at(int col,int y){
    return y<0||y>=q.b?-1:((col+14*q.b)%(14*q.b))*q.b+y;
}
void init_gate(int b,int input,const Word *board,const int *lock,int strip){
    memset(&q,0,sizeof q);
    q.b=b;q.d=b*b*14;q.strip=strip;
    assert(q.d<=MAX);
    int layer[]={0,7,3,10};
    for(int i=0;i<q.d;i++){
        Wire *z=&q.net[i];int c=i/b,y=i%b;
        for(int k=0;k<7;k++){
            z->p[k]=index_at(c-1,y+k-3);z->u[k]=index_at(c-2,y+k-3);
        }
        z->h[0]=index_at(c,y-2);z->h[1]=index_at(c,y+2);
        z->g=!c;
        q.ports[i]=-1;
        for(int j=0;j<4;j++)if(c==layer[j]*b)q.ports[i]=j;
        q.w[i]=q.ref[i]=board[i];q.ban[i]=lock[i];
    }
    for(int j=0;j<4;j++){
        q.seen[0][j]=input;
        q.src[j][0]=q.src[j][1]=input;
    }
}
const int *wire(int i){return (const int*)&q.net[i];}
const int *status(void){return (const int*)&q;}
const Word *words(void){return q.w;}
const Edge *edges(void){return q.log;}
void safe_state(int *out){
    memcpy(out,q.seen,12*sizeof(int)); // physical, m, d
    for(int t=0;t<3;t++)for(int j=0;j<2;j++){
        * (out+12+4*t+2*j)=q.cnt[t][j]%2;
        * (out+13+4*t+2*j)=q.src[t][j];
    }
}
static inline Word readpin(const Word *w,int i){return i<0?NONE:w[i];}
static View neighborhood(const Word *w,const Wire *z,int strip){
    View v;
    for(int k=0;k<7;k++){
        v.p[k]=readpin(w,z->p[k]);
        v.u[k]=strip?NONE:readpin(w,z->u[k]);
    }
    for(int j=0;j<2;j++)v.h[j]=strip?NONE:readpin(w,z->h[j]);
    v.gate=z->g;
    return v;
}
static Word slowread(const Word *w,int column,int y){
    if(y<0||y>=q.b)return NONE;
    if(column<0)column+=q.d/q.b;
    return w[column*q.b+y];
}
static View independent(int i){
    int x=i/q.b,y=i%q.b;
    View v;
    for(int d=-3;d<=3;d++){
        v.p[d+3]=slowread(q.ref,x-1,y+d);
        v.u[d+3]=slowread(q.ref,x-2,y+d);
    }
    v.h[0]=slowread(q.ref,x,y-2);v.h[1]=slowread(q.ref,x,y+2);
    v.gate=i<q.b;
    return v;
}
// Independent observation recomputes each distance from the full raw row.
static Edge observe(const Word *a,int t,int j,int prev,int direct){
    Edge e={.id=-2,.kind=t,.watch=j};
    int b=q.b;
    if(t==3){
        int p=1-prev;
        for(int i=0;i<b;i++){
            Word x=a[i];
            if(direct){
                if(!(x&4)&&(x&1)==p){e.left++;e.x+=!!(x&2);}
                if(!(x&32)&&!!(x&8)==p){e.right++;e.y+=!!(x&16);}
            }else{
                if((x&5)==p){e.left++;e.x+=(x>>1)&1;}
                if(((x>>3)&5)==p){e.right++;e.y+=(x>>4)&1;}
            }
        }
        if(e.left*4>=3*b&&e.right*4>=3*b)
            e.id=(2*e.x==e.left||2*e.y==e.right)?-1:p*4+2*(2*e.x>e.left)+(2*e.y>e.right);
        return e;
    }
    int count[8]={0};
    if(!direct){
        for(int i=0;i<b;i++){
            int z=decode_b(a[i]);
            if(z<(t==2?24:8))count[z&7]++;
        }
    }else{
        for(int k=0;k<8;k++)for(int i=0;i<b;i++)
            count[k]+=__builtin_popcount(a[i]^L[k])<=(t==2?2:0);
    }
    for(int k=0;k<8;k++)if(2*count[k]>b&&(t?k/4!=prev:k!=prev)){
        e.id=k;e.left=e.right=count[k];e.x=count[k]*((k/2)&1);e.y=count[k]*(k&1);
    }
    return e;
}
int checkrow(const Word *a,int t,int prev){
    Edge x=observe(a,t,0,prev,0),y=observe(a,t,0,prev,1);
    assert(!memcmp(&x,&y,sizeof x));return x.id;
}
static int watch(int i,int strict){
    int j=q.ports[i];if(j<0)return 0;
    int col=i-i%q.b,wrong=0,id=-2;
    for(int t=0;t<4;t++){
        Edge e=observe(q.w+col,t,j,q.seen[t][j],0);
        Edge r=observe(q.ref+col,t,j,q.seen[t][j],1);
        if(memcmp(&e,&r,sizeof e))return 2;
        if(!t)id=e.id;
        if(strict && t>0 && t<3 && e.id!=id)wrong=3;
        if(e.id==-2)continue;
        e.pass=q.pass;e.addr=i;e.pos=q.step;
        memcpy(e.raw,q.w+col,q.b*2);assert(q.ne<LOG);q.log[q.ne++]=e;
        q.seen[t][j]=t==0?e.id:(t==3?1-q.seen[t][j]:e.id/4);
        int pair=j/2,z=q.cnt[t][pair]++,s=q.src[t][pair];
        if(t<3){
            int next=(s<4)*4+((int[]){2,2,3,1})[s%4];
            if(strict&&((j&1)!=(z&1)||e.id!=next))wrong=4;
            if(j&1)q.src[t][pair]=next;
        }
    }
    return wrong;
}
// Compute from const old pages; the independent commit record is the only write interface.
static Commit propose(int i,const Word *w,View v,int fast){
    Word value=q.strip?no_u(w[i],v,fast):fast?atom_fast(w[i],v):atom(w[i],v);
    return (Commit){q.ban[i]||value==w[i]?-1:i,q.ban[i]?w[i]:value};
}
static int service(int i,int strict){
    q.step++;q.last=i;
    View v=neighborhood(q.w,&q.net[i],q.strip);
    Commit a=propose(i,q.w,v,0),b=propose(i,q.w,v,1);
    Check r=reference(q.ref[i],independent(i),q.strip);
    int c=reason(q.w[i],v,q.strip,1);
    if(a.target!=b.target||a.after!=b.after||c!=reason(q.w[i],v,q.strip,0)||c!=r.why)return 1;
    if(b.target!=-1&&b.target!=i)return 5;
    if(q.ban[i]){q.locked++;return b.target!=-1?6:0;}
    q.bins[c]++;
    if(r.value!=b.after||b.after>=4096)return 7;
    if(b.target<0){q.same++;return q.w[i]!=b.after?8:0;}
    q.attempts++;
    if(exact(b.after)<0&&b.after!=MARK)return 9;
    q.w[b.target]=b.after;q.ref[i]=r.value;q.changed++;q.passwrites++;
    return watch(i,strict);
}
int scan(void){
    int count=0;
    for(int i=0;i<q.d;i++)if(!q.ban[i]){
        View v=neighborhood(q.w,&q.net[i],q.strip);
        Word z=q.strip?no_u(q.w[i],v,1):atom_fast(q.w[i],v);
        count+=z!=q.w[i];
    }
    q.active=count;q.stale=0;
    for(int i=0;i<q.d;i+=q.b){
        int cnt[8]={0};
        for(int j=i;j<i+q.b;j++){int u=exact(q.w[j]);if(u>=0)cnt[u]++;}
        for(int k=0;k<8;k++)if(2*cnt[k]>q.b)
            for(int j=0;j<8;j++)if(k!=j&&k/4==j/4)q.stale+=cnt[j];
    }
    return count;
}
int play(const int *seq,int size,int strict){
    for(int a=0;a<size;a++){
        int i=seq[a];q.at=a;
        if(i==-1){
            if(memcmp(q.w,q.ref,q.d*2))return q.failed=10;
            if(!q.passwrites&&!scan()&&strict)return q.failed=11;
            q.pass++;q.passwrites=0;continue;
        }
        assert(i>=0&&i<q.d);
        int e=service(i,strict);if(e)return q.failed=e;
    }
    return q.failed=memcmp(q.w,q.ref,q.d*2)?10:0;
}


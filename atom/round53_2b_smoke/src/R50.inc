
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

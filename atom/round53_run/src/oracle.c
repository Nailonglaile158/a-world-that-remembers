// Independent recognizer. Use Hamming geometry rather than production table or counters.
#include "atom.h"
static int center(Word z,int *dist){
    if(z==NONE){*dist=13;return -1;}
    for(int k=0;k<8;k++){
        int d=__builtin_popcount(z^L[k]);
        if(d<3){*dist=d;return k;}
    }
    *dist=13;return -1;
}
static Word routed(int k,int gate){
    int a=(k>>1)&1,c=k&1;
    return gate?L[(k<4)*4+2*(1-a*c)+a]:L[k];
}
Check reference(Word old,View v,int strip){
#define RET(x,b) return (Check){x,b}
    int ph[7],live=0,n=0,hard=0,phset=0,uset=0,pm=0,um=0;
    int weights[8]={0},support[8]={0},strong[8]={0},exactvotes[8]={0};
    for(int i=0;i<7;i++){
        Word x=v.p[i],u=v.u[i];
        ph[i]=exact(x);
        if(ph[i]>=0)phset|=1<<ph[i];
        if(exact(u)>=0)uset|=1<<exact(u);
        pm|=x==MARK;um|=u==MARK;
        if(x==NONE)continue;
        n++;if(x==HOLE||x==MARK)continue;
        live++;
        int d,k=center(x,&d);
        if(k<0)continue;
        support[k]++;weights[k]+=4-d;
        strong[k]+=d<=1;exactvotes[k]+=!d;hard+=!d;
    }
    if(!strip){
        if(n==7)for(int side=0;side<2;side++){
            int matches=v.h[side]!=HOLE;
            for(int k=0;k<7;k++){
                int i=side?6-k:k;
                if(k<2)matches&=v.p[i]==HOLE&&v.u[i]==HOLE;
                else matches&=ph[i]>=0;
            }
            if(matches)RET(MARK,EDGE);
        }
        int a=pm&&__builtin_popcount(uset)>1,b=um&&__builtin_popcount(phset)>1;
        if(a||b)RET(old,a?(b?BOTH:CROSS1):CROSS2);
    }
    if(!hard&&live<2)RET(MARK,EMPTY);
    for(int k=0;k<8;k++){
        if(!exactvotes[k]||live-exactvotes[k]>1)continue;
        if(n>live&&hard>exactvotes[k])continue;
        RET(routed(k,v.gate),HARD);
    }
    if(live==hard){
        if(n==live)for(int k=0;k<8;k++)if(exactvotes[k]*2>n){
            int adj=0;
            for(int i=1;i<7;i++)if(ph[i]>=0&&ph[i-1]>=0&&ph[i]!=k&&ph[i-1]!=k)adj=1;
            if(!adj)RET(routed(k,v.gate),FULL);
        }
        RET(old,SPLIT);
    }
    for(int k=0;k<8;k++)if(support[k]>=2&&(n==live||strong[k])){
        int ok=1;for(int i=0;i<8;i++)if(i!=k&&weights[i]>=weights[k])ok=0;
        if(ok)RET(routed(k,v.gate),SOFT);
    }
    RET(old,REFUSE);
#undef RET
}
int test_table(void){
    for(int i=0;i<=4096;i++){int d,k=center(i,&d);assert(decode_b(i)==(k<0?24:8*d+k));}
    return 4097;
}

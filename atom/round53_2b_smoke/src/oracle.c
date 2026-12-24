#include "atom.h"
// Independent direct rule, no packed tables, no fast path.
static Word route(Word z,int g){
    int t=exact(z),a=(t>>1)&1,c=t&1;
    return g?L[(t<4)*4+2*(1-a*c)+a]:z;
}
Check reference(Word old,View v,int strip){
#define RET(word,id) return (Check){(word),(id)}
    Word a[7];int n=0,k=0,pc=0,uc=0,m=0,r=0;
    for(int j=0;j<7;j++){
        Word x=v.p[j],y=v.u[j];
        if(x==NONE)continue;
        n++;
        if(x!=MARK&&x!=HOLE)a[k++]=x;
        if(exact(x)>=0)pc|=1<<exact(x);
        if(exact(y)>=0)uc|=1<<exact(y);
        m|=x==MARK;r|=y==MARK;
    }
    if(!strip){
        if(n==7)for(int side=0;side<2;side++){
            int ok=v.h[side]!=HOLE;
            for(int t=0;t<7;t++){
                int j=side?6-t:t;
                ok&=t<2?(v.p[j]==HOLE&&v.u[j]==HOLE):exact(v.p[j])>=0;
            }
            if(ok)RET(MARK,EDGE);
        }
        int test=m*(__builtin_popcount(uc)>1)+2*r*(__builtin_popcount(pc)>1);
        if(test)RET(old,1+test);
    }
    if(!pc&&k<=1)RET(MARK,EMPTY);

    int exacts=0,F[8]={0},A[8]={0},T[8]={0};
    for(int j=0;j<k;j++){
        exacts+=exact(a[j])>=0;
        for(int z=0;z<8;z++){
            int d=__builtin_popcount(a[j]^L[z]);
            F[z]+=d==0;A[z]+=d<2;T[z]+=d<3;
        }
    }
    for(int z=0;z<8;z++)if(F[z] && k-F[z]<=1 && (n==k||F[z]==exacts))
        RET(route(L[z],v.gate),HARD);
    if(exacts==k){
        if(k==n)for(int z=0;z<8;z++)if(2*F[z]>n){
            int adjacent=0,prev=-20;
            for(int t=0;t<7;t++)if(v.p[t]!=NONE){
                if(v.p[t]!=L[z]){adjacent|=t-prev<=1;prev=t;}
            }
            if(!adjacent)RET(route(L[z],v.gate),FULL);
        }
        RET(old,SPLIT);
    }
    int scores[8];
    for(int i=0;i<8;i++)scores[i]=VERSION==1?T[i]:VERSION==2?T[i]+A[i]:2*T[i]+A[i]+F[i];
    for(int z=0;z<8;z++)if(T[z]>=2&&(n==k||A[z])){
        int good=1;
        for(int y=0;y<8;y++)if(z!=y&&scores[z]<=scores[y])good=0;
        if(good)RET(route(L[z],v.gate),SOFT);
    }
    RET(old,REFUSE);
#undef RET
}

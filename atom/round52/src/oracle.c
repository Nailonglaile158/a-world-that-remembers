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
    int hard=0;
    Word last=NONE;
    for(int j=0;j<k;j++)if(exact(a[j])>=0){last=a[j];hard++;}
    if(hard==n){
        for(int i=0;i<2;i++){
            int other=0;
            for(int j=0;j<k;j++)other+=a[j]!=a[i];
            if(other<=1)RET(route(a[i],v.gate),FULL);
        }
        RET(old,SPLIT);
    }
    if(__builtin_popcount(pc)>1)RET(old,HARDMIX);
    if(pc&&k-hard<=1)RET(route(last,v.gate),HARD);
    for(int z=0;z<8;z++){
        if(pc&&L[z]!=last)continue;
        int weak=0,strong=0,bad=0;
        for(int j=0;j<k;j++){
            int dist=__builtin_popcount(L[z]^a[j]);
            weak+=dist<=2;strong+=dist<=1;
            if(dist>2)for(int y=0;y<8;y++)bad+=__builtin_popcount(L[y]^a[j])<=1;
        }
        if(strong>=2&&weak*3>=2*k&&bad<2)RET(route(L[z],v.gate),SOFT);
    }
    RET(old,REFUSE);
#undef RET
}

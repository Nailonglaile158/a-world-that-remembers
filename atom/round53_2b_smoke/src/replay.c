// Independent B3 endpoint audit. Does not link production code or use its lookup/step.
#include "atom.h"
#include <stdio.h>
#include <stdlib.h>
#include <inttypes.h>
typedef uint64_t U;
static U mix(U x){
    x^=x>>30;x*=UINT64_C(0xbf58476d1ce4e5b9);x^=x>>27;x*=UINT64_C(0x94d049bb133111eb);return x^(x>>31);
}
static double rnd(U *state){
    *state+=UINT64_C(11400714819323198485);return (mix(*state)>>11)/9007199254740992.;
}
static int decode(Word t){
    for(int i=0;i<8;i++)if(__builtin_popcount(t^L[i])<=2)return i;
    return -1;
}
static Word w[4536];
static int b;
static Word at(int col,int y){
    if(y<0||y>=b)return NONE;
    if(col<0)col+=14*b;
    return w[col*b+y];
}
int main(int argc,char**argv){
    assert(argc==8);
    U seed=strtoull(argv[1],0,10);
    b=atoi(argv[2]);int u=atoi(argv[3]),pair=atoi(argv[4]),stop=atoi(argv[5]),slow=atoi(argv[6]),neg=atoi(argv[7]);
    assert(seed/1000000000==5320);
    U bit=mix(seed),site=mix(seed+1),type=mix(seed+2);
    int D=14*b*b,A=0,F=0,prev[]={0,0},n=0;
    int small[4536],large[4536],ns=0,nl=0,alias[4536];
    double p[4536],weight[324],sum=0;
    for(int g=0;g<b*b;g++){
        int y=g%b;
        weight[g]=slow&&(g<b||(slow==2&&(y==0||y==b-1)))?1./3:1.;
        sum+=weight[g];
    }
    for(int i=0;i<D;i++){
        int c=i/b,g=(c/b%2?b-1-c%b:c%b)*b+i%b;
        w[i]=L[u];p[i]=weight[g]*(b*b/sum);alias[i]=i;
        if(p[i]<1)small[ns++]=i;else large[nl++]=i;
    }
    while(ns&&nl){
        int x=small[--ns],z=large[--nl];alias[x]=z;p[z]-=1-p[x];
        if(p[z]<1)small[ns++]=z;else large[nl++]=z;
    }
    while(ns)p[small[--ns]]=1;
    while(nl)p[large[--nl]]=1;
    for(int e=1;e<=stop;e++){
        int i;
        if(rnd(&type)<1.32/2.32){
            int t=(int)((12*D)*rnd(&bit));F++;i=t/12;w[i]^=1<<(t%12);
        }else{
            A++;double a=D*rnd(&site);i=(int)a;if(a-i>=p[i])i=alias[i];
            int col=i/b,y=i%b;
            if(neg&&col){
                Word v=at(col-1,y);int k=decode(v);
                if(v==MARK||v==HOLE)w[i]=MARK;else if(k>=0)w[i]=L[k];
            }else{
                View v;v.gate=!col;
                for(int d=-3;d<=3;d++){v.p[d+3]=at(col-1,y+d);v.u[d+3]=at(col-2,y+d);}
                v.h[0]=at(col,y-2);v.h[1]=at(col,y+2);
                w[i]=reference(w[i],v,0).value;
            }
        }
        for(int z=0;z<2;z++){
            int first=(3*pair+7*z)*b*b;
            if(i<first||i>=first+b)continue;
            int votes[8]={0};
            for(int t=0;t<b;t++){int h=decode(w[first+t]);if(h>=0)votes[h]++;}
            for(int t=(1-prev[z])*4;t<(2-prev[z])*4;t++)if(votes[t]>b/2){
                int a[]={e,A,F,z,t,votes[t]};fwrite(a,4,6,stdout);fwrite(w+first,2,b,stdout);
                prev[z]^=1;n++;break;
            }
        }
    }
    int tail[]={n,A,F};fwrite(tail,4,3,stdout);fwrite(w,2,D,stdout);
}

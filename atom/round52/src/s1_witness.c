// Audit four sealed d endpoints only. Does not link production code or use its lookup/step.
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
int main(void){
    for(int run=0;run<4;run++){
        int neg=run<2,strip=run==3,u=neg?run+1:0,pair=run==0;
        b=neg?6:18;
        U seed=neg?5221060060010ULL:5221000180000ULL;
        U bit=mix(seed),site=mix(seed+1),type=mix(seed+2);
        int D=14*b*b,stop=((int[]){802995,214968,10783965,10783965})[run];
        for(int i=0;i<D;i++)w[i]=L[u];
        int A=0,F=0,prev[]={0,0},n=0,hold=0,edge=0,empty=0,cross=0;
        for(int e=1;e<=stop;e++){
            int i;
            if(rnd(&type)<1.32/2.32){
                int t=(int)((12*D)*rnd(&bit));F++;
                i=t/12;w[i]^=1<<(t%12);
            }else{
                A++;i=(int)(D*rnd(&site));int col=i/b,y=i%b;
                if(neg&&col){
                    Word p=at(col-1,y);int j=decode(p);
                    if(p==MARK||p==HOLE)w[i]=MARK;else if(j>=0)w[i]=L[j];
                }else{
                    View v;v.gate=!col;
                    for(int d=-3;d<=3;d++){v.p[d+3]=at(col-1,y+d);v.u[d+3]=at(col-2,y+d);}
                    v.h[0]=at(col,y-2);v.h[1]=at(col,y+2);
                    Check t=reference(w[i],v,strip);w[i]=t.value;
                    int c=t.why==CROSS1||t.why==CROSS2||t.why==BOTH;
                    hold+=c||t.why==SPLIT||t.why==HARDMIX||t.why==REFUSE;
                    edge+=t.why==EDGE;empty+=t.why==EMPTY;cross+=c;
                }
            }
            // Inspect every affected section including no-op writes, before reading expected edges.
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
        int tail[]={n,A,F,hold,edge,empty,cross};fwrite(tail,4,7,stdout);fwrite(w,2,D,stdout);
    }
}

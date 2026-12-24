// Alternate full-stream B3 recount. Does not link production pool or atom.c.
// All lookup, voter, address generation and observations are independent.
#include "atom.h"
#include <stdio.h>
#include <stdlib.h>
typedef uint64_t U;
static U mix(U a){
    a^=a>>30;a*=UINT64_C(13787848793156543929);
    a^=a>>27;a*=UINT64_C(10723151780598845931);
    return a^(a>>31);
}
static double rnd(U *s){return (mix(*s+=UINT64_C(11400714819323198485))>>11)/9007199254740992.;}
static Word w[4536];
static int b;
static Word readword(int x,int y){
    if(y<0||y>=b)return NONE;
    return w[(x<0?x+14*b:x)*b+y];
}
int main(void){
    int g,ppm,limit,stop[4];
    unsigned long long seed;
    assert(scanf("%d %d %d %llu %d %d %d %d %d",&g,&b,&ppm,&seed,&limit,stop,stop+1,stop+2,stop+3)==9);
    int D=14*b*b;assert(seed==5330000000000ULL+10000000ULL*g+10000*b);
    double weight[324],sum=0,cut[4536],rate=ppm==110000?1.32:12*ppm/1.e6;
    int slow=g==4||g==5,sm[4536],lg[4536],sn=0,ln=0,alias[4536];
    for(int c=0;c<b*b;c++){
        int y=c%b;
        weight[c]=slow&&(c<b||(g==5&&(y==0||y==b-1)))?.2:1;
        sum+=weight[c];
    }
    for(int i=0;i<D;i++){
        int l=i/(b*b),x=i/b%b,cell=(l&1?b-1-x:x)*b+i%b;
        cut[i]=weight[cell]*(b*b/sum);alias[i]=i;
        if(cut[i]<1)sm[sn++]=i;else lg[ln++]=i;
    }
    while(sn&&ln){
        int i=sm[--sn],j=lg[--ln];alias[i]=j;
        cut[j]-=1-cut[i];if(cut[j]<1)sm[sn++]=j;else lg[ln++]=j;
    }
    while(sn)cut[sm[--sn]]=1;
    while(ln)cut[lg[--ln]]=1;
    U bit=mix(seed),act=mix(seed+1),kind=mix(seed+2);
    int A=0,F=0,prev[4][2]={{0}},holds=0;
    for(int e=1;e<=limit;e++){
        int i;
        if(rnd(&kind)<rate/(1+rate)){
            int t=rnd(&bit)*(12*D);F++;i=t/12;w[i]^=1<<(t%12);
        }else{
            A++;double f=rnd(&act)*D;
            i=(int)f;if(f-i>=cut[i])i=alias[i];
            View v;int x=i/b,y=i%b;v.gate=x==0;
            for(int j=-3;j<=3;j++){
                v.p[3+j]=readword(x-1,y+j);v.u[3+j]=readword(x-2,y+j);
            }
            v.h[0]=readword(x,y-2);v.h[1]=readword(x,y+2);
            Check t=reference(w[i],v,0);
            holds+=(t.why>=CROSS1&&t.why<=BOTH)||t.why==SPLIT||t.why==REFUSE;
            w[i]=t.value;
        }
        if(i%(b*b)<b){
            int layer=i/(b*b);
            int p=layer==0||layer==7?0:layer==3||layer==10?1:-1;
            if(p>=0)for(int k=p;k<4;k+=2)if(e<=stop[k]){
                int z=layer>=7,phase=1-prev[k][z];
                for(int j=phase*4;j<phase*4+4;j++){
                    int n=0;
                    for(int a=0;a<b;a++)n+=__builtin_popcount(w[layer*b*b+a]^L[j])<=(k<2?0:2);
                    if(n>b/2){
                        int edge[]={k,e,A,F,z,j,n};fwrite(edge,4,7,stdout);fwrite(w+layer*b*b,2,b,stdout);
                        prev[k][z]=phase;break;
                    }
                }
            }
        }
        for(int k=0;k<4;k++)if(stop[k]==e){
            int final[]={k+4,e,A,F,holds,0,0};fwrite(final,4,7,stdout);fwrite(w,2,D,stdout);
        }
    }
}

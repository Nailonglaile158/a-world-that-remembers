// Standalone audit program: no atom.c or production lookup. Audit streams for
// every job and optionally play input 00 against the direct-distance oracle.
#include "atom.h"
#include <math.h>
#include <stdio.h>
typedef uint64_t U;
static U mix(U a){
    a^=a>>30;a*=UINT64_C(13787848793156543929);
    a^=a>>27;a*=UINT64_C(10723151780598845931);
    return a^(a>>31);
}
static U bits(U *s){return mix(*s+=UINT64_C(11400714819323198485))>>11;}
static double rnd(U *s){return bits(s)/9007199254740992.;}
static int b,d;
static Word w[4536],locked[4536];
static Word readword(int x,int y){
    if(y<0||y>=b)return NONE;
    return w[(x<0?x+14*b:x)*b+y];
}
static int cell(int i){
    int x=i/b%b;
    return ((i/(b*b))%2?b-1-x:x)*b+i%b;
}
static int prev[6][2],cap,alive[6]={1,1,1,1,1,1},src[6];
static U last[6],num[6],K[6],A,F,E,bursts,refused;
static double now;
static void record(int k,int why,int row,int z,int q,int x,int y,int l,int r,int out){
    U data[]={k,E,A,F,bursts,K[k],why,z,q,x,y,l,r,out,refused};
    fwrite(data,8,15,stdout);fwrite(&now,8,1,stdout);
    if(why){alive[k]=0;fwrite(w,2,d,stdout);}
    else fwrite(w+row,2,b,stdout);
}
static void check(int t){
    int z=t&1,row=(3*(t/2)+7*z)*b*b;
    for(int k=t/2;k<6;k+=2)if(alive[k]){
        int q=!prev[k][z],x=0,y=0,l=0,r=0,out=-1;
        if(k<2){
            for(int i=0;i<b;i++){
                Word h=w[row+i];
                if(!(h&4)&&(h&1)==q){x+=!!(h&2);l++;}
                if(!(h&32)&&!!(h&8)==q){y+=!!(h&16);r++;}
            }
            if(l*4<b*3||r*4<b*3)continue;
            if(2*x!=l&&2*y!=r)out=2*(x*2>l)+(y*2>r);
        }else{
            for(int j=0;j<4;j++){
                int n=0;for(int i=0;i<b;i++)n+=__builtin_popcount(w[row+i]^L[4*q+j])<=(k<4?0:2);
                if(n>b/2){l=r=n;out=j;x=n*(j>>1);y=n*(j&1);break;}
            }
            if(out<0)continue;
        }
        record(k,0,row,z,q,x,y,l,r,out);
        prev[k][z]=q;
        int want=2*(1-((src[k]&3)==3))+(src[k]>>1);
        int why=z!=num[k]%2?1:out<0?2:out!=want?3:0;
        if(!why){
            last[k]=A;
            if(z)src[k]=want;else if(num[k]&&++K[k]==cap)why=4;
        }
        num[k]++;
        if(why)record(k,why,0,0,0,0,0,0,0,0);
    }
}
static int apply(int i,int mask,int neg){
    if(locked[i]!=NONE)return 0;
    Word old=w[i];
    if(mask)w[i]^=mask;
    else{
        View a;int c=i/b,y=i%b;a.gate=!c;
        for(int r=-3;r<=3;r++){
            a.p[3+r]=readword(c-1,y+r);a.u[3+r]=readword(c-2,y+r);
        }
        a.h[0]=readword(c,y-2);a.h[1]=readword(c,y+2);
        if(neg&&(c||neg==3)){
            Word x=a.p[3];
            if(x==MARK||x==HOLE)w[i]=MARK;
            else{
                int j=0;while(j<8&&__builtin_popcount(x^L[j])>(neg==2?0:2))j++;
                if(j<8)w[i]=c?L[j]:L[(j<4)*4+2*((j&3)!=3)+((j>>1)&1)];
                else refused++;
            }
        }else{
            Check z=reference(old,a,0);w[i]=z.value;
            refused+=(z.why>=CROSS1&&z.why<=BOTH)||z.why==SPLIT||z.why==REFUSE;
        }
    }
    if(w[i]==old||i%(b*b)>=b)return 0;
    int l=i/(b*b);
    return l==0?1:l==7?2:l==3?4:l==10?8:0;
}
int main(void){
    U header[10],targets[64];
    assert(fread(header,8,10,stdin)==10);
    U seed=header[0],limit=header[1],end=header[2];
    b=header[3];int ppm=header[4],x=header[5],slow=header[6],strength=header[7],neg=header[8],nc=header[9];
    assert(seed/1000000000==5442&&nc<=64&&fread(targets,8,nc,stdin)==nc);
    d=b*b*14;cap=seed/10000000%10==7?100:25;
    assert(fread(locked,2,d,stdin)==d);
    double wt[324],sum=0,cut[4536],noise=x?.66:ppm==110000?1.32:12*ppm/1.e6,rate=x?1.825:ppm==110000?2.32:5.8;
    int sm[4536],lg[4536],sn=0,ln=0,alias[4536];
    for(int c=0;c<b*b;c++){
        int y=c%b;
        wt[c]=slow&&(c<b||(slow==2&&(y==0||y==b-1)))?1./strength:1;
        sum+=wt[c];
    }
    for(int i=0;i<d;i++){
        w[i]=locked[i]==NONE?0:locked[i];
        cut[i]=wt[cell(i)]*(b*b/sum);alias[i]=i;
        if(cut[i]<1)sm[sn++]=i;else lg[ln++]=i;
    }
    while(sn&&ln){
        int i=sm[--sn],j=lg[--ln];alias[i]=j;
        cut[j]-=1-cut[i];if(cut[j]<1)sm[sn++]=j;else lg[ln++]=j;
    }
    while(sn)cut[sm[--sn]]=1;
    while(ln)cut[lg[--ln]]=1;
    U r[5],raw=0,actual=0,attempt[324]={0},flips[324]={0},lastA[324]={0},gap[324]={0},locks=0;
    for(int i=0;i<5;i++)r[i]=mix(seed+i);
    int pos=0;
    for(E=1;E<=limit;E++){
        U t=bits(r+3),h=bits(r+2),base=0;double p=h*0x1p-53;
        now-=log1p(-(t*0x1p-53))/(rate*d);
        int kind=0,i=0,mask=0;
        if(p<noise/rate){
            kind=1;F++;base=rnd(r)*(12*d); // use same floor of U*(12D)
            flips[cell(base/12)]++;
            if(E<=end)mask=apply(base/12,1<<(base%12),0);
        }else if(x&&p<.825/1.825){
            bursts++;F+=4;int g=rnd(r+4)*(b*b),a[4];flips[g]+=4;
            while(kind<4){
                int y=rnd(r+4)*168,l=y/12,j=12*((l*b+(l%2?b-1-g/b:g/b))*b+g%b)+y%12;
                int m=0;while(m<kind&&a[m]!=j)m++;
                if(m==kind){
                    a[kind++]=j;base=65537*base+j;
                    if(E<=end)mask|=apply(j/12,1<<(j%12),0);
                }
            }
        }else{
            A++;base=bits(r+1);double f=(base*0x1p-53)*d;
            i=f;if(f-i>=cut[i])i=alias[i];
            int g=cell(i);attempt[g]++;
            if(gap[g]<A-1-lastA[g])gap[g]=A-1-lastA[g];
            lastA[g]=A;locks+=locked[i]!=NONE;
            if(E<=end)mask=apply(i,0,neg);
        }
        U key=t^(h<<7)^((U)kind<<60);
        raw=(raw^key^base)*UINT64_C(1099511628211);
        actual=(actual+key+(kind?base:i))*UINT64_C(11400714819323198485);
        if(E<=end){
            for(int j=0;j<4;j++)if(mask&(1<<j))check(j);
            if(!kind)for(int k=0;k<6;k++)if(alive[k]&&A-last[k]>=1024ULL*d)record(k,5,0,0,0,0,0,0,0,0);
        }
        if(E==targets[pos]){
            U a[]={E,A,F,bursts,r[0],r[1],r[2],r[3],r[4],raw,actual,locks};
            fwrite(a,8,12,stderr);fwrite(&now,8,1,stderr);
            for(int g=0;g<b*b;g++){
                U v[]={attempt[g],flips[g],gap[g]>A-lastA[g]?gap[g]:A-lastA[g]};
                fwrite(v,8,3,stderr);
            }
            pos++;
        }
    }
    assert(pos==nc);
}
// Satisfy oracle.c's optional table test without linking any production tables.
int decode_b(Word x){
    if(x<4096)for(int k=0;k<8;k++){
        int d=__builtin_popcount(x^L[k]);if(d<=2)return 8*d+k;
    }
    return 24;
}

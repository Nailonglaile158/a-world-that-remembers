#include "atom.h"
// Table generated once before compilation, no mutable storage. 8*distance+index or 24.
static const unsigned char dec[4097]={
#include "balls.inc"
24};
int decode_b(Word w){return dec[w];}
static inline int mixed(const Word x[7]){
    int seen=0;
    for(int i=0;i<7;i++) if(dec[x[i]]<8)seen|=1<<dec[x[i]];
    return !!(seen&(seen-1));
}
static inline int has(const Word x[7],Word w){
    for(int i=0;i<7;i++)if(x[i]==w)return 1;
    return 0;
}
static inline Word out(int j,int g){
    const int m[8]={6,6,7,5,2,2,3,1};
    return L[g?m[j]:j];
}
// Private classification by value. Public board-visible output is a single Word.
static inline Check classify(Word old,View a,int strip,int fast,int version){
#define DONE(x,y) return (Check){(x),(y)}
    int n=0;Word mid=a.p[3];
    if(fast && dec[mid]<8 && old==out(dec[mid],a.gate)){
        int j=0;
        while(j<7 && (a.p[j]==NONE||a.p[j]==mid))j++;
        if(j==7)DONE(old,version?HARD:FULL);
    }
    if(!strip){
        if(a.p[0]!=NONE && a.p[6]!=NONE){
            for(int d=-1;d<=1;d+=2){
                int i=3+2*d,j=i+d;
                if(a.p[i]!=HOLE||a.p[j]!=HOLE||a.u[i]!=HOLE||a.u[j]!=HOLE||
                   a.h[d>0]==HOLE)continue;
                int k=-3;while(k<=1 && dec[a.p[3+k*d]]<8)k++;
                if(k==2)DONE(MARK,EDGE);
            }
        }
        int c=has(a.p,MARK)&&mixed(a.u),b=has(a.u,MARK)&&mixed(a.p);
        if(c||b)DONE(old,c?(b?BOTH:CROSS1):CROSS2);
    }

    // v1 used only as a matched diagnostic.
    if(version==0){
    int h[8]={0},s[8]={0},w[8]={0};
    int total=0,nh=0,ns=0,kind=0,key=0;
    for(int i=0;i<7;i++){
        Word z=a.p[i];if(z==NONE)continue;
        n++;
        if(z==HOLE||z==MARK)continue;
        total++;
        int r=dec[z],j=r&7;
        if(r<8){nh++;kind+=!h[j]++;key=j;}
        if(r<16){s[j]++;ns++;}
        else if(r<24)w[j]++;
    }
    if(!nh&&total<=1)DONE(MARK,EMPTY);
    if(nh==n){
        for(int j=0;j<8;j++)if(h[j]>=n-1)DONE(out(j,a.gate),FULL);
        DONE(old,SPLIT);
    }
    if(kind>1)DONE(old,HARDMIX);
    if(nh&&nh>=total-1)DONE(out(key,a.gate),HARD);
    for(int j=0;j<8;j++)
        if((!nh||h[j])&&s[j]>=2&&3*(s[j]+w[j])>=2*total&&ns-s[j]<=1)
            DONE(out(j,a.gate),SOFT);
    DONE(old,REFUSE);

    }
    int hard[8]={0},count[8]={0},near[8]={0},nh=0,t=0;
    for(int i=0;i<7;i++){
        Word z=a.p[i];if(z==NONE)continue;
        n++;if(z==HOLE||z==MARK)continue;t++;
        int d=dec[z],j=d&7;
        if(d<8){hard[j]++;nh++;}
        if(d<16)near[j]++;
        if(d<24)count[j]++;
    }
    if(!nh&&t<=1)DONE(MARK,EMPTY);
    // Lossless support and IE: one raw non-code must not defeat all true hard parents.
    for(int j=0;j<8;j++)if(hard[j]&&hard[j]>=t-1 && (nh==hard[j] || n==t))
        DONE(out(j,a.gate),HARD);
    if(nh==t && n!=t)DONE(old,SPLIT);
    if(nh==n){
        // Fully exact split: preserve a contiguous dissenting pair.
        // Scattered dissent is tolerated without the witness.
        for(int j=0;j<8;j++)if(2*hard[j]>n){
            int seen=0;
            for(int i=0;i<7;i++)if(a.p[i]!=NONE){
                seen|=(a.p[i]!=L[j])<<i;
            }
            if(!(seen&(seen>>1)))DONE(out(j,a.gate),FULL);
        }
        DONE(old,SPLIT);
    }
    int win=-1,top=0,tie=0;
    for(int j=0;j<8;j++){
        int value=version==1?count[j]:version==2?count[j]+near[j]:2*count[j]+near[j]+hard[j];
        if(value>top){top=value;tie=0;win=j;}
        else if(value==top)tie=1;
    }
    if(tie||win<0||count[win]<2||(n!=t && !near[win]))DONE(old,REFUSE);
    DONE(out(win,a.gate),SOFT);
#undef DONE
}
Word atom(Word old,View v){return classify(old,v,0,0,VERSION).value;}
Word atom_fast(Word old,View v){return classify(old,v,0,1,VERSION).value;}
Word no_u(Word old,View v,int quick){return classify(old,v,1,quick,VERSION).value;}
int reason(Word old,View v,int strip,int quick){return classify(old,v,strip,quick,VERSION).why;}
Word negative(Word old,Word p,int tight){
    if(p==HOLE||p==MARK)return MARK;
    return dec[p]<(tight?8:24)?L[dec[p]&7]:old;
}

Word vote(Word old,View a,int version){return classify(old,a,0,1,version).value;}
int branch(Word old,View a,int version){return classify(old,a,0,1,version).why;}

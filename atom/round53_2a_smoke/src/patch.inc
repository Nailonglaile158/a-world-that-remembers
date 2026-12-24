
// Appended after the unaltered 3,797-byte KERNEL. No trial or lock inputs to rescue.
// A1: drop exact holes but never pack physical distances or change the pin permit mask.
static inline int phase(Word x){return (x&4)?((x>>3)&1):(x&1);}
static int rescue(Word *w,int i,Pins t,int *fix,int *accepted){
    Word *p=w+t.first;
    int alive=0,ones=0;
    for(int k=0;k<t.n;k++)if(p[k]!=36){
        alive|=1<<k;if(phase(p[k]))ones|=1<<k;
    }
    int n=__builtin_popcount(alive),h=__builtin_popcount(ones);
    if(2*h==n)return -1;
    int q=2*h>n,same=q?ones:(alive^ones),odd=alive^same;
    if(odd&((odd>>1)|(odd>>2)))return -1;
    int m=__builtin_popcount(same),score[4]={0};
    for(int k=0;k<t.n;k++)if(same>>k&1){
        if(m==1&&decode[p[k]]>=36)return -1;
        for(int a=0;a<4;a++)score[a]+=cost[p[k]][a];
    }
    int best=0;
    for(int a=1;a<4;a++)if(score[a]<score[best])best=a;
    for(int a=0;a<4;a++)if(a!=best&&score[a]==score[best])return -1;
    if(m>1&&score[best]>=(m==2?5:5*m-8))return -1;
    int bad=0;
    for(int k=0;k<t.n;k++)if(same>>k&1){
        const Byte *d=cost[p[k]];
        for(int a=0;a<4;a++)if(d[a]+2<d[best])bad|=1<<k;
    }
    if(bad&((bad>>1)|(bad>>2)))return -1;
    *accepted=1;
    int v=9*q+2*(best/2)+16*(best%2);
    Word target=canon[v],next=t.west?west[v]:target;
    int use=0;
    // Repair dissent only on an edge corroborated by both old child phase bits.
    if(((w[i]&1)==((w[i]>>3)&1))&&((w[i]^next)&1))use=odd&t.allowed;
    if(use){
        for(int a=0;a<2&&use;a++){
            int k=__builtin_ctz(use);use&=use-1;
            fix[a]=t.first+k;p[k]=target;
        }
    }else{
        for(int k=t.mid-1;k<=t.mid+1;k++)
            if(k>=0&&k<t.n&&(same>>k&1)&&p[k]!=target){
                fix[0]=t.first+k;p[k]=target;break;
            }
    }
    if(next==w[i])return -1;
    w[i]=next;return i;
}
// Frozen R, A1 or A2. Counter writes are diagnostics only.
void prepareR(int width){
    static int done;
    if(!done){gates();done=1;}
    if(B==width)return;
    if(B){free(nbr);free(port);for(int k=0;k<4;k++)free(board[k]);}
    B=width;layout(0,65536);
}
int rclass(int w){return decode[w];}
int rball(int w){
    if((w&36)||((w^(w>>3))&1))return 24;
    for(int a=0;a<4;a++)if(cost[w][a]<=2)return 8*cost[w][a]+4*(w&1)+a;
    return 24;
}
int step(Word *w,int i,int neg,const Word *locks,int *addr,int arm,U *counts){
    Pins t=nbr[i];int n=0;
    if(neg&&!t.west){
        Word p=w[t.first+t.mid],x=w[i];
        if(p&36)x|=36;
        else if(neg==2){if(decode[p]<36)x=p;}
        else if(!((p^(p>>3))&1)){
            for(int h=0;h<4;h++)if(cost[p][h]<=2){x=canon[9*(p&1)+2*(h>>1)+16*(h&1)];break;}
        }
        if(x!=w[i]){w[i]=x;addr[n++]=i;}
        return n;
    }
    int hole=0,empty=0,illegal=0;
    for(int k=0;k<t.n;k++){
        Word p=w[t.first+k];hole|=p==36;empty|=(p&36)==36;illegal|=decode[p]==63;
    }
    counts[2]+=hole;counts[3]+=hole&&illegal;counts[4]+=empty;
    int fix[2]={-1,-1},accepted=0,res;
    if(arm&&hole){
        res=rescue(w,i,t,fix,&accepted);
        counts[5]+=accepted;counts[6]+=accepted&&illegal;
    }else res=change(w,i,fix);
    // A2 uses a previously unused commit slot. Read no repaired pin as fresh evidence.
    if(arm==2&&fix[0]>=0&&fix[1]<0){
        Word tgt=w[fix[0]];
        for(int k=t.mid-1;k<=t.mid+1;k++){
            int h=t.first+k;if(k<0||k>=t.n||h==fix[0])continue;
            Word x=w[h];
            if(x!=36&&x!=tgt&&!((x^tgt)&9)&&__builtin_popcount((x^tgt)&4050)<=2){
                fix[1]=h;w[h]=tgt;counts[7]++;break;
            }
        }
    }
    if(res>=0){addr[n++]=i;counts[8]++;}
    // External fault mask, after the entire plan. No readout observes a transient.
    for(int k=0;k<2;k++){
        int a=fix[k];if(a<0)continue;
        if(locks[a]!=4096){w[a]=locks[a];counts[9]++;}
        else {addr[n++]=a;counts[10]++;}
    }
    assert(n<=3);
    counts[11]+=hole&&n;counts[12]+=hole&&illegal&&n;
    return n;
}

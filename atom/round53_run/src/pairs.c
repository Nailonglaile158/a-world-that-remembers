#include "atom.h"
// Both active slots use the real gate type. Map entries: -1 absent,
// 0/1 active, >=2 unique outside slots. Reverse order is tested separately.
typedef unsigned long long Count;
static View make(const int *s,const Word *x){
    View v;
    for(int j=0;j<7;j++){
        v.p[j]=s[j]<0?NONE:x[s[j]];
        v.u[j]=s[7+j]<0?NONE:x[s[7+j]];
    }
    for(int j=0;j<2;j++)v.h[j]=s[14+j]<0?NONE:x[s[14+j]];
    v.gate=s[16];return v;
}
static const Word letters[15]={0,0x3d2,0xc33,0xfe1,0xcdc,0xf0e,0xef,0x33d,HOLE,MARK,1,3,7,0xcb,0x3d3};
static View reflect(View a){
    View b=a;
    for(int j=0;j<7;j++){b.p[j]=a.p[6-j];b.u[j]=a.u[6-j];}
    b.h[0]=a.h[1];b.h[1]=a.h[0];return b;
}
static void checkpair(const int *w,Word *x,int first,Count *stats){
    // In two rounds both E indicators stabilize. Dependency then is a DAG.
    int quiet=0;stats[0]++;
    for(int step=0;step<64;step++){
        int i=first^(step%2);
        View v=make(w+i*17,x);
        Word a=x[i],y=atom_fast(a,v);
        assert(y==atom(a,reflect(v))&&atom(y,v)==y);
        assert(y==a||y==MARK||exact(y)>=0);
        if(y!=a&&y!=MARK){
            Word parent=no_u(a,v,0);
            assert(y==parent);
        }
        assert(y==reference(a,v,0).value);
        x[i]=y;stats[1]++;
        if(y!=a){quiet=0;stats[2]++;}else quiet++;
        if(quiet==2){
            if(stats[3]<step+1)stats[3]=step+1;
            return;
        }
    }
    assert(0 && "feedback loop or no convergence");
}
static void background(const int *w,Word *x,Count *stats){
    for(int i=0;i<15;i++)for(int j=0;j<15;j++)for(int f=0;f<2;f++){
        x[0]=letters[i];x[1]=letters[j];checkpair(w,x,f,stats);
    }
}
void pairs(const int *w,int n,const int *ys,const int *xs,Count *stats){
    Word x[36];
    for(int i=0;i<8;i++){
        for(int k=2;k<n;k++)x[k]=letters[i];
        background(w,x,stats);
        for(int k=2;k<n;k++){
            for(int j=8;j<15;j++){x[k]=letters[j];background(w,x,stats);}
            x[k]=letters[i];
        }
        for(int j=0;j<8;j++)for(int axis=0;axis<2;axis++){
            for(int k=2;k<n;k++)x[k]=letters[(axis?xs:ys)[k]>0?j:i];
            background(w,x,stats);
        }
    }
}
void special(const int *w,const Word *v,Count *stats){
    for(int f=0;f<2;f++){Word x[36];memcpy(x,v,sizeof x);checkpair(w,x,f,stats);}
}


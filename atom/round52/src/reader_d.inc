// Gate R only: additional reader observes archived physical words. No new seeds.
#include <time.h>
static unsigned char ball[4096];
static int profile,independent;
static long long calls,dreads;
static clock_t observer_ticks;
static int d_look(const W *row,int z,int *prev,Event *e,int slow){
    int q=1-prev[z],count[4]={0};
    if(!slow){
        for(int i=0;i<B;i++){
            int h=ball[row[i]];
            if(h/4==q)count[h%4]++;
        }
    }else{
        for(int k=0;k<4;k++)for(int i=0;i<B;i++){
            int diff=row[i]^(base[k]+9*q);
            if(!(diff&45)&&__builtin_popcount(diff)<=2)count[k]++;
        }
    }
    int d=0;while(d<4 && 2*count[d]<=B)d++;
    if(d==4)return 0;
    prev[z]=q;e->z=z;e->q=q;e->out=d;
    e->l=e->r=count[d];e->x=d/2*count[d];e->y=d%2*count[d];
    memcpy(e->raw,row,B*sizeof(W));return 1;
}
static int dual_emit(const W *row,int z,int *prev,Event *e,int mode){
    if(mode!=2)return emit(row,z,prev,e,mode);
    dreads++;
    if(!independent)return d_look(row,z,prev,e,0);
    int other[2]={prev[0],prev[1]};Event raw={0};
    int ref=d_look(row,z,other,&raw,1);
    int result=d_look(row,z,prev,e,0);
    assert(ref==result && !memcmp(other,prev,sizeof other));
    if(result){
        assert(raw.z==e->z && raw.q==e->q && raw.out==e->out);
        assert(raw.l==e->l && raw.r==e->r && raw.x==e->x && raw.y==e->y);
        assert(!memcmp(raw.raw,e->raw,2*B));
    }
    return result;
}


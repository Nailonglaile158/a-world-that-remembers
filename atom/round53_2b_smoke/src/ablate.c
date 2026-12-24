// Fixed-horizon causal exploration. All boards receive exactly one common S event at each step.
#define main production_main
#include "worker.c"
#undef main
typedef struct {U ok,hold,mix,split,ref,w43,w52,g43,g52;} ACount;
static Word variant(Word old, View a, int arm, ACount *v){
    int oldlaw=arm<2, ver=oldlaw?0:3;
    int why=branch(old,a,ver);Word z=vote(old,a,ver);
    int near[8]={0},cnt[8]={0},hard[8]={0},nh=0,ns=0,n=0,total=0,seen=0,mask=0,side=0;
    for(int k=0;k<7;k++){
        Word x=a.p[k];if(x==NONE)continue;n++;if(x==HOLE||x==MARK)continue;total++;
        int t=decode_b(x),j=t&7;
        if(t<8){hard[j]++;nh++;mask|=1<<j;}
        if(t<16){near[j]++;ns++;}
        if(t<24){cnt[j]++;seen|=1<<j;side+=(j>=4);}
    }
    // Remove the blanket conflict veto, keeping the old anchor and threshold.
    // "all but one hard" checked per winner, never last-pin tie-breaking.
    if(arm==1&&why==HARDMIX){
        why=REFUSE;
        for(int j=0;j<8;j++)if(hard[j] && ((total>2&&hard[j]>=total-1)||
             (near[j]>=2 && 3*cnt[j]>=2*total && ns-near[j]<=1))){
            z=L[a.gate?((int[]){6,6,7,5,2,2,3,1})[j]:j];why=SOFT;break;
        }
    }
    if(arm==2&&nh<n && (mask&(mask-1)) && (why==SOFT||why==HARD)){
        z=old;why=HARDMIX;
    }
    int hold=why==SPLIT||why==REFUSE||why==HARDMIX||why==CROSS1||why==CROSS2||why==BOTH;
    v->ok++;v->hold+=hold;v->mix+=why==HARDMIX;v->split+=why==SPLIT;v->ref+=why==REFUSE;
    if(total==7&&__builtin_popcount(seen)==2 && side>0 && side<7){
        int ballots=0;for(int j=0;j<8;j++)ballots+=cnt[j];
        if(ballots==7){
            if(side==3||side==4){v->w43++;v->g43+=!hold;}
            if(side==2||side==5){v->w52++;v->g52+=!hold;}
        }
    }
    return z;
}
int main(void){
    setup(18);
    puts("seed,input,model,T,AOK,hold,mix,split,ref,w43,w52,set43,set52,exact,ball,reach");
    for(int r=0;r<4;r++){
        U seed=5320300180000ULL+10*r;
        ACount counts[4][4]={0};
        for(int k=0;k<4;k++)init(jobs+k,1,S,seed);
        JobState *j=jobs;
        while(j->sig.a<256*D){
            Action action=advance(j);
            for(int k=0;k<4;k++)for(int u=0;u<4;u++){
                Board *q=jobs[k].board+u;
                int i=action.t[0];
                if(action.kind){q->w[i/12]^=1<<(i%12);continue;}
                ACount *v=&counts[k][u];
                q->w[i]=variant(q->w[i],loadview(q->w,net+i,0),k,v);
                if(j->sig.a==((U)D<<(2*q->level))){
                    frame(j,q,u);Frame *f=q->fr+q->level-1;
                    printf("%llu,%d,%s,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu\n",
                    seed,u,((char*[]){"V1","openMix","B3plusMix","B3"})[k],j->sig.a/D,v->ok,v->hold,v->mix,v->split,v->ref,v->w43,v->w52,v->g43,v->g52,f->exact,f->ball,f->newmax);
                }
            }
        }
    }
}

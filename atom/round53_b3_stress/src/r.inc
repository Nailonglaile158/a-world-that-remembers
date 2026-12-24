// This file is concatenated AFTER the locked prefix. Only this unit sees R globals.
void prepareR(int b){
    static int initialized;
    if(!initialized){gates();initialized=1;}
    if(B==b)return;
    if(B){free(nbr);free(port);for(int k=0;k<4;k++)free(board[k]);}
    B=b;layout(0,65536);
}
int rball(int w){
    if(w&36||((w^(w>>3))&1))return 24;
    for(int h=0;h<4;h++)if(cost[w][h]<=2)return cost[w][h]*8+(w&1)*4+h;
    return 24;
}
int rclass(int w){return decode[w];}

// The second pass is diagnostic only: on a zero-write action it distinguishes
// a rejected transition from an accepted equal-value commit.
int rstep(Word *w,int i,const Word *locks,int *addr,int *hold){
    int n=0,repair[2]={-1,-1};
    if(change(w,i,repair)>=0)addr[n++]=i;
    if(!n&&repair[0]<0&&repair[1]<0){
        int z=probe(w,i,repair);assert(z<0&&repair[0]<0&&repair[1]<0);*hold=z==-1;
    }
    for(int k=0;k<2;k++){
        int j=repair[k];if(j<0)continue;
        if(locks[j]!=4096)w[j]=locks[j];else addr[n++]=j;
    }
    return n;
}

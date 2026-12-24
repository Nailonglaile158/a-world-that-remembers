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
int rstep(Word *w,int i,int neg,const Word *locks,int *addr){
    int n=0;
    if(neg&&!nbr[i].west){
        Word a=w[nbr[i].first+nbr[i].mid],v=w[i];
        if(a&36)v|=36;
        else if(neg==2){if(decode[a]<36)v=a;}
        else if(!((a^(a>>3))&1)){
            for(int h=0;h<4;h++)if(cost[a][h]<=2){v=canon[9*(a&1)+2*(h>>1)+16*(h&1)];break;}
        }
        if(v!=w[i]){w[i]=v;addr[n++]=i;}
        return n;
    }
    int repair[2]={-1,-1};
    if(change(w,i,repair)>=0)addr[n++]=i;
    for(int k=0;k<2;k++){
        int j=repair[k];if(j<0)continue;
        if(locks[j]!=4096)w[j]=locks[j];else addr[n++]=j;
    }
    return n;
}

// Follows the unmodified 3797-byte prefix. R declarations are private.
void rinit(void){gates();}
int decode_r(Word w,int strict){
    if(w&36||((w^(w>>3))&1))return -1;
    for(int j=0;j<4;j++)if(cost[w][j]<=(strict?0:2))return 4*(w&1)+j;
    return -1;
}
int rneg(int old,int w,int strict){
    if(w&36)return old|36;
    int j=decode_r(w,strict);
    return j<0?old:canon[9*(j/4)+2*((j/2)&1)+16*(j&1)];
}


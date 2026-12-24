
// Independent, deterministic local fixtures. No calls to RNG.
static int call(int arm,int i,Word child,const Word *p,Word *result){
    Word pad[14*6*6],locks[14*6*6];
    Pins t=nbr[i];U cnt[13]={0};int addr[3];
    for(int k=0;k<14*6*6;k++){pad[k]=0;locks[k]=4096;}
    memcpy(pad+t.first,p,t.n*2);pad[i]=child;
    int n=step(pad,i,0,locks,addr,arm,cnt);
    for(int k=0;k<n;k++){
        int j=addr[k];assert(j==i||(j>=t.first&&j<t.first+t.n));
        for(int l=0;l<k;l++)assert(addr[l]!=j);
    }
    memcpy(result,pad+t.first,t.n*2);result[t.n]=pad[i];return n;
}
int main(void){
    // Use width 10 to include a full seven-pin interior. Address-specific buffers
    // for that enumeration are allocated separately from the small fixture helper.
    prepareR(10);
    Word pad[1400]={0},locks[1400],p[7];
    for(int i=0;i<1400;i++)locks[i]=4096;
    int totals[3]={0},mods[3]={0};
    for(int arm=0;arm<3;arm++)
    for(int gatebit=0;gatebit<2;gatebit++)
    for(int y=0;y<10;y++){
        int i=(gatebit?0:10)+y;Pins t=nbr[i];
        for(int idx=0;idx<8;idx++){
            int z=(idx/4)*9+2*((idx/2)%2)+16*(idx%2);
            Word clean=canon[z],target=t.west?west[z]:clean;
            for(int holes=0;holes<(1<<t.n)-1;holes++){
                for(int k=0;k<t.n;k++)p[k]=(holes>>k)&1?36:clean;
                memcpy(pad+t.first,p,t.n*2);pad[i]=target^9;
                int addr[3];U v[13]={0};
                int n=step(pad,i,0,locks,addr,arm,v);
                assert(n==1&&addr[0]==i&&pad[i]==target&&!memcmp(p,pad+t.first,2*t.n));
                totals[arm]++;
            }
        }
    }
    prepareR(6);
    Word out[8];
    for(int arm=0;arm<3;arm++){
        Word test[]={36,0,0,64};int n=call(arm,6,9,test,out);
        assert(out[0]==36&&out[4]==(arm?0:9));assert(arm?n>0:n==0);
        Word two[]={64,128,0,0};mods[arm]=call(arm,6,9,two,out);
        assert(mods[arm]==(arm==2?3:2));
        assert(out[0]==0&&out[1]==(arm==2?0:128)&&out[4]==0);
        if(arm){
            Word tie[]={36,36,9,0},voids[]={36,36,36,36},odd[]={9,0,0,36};
            assert(call(arm,6,9,tie,out)==0&&out[4]==9);
            assert(call(arm,6,9,voids,out)==0&&out[4]==9);
            assert(call(arm,6,0,odd,out)==0&&out[0]==9);
            assert(call(arm,6,1,odd,out)==1&&out[0]==9);
            assert(call(arm,6,9,odd,out)==2&&out[0]==0);
        }
    }
    printf("{\"clean_masks\":[%d,%d,%d],\"two_dirty_writes\":[%d,%d,%d],\"pass\":true}\n",
        totals[0],totals[1],totals[2],mods[0],mods[1],mods[2]);
}

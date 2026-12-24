Check production(Word,View); // defined with two arguments below
static Word trans(int z,int gate){return L[gate?((int[]){6,6,7,5,2,2,3,1})[z]:z];}
static Word ctrl(Word x,Word p,int type,int gate){
    int k=decode_b(p);
    if(type==3&&gate&&k<24)return trans(k&7,1);
    return negative(x,p,type==2);
}
static void detail(U *v,View a,int why,Word next){
    int count[8]={0},score[8]={0},near[8]={0},hits=0,hard=0,holes=0;
    for(int i=0;i<7;i++){
        Word x=a.p[i];int z=decode_b(x),k=z&7;
        holes+=x==HOLE||x==MARK;
        if(z>=24)continue;
        count[k]++;score[k]+=4-(z>>3);near[k]+=z<16;hard+=z<8;hits++;
    }
    if(why==REFUSE){
        int w=0,t=0;
        for(int k=1;k<8;k++)if(score[k]>score[w])w=k;
        for(int k=0;k<8;k++)t+=score[k]==score[w];
        if(t>1||!hits)v[TIED]++;
        else if(count[w]<2)v[WEAK]++;
        else {assert(holes&&!near[w]);v[ANCHOR]++;}
    }
    if(why==SPLIT){
        int high=0,n=0;
        for(int i=0;i<7;i++)n+=a.p[i]!=NONE;
        for(int k=0;k<8;k++)if(count[k]>high)high=count[k];
        v[holes?BROKEN:2*high>n?ADJ:NOMAJ]++;
    }
    if(hits!=7)return;
    for(int w=0;w<8;w++)if(count[w]==4||count[w]==5){
        for(int m=0;m<8;m++)if((m^w)&4 && count[m]+count[w]==7){
            int cat=why==EDGE||why==EMPTY?4:why==SOFT||why==HARD||why==FULL?
                (next==trans(w,a.gate)?2:3):1;
            for(int l=0;l<= (hard==7);l++){
                int h=WIN+10*(count[w]-4)+5*l;v[h]++;v[h+cat]++;
            }
        }
    }
}

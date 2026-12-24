// Stage 2 dispatch requires independent release and custody.
static int matrix(int t,int g,int r){
    const int cases[9][6]={{S,-1},{X,-1},{ER,IE,-1},{W2,H2,-1},{W3,H3,-1},{W5,H5,-1},{P,PNB,-1},{LS,LE,LW3,LH3,-1},{NB,NN,NB0,-1}};
    assert((t==1||t==2)&&(b==18||g==0||g==1||g==6||g==8));
    int n=0;
    for(int l=0;cases[g][l]>=0;l++){
        int c=cases[g][l];
        for(int k=g==7||c==PNB||c==NB0;k<2;k++){
            int count=g==6?(k&&c==P?(b<=10?256:96):b==18?96:16):g==8?(c==NB0?16:c==NB&&k?96:64):
                ((int[]){b==18?80:32,b==18?80:8,40,80,40,12,0,16})[g];
            if(r<(t==1?4:count))init(jobs+n++,k,c,5440000000000ULL+1000000000ULL*t+10000000ULL*g+b*10000+10*r);
        }
    }return n;
}
static void selfcheck(int test){
    JobState *j=jobs,*k=jobs+1;
    if(!test){
        for(int i=0;i<D;i++){
            int l=i/C,x=i/b%b,y=i%b;Link *a=net+i;
            assert(a->cell==(l%2?b-1-x:x)*b+y&&a->gate==(i<b));
            for(int p=0;p<16;p++){
                int yy=y+(p<14?p%7-3:p==14?-2:2),s=p<7?b:p<14?2*b:0;
                int h=p<7?a->parent[p]:p<14?a->up[p-7]:a->side[p-14];
                assert(h==(yy<0||yy>=b?-1:(D+i-s-y+yy)%D));
            }
        }
        for(int c=0;c<=NB0;c++){
            memset(k,255,sizeof *k);
            init(j,1,c,9130000+b+c);init(k,1,c,9130000+b+c);
            assert(!memcmp(j,k,sizeof *j));
            for(int i=0;i<2048;i++){
                Action a=advance(j),z=advance(k);
                assert(a.kind==z.kind&&a.base==z.base&&!memcmp(a.t,z.t,16));
                slow_ref=0;int v=tick(j,a);slow_ref=1;int w=tick(k,z);
                assert(v==w&&!memcmp(&j->sig,&k->sig,sizeof(Sig)));
                for(int u=0;u<4;u++){
                    Board *q=j->board+u,*r=k->board+u;
                    assert(!memcmp(q->w,r->w,D*2)&&!memcmp(q->full.v,r->full.v,sizeof q->full.v));
                    for(int h=0;h<6;h++)assert(!memcmp(&q->sc[h],&r->sc[h],offsetof(Score,log)+q->sc[h].end.n*sizeof(Edge)));
                }
            }
            assert(!memcmp(j,k,sizeof *j));
        }
        slow_ref=0;
    }else{
        for(int p=0;p<4096;p++)for(int z=1;z<=3;z++)for(int gate=0;gate<2;gate++){
            int code=-1;for(int i=0;i<8;i++)if(__builtin_popcount(p^L[i])<=(z==2?0:2))code=i;
            for(int old=0;old<=4095;old+=4095){
                int want=p==HOLE||p==MARK?MARK:code<0?old:z==3&&gate?L[4*(code<4)+2*(1-((code&3)==3))+((code>>1)&1)]:L[code];
                assert(ctrl(old,p,z,gate)==want);
            }
        }
        for(int lg=0;lg<=1;lg++){
            init(j,1,lg?LS:S,0);Board *q=j->board;
            for(int n=0;n<2*j->cap+1;n++){
                int side=n%2,z=(n/2+1)%2,id=(int[]){2,2,3,1}[q->sc[2].src]+4*z;
                for(int y=0;y<b;y++)q->w[startrow(side)+y]=L[id];
                j->sig.a+=1024ULL*D;j->sig.e=j->sig.a;
                observe(j,q,1<<side,0);
            }
            for(int h=2;h<=4;h+=2)assert(q->sc[h].end.n==2*j->cap+1&&q->sc[h].end.k==j->cap&&q->sc[h].end.why==CAP);
            init(j,1,lg?LS:S,0);j->sig.a=j->safe;j->sig.e=j->safe;
            for(int i=0;i<b;i++)q->w[startrow(1)+i]=L[6];
            q->sc[3].last=j->safe-1;observe(j,q,2,0);tick(j,(Action){0,{b},0});
            assert(q->sc[2].end.why==ORDER&&q->sc[1].end.why==TIMEOUT&&q->sc[3].end.why==SAFE);
        }
        init(j,1,X,0);Board *q=j->board;
        for(int i=0;i<b/2;i++)q->w[i]=L[6];
        observe(j,q,1,1);assert(!q->sc[4].end.n);
        int l=b/2;q->w[l]=L[6]^1^2^4^8;
        Action a={4,{12*l,12*l+1,12*l+2,12*l+3},0};
        int mask=noise(j,q,a);observe(j,q,mask,4);
        assert(q->sc[2].end.n==1&&q->sc[4].end.n==1&&q->full.v[XNOISE]==1);
        for(int i=0;i<b;i++)q->w[i]=i<b/2?9:27;
        observe(j,q,1,1);assert(q->sc[0].end.why==TIE);
    }
    puts("OK");fflush(stdout);
}

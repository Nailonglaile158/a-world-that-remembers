
// Diagnostic replay only of S18 r3 input 00. No search, no new tape.
typedef struct {
    U e,a;int i,n,west;Word child,left[7],pr[7],pa[7],r,x;
    U birth[7];int source[7],prior[7];
} Record;
static void show(Record *r){
    printf("{\"event\":%llu,\"A\":%llu,\"slot\":%d,\"gate\":%d,\"child\":[%d,%d,%d],\"parents\":[",
        (unsigned long long)r->e,(unsigned long long)r->a,r->i,r->west,r->child,r->r,r->x);
    for(int k=0;k<r->n;k++)printf("%s[%d,%d,%d,%llu,%d,%d]",k?",":"",r->left[k],r->pr[k],r->pa[k],
        (unsigned long long)r->birth[k],r->source[k],r->prior[k]);
    printf("]}");
}
int main(void){
    prepareR(18);
    Word r[4536]={0},x[4536]={0},locks[4536];
    U birth[4536]={0},v[2][13]={{0}};
    int source[4536]={0},prior[4536]={0};
    for(int i=0;i<D;i++)locks[i]=4096;
    U seed=5310000180030ULL,bit=mix(seed),act=mix(seed+1),kind=mix(seed+2),A=0;
    int diff=0,breaks=0,joins=0;Record first={0},last={0};
    int stop[]={19655890,19656658,86165391,105969749},t=0;
    for(int e=1;e<=stop[3];e++){
        if(rnd(&kind)<1.32/2.32){
            int o=(int)(rnd(&bit)*(12*D)),i=o/12,h=1<<(o%12);
            if((x[i]^h)==36){birth[i]=e;source[i]=o%12;prior[i]=x[i];}
            x[i]^=h;r[i]^=h;
        }else{
            int i=(int)(D*rnd(&act));A++;
            Pins p=nbr[i];
            Word a[8];int old=diff;
            for(int k=0;k<p.n;k++){
                int z=p.first+k;a[k]=x[z];diff-=r[z]!=x[z];
            }
            diff-=r[i]!=x[i];a[7]=x[i];
            int addr[3];step(r,i,0,locks,addr,0,v[0]);step(x,i,0,locks,addr,1,v[1]);
            diff+=r[i]!=x[i];
            if(x[i]==36&&a[7]!=36){birth[i]=e;source[i]=-1;prior[i]=a[7];}
            for(int k=0;k<p.n;k++)diff+=r[p.first+k]!=x[p.first+k];
            if(!old&&diff){
                breaks++;
                last.e=e;last.a=A;last.n=p.n;last.i=i;last.west=p.west;last.child=a[7];last.r=r[i];last.x=x[i];
                int touched=0;
                for(int k=0;k<p.n;k++){
                    int z=p.first+k;
                    last.left[k]=a[k];last.pr[k]=r[z];last.pa[k]=x[z];
                    touched|=a[k]==36;
                    if(a[k]==36){last.birth[k]=birth[z];last.source[k]=source[z];last.prior[k]=prior[z];}
                    else{last.birth[k]=0;last.source[k]=last.prior[k]=-2;}
                }
                assert(touched);if(breaks==1)first=last;
            }else if(old&&!diff)joins++;
        }
        if(e==stop[t]){
            int d=0;for(int i=0;i<D;i++)d+=r[i]!=x[i];assert(d==diff);
            fwrite(t<2?x:r,2,D,stdout);
            if(t==1){
                fwrite(&breaks,4,1,stdout);fwrite(&joins,4,1,stdout);fwrite(&diff,4,1,stdout);
                printf("{\"first\":");show(&first);printf(",\"last\":");show(&last);printf("}\n");
            }
            t++;
        }
    }
}

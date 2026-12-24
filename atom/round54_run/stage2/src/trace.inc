#include <CommonCrypto/CommonDigest.h>
#if VERSION != 3
#error Locked B3 required
#endif
typedef struct {int id,u; U events; CC_SHA256_CTX sha; char buf[65536];unsigned fill;} Track;
static Track audit[MAXJ];
static inline char *decU(char *p,U x){
    char tmp[24],*end=tmp;
    do{*end++='0'+x%10;x/=10;}while(x);
    while(end!=tmp)*p++=*--end;
    return p;
}
static void digest_flush(Track *t){
    assert(CC_SHA256_Update(&t->sha,t->buf,t->fill));t->fill=0;
}
static int traced_tick(JobState *j,Action z,Track *t){
    Board *q=&j->board[t->u]; const Word *w=q->w;
    int a[8],n=0;Word old[8];
    if(!z.kind){
        int i=z.t[0];a[n++]=i;
        if(!j->arm)for(int h=0;h<7;h++){
            int p=net[i].parent[h];if(p>=0)a[n++]=p;
        }
    }else for(int h=0;h<z.kind;h++)a[n++]=z.t[h]/12;
    for(int i=1;i<n;i++){int v=a[i],l=i;while(l&&v<a[l-1]){a[l]=a[l-1];l--;}a[l]=v;}
    for(int i=0;i<n;i++)old[i]=w[a[i]];
    int ans=tick(j,z);
    if(t->fill>sizeof(t->buf)-512)digest_flush(t);
    char *p=t->buf+t->fill;
#define STR(X) do{memcpy(p,X,sizeof(X)-1);p+=sizeof(X)-1;}while(0)
#define VAL(X) do{p=decU(p,(X));*p++=',';}while(0)
    if(j->arm){STR("[\"C\",");}else{STR("[\"R\",");}
    assert(++t->events==j->sig.e);
    VAL(j->sig.e);VAL(j->sig.a);VAL(j->sig.f);
    if(!z.kind){STR("\"service\",[");}else if(z.kind==1){STR("\"flip\",[");}else{STR("\"burst\",[");}
    for(int h=0;h<(z.kind?z.kind:1);h++){if(h)*p++=',';p=decU(p,z.t[h]);}
    STR("],[");
    int m=0;
    for(int h=0;h<n;h++){
        int i=a[h];
        if((h&&a[h-1]==i)||old[h]==w[i])continue;
        assert(j->lock[i]==NONE&&w[i]<4096);
        if(m++)*p++=',';
        *p++='[';VAL(i);VAL(old[h]);p=decU(p,w[i]);*p++=']';
    }
    assert(m<=(z.kind?z.kind:j->arm?1:3));
    STR("]]\n");
    t->fill=p-t->buf;
#undef STR
#undef VAL
    return ans;
}
static void complete_traces(int n){
   for(int i=0;i<n;i++){
       Track *t=&audit[i];if(!t->id)continue;
       unsigned char h[32]; digest_flush(t);
       assert(CC_SHA256_Final(h,&t->sha));
       assert(t->events==jobs[i].board[t->u].final.e);
       fwrite(&t->id,4,1,stdout);fwrite(&t->events,8,1,stdout);fwrite(h,1,32,stdout);
   }
   fflush(stdout);
}

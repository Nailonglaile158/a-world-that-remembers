// Supplemental enforcement: unlike the high-throughput mirror check, make the
// old board non-writable at the OS level and examine every Word after commit.
#include <sys/mman.h>
#include <unistd.h>
#include "atom.h"
#include <stdlib.h>
static Word pin(const Word *a,int x,int y,int b){
    return (y<0||y>=b)?NONE:a[((x+14*b)%(14*b))*b+y];
}
static View load(const Word *a,int i,int b,int strip){
    int x=i/b,y=i%b;
    View v;
    for(int k=0;k<7;k++){
        v.p[k]=pin(a,x-1,y+k-3,b);
        v.u[k]=strip?NONE:pin(a,x-2,y+k-3,b);
    }
    for(int k=0;k<2;k++)v.h[k]=strip?NONE:pin(a,x,y-2+4*k,b);
    v.gate=!x;return v;
}
void pagecheck(int b,int strip,int *record){
    size_t n=14*b*b,bytes=n*sizeof(Word),limit=sysconf(_SC_PAGESIZE);
    assert(bytes<=limit);
    Word *a=mmap(NULL,limit,PROT_READ|PROT_WRITE,MAP_ANON|MAP_PRIVATE,-1,0);
    Word *c=mmap(NULL,limit,PROT_READ|PROT_WRITE,MAP_ANON|MAP_PRIVATE,-1,0);
    assert(a!=MAP_FAILED&&c!=MAP_FAILED&&a!=c);
    memset(a,0,bytes);
    // Deterministic diagnostic scenery: a fixed slot in each layer and
    // repeated immediate self-services. Not an environmental tape.
    for(int j=0;j<(int)n;j++)if(j%(b*b)==0)a[j]=HOLE;
    assert(!mprotect(a,limit,PROT_READ));
    for(int rep=0;rep<3;rep++)for(int i=0;i<(int)n;i++)for(int pass=0;pass<2;pass++){
        assert(!mprotect(c,limit,PROT_READ|PROT_WRITE));
        memcpy(c,a,bytes);
        const int lock=i%(b*b)==0;
        View v=load(a,i,b,strip);
        Word x=strip?no_u(a[i],v,0):atom(a[i],v);
        Word y=strip?no_u(a[i],v,1):atom_fast(a[i],v);
        Check r=reference(a[i],v,strip);
        assert(x==y&&x==r.value&&r.why==reason(a[i],v,strip,1));
        int attempted=-1;
        if(!lock&&y!=a[i]){attempted=i;c[i]=y;}
        assert(attempted<0||attempted==i);
        assert(!mprotect(c,limit,PROT_READ));
        assert(!memcmp(a,c,i*2)&&!memcmp(a+i+1,c+i+1,(n-i-1)*2));
        assert(c[i]==(lock?a[i]:x));
        record[0]++;record[1+(!lock)+(attempted>=0)]++;
        Word *tmp=a;a=c;c=tmp;
    }
    assert(!munmap(a,limit)&&!munmap(c,limit));
}


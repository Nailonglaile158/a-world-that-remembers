// Convert the three disjoint service bins to endpoint observations. Native little endian.
#include <stdint.h>
#include <assert.h>
#include <string.h>
#include <math.h>
typedef struct { uint32_t f,a,child,parent,first,last,gap,flags; double perbit,perslot,ppm; } Cell;
typedef struct { uint32_t f,a,child,parent,zero,maxgap; } Totals;
static void add(Totals *g,Cell c){
 g->f+=c.f;g->a+=c.a;g->child+=c.child;g->parent+=c.parent;g->zero+=!c.a;
 if(c.gap>g->maxgap)g->maxgap=c.gap;
}
void expand(int b,int input,int A,int F,double clock,const unsigned char*raw,Cell*dst,Totals*parts,double *ts){
 assert(sizeof(Cell)==56 && sizeof(Totals)==24);
 int N=b*b,d=300*14*N,h=b/2;
 int step=8+N*28;
 double last=0;
 for(int j=1;j<4;j++){
  double stop;memcpy(&stop,raw+(3*input+j-1)*step,8);
  assert(stop>=last||stop==0);
  ts[j]=stop?stop-last:0;
  if(stop)last=stop;
 }
 assert(last==clock);
 ts[0]=clock;
 for(int i=0;i<N;i++){
  int u=i/b,y=i%b;
  int groups[4]={u==h&&y==h,(u==h||u==h-1)&&(y==h||y==h-1),u==0,u==0||y==0||y==b-1};
  Cell *whole=&dst[i]; // all output buffers initially zero
  for(int j=1;j<=3;j++){
   Cell *v=&dst[j*N+i];
   uint32_t x[7];
   for(int k=0;k<7;k++)memcpy(&x[k],raw+(3*input+j-1)*step+8+4*(k*N+i),4);
   v->f=x[0];v->a=x[1];v->child=x[2];v->parent=x[3];v->first=x[4];v->last=x[5];v->gap=x[6];
   whole->f+=v->f;whole->a+=v->a;whole->child+=v->child;whole->parent+=v->parent;
   if(v->a){
    assert(v->first>(j-1)*d&&v->first<=v->last&&v->last<=A&&(j==3||v->last<=j*d));
    if(!whole->first)whole->first=v->first;
    uint32_t between=v->first-whole->last-1;
    if(between>whole->gap)whole->gap=between;
    if(v->gap>whole->gap)whole->gap=v->gap;
    whole->last=v->last;
   }else assert(!v->first&&!v->last&&!v->gap);
  }
  for(int j=0;j<4;j++){
   Cell *v=&dst[j*N+i];
   int low=j?(j-1)*d:0,high=(j==1||j==2)?j*d:A;
   if(high>A)high=A;
   if(low>A)low=A;
   int head=v->a?v->first-low-1:high-low,tail=high-(v->a?v->last:low);
   if(tail>v->gap)v->gap=tail;
   assert(v->gap>=head&&v->gap<=high-low);
   v->flags=(v->gap==head)+2*(v->gap==tail)+4*(!v->a);
   v->perbit=ts[j]>0?v->f/(168*ts[j]):-1;
   v->perslot=ts[j]>0?v->a/(14*ts[j]):-1;
   v->ppm=v->a&&ts[j]>0?1e6*v->f/(12.*v->a):-1;
   add(parts+j*9,*v);
   for(int z=0;z<4;z++)add(parts+j*9+1+2*z+!groups[z],*v);
  }
 }
 assert(parts[0].a==A && parts[0].f==F);
}

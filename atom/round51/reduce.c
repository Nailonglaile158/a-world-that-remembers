#include <stdint.h>
#include <stdlib.h>
#include <string.h>
// Input indices come from Python only. Column-major source, draw-major indices.
void sumblocks(int n,int m,int R,const unsigned char *idx,const int64_t *v,int64_t *out){
 for(int k=0;k<m;k++){
  const int64_t*x=v+k*n;
  for(int t=0;t<R;t++){
   const unsigned char*i=idx+t*n;int64_t s=0;
   for(int j=0;j<n;j++)s+=x[i[j]];
   out[k*R+t]=s;
  }
 }
}
static int cmp(const void*a,const void*b){
 double x=*(const double*)a,y=*(const double*)b;return (x>y)-(x<y);
}
void sortd(double*x,int n){qsort(x,n,sizeof(double),cmp);}


// Deterministic reductions only. Position 0 is original, 1..R are the Python draws.
#include <stdint.h>
#include <stdlib.h>
#include <math.h>
#define R 20000
#define N 48
#define M 20001
void sums(int m,const uint8_t *ix,const int64_t *source,const double *scale,double out[][M]){
 for(int j=0;j<m;j++){
  const int64_t *v=source+N*j;
  for(int t=0;t<=R;t++){
   int64_t s=0;
   if(t){const uint8_t *x=ix+N*(t-1);for(int k=0;k<N;k++)s+=v[x[k]];}
   else for(int k=0;k<N;k++)s+=v[k];
   out[j][t]=s/scale[j];
  }
 }
}
static int cmp(const void*a,const void*b){double x=*(const double*)a,y=*(const double*)b;return (x>y)-(x<y);}
void ci(const double *x,double *result){
 double a[R];int n=0;
 for(int t=1;t<=R;t++)if(isfinite(x[t]))a[n++]=x[t];
 qsort(a,n,sizeof(double),cmp);
 result[0]=x[0];result[1]=n>=19000?a[(n+39)/40-1]:NAN;result[2]=n>=19000?a[(n*39+39)/40-1]:NAN;
 result[3]=n;result[4]=n&&a[0]==a[n-1];
}
void ratio(const double *num,const double *den,double *c){for(int k=0;k<M;k++)c[k]=den[k]?num[k]/den[k]:NAN;}
void diff(const double*a,const double*b,double*c){for(int k=0;k<M;k++)c[k]=a[k]-b[k];}
void update(const double*x,double*family){for(int k=1;k<M;k++)family[k]=fmax(family[k],fabs(x[k]-x[0]));}
void radius(double *family,double*out){qsort(family+1,R,sizeof(double),cmp);*out=family[19000];}

// Deterministic reduction of pre-generated environment indices. No random number generation here.
#include <stdint.h>
#include <stdlib.h>
#include <math.h>
#include <assert.h>
#define M 20001
#define T 60
static double divide(int a,int b){return b?(double)a/b:NAN;}
void estimate(int n,int width,const unsigned char *idx,const int *k,const int64_t *A,double result[T][M]){
 const int begin[]={1,2,6,16},end[]={1,5,15,25};
 for(int r=0;r<M;r++){
  int seen[26]={0},K=0;
  int64_t act=0;
  for(int j=0;j<n;j++){
   int a=r?idx[(r-1)*n+j]:j;
   for(int u=4*a;u<4*a+4;u++){seen[k[u]]++;K+=k[u];act+=A[u];}
  }
  int total=4*n,F=total-seen[25],L=K+F;
  result[0][r]=divide(K,total);
  result[1][r]=(double)act/(total*14*width*width);
  result[2][r]=divide(seen[25],total);
  result[3][r]=divide(total-seen[0],total);
  result[4][r]=divide(F,L);
  result[5][r]=divide(F-seen[0],L-total);
  int Y=total,exposure=0;
  for(int j=0;j<4;j++){
   int den=0,fail=0;
   for(int t=begin[j];t<=end[j];t++){
    int d=seen[t-1];den+=Y;fail+=d;
    result[10+t-1][r]=divide(d,Y);
    Y-=d;
    // No censoring before 25, so the product-limit estimator telescopes.
    result[35+t-1][r]=divide(Y,total);
   }
   result[6+j][r]=divide(fail,den);exposure+=den;
  }
  assert(exposure==L&&Y==seen[25]);
 }
}
static double kth(double*x,int n,int k){
 int low=0,high=n;
 while(high-low>1){
  double p=x[(low+high)/2];int a=low,b=high,r=a;
  while(r<b){
   double w=x[r];
   if(w<p){x[r++]=x[a];x[a++]=w;}
   else if(w>p){x[r]=x[--b];x[b]=w;}
   else r++;
  }
  if(k<a)high=a;else if(k>=b)low=b;else return p;
 }
 return x[low];
}
// Return [point,lo,hi,valid,constant]. 1/80 and 1/40 are exact integer rank fractions.
void interval(const double*x,int denom,double*out){
 double a[M];int n=0,constant=1;
 for(int i=1;i<M;i++)if(isfinite(x[i])){
  if(n&&x[i]!=a[0])constant=0;
  a[n++]=x[i];
 }
 out[0]=x[0];out[1]=out[2]=NAN;out[3]=n;out[4]=constant&&n;
 if(n>=19000){
  out[1]=kth(a,n,(n+denom-1)/denom-1);
  out[2]=kth(a,n,((denom-1)*n+denom-1)/denom-1);
 }
}
void contrast(const double*left,const double*right,double*out,double*maxabs,int family){
 for(int r=0;r<M;r++){
  out[r]=right[r]-left[r];
  if(family)maxabs[r]=fmax(maxabs[r],fabs(out[r]-out[0]));
 }
}
void fit(const double*a,const double*b,const double*c,const double*d,double out[9][M]){
 for(int r=0;r<M;r++){
  double p[4]={a[r],b[r],c[r],d[r]},sum=0,cov=0;
  int valid=1;
  for(int j=0;j<9;j++)out[j][r]=NAN;
  for(int j=0;j<4;j++){
   if(!(p[j]>0&&p[j]<1)){valid=0;break;}
   p[j]=log(p[j]);sum+=p[j];cov+=(4*j-6)*p[j];
  }
  if(!valid)continue;
  if(p[0]==p[1]&&p[0]==p[2]&&p[0]==p[3])continue;
  double beta=-cov/80.,mean=sum/4.,alpha=mean+12*beta;
  double sse=0,sst=0,mx=0,res[4];
  for(int j=0;j<4;j++){
   double dev=p[j]-mean;
   res[j]=p[j]-(alpha-beta*(6+4*j));
   sse+=res[j]*res[j];sst+=dev*dev;mx=fmax(mx,fabs(res[j]));
  }
  if(sst<=0)continue;
  out[0][r]=alpha;out[1][r]=beta;out[2][r]=exp(-4*beta);
  out[3][r]=1.-sse/sst;out[4][r]=mx;
  for(int j=0;j<4;j++)out[5+j][r]=res[j];
 }
}

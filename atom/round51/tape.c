// Read-only action tape audit. No state transition functions.
#include <stdint.h>
#include <assert.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <CommonCrypto/CommonDigest.h>
typedef uint16_t W;
typedef uint64_t U;
static inline U mix(U x){
 x=(x^(x>>30))*UINT64_C(0xbf58476d1ce4e5b9);
 x=(x^(x>>27))*UINT64_C(0x94d049bb133111eb);
 return x^(x>>31);
}
static inline double rnd(U*x){
 *x+=UINT64_C(0x9e3779b97f4a7c15);
 return (mix(*x)>>11)*0x1p-53;
}
typedef struct { CC_SHA256_CTX ctx;char buf[65536];int len; } Hash;
static void init(Hash*d){d->len=0;CC_SHA256_Init(&d->ctx);}
static void push(Hash*d,char*p,int n){
 if(n+d->len>65536){CC_SHA256_Update(&d->ctx,d->buf,d->len);d->len=0;}
 memcpy(d->buf+d->len,p,n);d->len+=n;
}
static void printsha(Hash*d){
 unsigned char out[32];CC_SHA256_Update(&d->ctx,d->buf,d->len);CC_SHA256_Final(out,&d->ctx);
 for(int k=0;k<32;k++)printf("%02x",out[k]);puts("");
}
static char* num(char*p,unsigned x){
 char tmp[12];int n=0;
 do{tmp[n++]='0'+x%10;x/=10;}while(x);
 while(n)*p++=tmp[--n];return p;
}
static char* row(char*p,int E,int A,int F,int flip,int target){
 *p++='[';p=num(p,E);*p++=',';p=num(p,A);*p++=',';p=num(p,F);
 if(flip){memcpy(p,",\"flip\",[",9);p+=9;}
 else{memcpy(p,",\"service\",[",12);p+=12;}
 p=num(p,target);*p++=']';return p;
}
static char* edits(char*p,W*x){
 *p++=',';*p++='[';
 for(int k=0;k<x[1];k++){
  if(k)*p++=',';*p++='[';
  for(int j=0;j<3;j++){
   if(j)*p++=',';
   p=num(p,x[2+k*3+j]);
  }
  *p++=']';
 }
 *p++=']';*p++=']';*p++='\n';return p;
}
static void sort_changes(W*x){
 for(int k=1;k<x[1];k++)for(int j=k;j>0;j--){
  W*q=x+2+3*j;
  if(q[-3]<*q)break;
  for(int i=0;i<3;i++){W tmp=q[i];q[i]=q[i-3];q[i-3]=tmp;}
 }
}
static void audit(int b,U seed,int length,int id,int stopA){
 U bit=mix(seed),act=mix(seed+1),kind=mix(seed+2);
 int A=0,F=0,D=14*b*b;
 char s[512];Hash ev,common;init(&ev);init(&common);
 FILE*f=NULL;
 if(id){snprintf(s,sizeof s,"work/trace_%d.bin",id);f=fopen(s,"rb");assert(f);}
 for(int E=1;E<=length;E++){
  int flip=rnd(&kind)<1.32/2.32;
  int target=flip?(int)(rnd(&bit)*(12*D)):(int)(rnd(&act)*D);
  if(flip)F++;else A++;
  char*p=row(s,E,A,F,flip,target);
  *p++=']';*p++='\n';push(&common,s,p-s);p-=2;
  if(f){
   W data[14];
   assert(fread(data,2,2,f)==2&&data[0]==target+flip*4536&&data[1]<=4);
   assert(fread(data+2,2,data[1]*3,f)==data[1]*3);
   sort_changes(data);p=edits(p,data);push(&ev,s,p-s);
  }
  if(stopA&&A==stopA)break;
 }
 if(f)fclose(f);
 printf("%d %d ",A,F);printsha(&common);
 if(id)printsha(&ev);
}
int main(int argc,char**argv){
 assert(argc==6);audit(atoi(argv[1]),strtoull(argv[2],NULL,10),atoi(argv[3]),atoi(argv[4]),atoi(argv[5]));return 0;
}

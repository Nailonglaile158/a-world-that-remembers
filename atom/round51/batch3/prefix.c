// Reconstruct only the common random prefix, with U_act represented before the Walker map.
#include <stdlib.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <CommonCrypto/CommonDigest.h>
typedef uint64_t U;
static inline U mix(U x){
 x=(x^(x>>30))*UINT64_C(0xbf58476d1ce4e5b9);
 x=(x^(x>>27))*UINT64_C(0x94d049bb133111eb);
 return x^(x>>31);
}
static inline U next(U *x){
 *x+=UINT64_C(0x9e3779b97f4a7c15);
 return mix(*x)>>11;
}
static char* num(char*p,U x){
 char tmp[24];int n=0;
 do{tmp[n++]='0'+x%10;x/=10;}while(x);
 while(n)*p++=tmp[--n];return p;
}
void prefix(int b,U seed,int N,unsigned char*out,int*counts){
 U x=mix(seed),y=mix(seed+1),z=mix(seed+2);
 char block[65536],*p=block;
 int A=0,F=0;
 CC_SHA256_CTX ctx;CC_SHA256_Init(&ctx);
 for(int E=1;E<=N;E++){
  int flip=next(&z)*0x1p-53<1.32/2.32;
  U target;
  if(flip){F++;target=(int)(next(&x)*0x1p-53*(12*14*b*b));}
  else{A++;target=next(&y);}
  if(p-block>65400){CC_SHA256_Update(&ctx,block,p-block);p=block;}
  *p++='[';p=num(p,E);*p++=',';p=num(p,A);*p++=',';p=num(p,F);
  if(flip){memcpy(p,",\"flip\",[",9);p+=9;}
  else{memcpy(p,",\"service\",[",12);p+=12;}
  p=num(p,target);*p++=']';*p++=']';*p++='\n';
 }
 CC_SHA256_Update(&ctx,block,p-block);CC_SHA256_Final(out,&ctx);
 counts[0]=A;counts[1]=F;
}

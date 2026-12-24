#include "atom.h"
static int nsites[18];
static int closure(int b,int h,int left,int lower){
    if(left){
        int ret=0;
        for(int i=lower;i<b;i++){
            nsites[i]++;ret+=closure(b,h,left-1,i);nsites[i]--;
        }
        return ret;
    }
    int m=0,first=-1;
    for(int j=0;j<4*b;j++){
        int x=j%b;if((j/b)&1)x=b-1-x;
        int p=nsites[x],k=m+p;
        assert(k<=h);
        int prev=(j%b==0)?x:((j/b)&1)?x+1:x-1;
        int q=nsites[prev];
        if(j%b==b-1){if(m>k-3)m=k-3;}
        else if(p<2||q<2)m=k-3;
        else{int a=p<q?p:q;if(a>4)a=4;m=a>k-2?a:k-2;}
        if(m<0)m=0;
        if(j==2*b-1)first=m;
    }
    assert(first==m);
    return 1;
}
int certify(int b){
    int count=0;
    for(int h=0;h<b/2;h++)count+=closure(b,h,h,0);
    return count;
}

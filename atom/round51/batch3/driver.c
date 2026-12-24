// Only S, all 16 readouts share exogenous randomness; no diagnostics after the last stop.
static void configure(int id) {
 pattern=id==0||id==31?0:id<=20?(id-1)/5+1:id<=25?2:4;
 double levels[5]={1.5,2,2.5,3,5};
 factor=pattern?levels[(id-1)%5]:1.;
 finiteWindow=id>=21&&id<=30;
 model=id==31?2:id?3:0;
}
static void startcase(int b,int id,U seed){
 configure(id);initjob(b,model,seed,25,0);
 if(id){double sum=0;for(int i=0;i<b*b;i++)sum+=weights[i];assert(fabs(sum-b*b)<1e-9);}
}
static void saveprefix(int b,U seed){
 startcase(b,0,seed);run(300*D);memcpy(&Snap,&J,sizeof J);
}
static void resume(int id){
 assert(id>=21&&id<=30);
 memset(&J,0,sizeof J);memcpy(&J,&Snap,sizeof J);attach();
 configure(id);environment(J.seed);
 if(active())run(end);
}
static void block(const void*p,size_t len){assert(fwrite(p,1,len,stdout)==len);}
static void extra(int id){
 int offset=finiteWindow?Snap.E:0,cells=B*B;
 printf("BIN %d %d %d %d %d %d %d\n",id,offset,finiteWindow&&!Snap.live,J.A,J.F,J.E,D*12+48*9+48*cells*28);
 block(J.ali,D*4);block(J.cut,D*8);block(J.rng,48);
 for(int u=0;u<4;u++)for(int h=0;h<4;h++)for(int t=0;t<3;t++){
  Counts*c=&J.ends[u][h][t];
  block(&c->clock,8);
  block(c->f,cells*4);block(c->a,cells*4);
  block(c->child[u],cells*4);block(c->parent[u],cells*4);
  block(c->first,cells*4);block(c->last,cells*4);block(c->gap,cells*4);
 }
}
int main(void){
 gates();for(int u=0;u<4;u++)base[u]=canon[2*(u/2)+16*(u%2)];
 int b,id;U seed;windowed=1;
 while(scanf("%d%d%d%llu",&testmode,&b,&id,&seed)==4){
  assert(b==6||b==10||b==14||b==18);
  if(testmode==2){
   startcase(b,id,seed);run(end);memcpy(&Full,&J,sizeof J);
   saveprefix(b,seed);resume(id);
   assert(!active()&&!memcmp(&Full,&J,sizeof J));
   printf("SNAP %d %d %llu %d %d %d %zu %a\n",id,b,seed,Snap.A,!Snap.live,J.E,sizeof J,J.elapsed);
  }else if(testmode==1){
   startcase(b,id,seed);run(1000000);assert(J.tries==4000000&&J.hits&&walks==1000000);
   printf("FAST %d %d %llu %llu %llu %d %d\n",id,b,seed,J.tries,J.hits,J.E,walks);
   walks=0;
  }else{
   if(id==0){saveprefix(b,seed);if(active())run(end);}
   else if(id>=21&&id<=30){assert(Snap.seed==seed&&Snap.width==b);resume(id);}
   else{startcase(b,id,seed);run(end);}
   assert(!active());report();extra(id);
  }
  fflush(stdout);
 }
 return 0;
}

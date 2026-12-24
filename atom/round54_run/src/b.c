// Include frozen source unmodified, expose classification for instrumentation.
#include "atom.c"
#if VERSION != 3
#error B3 required
#endif
Check production(Word old,View v){return classify(old,v,0,1,3);}


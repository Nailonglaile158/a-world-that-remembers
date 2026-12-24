#pragma once
#include <stdint.h>
#include <assert.h>
#include <string.h>
typedef uint16_t Word;
enum {HOLE=0xaaa, MARK=0xaba, NONE=4096};
static const Word L[8]={0,0x3d2,0xc33,0xfe1,0xcdc,0xf0e,0xef,0x33d};
typedef struct {Word p[7],u[7],h[2]; unsigned char gate;} View;
typedef struct {Word value; int why;} Check;
enum {EDGE=1,CROSS1,CROSS2,BOTH,EMPTY,FULL,SPLIT,HARDMIX,HARD,SOFT,REFUSE,NEG};
// Public transitions never receive an address.
Word atom(Word self, View v);
Word atom_fast(Word self, View v);
Word no_u(Word self, View v,int quick);
Word negative(Word self,Word parent,int tight);
int reason(Word old,View v,int strip,int quick);
int decode_b(Word w);
Check reference(Word old,View v,int strip);
int decode_r(Word w,int strict);
static inline int exact(Word w) {
    for(int i=0;i<8;i++) if(w==L[i])return i;
    return -1;
}

#ifndef VERSION
#define VERSION 1
#endif
// A fixed rule number selects the executable transition, never a board feature.
Word vote(Word old,View a,int version);
int branch(Word old,View a,int version);

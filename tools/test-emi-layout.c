/* SPDX-License-Identifier: GPL-2.0-only */
#include <assert.h>
#include <stdio.h>
#include "../modules/lab-consys-start/emi_layout.h"
int main(void){
 u32 r,m;u64 b;unsigned int n=0;
 for(b=0x48000000ULL;b<=0x4fe00000ULL;b+=0x200000){
  assert(!openstick_emi_layout(b,&r,&m));
  assert((r>>16)==(b-0x40000000ULL)/65536);
  assert((r&65535)==(r>>16)+15);assert(m==0x1000+b/1048576);n++;
 }
 assert(!openstick_emi_layout(0x4e000000,&r,&m)&&r==0x0e000e0f&&m==0x14e0);
 const u64 bad[]={0,0x47e00000,0x48000001,0x48100000,0x4ff00000,0x50000000,~0ULL};
 for(unsigned int i=0;i<sizeof(bad)/sizeof(*bad);i++)assert(openstick_emi_layout(bad[i],&r,&m)==-ERANGE);
 printf("PASS: %u aligned windows, 7 invalid addresses, known live mapping\n",n);
}

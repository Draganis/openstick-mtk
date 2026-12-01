/* SPDX-License-Identifier: BSD-3-Clause */
/* Read-only audit of provisional boot destinations. No MMIO or storage access. */
#include <stdint.h>
#define RES ((volatile uint32_t *)0x46012000u)
__attribute__((section(".text.entry"),used)) void entry(void){
 const uint32_t start[]={0x48000000,0x4a000000,0x4a200000};
 const uint32_t len[]={0x01320000,0x001b8000,0x00004000};
 RES[0]=0;RES[1]=0;
 for(unsigned k=0;k<3;k++){
  uint32_t nz=0,first=0,last=0,h=0x811c9dc5u;
  for(uint32_t off=0;off<len[k];off+=4){uint32_t v=*(volatile uint32_t *)(start[k]+off);if(v){if(!nz)first=start[k]+off;last=start[k]+off;nz++;}h=(h^v)*0x01000193u;}
  unsigned j=2+k*6;RES[j]=start[k];RES[j+1]=len[k];RES[j+2]=nz;RES[j+3]=first;RES[j+4]=last;RES[j+5]=h;RES[1]=k+1;
 }
 __asm__ volatile("dsb sy" ::: "memory");RES[0]=0x52414d4fu;__asm__ volatile("dsb sy" ::: "memory");
}

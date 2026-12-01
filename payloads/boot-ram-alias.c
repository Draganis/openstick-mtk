/* SPDX-License-Identifier: BSD-3-Clause */
/* Reversible simultaneous address-distinct markers at candidate range boundaries. */
#include <stdint.h>
#define RES ((volatile uint32_t *)0x46012000u)
#define SAVE ((volatile uint32_t *)0x46012300u)
static inline void barrier(void){__asm__ volatile("dsb sy" ::: "memory");}
__attribute__((section(".text.entry"),used)) void entry(void){
 uint32_t a[48];unsigned n=0;
 for(uint32_t p=0x48000000;p<0x49320000;p+=0x100000){a[n++]=p;a[n++]=p+0xfffc;}
 a[n++]=0x4931fffc;a[n++]=0x4a000000;a[n++]=0x4a100000;a[n++]=0x4a1b7ffc;a[n++]=0x4a200000;a[n++]=0x4a203ffc;
 RES[0]=0;RES[1]=n;RES[2]=0;RES[3]=0;RES[4]=0;
 for(unsigned i=0;i<n;i++)SAVE[i]=*(volatile uint32_t *)a[i];
 for(unsigned i=0;i<n;i++){*(volatile uint32_t *)a[i]=0x5a000000u|i;barrier();}
 for(unsigned i=0;i<n;i++){if(*(volatile uint32_t *)a[i]!=(0x5a000000u|i)){RES[2]++;if(!RES[4])RES[4]=a[i];}}
 for(unsigned i=0;i<n;i++){*(volatile uint32_t *)a[i]=SAVE[i];barrier();}
 for(unsigned i=0;i<n;i++)if(*(volatile uint32_t *)a[i]!=SAVE[i])RES[3]++;
 barrier();RES[0]=0x414c4941;barrier();
}

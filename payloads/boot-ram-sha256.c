/* SPDX-License-Identifier: BSD-3-Clause */
/* SHA-256 of three fixed, already staged boot regions; read-only outside scratch. */
#include <stdint.h>
#ifndef BOOT_KERNEL_SIZE
#define BOOT_KERNEL_SIZE 19415048u
#endif
#define RES ((volatile uint32_t *)0x46012000u)
static const uint32_t K[64]={
0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
static inline uint32_t rr(uint32_t x,unsigned n){return (x>>n)|(x<<(32-n));}
static void block(uint32_t *h,const uint8_t *p){
 uint32_t w[64];for(unsigned i=0;i<16;i++)w[i]=((uint32_t)p[4*i]<<24)|((uint32_t)p[4*i+1]<<16)|((uint32_t)p[4*i+2]<<8)|p[4*i+3];
 for(unsigned i=16;i<64;i++){uint32_t x=w[i-15],y=w[i-2];w[i]=w[i-16]+(rr(x,7)^rr(x,18)^(x>>3))+w[i-7]+(rr(y,17)^rr(y,19)^(y>>10));}
 uint32_t a=h[0],b=h[1],c=h[2],d=h[3],e=h[4],f=h[5],g=h[6],z=h[7];
 for(unsigned i=0;i<64;i++){uint32_t t=z+(rr(e,6)^rr(e,11)^rr(e,25))+((e&f)^(~e&g))+K[i]+w[i],u=(rr(a,2)^rr(a,13)^rr(a,22))+((a&b)^(a&c)^(b&c));z=g;g=f;f=e;e=d+t;d=c;c=b;b=a;a=t+u;}
 h[0]+=a;h[1]+=b;h[2]+=c;h[3]+=d;h[4]+=e;h[5]+=f;h[6]+=g;h[7]+=z;
}
static void digest(const uint8_t *p,uint32_t n,volatile uint32_t *out){
 uint32_t h[]={0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};uint32_t i=0;
 for(;n-i>=64;i+=64)block(h,p+i);
 uint8_t last[128];for(unsigned j=0;j<128;j++)last[j]=0;unsigned rem=n-i;for(unsigned j=0;j<rem;j++)last[j]=p[i+j];last[rem]=128;
 unsigned end=rem<56?64:128;uint32_t bits=n*8;for(unsigned j=0;j<4;j++)last[end-1-j]=bits>>(8*j);
 block(h,last);if(end==128)block(h,last+64);for(unsigned j=0;j<8;j++)out[j]=h[j];
}
__attribute__((section(".text.main"),used)) void entry(void){
 RES[0]=0;RES[1]=0;
 digest((const uint8_t*)0x48000000u,BOOT_KERNEL_SIZE,RES+2);RES[1]=1;
 digest((const uint8_t*)0x4a000000u,1802142u,RES+10);RES[1]=2;
 digest((const uint8_t*)0x4a200000u,14016u,RES+18);RES[1]=3;
 __asm__ volatile("dsb sy" ::: "memory");RES[0]=0x53484132;__asm__ volatile("dsb sy" ::: "memory");
}

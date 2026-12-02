/* SPDX-License-Identifier: BSD-3-Clause */
/* Returning AArch32 lab payload: MSDC1 SDHC read only, no eMMC/PMIC writes. */
#include <stdint.h>
#ifdef SD_FAT32
#include "fat32-read.h"
#endif
#define R(o) (*(volatile uint32_t *)(0x11240000u+(o)))
#define GPIO(a) (*(volatile uint32_t *)(a))
#define LIMIT 2000000u
#define RES ((volatile uint32_t *)0x46012000u)
#define DATA ((volatile uint32_t *)0x46013000u)
#define MARK 0x53444f4bu
#ifndef SD_RUN_SECTORS
#define SD_RUN_SECTORS 32u
#endif
_Static_assert(SD_RUN_SECTORS >= 1 && SD_RUN_SECTORS <= 256, "bounded scratch range");
static inline void barrier(void){ __asm__ volatile("dsb sy" ::: "memory"); }
static uint32_t wait_bits(unsigned reg,uint32_t mask){
 for(uint32_t i=0;i<LIMIT;i++){uint32_t v=R(reg)&mask;if(v)return v;}return 0;
}
static int idle(void){for(uint32_t i=0;i<LIMIT;i++)if(!(R(0x3c)&3))return 1;return 0;}
static int cmd(unsigned n,uint32_t arg,unsigned resp,uint32_t data){
 if(!idle())return 0;
 R(0xc)=0xd700;if(data)R(0x50)=1;R(0x38)=arg;R(0x34)=n|(resp<<7)|data;barrier();
 uint32_t st=wait_bits(0xc,0x700);R(0xc)=st;
 RES[3]=n;RES[4]=st;RES[5]=R(0x40);return st==0x100;
}
static int sector(uint32_t lba,volatile uint32_t *dst){
 if(!cmd(17,lba,1,0x02000800)|| (RES[5]&0xfdffa080))return 0;
 for(unsigned i=0;i<128;i++){
  unsigned j;for(j=0;j<LIMIT;j++){if(R(0xc)&0xc000)return 0;if((R(0x14)&255)>=4)break;}
  if(j==LIMIT)return 0;dst[i]=R(0x1c);
 }
 uint32_t st=wait_bits(0xc,0xd000);R(0xc)=st;return st==0x1000&&idle();
}
#ifdef SD_FAT32
static int fat_sector(uint32_t lba,uint8_t *dst){
 if(lba>=62333952u)return 0;RES[9]=lba;return sector(lba,(volatile uint32_t *)dst);
}
#endif
static void delay(void){for(volatile unsigned i=0;i<2000000u;i++)__asm__ volatile("nop");}
#ifdef SD_FAT32
__attribute__((section(".text.main"),used))
#else
__attribute__((section(".text.entry"),used))
#endif
void entry(void){
#ifndef SD_FAT32
 const uint32_t lbas[]={0,2048,2049,2054,2080,17312,32544};
#endif
 RES[0]=0;RES[1]=0;RES[2]=0;RES[3]=0;RES[4]=0;RES[5]=0;RES[6]=0;
 uint32_t cfg=R(0),ien=R(0x10),sdc=R(0x30),blk=R(0x50);
 RES[7]=cfg;RES[8]=sdc;RES[9]=0;RES[10]=0;RES[11]=0;
 if((cfg&9)!=9||(R(0x3c)&3)||(R(0x9c)&1)||(R(0x14)&0x00ff00ff)){RES[1]=1;goto done;}
 for(unsigned pin=166;pin<172;pin++){unsigned shift=(pin%10>=5?16:0)+(pin%5)*3; if(((GPIO(0x10211300+(pin/10)*16)>>shift)&7)!=1){RES[1]=2;goto done;}}
 R(0x10)=0;R(0x30)=(sdc&~(0xff000000u|0x30000u|0x100000u))|0xff000000u;R(0)=(cfg&~0x3ff00u)|0xff00u|2u;
 if(!wait_bits(0,0x80)){RES[1]=3;goto restore;}delay();
 if(!cmd(0,0,0,0)||!cmd(8,0x1aa,1,0)||(RES[5]&0xfff)!=0x1aa){RES[1]=4;goto restore;}
 for(unsigned i=0;i<150;i++){if(!cmd(55,0,1,0)||!cmd(41,0x40ff8000,3,0)){RES[1]=5;goto restore;}if(RES[5]&0x80000000u)break;delay();}
 RES[6]=RES[5];if((RES[6]&0xc0000000u)!=0xc0000000u){RES[1]=6;goto restore;}
 if(!cmd(2,0,2,0)||!cmd(3,0,1,0)){RES[1]=7;goto restore;}
 uint32_t rca=RES[5]&0xffff0000u;if(!rca||!cmd(7,rca,7,0)||!idle()){RES[1]=8;goto restore;}
#ifdef SD_BOOT_DEST
#ifndef SD_BOOT_DIV
#define SD_BOOT_DIV 32u
#endif
 _Static_assert(SD_BOOT_DIV>=8 && SD_BOOT_DIV<=255,"bounded clock divider");
 /* Increase only the divider-controlled SD clock after card selection. */
 R(0)=(R(0)&~0xff00u)|(SD_BOOT_DIV<<8);
 if(!wait_bits(0,0x80)){RES[1]=10;goto restore;}
#endif
#ifdef SD_FAT32
 { struct fat32 f;uint32_t scratch[128],first=0,size=0;uint8_t *b=(uint8_t *)scratch;
 uint32_t sel=RES[32],offset=RES[33],request=RES[34];
 const char *names[]={"TEST    BIN","BOARD   DTB","INITRD  GZ ","KERNEL  BIN","PIO     BIN"};
 int status=sel<
#ifdef SD_BOOT_DEST
 5
#else
 4
#endif
 ?fat_open(&f,fat_sector,b,62333952u):20;
 if(!status){RES[12]=f.start;RES[13]=f.data;RES[14]=f.spc;RES[15]=f.root;status=fat_find(&f,fat_sector,b,names[sel],&first,&size);}
 RES[16]=first;RES[17]=size;
 uint32_t length=request;uint8_t *dest=(uint8_t *)DATA;uint32_t limit=262144;
#ifdef SD_BOOT_DEST
 const uint32_t bases[]={0,0x4a200000u,0x4a000000u,0x48000000u,0x48000000u};
 const uint32_t sizes[]={0,14016u,1802142u,19415048u,19413000u};
 if(sel<1||sel>4||size!=sizes[sel]||offset>size)status=20;
 else {dest=(uint8_t *)(bases[sel]+offset);limit=2097152u;}
#endif
 if(!status){if(offset>size)status=20;else {if(!length)length=size-offset;status=fat_load_range(&f,fat_sector,b,first,size,offset,length,dest,limit);}}
 RES[18]=status;
 if(!status){RES[2]=length;uint32_t h=0x811c9dc5u;volatile uint8_t *p=(volatile uint8_t *)dest;for(uint32_t i=0;i<length;i++)h=(h^p[i])*0x01000193u;RES[11]=h;}
 }
#else
 for(unsigned i=0;i<7+SD_RUN_SECTORS;i++){
  uint32_t lba=i<7?lbas[i]:32544u+(i-7);RES[9]=lba;
  if(!sector(lba,DATA+i*128)){RES[1]=9;goto restore;}RES[2]=i+1;
 }
{ uint32_t hash=0x811c9dc5u;volatile uint8_t *p=(volatile uint8_t *)DATA;
 for(unsigned i=0;i<(7+SD_RUN_SECTORS)*512u;i++)hash=(hash^p[i])*0x01000193u;RES[11]=hash; }
#endif
restore:
 if(idle()){R(0x50)=blk;R(0x30)=sdc;R(0)=cfg;R(0x10)=ien;RES[10]=1;}else RES[10]=0;
done:
 barrier();RES[0]=MARK;barrier();
}

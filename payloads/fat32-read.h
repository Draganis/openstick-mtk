/* SPDX-License-Identifier: BSD-3-Clause */
/* Bounded, read-only FAT32 short-name root-directory reader. */
#include <stdint.h>
struct fat32 {uint32_t start,end,fat,data,spc,clusters,root,fatsz;};
typedef int (*block_read)(uint32_t, uint8_t *);
static uint32_t le16(const uint8_t *p){return (uint32_t)p[0]|((uint32_t)p[1]<<8);}
static uint32_t le32(const uint8_t *p){return le16(p)|(le16(p+2)<<16);}
static int fat_open(struct fat32 *f,block_read rd,uint8_t *b,uint32_t capacity){
 if(!rd(0,b)||le16(b+510)!=0xaa55||(b[450]!=0xc&&b[450]!=0xb))return 1;
 uint32_t start=le32(b+454),count=le32(b+458);
 if(!start||start>=capacity||!count||count>capacity-start)return 2;
 if(!rd(start,b)||le16(b+510)!=0xaa55||le16(b+11)!=512||le16(b+17)||le16(b+22)||le16(b+42))return 3;
 uint32_t spc=b[13],res=le16(b+14),nf=b[16],sz=le32(b+36),total=le32(b+32),root=le32(b+44),flags=le16(b+40);
 if(!spc||spc>128||(spc&(spc-1))||!res||!sz||nf<1||nf>2||!total||total>count||res>=total||sz>(total-res)/nf)return 4;
 uint32_t overhead=res+nf*sz,clusters=(total-overhead)/spc;
 if(clusters<65525||clusters>0x0ffffff5u||sz<(clusters+2+127)/128||root<2||root>clusters+1)return 5;
 uint32_t active=(flags&128)?flags&15:0;if(active>=nf)return 6;
 *f=(struct fat32){start,start+total,start+res+active*sz,start+overhead,spc,clusters,root,sz};return 0;
}
static int fat_valid(const struct fat32 *f,uint32_t c){return c>=2&&c<=f->clusters+1;}
static int fat_next(const struct fat32 *f,block_read rd,uint8_t *b,uint32_t c,uint32_t *next){
 if(!fat_valid(f,c)||!rd(f->fat+c/128,b))return 0;
 *next=le32(b+(c%128)*4)&0x0fffffffu;return *next>=0x0ffffff8u||fat_valid(f,*next);
}
static int fat_name(const uint8_t *p,const char *name){for(unsigned i=0;i<11;i++)if(p[i]!=(uint8_t)name[i])return 0;return 1;}
/* Status 0 found; 10 not found; 11 I/O; 12 invalid/cyclic chain or bound. */
static int fat_find(const struct fat32 *f,block_read rd,uint8_t *b,const char *name,uint32_t *first,uint32_t *size){
 uint32_t c=f->root;
 for(unsigned hops=0;hops<64;hops++){
  if(!fat_valid(f,c))return 12;
  for(uint32_t s=0;s<f->spc;s++){
   if(!rd(f->data+(c-2)*f->spc+s,b))return 11;
   for(unsigned off=0;off<512;off+=32){const uint8_t *p=b+off;if(!p[0])return 10;if(p[0]==0xe5||(p[11]&0x18))continue;
    if(fat_name(p,name)){*first=((le16(p+20)<<16)|le16(p+26))&0x0fffffffu;*size=le32(p+28);return 0;}
   }
  }
  uint32_t n;if(!fat_next(f,rd,b,c,&n))return 12;if(n>=0x0ffffff8u)return 10;c=n;
 }return 12;
}
/* Read a bounded byte range, traversing the actual cluster chain. */
static int fat_load_range(const struct fat32 *f,block_read rd,uint8_t *b,uint32_t c,uint32_t size,uint32_t offset,uint32_t length,uint8_t *out,uint32_t limit){
 if(offset>size||length>size-offset||length>limit)return 20;
 if(!length)return size==0&&c!=0?21:0;
 uint32_t cb=512*f->spc,skip=offset/cb,pos=offset%cb,remain=length;
 /* Bound traversal to the supported lab image size (32 MiB). */
 if(size>33554432u)return 20;
 for(uint32_t i=0;i<skip;i++){
  uint32_t n;if(!fat_next(f,rd,b,c,&n)||n>=0x0ffffff8u)return 21;c=n;
 }
 while(remain){
  if(!fat_valid(f,c))return 21;
  for(uint32_t s=pos/512;s<f->spc&&remain;s++){
   if(!rd(f->data+(c-2)*f->spc+s,b))return 22;
   unsigned at=pos%512,n=512-at;if(n>remain)n=remain;
   for(unsigned j=0;j<n;j++)*out++=b[at+j];
   remain-=n;pos=0;
  }
  if(!remain){
   if(offset+length==size){uint32_t n;if(!fat_next(f,rd,b,c,&n)||n<0x0ffffff8u)return 21;}
   return 0;
  }
  uint32_t n;if(!fat_next(f,rd,b,c,&n)||n>=0x0ffffff8u)return 21;c=n;
 }return 21;
}
static inline int fat_load(const struct fat32 *f,block_read rd,uint8_t *b,uint32_t c,uint32_t size,uint8_t *out,uint32_t limit){
 return fat_load_range(f,rd,b,c,size,0,size,out,limit);
}

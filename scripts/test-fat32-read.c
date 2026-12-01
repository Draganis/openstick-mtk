/* Host harness for exactly the same FAT32 parser used on target. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../payloads/fat32-read.h"
static FILE *disk;
static int rd(uint32_t lba,uint8_t *b){return !fseek(disk,(long)lba*512,SEEK_SET)&&fread(b,1,512,disk)==512;}
int main(int argc,char **argv){
 if(argc!=4||strlen(argv[2])!=11)return 99;
 disk=fopen(argv[1],"rb");if(!disk)return 98;fseek(disk,0,SEEK_END);uint32_t cap=ftell(disk)/512;
 struct fat32 f;uint8_t b[512],out[262144];uint32_t first=0,size=0;int s=fat_open(&f,rd,b,cap);
 if(!s)s=fat_find(&f,rd,b,argv[2],&first,&size);
 if(!s)s=fat_load(&f,rd,b,first,size,out,sizeof(out));
 fprintf(stderr,"FAT_STATUS %d first=%u size=%u\n",s,first,size);if(s)return s;
 FILE *fp=fopen(argv[3],"wb");if(!fp)return 97;return fwrite(out,1,size,fp)!=size||fclose(fp);
}

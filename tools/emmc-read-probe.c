/* SPDX-License-Identifier: BSD-3-Clause */
/* Strictly read-only, known lab eMMC, CMD8 and CMD17 only. */
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <linux/fs.h>
#include <linux/mmc/ioctl.h>
static int read_cmd(int fd,unsigned op,unsigned arg,unsigned char *buf){
 struct mmc_ioc_cmd c={.opcode=op,.arg=arg,.flags=0x35,.blksz=512,.blocks=1};
 if(op!=8 && op!=17)return 1;
 memset(buf,0x55,512);mmc_ioc_cmd_set_data(c,buf);
 if(ioctl(fd,MMC_IOC_CMD,&c)){perror("MMC_IOC_CMD");return 1;}
 fprintf(stderr,"CMD%u arg=%08x R1=%08x\n",op,arg,c.response[0]);
 return !!(c.response[0]&0xfdffa080U);
}
int main(void){
 int fd=open("/dev/mmcblk1",O_RDONLY);int ro=0;uint64_t size=0;unsigned char buf[512];
 if(fd<0||ioctl(fd,BLKROGET,&ro)||ro!=1||ioctl(fd,BLKGETSIZE64,&size)||size!=3670016ULL*512)return 1;
 if(read_cmd(fd,8,0,buf))return 1;
 if(fwrite(buf,1,512,stdout)!=512)return 1;
 /* Known byte-addressed 1.75GiB card: verify GPT before any further reads. */
 if(read_cmd(fd,17,512,buf)||memcmp(buf,"EFI PART",8))return 1;
 if(fwrite(buf,1,512,stdout)!=512)return 1;
 const unsigned lbas[]={1482800,1484848,1481748,1481749};
 for(unsigned j=0;j<4;j++)for(unsigned i=0;i<8;i++){
  if(read_cmd(fd,17,lbas[j]*512U,buf))return 1;
  if(fwrite(buf,1,512,stdout)!=512)return 1;
 }
 return close(fd)!=0;
}

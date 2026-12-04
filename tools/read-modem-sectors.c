// SPDX-License-Identifier: BSD-3-Clause
/* Read-only recovery of sectors of the verified single-extent LWG modem/DSP images.
 * Input: strictly increasing logical file sector indices, one per line.
 * Output: fixed 512-byte records, 16 samples per index, no writes to media. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <linux/fs.h>
#define SECTOR 512U
#define REPEATS 16
int main(int argc,char **argv)
{
 uint64_t base=360448ULL*512+586137600ULL;
 unsigned image_size=9617524U;
 if(argc==2 && !strcmp(argv[1],"lwg-dsp")){
  base=360448ULL*512+576077824ULL;image_size=1411752U;
 }else if(argc!=1)return 2;
 int fd=open("/dev/mmcblk1",O_RDONLY|O_DIRECT|O_CLOEXEC),ro=0,rc=1;
 uint64_t size=0;void *buf=NULL;char line[64];long prev=-1;unsigned count=0;
 if(fd<0||ioctl(fd,BLKROGET,&ro)||ro!=1||ioctl(fd,BLKGETSIZE64,&size)||size!=3670016ULL*512)goto out;
 if(posix_memalign(&buf,4096,4096))goto out;
 if(pread(fd,buf,512,512)!=512||memcmp(buf,"EFI PART",8))goto out;
 while(fgets(line,sizeof(line),stdin)){
  char *end;errno=0;long idx=strtol(line,&end,10);
  if(errno||end==line||strcmp(end,"\n")||idx<=prev||idx<0||idx>=(image_size+511)/512||++count>4096)goto out;
  prev=idx;
  for(unsigned i=0;i<REPEATS;i++){
   off_t off=(off_t)(base+(uint64_t)idx*SECTOR);
   if(pread(fd,buf,SECTOR,off)!=SECTOR){perror("pread");goto out;}
   if(fwrite(buf,1,SECTOR,stdout)!=SECTOR)goto out;
  }
 }
 if(!count||ferror(stdin)||fflush(stdout))goto out;
 rc=0;
out:free(buf);if(fd>=0)close(fd);return rc;
}

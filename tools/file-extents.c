/* SPDX-License-Identifier: BSD-3-Clause */
/* Read-only FIEMAP query for mapping original firmware file offsets to LBAs. */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <inttypes.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <linux/fiemap.h>
#include <linux/fs.h>
int main(int argc,char **argv){
 if(argc!=2)return 2;
 int fd=open(argv[1],O_RDONLY|O_NOFOLLOW);if(fd<0){perror("open");return 1;}
 struct stat st;if(fstat(fd,&st)||!S_ISREG(st.st_mode))return 1;
 const unsigned cap=256;
 struct fiemap *fm=calloc(1,sizeof(*fm)+cap*sizeof(struct fiemap_extent));if(!fm)return 1;
 fm->fm_length=UINT64_MAX;fm->fm_extent_count=cap;
 if(ioctl(fd,FS_IOC_FIEMAP,fm)){perror("FIEMAP");return 1;}
 printf("SIZE %"PRIu64"\n",(uint64_t)st.st_size);
 for(unsigned i=0;i<fm->fm_mapped_extents;i++){
  struct fiemap_extent *e=&fm->fm_extents[i];
  printf("EXTENT %"PRIu64" %"PRIu64" %"PRIu64" %08x\n",(uint64_t)e->fe_logical,(uint64_t)e->fe_physical,(uint64_t)e->fe_length,e->fe_flags);
  if(e->fe_flags&~FIEMAP_EXTENT_LAST)return 1;
 }
 int ok=fm->fm_mapped_extents && (fm->fm_extents[fm->fm_mapped_extents-1].fe_flags&FIEMAP_EXTENT_LAST);
 free(fm);close(fd);return !ok;
}

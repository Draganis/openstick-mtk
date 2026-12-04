// SPDX-License-Identifier: GPL-2.0-only
/* Read only from the allocator-owned window. Run after a completed probe. */
#include <linux/module.h>
#include <linux/slab.h>
#include <linux/vmalloc.h>
#include <linux/unaligned.h>
#include <linux/sizes.h>
extern int openstick_consys_emi_snapshot(unsigned int offset,void *dst,size_t len);
static int __init lab_init(void)
{
 u8 *buf;unsigned int off,i,n,count=0;int ret;
 buf=kvmalloc(SZ_1M,GFP_KERNEL);if(!buf)return -ENOMEM;
 ret=openstick_consys_emi_snapshot(0,buf,SZ_1M);if(ret)goto out;
 pr_info("openstick EMI trace control start=%08x len=%08x index=%08x\n",get_unaligned_le32(buf+0x8001c),get_unaligned_le32(buf+0x80020),get_unaligned_le32(buf+0x80024));
 print_hex_dump(KERN_INFO,"openstick EMI control ",DUMP_PREFIX_OFFSET,16,1,buf+0x80000,0x48,false);
 for(off=0;off<SZ_1M;off+=SZ_4K){
  n=0;for(i=0;i<SZ_4K;i++)n+=buf[off+i]!=0;
  if(n){count++;pr_info("openstick EMI page offset=%05x nonzero=%u\n",off,n);}
 }
 pr_info("openstick EMI total nonzero pages=%u\n",count);
 print_hex_dump(KERN_INFO,"openstick EMI trace ",DUMP_PREFIX_OFFSET,16,1,buf+0x80400,256,true);
 /* The reported firmware pointer is data, never map or dereference it.
  * Only translate addresses already inside the dedicated 1MiB window. */
 off=get_unaligned_le32(buf+0x8001c);n=get_unaligned_le32(buf+0x80020);
 if(off>=0xf0000000U&&off<0xf0100000U){off-=0xf0000000U;n=min_t(unsigned int,n,256);n=min_t(unsigned int,n,SZ_1M-off);if(n)print_hex_dump(KERN_INFO,"openstick EMI reported print ",DUMP_PREFIX_OFFSET,16,1,buf+off,n,true);}
 ret=0;
out:kvfree(buf);return ret;
}
static void __exit lab_exit(void){}
module_init(lab_init);module_exit(lab_exit);MODULE_LICENSE("GPL");MODULE_DESCRIPTION("OpenStick read-only coherent EMI trace snapshot");

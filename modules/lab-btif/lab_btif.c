// SPDX-License-Identifier: GPL-2.0-only
/* AP-side BTIF snapshot and opt-in internal loopback only. No remote commands. */
#include <linux/module.h>
#include <linux/of.h>
#include <linux/io.h>
#include <linux/ioport.h>
#include <linux/iopoll.h>
#include <linux/delay.h>
#define BASE 0x1100c000
#define SIZE 0x1000
static bool loopback;
module_param(loopback,bool,0400);
static bool capture;
module_param(capture,bool,0400);
static const unsigned int offsets[]={4,0xc,0x14,0x48,0x4c,0x54,0x60,0x68,0x6c};
static int __init lab_init(void)
{
 void __iomem *p,*b; unsigned int old[ARRAY_SIZE(offsets)],v; int i,ret=0; bool changed=false;
 /* Local loopback only: pattern + WMT mandatory-mode read frames.
  * STP task4, payload20, zero checksum/CRC per vendor stp_core.c.
  * GEN_HCR/HVR/FVR are internal WMT protocol addresses. */
 static const u8 pattern[]={0x00,0xff,0x55,0xaa,0x12,0x34,0x80,0x7f,
  0x80,0x40,0x14,0,1,8,0x10,0,2,1,0,1,8,0,0,0x80,0,0,0,0,0xff,0xff,0,0,0,0,
  0x80,0x40,0x14,0,1,8,0x10,0,2,1,0,1,0,0,0,0x80,0,0,0,0,0xff,0xff,0,0,0,0,
  0x80,0x40,0x14,0,1,8,0x10,0,2,1,0,1,4,0,0,0x80,0,0,0,0,0xff,0xff,0,0,0,0};
 if(!of_machine_is_compatible("hilan,ufi6735w-v1.1"))return -ENODEV;
 p=ioremap(0x10002000,0x1000);if(!p)return -ENOMEM;
 v=readl(p+0x18);iounmap(p);if(v&BIT(22))return -EIO; /* already on; don't change clock ownership */
 if(!request_mem_region(BASE,SIZE,"openstick-btif-lab"))return -EBUSY;
 b=ioremap(BASE,SIZE);if(!b){ret=-ENOMEM;goto release;}
 for(i=0;i<ARRAY_SIZE(offsets);i++){old[i]=readl(b+offsets[i]);pr_info("openstick BTIF pre %02x=%08x\n",offsets[i],old[i]);}
 if(capture){
  /* Read only already-pending FIFO data, no transmit/reset/IRQ changes. */
  if(loopback||old[0]||old[1]||(old[3]&1)||(old[4]&3)||(old[6]&BIT(7))){ret=-EBUSY;goto unmap;}
  for(i=0;i<256;i++){
   v=readl(b+0x14);if(!(v&BIT(0)))break;
   v=readl(b)&0xff;pr_info("openstick BTIF pending byte %d=%02x\n",i,v);
  }
  v=readl(b+0x14);pr_info("openstick BTIF captured=%d LSR=%08x\n",i,v);
  if(v&BIT(0))ret=-EOVERFLOW;
  goto unmap;
 }
 if(!loopback)goto unmap;
 /* Refuse active IRQ, DMA, pending FIFO, sleep or non-normal mode. */
 if(old[0]||old[1]||(old[2]&0x61)!=0x60||old[3]&1||old[4]&3||old[6]&BIT(7)){ret=-EBUSY;goto unmap;}
 writel(old[6]|BIT(7),b+0x60);changed=true;
 if(readl(b+0x60)!=(old[6]|BIT(7))){ret=-EIO;goto rollback;}
 for(i=0;i<ARRAY_SIZE(pattern);i++){
  ret=readl_poll_timeout(b+0x14,v,v&BIT(6),10,20000);if(ret)break;
  if(readl(b+0x60)!=(old[6]|BIT(7))){ret=-EIO;break;}
  writeb(pattern[i],b);wmb();
  ret=readl_poll_timeout(b+0x14,v,v&BIT(0),10,20000);if(ret)break;
  v=readl(b)&0xff;pr_info("openstick BTIF loop byte %d tx=%02x rx=%02x\n",i,pattern[i],v);
  if(v!=pattern[i]){ret=-EIO;break;}
 }
rollback:
 /* Keep local loopback selected until FIFO empty, even on failure. */
 if(changed){int t=readl_poll_timeout(b+0x14,v,(v&0x61)==0x60,10,20000);if(t){pr_err("openstick BTIF FIFO not idle; preserving loopback\n");ret=t;goto unmap;}writel(old[6],b+0x60);if(readl(b+0x60)!=old[6])ret=-EIO;}
 for(i=0;i<ARRAY_SIZE(offsets);i++){v=readl(b+offsets[i]);pr_info("openstick BTIF post %02x=%08x\n",offsets[i],v);if(v!=old[i])ret=-EIO;}
 pr_info("openstick BTIF loopback result=%d\n",ret);
unmap:iounmap(b);
release:release_mem_region(BASE,SIZE);return ret;
}
static void __exit lab_exit(void){}
module_init(lab_init);module_exit(lab_exit);MODULE_LICENSE("GPL");MODULE_DESCRIPTION("OpenStick local BTIF FIFO probe");

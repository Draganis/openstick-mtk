// SPDX-License-Identifier: GPL-2.0-only
/* Allocate and retain a dedicated coherent EMI window. No radio MMIO writes. */
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/dma-mapping.h>
#include <linux/dma-direct.h>
#include <linux/io.h>
#include <linux/sizes.h>
static struct platform_device *pdev;
static void *cpu;
static dma_addr_t dma;
static phys_addr_t phys,window;
static unsigned long long window_base;
static int get_window(char *buf,const struct kernel_param *kp){return sysfs_emit(buf,"0x%llx\n",window_base);}
static const struct kernel_param_ops window_ops={.get=get_window};
module_param_cb(window_base,&window_ops,NULL,0444);
/* Published only after coherent allocation and full RAM test succeed. */
u64 openstick_consys_emi_base(void);
u64 openstick_consys_emi_base(void){return window_base;}
EXPORT_SYMBOL_GPL(openstick_consys_emi_base);
/* Copy exclusively from the live allocator-owned coherent window. No arbitrary
 * physical memory mapping or mutable address exposed to userspace. */
int openstick_consys_emi_snapshot(unsigned int offset,void *dst,size_t len);
int openstick_consys_emi_snapshot(unsigned int offset,void *dst,size_t len)
{
 if(!window_base||!cpu||!dst||offset>SZ_1M||len>SZ_1M-offset)return -EINVAL;
 dma_rmb();memcpy(dst,(u8 *)cpu+(window-phys)+offset,len);dma_rmb();
 return 0;
}
EXPORT_SYMBOL_GPL(openstick_consys_emi_snapshot);

static int __init lab_init(void)
{
 struct platform_device_info info={.name="openstick-consys-emi-lab",.id=PLATFORM_DEVID_NONE,.dma_mask=DMA_BIT_MASK(32)};
 void __iomem *m;u32 *words;size_t i;int ret=0;
 if(!of_machine_is_compatible("hilan,ufi6735w-v1.1"))return -ENODEV;
 m=ioremap(0x10000320,4);if(!m)return -ENOMEM;
 if(readl(m)!=0)ret=-EBUSY;
 iounmap(m);
 if(ret)return ret;
 pdev=platform_device_register_full(&info);if(IS_ERR(pdev))return PTR_ERR(pdev);
 ret=dma_set_mask_and_coherent(&pdev->dev,DMA_BIT_MASK(32));if(ret)goto unregister;
 cpu=dma_alloc_coherent(&pdev->dev,SZ_2M,&dma,GFP_KERNEL);if(!cpu){ret=-ENOMEM;goto unregister;}
 phys=dma_to_phys(&pdev->dev,dma);window=ALIGN(phys,SZ_2M);
 if(phys!=dma||phys<0x48000000ULL||phys+SZ_2M>0x50000000ULL||window+SZ_1M>phys+SZ_2M){ret=-ERANGE;goto free;}
 words=cpu;
 for(i=0;i<SZ_2M/4;i++)WRITE_ONCE(words[i],0xa5c35a3cU^(u32)i);
 dma_wmb();
 for(i=0;i<SZ_2M/4;i++)if(READ_ONCE(words[i])!=(0xa5c35a3cU^(u32)i)){ret=-EIO;goto free;}
 for(i=0;i<SZ_2M/4;i++)WRITE_ONCE(words[i],~(0xa5c35a3cU^(u32)i));
 dma_wmb();
 for(i=0;i<SZ_2M/4;i++)if(READ_ONCE(words[i])!=~(0xa5c35a3cU^(u32)i)){ret=-EIO;goto free;}
 memset(cpu,0,SZ_2M);dma_wmb();
 for(i=0;i<SZ_2M/4;i++)if(READ_ONCE(words[i])){ret=-EIO;goto free;}
 window_base=window;
 pr_info("openstick EMI coherent allocation phys=%pa dma=%pad size=%u window=%pa size=%u full RAM test passed\n",&phys,&dma,SZ_2M,&window,SZ_1M);
 return 0;
free:dma_free_coherent(&pdev->dev,SZ_2M,cpu,dma);
unregister:platform_device_unregister(pdev);return ret;
}
/* Intentionally permanent while booted. No free after potential remote use. */
module_init(lab_init);MODULE_LICENSE("GPL");MODULE_DESCRIPTION("OpenStick dedicated coherent CONSYS EMI allocation");

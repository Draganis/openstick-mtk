// SPDX-License-Identifier: GPL-2.0-only
/* Bounded MT6735 SPM-v1 CONN clock-buffer request test, no firmware. */
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>
#include <linux/mfd/syscon.h>
#include <linux/regmap.h>
#include <linux/regulator/consumer.h>
#include <linux/mfd/mt6328/registers.h>
#include <linux/delay.h>
#include <linux/iopoll.h>
#include <linux/io.h>
static bool read_id;
module_param(read_id,bool,0400);
#define REQ 0x014
#define PCM13 0x3b4
#define BUF 0x614
#define REQ_BIT BIT(17)
#define ACK_BIT BIT(5)
#define CONN_BIT BIT(0)
static int __init lab_init(void)
{
 struct regmap *spm,*infra,*pmic;struct device_node *np;struct platform_device *pdev;struct regulator *rail;
 unsigned int r,b,v,p1,p2,pc,protect,gate,rail0,rail1=0,mode,sd0,sd1,ack0;int ret,t;bool enabled=false,req=false,buf=false;
 if(!of_machine_is_compatible("hilan,ufi6735w-v1.1"))return -ENODEV;
 spm=syscon_regmap_lookup_by_compatible("mediatek,mt6735-scpsys");if(IS_ERR(spm))return PTR_ERR(spm);
 infra=syscon_regmap_lookup_by_compatible("mediatek,mt6735-infracfg");if(IS_ERR(infra))return PTR_ERR(infra);
 np=of_find_node_by_path("/soc/pwrap@10001000");if(!np)return -ENODEV;pdev=of_find_device_by_node(np);of_node_put(np);if(!pdev)return -ENODEV;
 pmic=dev_get_regmap(&pdev->dev,NULL);if(!pmic){ret=-ENODEV;goto put;}
#define RD(m,o,x) do {ret=regmap_read(m,o,&x);if(ret)goto put;}while(0)
 RD(spm,0x0,v);if(v!=1){ret=-EINVAL;goto put;}
 RD(spm,REQ,r);RD(spm,BUF,b);RD(spm,PCM13,ack0);RD(spm,0x60c,p1);RD(spm,0x610,p2);RD(spm,0x280,pc);RD(infra,0x228,protect);RD(infra,0x48,gate);
 RD(pmic,MT6328_VCN18_CON0,rail0);RD(pmic,MT6328_VCN28_CON0,mode);RD(pmic,MT6328_VMC_CON0,sd0);RD(pmic,MT6328_VMCH_CON0,sd1);
 pr_info("openstick CONN clock pre req=%08x buf=%08x pcm13=%08x rail=%04x vcn28=%04x\n",r,b,ack0,rail0,mode);
 if(r!=0x60015830||b!=0||pc!=0xd||(p1&3)!=3||(p2&3)!=3||(protect&0x104)||(gate&BIT(15))||rail0!=0x100||mode!=0x100||sd0!=0xc102||sd1!=0xc102){ret=-EINVAL;goto put;}
 rail=regulator_get(NULL,"openstick-vcn18-lab");if(IS_ERR(rail)){ret=PTR_ERR(rail);goto put;}
 if(regulator_is_enabled(rail)!=0||regulator_get_voltage(rail)!=1800000){ret=-EINVAL;goto release;}
 ret=regulator_enable(rail);if(ret)goto release;enabled=true;usleep_range(200,400);
 ret=regmap_read(pmic,MT6328_VCN18_CON0,&v);if(ret||((v&0x8002)!=0x8002)){ret=ret?:-EIO;goto rollback;}
 req=true;ret=regmap_update_bits(spm,REQ,REQ_BIT,REQ_BIT);if(ret)goto rollback;
 ret=regmap_read(spm,REQ,&v);if(ret||v!=(r|REQ_BIT)){ret=ret?:-EIO;goto rollback;}
 usleep_range(3000,3500);
 ret=regmap_read_poll_timeout(spm,PCM13,v,v&ACK_BIT,1000,12000);if(ret)goto rollback;
 pr_info("openstick CONN clock request readback=%08x pcm13=%08x (initial ack=%d)\n", (unsigned int)(r|REQ_BIT),v,!!(ack0&ACK_BIT));
 buf=true;ret=regmap_update_bits(spm,BUF,CONN_BIT,CONN_BIT);if(ret)goto rollback;
 ret=regmap_read(spm,BUF,&v);if(ret||v!=(b|CONN_BIT)){ret=ret?:-EIO;goto rollback;}
 pr_info("openstick CONN clock buffer readback=%08x\n",v);msleep(20);
 if(read_id){
  void __iomem *idreg=ioremap(0x18070000,0x200);unsigned int id,id2,id3;
  if(!idreg){ret=-ENOMEM;goto rollback;}
  pr_info("openstick CONN first ID read at 18070008 (no reset changes)\n");
  id=readl(idreg+8);
  pr_info("openstick CONN ID first=%08x\n",id);
  if(id==0x321||id==0x335||id==0x337){id2=readl(idreg+8);id3=readl(idreg+8);pr_info("openstick CONN ID repeat=%08x %08x\n",id2,id3);if(id!=id2||id!=id3)ret=-EIO;}
  else ret=-ENODEV;
  iounmap(idreg);
 }
rollback:
 if(buf){t=regmap_update_bits(spm,BUF,CONN_BIT,b&CONN_BIT);if(t)ret=t;}
 if(req){t=regmap_update_bits(spm,REQ,REQ_BIT,r&REQ_BIT);if(t)ret=t;}
 if(enabled){t=regulator_disable(rail);if(t)ret=t;}
 msleep(20);
 t=regmap_read(spm,REQ,&v);if(t||v!=r)ret=-EIO;
 t=regmap_read(spm,BUF,&v);if(t||v!=b)ret=-EIO;
 t=regmap_read(pmic,MT6328_VCN18_CON0,&rail1);if(t||rail1!=rail0)ret=-EIO;
 t=regmap_read(pmic,MT6328_VCN28_CON0,&v);if(t||v!=mode)ret=-EIO;
 t=regmap_read(pmic,MT6328_VMC_CON0,&v);if(t||v!=sd0)ret=-EIO;
 t=regmap_read(pmic,MT6328_VMCH_CON0,&v);if(t||v!=sd1)ret=-EIO;
 pr_info("openstick CONN clock rollback ret=%d VCN18=%04x\n",ret,rail1);
release:regulator_put(rail);
put:put_device(&pdev->dev);return ret;
#undef RD
}
static void __exit lab_exit(void){}
module_init(lab_init);module_exit(lab_exit);MODULE_LICENSE("GPL");MODULE_DESCRIPTION("OpenStick bounded CONN clock request test");

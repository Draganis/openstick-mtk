// SPDX-License-Identifier: GPL-2.0-only
/* Experimental activation of prepowered eMMC. No PMIC writes. */
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>
#include <linux/regmap.h>
#include <linux/mfd/mt6328/registers.h>
#include "emmc_overlay_blob.h"
static int ovcs_id=-1;
static int __init lab_init(void)
{
 struct device_node *np; struct platform_device *pdev; struct regmap *map;
 unsigned int en,sel,io,sd,sdh; int ret;
 if(!of_machine_is_compatible("hilan,ufi6735w-v1.1"))return -ENODEV;
 np=of_find_node_by_path("/soc/mmc@11230000");if(!np)return -ENODEV;
 ret=of_device_is_available(np);of_node_put(np);if(ret)return -EBUSY;
 np=of_find_node_by_path("/soc/pwrap@10001000");if(!np)return -ENODEV;
 pdev=of_find_device_by_node(np);of_node_put(np);if(!pdev)return -ENODEV;
 map=dev_get_regmap(&pdev->dev,NULL);if(!map){ret=-ENODEV;goto put;}
 ret=regmap_read(map,MT6328_VEMC_3V3_CON0,&en);if(ret)goto put;
 ret=regmap_read(map,MT6328_ADLDO_ANA_CON11,&sel);if(ret)goto put;
 ret=regmap_read(map,MT6328_VIO18_CON0,&io);if(ret)goto put;
 ret=regmap_read(map,MT6328_VMC_CON0,&sd);if(ret)goto put;
 ret=regmap_read(map,MT6328_VMCH_CON0,&sdh);if(ret)goto put;
 pr_info("openstick eMMC preflight VEMC=%04x selector=%04x VIO18=%04x VMC=%04x VMCH=%04x\n",en,sel,io,sd,sdh);
 if((en&0x8002)!=0x8002||(sel&0x30)!=0x20||(io&0x8002)!=0x8002||sd!=0xc102||sdh!=0xc102){ret=-EINVAL;goto put;}
 ret=of_overlay_fdt_apply(emmc_overlay_blob,sizeof(emmc_overlay_blob),&ovcs_id,NULL);
 pr_info("openstick eMMC overlay ret=%d id=%d\n",ret,ovcs_id);
 if(ret&&ovcs_id>=0)of_overlay_remove(&ovcs_id);
put:put_device(&pdev->dev);return ret;
}
module_init(lab_init);
MODULE_LICENSE("GPL");MODULE_DESCRIPTION("OpenStick lab prepowered eMMC activation");

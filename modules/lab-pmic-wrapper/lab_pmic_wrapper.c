// SPDX-License-Identifier: GPL-2.0-only
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/io.h>
#include <linux/iopoll.h>
#include "pmic_overlay_blob.h"
static int ovcs_id = -1;
static int __init lab_init(void)
{
    struct device_node *np;
    void __iomem *base;
    int ret;
    u32 en, wacs, init, status;
    if (!of_machine_is_compatible("hilan,ufi6735w-v1.1")) return -ENODEV;
    np = of_find_node_by_path("/soc/pwrap@10001000");
    if (!np) return -ENODEV;
    ret = of_device_is_available(np) || !of_device_is_compatible(np, "mediatek,mt6735m-pwrap");
    of_node_put(np);
    if (ret) return -EBUSY;
    base = ioremap(0x10001000, 0x250);
    if (!base) return -ENOMEM;
    en = readl(base+4);
    wacs = readl(base+0x98);
    init = readl(base+0x9c);
    status = readl(base+0xa4);
    pr_info("openstick PMIC preflight en=%08x wacs=%08x init=%08x status=%08x\n", en,wacs,init,status);
    ret = -EIO;
    if (en == 1 && wacs == 1 && init == 1)
        ret = readl_poll_timeout(base+0xa4,status,(status&0x370000)==0x300000,1000,500000);
    pr_info("openstick PMIC preflight final status=%08x ret=%d\n",status,ret);
    iounmap(base);
    if (ret) return ret;
    ret = of_overlay_fdt_apply(pmic_overlay_blob, sizeof(pmic_overlay_blob), &ovcs_id, NULL);
    pr_info("openstick PMIC wrapper overlay ret=%d id=%d\n",ret,ovcs_id);
    if (ret && ovcs_id >= 0) of_overlay_remove(&ovcs_id);
    return ret;
}
/* Intentionally no exit: do not detach active wrapper in a running system. */
module_init(lab_init);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("OpenStick lab preinitialized PMIC wrapper only");

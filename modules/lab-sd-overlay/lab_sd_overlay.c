// SPDX-License-Identifier: GPL-2.0-only
#include <linux/module.h>
#include <linux/init.h>
#include <linux/of.h>
#include <linux/errno.h>
#include "sd_overlay_blob.h"
static int ovcs_id = -1;
static int __init lab_sd_init(void)
{
    struct device_node *np;
    int ret;
    if (!of_machine_is_compatible("hilan,ufi6735w-v1.1"))
        return -ENODEV;
    np = of_find_node_by_path("/soc/mmc@11230000");
    if (!np) return -ENODEV;
    ret = of_device_is_available(np);
    of_node_put(np);
    if (ret) return -EBUSY;
    np = of_find_node_by_path("/soc/mmc@11240000");
    if (!np) return -ENODEV;
    ret = of_device_is_available(np);
    of_node_put(np);
    if (ret) return -EBUSY;
    ret = of_overlay_fdt_apply(sd_overlay_blob, sizeof(sd_overlay_blob), &ovcs_id, NULL);
    pr_info("openstick lab SD overlay: result=%d id=%d\n", ret, ovcs_id);
    if (ret && ovcs_id >= 0) {
        int cleanup = of_overlay_remove(&ovcs_id);
        pr_warn("openstick SD overlay failed: cleanup=%d\n", cleanup);
    }
    return ret;
}
static void __exit lab_sd_exit(void)
{
    int ret = of_overlay_remove(&ovcs_id);
    pr_info("openstick lab SD overlay removal: %d\n", ret);
}
module_init(lab_sd_init);
module_exit(lab_sd_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Experimental OpenStick prepowered microSD-only overlay");

// SPDX-License-Identifier: GPL-2.0-only
/* Narrow lab adapter using the real pwrap regmap and regulator core.
 * No MFD IRQ guess, no registration of CPU/SD/USB supplies. */
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>
#include <linux/regmap.h>
#include <linux/regulator/driver.h>
#include <linux/regulator/machine.h>
#include <linux/regulator/consumer.h>
#include <linux/mfd/mt6328/registers.h>
#include <linux/delay.h>
static bool pulse;
module_param(pulse,bool,0400);
static const unsigned int regs[]={ MT6328_HWCID, MT6328_SWCID, MT6328_VPROC_CON9, MT6328_VCORE1_CON9, MT6328_VSYS22_CON9, MT6328_VLTE_CON9, MT6328_VUSB33_CON0, MT6328_VIO18_CON0, MT6328_VMCH_CON0, MT6328_VMC_CON0, MT6328_VCN18_CON0, MT6328_VCN28_CON0, MT6328_VCN33_CON0, MT6328_VCN33_CON1, MT6328_VCN33_CON2, MT6328_ADLDO_ANA_CON6 };
#define VCN18_INDEX 10
static int snapshot(struct regmap *map,unsigned int *v,const char *label)
{
    int i,ret;
    for(i=0;i<ARRAY_SIZE(regs);i++) {
        ret=regmap_read(map,regs[i],&v[i]); if(ret) return ret;
        pr_info("openstick VCN18 %s %04x=%04x\n",label,regs[i],v[i]);
    }
    return 0;
}
static int lab_status(struct regulator_dev *rdev)
{
    unsigned int val;
    int ret=regmap_read(rdev_get_regmap(rdev),MT6328_VCN18_CON0,&val);
    return ret ? ret : (val & BIT(15) ? REGULATOR_STATUS_ON : REGULATOR_STATUS_OFF);
}
static const struct regulator_ops lab_ops={
    .list_voltage=regulator_list_voltage_linear,
    .enable=regulator_enable_regmap,.disable=regulator_disable_regmap,
    .is_enabled=regulator_is_enabled_regmap,.get_status=lab_status,
};
static const struct regulator_desc lab_desc={
    .name="openstick-vcn18-lab",.type=REGULATOR_VOLTAGE,.owner=THIS_MODULE,
    .ops=&lab_ops,.n_voltages=1,.fixed_uV=1800000,.min_uV=1800000,
    .enable_reg=MT6328_VCN18_CON0,.enable_mask=BIT(1),.enable_time=264,
};
static const struct regulator_init_data lab_initdata={.constraints={.name="openstick-vcn18-lab",.min_uV=1800000,.max_uV=1800000,.valid_ops_mask=REGULATOR_CHANGE_STATUS}};
static struct regulator_dev *rdev;
static struct platform_device *pdev;
static int __init lab_init(void)
{
    struct device_node *np;
    struct regmap *map;
    struct regulator *r;
    struct regulator_config cfg={};
    unsigned int before[ARRAY_SIZE(regs)],after[ARRAY_SIZE(regs)],on;
    int ret,i,offret;
    if (!of_machine_is_compatible("hilan,ufi6735w-v1.1")) return -ENODEV;
    np=of_find_node_by_path("/soc/pwrap@10001000/pmic");
    if(!np) return -ENODEV;
    ret=of_device_is_available(np);of_node_put(np);if(ret) return -EBUSY;
    np=of_find_node_by_path("/soc/pwrap@10001000");if(!np) return -ENODEV;
    pdev=of_find_device_by_node(np);of_node_put(np);if(!pdev) return -ENODEV;
    map=dev_get_regmap(&pdev->dev,NULL);if(!map){ret=-ENODEV;goto put;}
    ret=snapshot(map,before,"before");if(ret) goto put;
    if(before[0]!=0x2830 || before[1]!=0x2820 || before[VCN18_INDEX]!=0x0100 || before[8]!=0xc102 || before[9]!=0xc102){ret=-EINVAL;goto put;}
    cfg.dev=&pdev->dev;cfg.regmap=map;cfg.init_data=&lab_initdata;
    rdev=regulator_register(&pdev->dev,&lab_desc,&cfg);
    if(IS_ERR(rdev)){ret=PTR_ERR(rdev);rdev=NULL;goto put;}
    if(pulse){
        r=regulator_get(NULL,"openstick-vcn18-lab");if(IS_ERR(r)){ret=PTR_ERR(r);goto unregister;}
        if(regulator_get_voltage(r)!=1800000 || regulator_is_enabled(r)!=0){ret=-EINVAL;goto put_r;}
        ret=regulator_enable(r);
        if(ret) goto put_r;
        msleep(20);
        ret=regmap_read(map,MT6328_VCN18_CON0,&on);
        if(!ret){pr_info("openstick VCN18 pulse on=%04x\n",on);if((on & (BIT(15)|BIT(1)))!=(BIT(15)|BIT(1)))ret=-EIO;}
        offret=regulator_disable(r);if(offret)ret=offret;
        msleep(20);
put_r:  regulator_put(r);
        if(ret) pr_err("openstick VCN18 pulse failed %d\n",ret);
    }
    offret=snapshot(map,after,"after");if(offret){ret=offret;goto unregister;}
    for(i=0;i<ARRAY_SIZE(regs);i++)if(before[i]!=after[i]){pr_err("openstick rail changed %04x %04x->%04x\n",regs[i],before[i],after[i]);ret=-EIO;}
    if(ret)goto unregister;
    pr_info("openstick VCN18 regulator registered; pulse=%d snapshot restored\n",pulse);
    return 0;
unregister: regulator_unregister(rdev);rdev=NULL;
put: put_device(&pdev->dev);return ret;
}
static void __exit lab_exit(void){regulator_unregister(rdev);put_device(&pdev->dev);}
module_init(lab_init);module_exit(lab_exit);
MODULE_LICENSE("GPL");MODULE_DESCRIPTION("OpenStick VCN18-only regulator lab adapter");

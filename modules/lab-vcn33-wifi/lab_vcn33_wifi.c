// SPDX-License-Identifier: GPL-2.0-only
/* Bounded supply test only. No reset, RF, firmware, VCN28 or selector changes. */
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
static const unsigned int regs[]={ MT6328_HWCID, MT6328_SWCID, MT6328_VPROC_CON9, MT6328_VCORE1_CON9, MT6328_VSYS22_CON9, MT6328_VLTE_CON9, MT6328_VUSB33_CON0, MT6328_VIO18_CON0, MT6328_VMCH_CON0, MT6328_VMC_CON0, MT6328_VCN18_CON0, MT6328_VCN28_CON0, MT6328_VCN33_CON0, MT6328_VCN33_CON1, MT6328_VCN33_CON2, MT6328_ADLDO_ANA_CON6 };
static struct regulator_dev *rdev;
static struct platform_device *pdev;
static const struct regulator_ops ops={.list_voltage=regulator_list_voltage_linear,.enable=regulator_enable_regmap,.disable=regulator_disable_regmap,.is_enabled=regulator_is_enabled_regmap};
static const struct regulator_desc desc={.name="openstick-vcn33-wifi-lab",.type=REGULATOR_VOLTAGE,.owner=THIS_MODULE,.ops=&ops,.n_voltages=1,.fixed_uV=3300000,.min_uV=3300000,.enable_reg=MT6328_VCN33_CON1,.enable_mask=BIT(1),.enable_time=264};
static const struct regulator_init_data initdata={.constraints={.name="openstick-vcn33-wifi-lab",.min_uV=3300000,.max_uV=3300000,.valid_ops_mask=REGULATOR_CHANGE_STATUS}};
static int snapshot(struct regmap *map,unsigned int *v,const char *label)
{
 int i,ret;for(i=0;i<ARRAY_SIZE(regs);i++){ret=regmap_read(map,regs[i],&v[i]);if(ret)return ret;pr_info("openstick VCN33 %s %04x=%04x\n",label,regs[i],v[i]);}return 0;
}
static int __init lab_init(void)
{
 struct device_node *np;struct regmap *map;struct regulator *a,*b;struct regulator_config cfg={};unsigned int before[ARRAY_SIZE(regs)],after[ARRAY_SIZE(regs)],on[ARRAY_SIZE(regs)];int ret,i,t;bool a_on=false,b_on=false;
 if(!of_machine_is_compatible("hilan,ufi6735w-v1.1"))return -ENODEV;
 np=of_find_node_by_path("/soc/pwrap@10001000/pmic");if(!np)return -ENODEV;ret=of_device_is_available(np);of_node_put(np);if(ret)return -EBUSY;
 np=of_find_node_by_path("/soc/pwrap@10001000");if(!np)return -ENODEV;pdev=of_find_device_by_node(np);of_node_put(np);if(!pdev)return -ENODEV;
 map=dev_get_regmap(&pdev->dev,NULL);if(!map){ret=-ENODEV;goto put;}
 ret=snapshot(map,before,"before");if(ret)goto put;
 if(before[0]!=0x2830||before[1]!=0x2820||before[8]!=0xc102||before[9]!=0xc102||before[10]!=0x0100||before[11]!=0x0100||before[12]!=0x0100||before[13]!=0||before[14]!=0||before[15]!=0x8000){ret=-EINVAL;goto put;}
 cfg.dev=&pdev->dev;cfg.regmap=map;cfg.init_data=&initdata;rdev=regulator_register(&pdev->dev,&desc,&cfg);if(IS_ERR(rdev)){ret=PTR_ERR(rdev);goto put;}
 a=regulator_get(NULL,"openstick-vcn18-lab");if(IS_ERR(a)){ret=PTR_ERR(a);goto unreg;}
 b=regulator_get(NULL,"openstick-vcn33-wifi-lab");if(IS_ERR(b)){ret=PTR_ERR(b);goto put_a;}
 if(regulator_get_voltage(a)!=1800000||regulator_get_voltage(b)!=3300000||regulator_is_enabled(a)!=0||regulator_is_enabled(b)!=0){ret=-EINVAL;goto put_b;}
 ret=regulator_enable(a);if(ret)goto put_b;a_on=true;msleep(20);
 ret=regmap_read(map,MT6328_VCN18_CON0,&on[10]);if(ret)goto rollback;if((on[10]&0x8002)!=0x8002){ret=-EIO;goto rollback;}
 ret=regulator_enable(b);if(ret)goto rollback;b_on=true;msleep(20);
 ret=snapshot(map,on,"on");if(ret)goto rollback;
 for(i=0;i<ARRAY_SIZE(regs);i++)if(i!=10&&i!=12&&i!=13&&on[i]!=before[i])ret=-EIO;
 if((on[10]&0x8002)!=0x8002||!(on[12]&0x8000)||on[13]!=2)ret=-EIO;
rollback:
 if(b_on){t=regulator_disable(b);if(t)ret=t;msleep(20);}
 if(a_on){t=regulator_disable(a);if(t)ret=t;msleep(20);}
put_b:regulator_put(b);
put_a:regulator_put(a);
 t=snapshot(map,after,"after");if(t){ret=t;goto unreg;}
 for(i=0;i<ARRAY_SIZE(regs);i++)if(before[i]!=after[i]){pr_err("openstick rail changed %04x %04x->%04x\n",regs[i],before[i],after[i]);ret=-EIO;}
 if(ret)goto unreg;
 pr_info("openstick VCN33 WIFI pulse succeeded; snapshot restored\n");return 0;
unreg:regulator_unregister(rdev);
put:put_device(&pdev->dev);return ret;
}
static void __exit lab_exit(void){regulator_unregister(rdev);put_device(&pdev->dev);}
module_init(lab_init);module_exit(lab_exit);MODULE_LICENSE("GPL");MODULE_DESCRIPTION("OpenStick bounded VCN33 WiFi supply test");

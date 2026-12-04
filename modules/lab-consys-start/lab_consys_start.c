// SPDX-License-Identifier: GPL-2.0-only
/* Experimental vendor CPU reset and MBIST sequence, exact live lab only. */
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
#include <linux/ioport.h>
#include <linux/ktime.h>
#include <linux/unaligned.h>
#include <linux/firmware.h>
#include <crypto/sha2.h>
#include <linux/slab.h>
#include <linux/hex.h>
#include "wmt_rx.h"
#include "emi_layout.h"
#include "stp_full.h"
extern u64 openstick_consys_emi_base(void);
extern int openstick_consys_emi_snapshot(unsigned int offset,void *dst,size_t len);
static bool stp_selftest;
module_param(stp_selftest,bool,0400);
static int stp_kernel_selftest(void)
{
 struct stp_session s={0};
 struct stp_full_frame f;
 const u8 payload[]={2,1,1,0,0};
 u8 tx[16],rx[16];
 unsigned int i;
 if(stp_vendor_crc((const u8 *)"123456789",9)!=0xbb3d)return -EINVAL;
 for(i=0;i<24;i++){
  if(stp_session_send(&s,tx,sizeof(tx),payload,sizeof(payload))!=11)return -EINVAL;
  if(stp_full_encode(rx,sizeof(rx),i&7,i&7,payload,sizeof(payload),stp_vendor_crc)!=11)return -EINVAL;
  if(stp_session_receive(&s,rx,11,&f)!=1||s.pending)return -EINVAL;
  if(stp_session_ack(&s,tx,sizeof(tx))!=4||(tx[0]&7)!=(i&7))return -EINVAL;
 }
 pr_info("openstick STP offline kernel selftest PASS\n");
 return 0;
}
static bool clock_probe;
module_param(clock_probe,bool,0400);
static bool full_probe;
module_param(full_probe,bool,0400);
static bool full_patch;
module_param(full_patch,bool,0400);
static bool patch_no_clock;
module_param(patch_no_clock,bool,0400);
static unsigned int seq_shift;
module_param(seq_shift,uint,0400);
static bool immediate_heartbeat;
module_param(immediate_heartbeat,bool,0400);
static bool inter_patch_probe;
module_param(inter_patch_probe,bool,0400);
static bool stage_trace;
module_param(stage_trace,bool,0400);
static bool rom_heartbeat;
module_param(rom_heartbeat,bool,0400);
static bool early_cal_rails;
module_param(early_cal_rails,bool,0400);
static bool direct_cal;
module_param(direct_cal,bool,0400);
static bool emi_diag;
module_param(emi_diag,bool,0400);
static bool post_patch_wake;
module_param(post_patch_wake,bool,0400);
static bool post_patch_filter;
module_param(post_patch_filter,bool,0400);
static bool post_patch_init;
module_param(post_patch_init,bool,0400);
static bool reference_patch;
module_param(reference_patch,bool,0400);
static bool start_cpu;
module_param(start_cpu,bool,0400);
static bool query;
module_param(query,bool,0400);
static bool wake;
module_param(wake,bool,0400);
static bool sample_pc;
module_param(sample_pc,bool,0400);
static int btif_wakeup(void __iomem *bt)
{
 static const u8 expected[]={0x80,0x40,6,0,2,3,2,0,0,3,0,0};
 u8 rx[128];unsigned int n=0;ktime_t until;
 /* Vendor MT6735 BTIF wake: active-low pulse, then deassert high. */
 writel(0,bt+0x64);usleep_range(64,96);writel(1,bt+0x64);wmb();
 until=ktime_add_ms(ktime_get(),1500);
 do{
  if(readl(bt+0x14)&1){if(n==sizeof(rx))return -EOVERFLOW;rx[n++]=readl(bt)&0xff;
   if(n>=sizeof(expected)&&!memcmp(rx+n-sizeof(expected),expected,sizeof(expected))){print_hex_dump(KERN_INFO,"openstick WMT wake RX ",DUMP_PREFIX_NONE,16,1,rx,n,false);return 0;}
  }else usleep_range(50,100);
 }while(ktime_before(ktime_get(),until));
 print_hex_dump(KERN_INFO,"openstick WMT wake timeout ",DUMP_PREFIX_NONE,16,1,rx,n,false);
 pr_info("openstick WMT wake timeout bytes=%u\n",n);return -ETIMEDOUT;
}
/* One transaction, no retries. A single TX deadline bounds the entire frame. */
static int btif_transaction(void __iomem *bt,const u8 *tx,size_t n,
 const u8 *expected,size_t expected_n,struct wmt_rx *rx)
{
 unsigned int i=0;int ret;ktime_t until;
 static const u8 wake_evt[]={0x80,0x40,6,0,2,3,2,0,0,3,0,0};
 if(n<10||n>1011||expected_n<10||expected_n>sizeof(rx->bytes))return -EINVAL;
 if(readl(bt+0x60)&BIT(7))return -EIO;
 if((readl(bt+0x14)&0x61)!=0x60)return -EBUSY;
 memset(rx,0,sizeof(*rx));
 until=ktime_add_ms(ktime_get(),500);
 for(i=0;i<n;i++){
  while(!(readl(bt+0x14)&BIT(5))){
   if(!ktime_before(ktime_get(),until))goto timeout;
   usleep_range(20,50);
  }
  if(!ktime_before(ktime_get(),until))goto timeout;
  writeb(tx[i],bt);wmb();
 }
 while(!(readl(bt+0x14)&BIT(6))){
  if(!ktime_before(ktime_get(),until))goto timeout;
  usleep_range(20,50);
 }
 until=ktime_add_ms(ktime_get(),1500);
 do {
  if(readl(bt+0x14)&BIT(0)){
   ret=wmt_rx_feed(rx,readl(bt)&0xff);
   if(ret<0)return ret;
   if(ret==1){
    if(rx->n==sizeof(wake_evt)&&!memcmp(rx->bytes,wake_evt,sizeof(wake_evt))){memset(rx,0,sizeof(*rx));continue;}
    if(rx->n!=expected_n||memcmp(rx->bytes,expected,expected_n))return -EPROTO;
    return 0;
   }
  }else usleep_range(50,100);
 }while(ktime_before(ktime_get(),until));
 timeout:pr_err("openstick WMT timeout tx=%u/%zu rx=%u\n",i,n,rx->n);return -ETIMEDOUT;
}
/* Full-mode transport supports WMT patch fragments and short replies. */
static int full_write(void __iomem *bt,const u8 *p,unsigned int n)
{
 ktime_t until=ktime_add_ms(ktime_get(),500);
 unsigned int i;
 for(i=0;i<n;i++){
  while(!(readl(bt+0x14)&BIT(5))){
   if(!ktime_before(ktime_get(),until))return -ETIMEDOUT;
   usleep_range(20,50);
  }
  if(!ktime_before(ktime_get(),until))return -ETIMEDOUT;
  writeb(p[i],bt);wmb();
 }
 while(!(readl(bt+0x14)&BIT(6))){
  if(!ktime_before(ktime_get(),until))return -ETIMEDOUT;
  usleep_range(20,50);
 }
 return 0;
}
static int full_exchange(void __iomem *bt,struct stp_session *s,
 const u8 *cmd,unsigned int cn,const u8 *evt,unsigned int en)
{
 u8 tx[1011],rx[128],ack[4];
 unsigned int n=0,target=0,len,total=0,frames=0;bool got=false;
 struct stp_full_frame f;int r;ktime_t until;
 r=stp_session_send(s,tx,sizeof(tx),cmd,cn);if(r<0)return r;
 r=full_write(bt,tx,r);if(r){pr_err("openstick STP TX failed opcode=%02x ret=%d\n",cmd[1],r);return r;}
 until=ktime_add_ms(ktime_get(),cmd[1]==0x14?12000:1500);
 while(ktime_before(ktime_get(),until)){
  if(!(readl(bt+0x14)&1)){usleep_range(50,100);continue;}
  if(n>=sizeof(rx))return -EOVERFLOW;
  rx[n++]=readl(bt)&255;total++;
  if(n==4){
   len=((rx[1]&15)<<8)|rx[2];target=len?len+6:4;
   if(target>sizeof(rx))return -EOVERFLOW;
  }
  if(target&&n==target){
   frames++;r=stp_session_receive(s,rx,n,&f);if(r<0){pr_err("openstick STP decode failed opcode=%02x ret=%d frame=%u bytes=%u tx=%u rx=%u pending=%u\n",cmd[1],r,frames,n,s->tx,s->rx,s->pending);return r;}
   if(r==1){
    if(got||f.len!=en||memcmp(f.payload,evt,en)){pr_err("openstick STP unexpected event opcode=%02x len=%u expected=%u duplicate=%u\n",cmd[1],f.len,en,got);return -EPROTO;}
    r=stp_session_ack(s,ack,sizeof(ack));if(r<0)return r;
    r=full_write(bt,ack,r);if(r)return r;
    got=true;
   }
   if(got&&!s->pending)return 0;
   n=target=0;
  }
 }
 pr_err("openstick STP timeout opcode=%02x bytes=%u frames=%u partial=%u target=%u event=%u tx=%u rx=%u pending=%u\n",cmd[1],total,frames,n,target,got,s->tx,s->rx,s->pending);
 return -ETIMEDOUT;
}
static int btif_full_probe(void __iomem *bt,struct stp_session *s)
{
 static const u8 q[]={1,4,1,0,4};
 static const u8 full_evt[]={2,4,6,0,0,4,0xdf,0x0e,0x68,1};
 static const u8 qtx[]={0x80,0x40,5,0,1,4,1,0,4,0,0};
 static const u8 qevt[]={0x80,0x40,10,0,2,4,6,0,0,4,0x11,0,0,0,0,0};
 static const u8 stx[]={0x80,0x40,9,0,1,4,5,0,3,0xdf,0x0e,0x68,1,0,0};
 static const u8 sevt[]={0x80,0x40,6,0,2,4,2,0,0,3,0,0};
 static const u8 dlm[][20]={
  {1,8,16,0,1,1,0,1,0x60,0,0x10,0x80,0,0,0,0,0,0x0f,0,0},
  {1,8,16,0,1,1,0,1,0x60,0,0x10,0x80,0,0,0,0,0xf0,0,0,0},
  {1,8,16,0,1,1,0,1,0x60,0,0x10,0x80,0,0,0,0,8,0,0,0}
 };
 static const u8 de[]={2,8,4,0,0,0,0,1};
 struct wmt_rx rx;int r,i;
 r=btif_transaction(bt,qtx,sizeof(qtx),qevt,sizeof(qevt),&rx);if(r)return r;
 r=btif_transaction(bt,stx,sizeof(stx),sevt,sizeof(sevt),&rx);if(r)return r;
 msleep(10);
 r=full_exchange(bt,s,q,sizeof(q),full_evt,sizeof(full_evt));if(r)return r;
 pr_info("openstick STP full mode query matched\n");
 for(i=0;i<ARRAY_SIZE(dlm);i++){
  r=full_exchange(bt,s,dlm[i],sizeof(dlm[i]),de,sizeof(de));if(r)return r;
  pr_info("openstick DLM command %d matched\n",i+1);
 }
 return 0;
}
static int btif_clock_range(void __iomem *bt,struct stp_session *s,int first,int end)
{
 static const u8 cmd[][20]={
  {1,8,16,0,1,1,0,1,0x34,3,0,0x80,0,0,1,0,255,255,255,255},
  {1,8,16,0,1,1,0,1,0x0c,1,0,0x80,0x59,0x4d,0x84,0,255,255,255,255},
  {1,8,16,0,1,1,0,1,0x0c,1,0,0x80,0,0x4d,0x84,0,255,255,255,255},
  {1,8,16,0,1,1,0,1,0x34,3,0,0x80,0,0,0,0,255,255,255,255}
 };
 static const u8 evt[]={2,8,4,0,0,0,0,1};
 int i,r;
 for(i=first;i<end;i++){
  r=full_exchange(bt,s,cmd[i],sizeof(cmd[i]),evt,sizeof(evt));
  if(r)return r;
  pr_info("openstick MCU clock command %d matched\n",i+1);
 }
 return 0;
}
static int btif_exchange(void __iomem *bt,u32 addr,u32 *answer)
{
 u8 tx[]={0x80,0x40,0x14,0,1,8,0x10,0,2,1,0,1,0,0,0,0,0,0,0,0,0xff,0xff,0,0,0,0};
 u8 expected[]={0x80,0x40,16,0,2,8,12,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0};
 struct wmt_rx rx;int ret;u32 value;
 switch(addr){case 0x80000008:value=0x335;break;case 0x80000000:case 0x80000004:value=0x8a00;break;default:return -EINVAL;}
 put_unaligned_le32(addr,tx+12);put_unaligned_le32(addr,expected+12);put_unaligned_le32(value,expected+16);
 ret=btif_transaction(bt,tx,sizeof(tx),expected,sizeof(expected),&rx);if(ret)return ret;
 *answer=get_unaligned_le32(rx.bytes+16);
 pr_info("openstick WMT MATCH address=%08x value=%08x\n",addr,*answer);return 0;
}
/* Reuse the validated mandatory-mode WMT payloads without their STP envelope. */
static int patch_exchange(void __iomem *bt,struct stp_session *s,
 const u8 *tx,unsigned int tn,const u8 *ack,unsigned int an,struct wmt_rx *rx)
{
 if(s)return full_exchange(bt,s,tx+4,tn-6,ack+4,an-6);
 return btif_transaction(bt,tx,tn,ack,an,rx);
}
/* Stage capture is bounded and buffered, to avoid printk latency between
 * WMT reset and the next request. Trace sample is not an atomic MCU snapshot. */
struct trace_sample {
 const char *phase;u64 ns;u32 pc,lsr;unsigned int tx,rx,pending;
 u8 ctrl[0x48],trace[64];int ret;
};
static struct trace_sample samples[32];
static unsigned int sample_count;
static void record_stage(const char *phase,void __iomem *mcu,void __iomem *bt,struct stp_session *s)
{
 struct trace_sample *v;
 if(!stage_trace||sample_count>=ARRAY_SIZE(samples))return;
 v=&samples[sample_count++];v->phase=phase;v->ns=ktime_get_ns();
 v->pc=readl(mcu+0x160);v->lsr=readl(bt+0x14);
 if(s){v->tx=s->tx;v->rx=s->rx;v->pending=s->pending;}
 v->ret=openstick_consys_emi_snapshot(0x80000,v->ctrl,sizeof(v->ctrl));
 if(!v->ret)v->ret=openstick_consys_emi_snapshot(0x80400,v->trace,sizeof(v->trace));
}
static void dump_stages(void)
{
 unsigned int i,j,n;char msg[65];struct trace_sample *v;
 for(i=0;i<sample_count;i++){
  v=&samples[i];n=min_t(unsigned int,get_unaligned_le32(v->ctrl+0x24),sizeof(v->trace));
  for(j=0;j<n;j++){u8 c=v->trace[j];msg[j]=(c>=32&&c<=126)?c:'.';}msg[n]=0;
  pr_info("openstick stage %s ns=%llu pc=%08x lsr=%02x tx=%u rx=%u pending=%u trace_start=%08x trace_len=%08x trace_idx=%u snapshot_ret=%d text=%s\n",v->phase,v->ns,v->pc,v->lsr,v->tx,v->rx,v->pending,get_unaligned_le32(v->ctrl+0x1c),get_unaligned_le32(v->ctrl+0x20),get_unaligned_le32(v->ctrl+0x24),v->ret,msg);
 }
}
static int heartbeat_series(void __iomem *bt,struct stp_session *s,void __iomem *mcu,bool patched)
{
 static const u8 q[]={1,8,16,0,2,1,0,1,8,0,0,0x80,0,0,0,0,0xff,0xff,0,0};
 static const u8 e[]={2,8,12,0,0,0,0,1,8,0,0,0x80,0x35,3,0,0};
 static const unsigned int delays[]={1,5,20,200,1000,2000};
 unsigned int i;int ret;
 for(i=0;i<ARRAY_SIZE(delays);i++){
  if(!(patched&&immediate_heartbeat&&i<3))msleep(delays[i]);
  record_stage(patched?"patched-pre-HCR":"rom-pre-HCR",mcu,bt,s);
  ret=full_exchange(bt,s,q,sizeof(q),e,sizeof(e));
  record_stage(patched?"patched-post-HCR":"rom-post-HCR",mcu,bt,s);
  pr_info("openstick %s heartbeat %u delay_ms=%u ret=%d\n",patched?"patched":"ROM",i+1,(patched&&immediate_heartbeat&&i<3)?0:delays[i],ret);
  if(ret)return ret;
 }
 return 0;
}
/* Small fixed-size snapshots; log metadata, not calibration or whole RAM. */
static void snapshot_emi(const char *phase)
{
 u8 buf[0x48];int ret,i;
 if(!emi_diag)return;
 ret=openstick_consys_emi_snapshot(0x80000,buf,sizeof(buf));
 if(ret){pr_info("openstick EMI snapshot %s failed=%d\n",phase,ret);return;}
 pr_info("openstick EMI control %s state=%08x host=%08x chip=%08x addr=%08x len=%08x print_idx=%08x int=%08x dump_end=%08x pages=%08x\n",phase,get_unaligned_le32(buf),get_unaligned_le32(buf+4),get_unaligned_le32(buf+0xc),get_unaligned_le32(buf+0x14),get_unaligned_le32(buf+0x18),get_unaligned_le32(buf+0x24),get_unaligned_le32(buf+0x28),get_unaligned_le32(buf+0x2c),get_unaligned_le32(buf+0x44));
 for(i=0;i<2;i++){
  unsigned int off=i?0xe0000:0x60000;
  ret=openstick_consys_emi_snapshot(off,buf,sizeof(buf));
  if(!ret)pr_info("openstick EMI patch %s offset=%x nonzero=%u first=%08x\n",phase,off,(unsigned int)(memchr_inv(buf,0,sizeof(buf))!=NULL),get_unaligned_le32(buf));
 }
}
static void compare_emi_patch(const struct firmware *fw,unsigned int offset,const char *phase)
{
 u8 *buf;size_t n=fw->size-28,i,matched=0,nonzero=0;int ret;
 if(!emi_diag||offset>0x100000||n>0x100000-offset)return;
 buf=kvmalloc(n,GFP_KERNEL);if(!buf)return;
 ret=openstick_consys_emi_snapshot(offset,buf,n);
 if(!ret){for(i=0;i<n;i++){matched+=buf[i]==fw->data[28+i];nonzero+=buf[i]!=0;}
 pr_info("openstick EMI patch compare %s offset=%x equal=%zu/%zu nonzero=%zu\n",phase,offset,matched,n,nonzero);}
 kvfree(buf);
}
/* For early calibration the existing VCN33 sequence is completed before the
 * final firmware reset, not after. All errors release only our own rails. */
static const unsigned int cal_regs[]={MT6328_VCN33_CON0,MT6328_VCN33_CON1,MT6328_VCN33_CON2,MT6328_ADLDO_ANA_CON6};
static const unsigned int cal_expected[]={0x100,0,0,0x8000};
static int cal_rails_off(struct regmap *pmic,bool *owned,int ret)
{
 int i,t;unsigned int v;
 if(!*owned)return ret;
 for(i=2;i>=1;i--){t=regmap_update_bits(pmic,cal_regs[i],BIT(3),0);if(t)ret=t;}
 for(i=2;i>=1;i--){t=regmap_update_bits(pmic,cal_regs[i],BIT(1),0);if(t)ret=t;}
 msleep(20);
 for(i=0;i<ARRAY_SIZE(cal_regs);i++){t=regmap_read(pmic,cal_regs[i],&v);if(t||v!=cal_expected[i])ret=-EIO;}
 *owned=false;
 pr_info("openstick calibration VCN33 rollback ret=%d\n",ret);
 return ret;
}
static int cal_rails_on(struct regmap *pmic,bool *owned)
{
 int ret,i;unsigned int v;
 if(*owned)return -EBUSY;
 for(i=0;i<ARRAY_SIZE(cal_regs);i++){
  ret=regmap_read(pmic,cal_regs[i],&v);if(ret)return ret;
  if(v!=cal_expected[i])return -EBUSY;
 }
 *owned=true;
 ret=regmap_update_bits(pmic,cal_regs[2],BIT(1),BIT(1));if(ret)goto off;
 ret=regmap_update_bits(pmic,cal_regs[1],BIT(1),BIT(1));if(ret)goto off;
 msleep(20);
 ret=regmap_read(pmic,cal_regs[0],&v);if(ret||!(v&BIT(15))){ret=ret?:-EIO;goto off;}
 pr_info("openstick calibration VCN33 shared on=%04x\n",v);
 ret=regmap_update_bits(pmic,cal_regs[2],BIT(3),BIT(3));if(ret)goto off;
 ret=regmap_update_bits(pmic,cal_regs[1],BIT(3),BIT(3));if(ret)goto off;
 for(i=1;i<=2;i++){ret=regmap_read(pmic,cal_regs[i],&v);if(ret||v!=0x0a){ret=ret?:-EIO;goto off;}}
 pr_info("openstick calibration both VCN33 HW control enabled\n");
 return 0;
 off:return cal_rails_off(pmic,owned,ret);
}
/* Explicit experimental complete OrangePi E1 set, never mix with original. */
static int btif_reference_patch(void __iomem *bt,struct device *dev,struct stp_session *session,struct regmap *pmic,bool *cal_owned,void __iomem *mcu)
{
 static const char *names[]={"openstick/ROMv2_lm_patch_1_1_hdr.bin","openstick/ROMv2_lm_patch_1_0_hdr.bin"};
 static const char *hashes[]={"3dc8d0f6bad90999e5dcc34cfaa76fefbff69d981bb2b7bd1cd79103caf40a16","7af862cabb85a2ba80cd6ccf477fd414d9e9d85542bf896c2fa3c45867056176"};
 static const size_t sizes[]={61688,128208};
 static const u8 address_ack[]={0x80,0x40,8,0,2,8,4,0,0,0,0,1,0,0};
 static const u8 patch_ack[]={0x80,0x40,5,0,2,1,1,0,0,0,0};
 static const u8 reset_tx[]={0x80,0x40,5,0,1,7,1,0,4,0,0};
 static const u8 reset_ack[]={0x80,0x40,5,0,2,7,1,0,0,0,0};
 const struct firmware *fw[2]={NULL,NULL};struct wmt_rx rx;
 u8 digest[32],want[32],*tx;size_t off,n;int i,j,ret;
 tx=kmalloc(1011,GFP_KERNEL);if(!tx)return -ENOMEM;
 for(i=0;i<2;i++){
  ret=request_firmware_direct(&fw[i],names[i],dev);if(ret)goto out;
  if(fw[i]->size!=sizes[i]){ret=-EINVAL;goto out;}
  sha256(fw[i]->data,fw[i]->size,digest);
  ret=hex2bin(want,hashes[i],32);if(ret||memcmp(digest,want,32)){ret=-EBADMSG;goto out;}
 }
 if(session&&!patch_no_clock){ret=btif_clock_range(bt,session,0,2);if(ret)goto out;}
 if(patch_no_clock)pr_info("openstick patch experiment: no optional MCU clock changes\n");
 for(i=0;i<2;i++){
  const u8 *b=fw[i]->data;
  record_stage(i?"patch2-before-transfer":"patch1-before-transfer",mcu,bt,session);
  u8 addr[]={0x80,0x40,20,0,1,8,16,0,1,1,0,1,0x40,2,9,2,0,0,0,0,255,255,255,255,0,0};
  for(j=0;j<2;j++){
   if(j){addr[12]=0xc8;memcpy(addr+17,b+25,3);}
   ret=patch_exchange(bt,session,addr,sizeof(addr),address_ack,sizeof(address_ack),&rx);if(ret)goto out;
  }
  for(off=28;off<fw[i]->size;off+=n){
   n=min_t(size_t,1000,fw[i]->size-off);
   tx[0]=0x80;tx[1]=0x40|((n+5)>>8);tx[2]=(n+5)&255;tx[3]=0;tx[4]=1;tx[5]=1;
   put_unaligned_le16(n+1,tx+6);tx[8]=off+n==fw[i]->size?3:off==28?1:2;
   memcpy(tx+9,b+off,n);tx[9+n]=0;tx[10+n]=0;
   ret=patch_exchange(bt,session,tx,n+11,patch_ack,sizeof(patch_ack),&rx);
   if(ret){pr_err("openstick reference patch %d offset %zu failed %d\n",i+1,off,ret);goto out;}
  }
  pr_info("openstick reference patch %d all fragments ACKed\n",i+1);
  if(!stage_trace)compare_emi_patch(fw[i],i?0x60000:0xe0000,"before-reset");
  record_stage(i?"patch2-before-reset":"patch1-before-reset",mcu,bt,session);
  if(i==1&&early_cal_rails){ret=cal_rails_on(pmic,cal_owned);if(ret)goto out;pr_info("openstick early calibration rails prepared before final reset\n");}
  ret=patch_exchange(bt,session,reset_tx,sizeof(reset_tx),reset_ack,sizeof(reset_ack),&rx);if(ret)goto out;
  pr_info("openstick reference patch %d reset ACKed\n",i+1);
  record_stage(i?"patch2-after-reset":"patch1-after-reset",mcu,bt,session);
  if(i==0&&!stage_trace)compare_emi_patch(fw[0],0xe0000,"after-first-reset");
  if(i==0&&seq_shift){
   static const u8 q[]={1,8,16,0,2,1,0,1,8,0,0,0x80,0,0,0,0,0xff,0xff,0,0};
   static const u8 e[]={2,8,12,0,0,0,0,1,8,0,0,0x80,0x35,3,0,0};
   unsigned int k;
   for(k=0;k<seq_shift;k++){
    ret=full_exchange(bt,session,q,sizeof(q),e,sizeof(e));if(ret)goto out;
   }
   record_stage("sequence-shift-after-patch1",mcu,bt,session);
   pr_info("openstick sequence shifted by %u real HCR exchanges tx=%u rx=%u\n",seq_shift,session->tx,session->rx);
  }
  if(i==0&&inter_patch_probe){
   pr_info("openstick first patch inter-reset heartbeat series\n");
   ret=heartbeat_series(bt,session,mcu,true);if(ret)goto out;
   pr_info("openstick first patch heartbeat series completed\n");
  }
 }
 if(session&&!patch_no_clock)ret=btif_clock_range(bt,session,2,4);
 if(patch_no_clock&&!direct_cal){
  /* Read-only chip ID command with known reply, on the same full-mode session. */
  const u8 q[]={1,8,16,0,2,1,0,1,8,0,0,0x80,0,0,0,0,0xff,0xff,0,0};
  const u8 e[]={2,8,12,0,0,0,0,1,8,0,0,0x80,0x35,3,0,0};
  ret=full_exchange(bt,session,q,sizeof(q),e,sizeof(e));
  if(!ret)pr_info("openstick post-patch WMT HCR matched\n");
  record_stage("patch-pair-first-HCR",mcu,bt,session);
 }
 out:for(i=0;i<2;i++)if(fw[i])release_firmware(fw[i]);kfree(tx);return ret;
}
/* Physical BTIF wake pulse, not UART FF. No outstanding STP TX allowed.
 * Accept and ACK only exact sequenced WMT wake event; log other frames. */
static int full_wake(void __iomem *bt,struct stp_session *s)
{
 static const u8 e[]={2,3,2,0,0,3};
 u8 rx[128],ack[4];unsigned int n=0,target=0,len;struct stp_full_frame f;
 int ret;ktime_t until;
 if(s->pending)return -EBUSY;
 writel(0,bt+0x64);usleep_range(64,96);writel(1,bt+0x64);wmb();
 until=ktime_add_ms(ktime_get(),1500);
 while(ktime_before(ktime_get(),until)){
  if(!(readl(bt+0x14)&1)){usleep_range(50,100);continue;}
  if(n>=sizeof(rx))return -EOVERFLOW;
  rx[n++]=readl(bt)&255;
  if(n==4){len=((rx[1]&15)<<8)|rx[2];target=len?len+6:4;if(target>sizeof(rx))return -EOVERFLOW;}
  if(target&&n==target){
   print_hex_dump(KERN_INFO,"openstick full wake RX ",DUMP_PREFIX_NONE,16,1,rx,n,false);
   ret=stp_full_decode(rx,n,&f,stp_vendor_crc);if(ret)return ret;
   if(f.len!=sizeof(e)||memcmp(f.payload,e,sizeof(e)))return -EPROTO;
   ret=stp_session_receive(s,rx,n,&f);if(ret!=1)return ret<0?ret:-EPROTO;
   ret=stp_session_ack(s,ack,sizeof(ack));if(ret<0)return ret;
   ret=full_write(bt,ack,ret);if(ret)return ret;
   pr_info("openstick full-mode wake event matched\n");return 0;
  }
 }
 pr_info("openstick full-mode wake timeout bytes=%u\n",n);
 return n?-ETIMEDOUT:0; /* no bytes: one subsequent HCR probe is safe */
}
/* Post-patch initialization: exact MT0335 vendor tables and original
 * WMT_SOC.cfg (ant mode 1, co-clock flag 3). No RF test-mode command. */
static int btif_post_patch_init(void __iomem *bt,struct stp_session *s,struct regmap *pmic,void __iomem *mcu,bool *cal_owned)
{
 static const u8 filter[]={0x01,0x10,0x45,0x00,0x11,0x00,0x00,0x01,0x00,0x11,0x11,0x16,0x00,0x00,0x00,0x00,0x00,0x63,0x63,0x63,0x00,0x39,0x43,0x63,0x63,0x02,0x02,0x03,0x00,0x01,0x01,0x01,0x01,0x0E,0x0E,0x0E,0x00,0x0A,0x0C,0x0E,0x0E,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00,0x00};
 static const u8 freq[]={0x01,0x10,0x21,0x00,0x12,0xFC,0x08,0x15,0x09,0x2E,0x09,0x47,0x09,0xC4,0x09,0xD4,0x09,0xE3,0x09,0x5A,0x0A,0x14,0x09,0x2D,0x09,0x46,0x09,0x60,0x09,0xD3,0x09,0xE2,0x09,0x59,0x0A,0x8B,0x0A};
 static const u8 lte[]={1,0x10,2,0,0x15,1},evt[]={2,0x10,1,0,0};
 static const u8 cal[]={1,0x14,1,0,1},ce[]={2,0x14,2,0,0,1};
 static const u8 ant[]={1,0x10,2,0,1,1};
 static const u8 clk[]={1,0x0a,2,0,8,3},clke[]={2,0x0a,1,0,0};
 static const u8 q[]={1,8,16,0,2,1,0,1,8,0,0,0x80,0,0,0,0,0xff,0xff,0,0};
 static const u8 e[]={2,8,12,0,0,0,0,1,8,0,0,0x80,0x35,3,0,0};
 int ret,i;
 if(post_patch_filter){
 ret=full_exchange(bt,s,filter,sizeof(filter),evt,sizeof(evt));if(ret)return ret;
 pr_info("openstick post-patch LTE/WLAN filter matched\n");
 ret=full_exchange(bt,s,freq,sizeof(freq),evt,sizeof(evt));if(ret)return ret;
 pr_info("openstick post-patch LTE frequency table matched\n");
 ret=full_exchange(bt,s,lte,sizeof(lte),evt,sizeof(evt));if(ret)return ret;
 pr_info("openstick post-patch LTE project flag matched\n");
 } else pr_info("openstick skip optional LTE/WLAN filter tables\n");
 if(!direct_cal)for(i=0;i<2;i++){
  pr_info("openstick post-patch PC before idle=%08x\n",readl(mcu+0x160));
  msleep(200);
  pr_info("openstick post-patch PC after idle=%08x LSR=%08x\n",readl(mcu+0x160),readl(bt+0x14));
  if(post_patch_wake){ret=full_wake(bt,s);if(ret)return ret;pr_info("openstick post-patch PC after wake=%08x\n",readl(mcu+0x160));}
  ret=full_exchange(bt,s,q,sizeof(q),e,sizeof(e));if(ret){pr_info("openstick post-patch PC after timeout=%08x\n",readl(mcu+0x160));return ret;}
  pr_info("openstick pre-calibration HCR heartbeat %d/2 matched\n",i+1);
 }
 if(!*cal_owned){ret=cal_rails_on(pmic,cal_owned);if(ret)return ret;}
 pr_info("openstick send vendor calibration PC=%08x direct=%d\n",readl(mcu+0x160),direct_cal);
 ret=full_exchange(bt,s,cal,sizeof(cal),ce,sizeof(ce));
 snapshot_emi("after-cal-command");
 if(!ret)pr_info("openstick vendor RF calibration event matched\n");
 ret=cal_rails_off(pmic,cal_owned,ret);
 if(ret)return ret;
 ret=full_exchange(bt,s,ant,sizeof(ant),evt,sizeof(evt));if(ret)return ret;
 pr_info("openstick original antenna mode 1 matched\n");
 ret=full_exchange(bt,s,clk,sizeof(clk),clke,sizeof(clke));if(ret)return ret;
 pr_info("openstick vendor co-clock command matched\n");
 for(i=0;i<5;i++){
  msleep(2000);ret=full_exchange(bt,s,q,sizeof(q),e,sizeof(e));if(ret)return ret;
  pr_info("openstick post-init HCR heartbeat %d/5 matched\n",i+1);
 }
 return 0;
}
#define REQ 0x014
#define PCM13 0x3b4
#define BUF 0x614
#define REQ_BIT BIT(17)
#define ACK_BIT BIT(5)
#define CONN_BIT BIT(0)
static int __init lab_init(void)
{
 struct regmap *spm,*infra,*pmic;struct device_node *np;struct platform_device *pdev;struct regulator *rail;
 unsigned int r,b,v,p1,p2,pc,protect,gate,rail0,rail1=0,mode,sd0,sd1,ack0;int ret,t,i;bool enabled=false,req=false,buf=false,mapped=false,mpu=false;
 void __iomem *emi=NULL,*bt=NULL,*rgu=NULL,*mcu=NULL;
 bool reset_asserted=false,acr_changed=false,cal_owned=false;u32 reset0=0,acr0=0;u32 hcr,hvr,fvr,region,remap;u64 window;
 if(early_cal_rails&&!direct_cal)return -EINVAL;
 if(direct_cal&&(!post_patch_init||post_patch_filter||post_patch_wake))return -EINVAL;
 if(seq_shift>7||(seq_shift&&(!stage_trace||!full_patch||!patch_no_clock||inter_patch_probe||rom_heartbeat)))return -EINVAL;
 if(immediate_heartbeat&&(!stage_trace||!full_patch||inter_patch_probe))return -EINVAL;
 if(inter_patch_probe&&(!stage_trace||!full_patch||!patch_no_clock||rom_heartbeat))return -EINVAL;
 if(stage_trace&&(!emi_diag||!full_probe||direct_cal||post_patch_init||clock_probe))return -EINVAL;
 if(rom_heartbeat&&!stage_trace)return -EINVAL;
 if(emi_diag&&!full_patch&&!stage_trace)return -EINVAL;
 if(post_patch_wake&&(!post_patch_init||post_patch_filter))return -EINVAL;
 if(post_patch_filter&&!post_patch_init)return -EINVAL;
 if(post_patch_init&&!patch_no_clock)return -EINVAL;
 if(patch_no_clock&&!full_patch)return -EINVAL;
 if(stp_selftest){if(start_cpu||query||reference_patch||full_patch||full_probe||clock_probe||wake||sample_pc)return -EINVAL;return stp_kernel_selftest();}
 if(clock_probe&&!full_probe)return -EINVAL;
 if(full_patch&&(!full_probe||clock_probe||reference_patch))return -EINVAL;
 if(full_probe&&(!start_cpu||!query||reference_patch))return -EINVAL;
 if(reference_patch&&(!start_cpu||!query))return -EINVAL;
 if(!of_machine_is_compatible("hilan,ufi6735w-v1.1"))return -ENODEV;
 window=openstick_consys_emi_base();
 ret=openstick_emi_layout(window,&region,&remap);if(ret)return ret;
 pr_info("openstick EMI verified allocator window=%llx region=%08x remap=%08x\n",window,region,remap);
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
 /* All eight legacy MPU regions/permission halves are expected unprogrammed.
  * Do not touch other regions, global controls, violation state or IRQs. */
 emi=ioremap(0x10203000,0x1000);if(!emi){ret=-ENOMEM;goto release;}
 for(i=0x160;i<=0x198;i+=8)if(readl(emi+i)){ret=-EBUSY;goto rollback;}
 for(i=0x1a0;i<=0x1bc;i+=4)if(readl(emi+i)){ret=-EBUSY;goto rollback;}
 ret=regmap_read(infra,0x320,&v);if(ret||v){ret=ret?:-EBUSY;goto rollback;}
 /* MT6735M vendor region6: 64KiB units relative to 0x40000000.
  * d3 forbidden, d2 allowed, d1 forbidden, d0 allowed. Region7 zero. */
 mpu=true;writel(region,emi+0x190);writel(0x00000a28,emi+0x1b8);
 if(readl(emi+0x190)!=region||readl(emi+0x1b8)!=0xa28){ret=-EIO;goto rollback;}
 mapped=true;ret=regmap_write(infra,0x320,remap);if(ret)goto rollback;
 ret=regmap_read(infra,0x320,&v);if(ret||v!=remap){ret=ret?:-EIO;goto rollback;}
 pr_info("openstick EMI region6=%08x permissions=%08x remap=%08x\n",readl(emi+0x190),readl(emi+0x1b8),v);
 ret=regulator_enable(rail);if(ret)goto rollback;enabled=true;usleep_range(200,400);
 ret=regmap_read(pmic,MT6328_VCN18_CON0,&v);if(ret||((v&0x8002)!=0x8002)){ret=ret?:-EIO;goto rollback;}
 req=true;ret=regmap_update_bits(spm,REQ,REQ_BIT,REQ_BIT);if(ret)goto rollback;
 ret=regmap_read(spm,REQ,&v);if(ret||v!=(r|REQ_BIT)){ret=ret?:-EIO;goto rollback;}
 usleep_range(3000,3500);
 ret=regmap_read_poll_timeout(spm,PCM13,v,v&ACK_BIT,1000,12000);if(ret)goto rollback;
 pr_info("openstick CONN clock request readback=%08x pcm13=%08x (initial ack=%d)\n", (unsigned int)(r|REQ_BIT),v,!!(ack0&ACK_BIT));
 buf=true;ret=regmap_update_bits(spm,BUF,CONN_BIT,CONN_BIT);if(ret)goto rollback;
 ret=regmap_read(spm,BUF,&v);if(ret||v!=(b|CONN_BIT)){ret=ret?:-EIO;goto rollback;}
 pr_info("openstick CONN clock buffer readback=%08x\n",v);msleep(20);
 mcu=ioremap(0x18070000,0x200);if(!mcu){ret=-ENOMEM;goto rollback;}
 v=readl(mcu+8);if(v!=0x335){ret=-ENODEV;goto rollback;}
 acr0=readl(mcu+0x110);
 pr_info("openstick MCU before ACR=%08x DELSEL=%08x PC=%08x\n",acr0,readl(mcu+0x114),readl(mcu+0x160));
 if(start_cpu){
  /* Vendor CONFIG_OF MT6735M uses CPU_SW_RST bit12, not WD_SYS_RST bit9.
   * Linux already owns the reset controller. No competing reset consumers
   * are active in this exact single-core lab boot; not production code. */
  rgu=ioremap(0x10212000,0x100);if(!rgu){ret=-ENOMEM;goto rollback;}
  reset0=readl(rgu+0x18);
  if(reset0!=0x8000||acr0!=0x00300002){ret=-EBUSY;goto rollback;}
  reset_asserted=true;writel(0x88000000|reset0|BIT(12),rgu+0x18);
  v=readl(rgu+0x18);pr_info("openstick MCU reset assert readback=%08x\n",v);
  if(v!=(reset0|BIT(12))){ret=-EIO;goto rollback;}
  udelay(10);
  if(readl(mcu+8)!=0x335){ret=-ENODEV;goto rollback;}
  acr_changed=true;writel(acr0|BIT(18),mcu+0x110);
  v=readl(mcu+0x110);pr_info("openstick MCU ACR MBIST readback=%08x\n",v);
  if(v!=(acr0|BIT(18))){ret=-EIO;goto rollback;}
  writel(0x88000000|reset0,rgu+0x18);v=readl(rgu+0x18);
  pr_info("openstick MCU reset release readback=%08x\n",v);
  if(v!=reset0){ret=-EIO;goto rollback;}reset_asserted=false;
  for(i=0;i<16;i++){pr_info("openstick MCU after start sample=%d PC=%08x\n",i,readl(mcu+0x160));usleep_range(1000,1500);}
  msleep(20);
 }
 if(sample_pc){for(i=0;i<16;i++){pr_info("openstick CONN CPUPCR sample=%d value=%08x\n",i,readl(mcu+0x160));usleep_range(1000,1500);}}

 if(query){
  if(!request_mem_region(0x1100c000,0x1000,"openstick-wmt-query")){ret=-EBUSY;goto rollback;}
  bt=ioremap(0x1100c000,0x1000);if(!bt){release_mem_region(0x1100c000,0x1000);ret=-ENOMEM;goto rollback;}
  if(readl(bt+4)||readl(bt+0xc)||readl(bt+0x48)||readl(bt+0x4c)||readl(bt+0x60)!=0x5a||readl(bt+0x6c)!=3){ret=-EBUSY;goto rollback;}
  /* Capture pending data separately rather than confuse it with replies. */
  for(i=0;i<128&&(readl(bt+0x14)&1);i++){v=readl(bt)&0xff;pr_info("openstick WMT preexisting byte=%02x\n",v);}
  if(wake){ret=btif_wakeup(bt);if(ret)goto rollback;}
  ret=btif_exchange(bt,0x80000008,&hcr);if(ret)goto rollback;
  if((hcr&0xffff)!=0x335){ret=-EIO;goto rollback;}
  ret=btif_exchange(bt,0x80000000,&hvr);if(ret)goto rollback;
  ret=btif_exchange(bt,0x80000004,&fvr);if(ret)goto rollback;
  pr_info("openstick WMT VERSIONS HCR=%08x HVR=%08x FVR=%08x\n",hcr,hvr,fvr);
  if(full_probe){
   struct stp_session session={0};
   record_stage("ROM-mandatory",mcu,bt,NULL);
   ret=btif_full_probe(bt,&session);if(ret)goto rollback;
   record_stage("ROM-full-DLM",mcu,bt,&session);
   if(rom_heartbeat){ret=heartbeat_series(bt,&session,mcu,false);if(ret)goto rollback;}
   if(clock_probe){ret=btif_clock_range(bt,&session,0,4);if(ret)goto rollback;}
   if(full_patch){ret=btif_reference_patch(bt,&pdev->dev,&session,pmic,&cal_owned,mcu);if(ret)goto rollback;
    if(stage_trace){ret=heartbeat_series(bt,&session,mcu,true);if(ret)goto rollback;}
    if(post_patch_init){ret=btif_post_patch_init(bt,&session,pmic,mcu,&cal_owned);if(ret)goto rollback;}
   }
  }
  if(reference_patch){ret=btif_reference_patch(bt,&pdev->dev,NULL,pmic,&cal_owned,mcu);if(ret)goto rollback;}
 }
rollback:
 dump_stages();
 if(cal_owned)ret=cal_rails_off(pmic,&cal_owned,ret);
 if(emi_diag&&mapped){snapshot_emi("before-rollback");if(mcu&&enabled&&buf)pr_info("openstick final MCU PC=%08x\n",readl(mcu+0x160));pr_info("openstick live EMI MPU status=%08x target=%08x\n",readl(emi+0x1f0),readl(emi+0x1f8));}
 if(reset_asserted&&rgu){writel(0x88000000|reset0,rgu+0x18);if(readl(rgu+0x18)!=reset0)ret=-EIO;}
 if(acr_changed&&mcu){writel(acr0,mcu+0x110);if(readl(mcu+0x110)!=acr0)ret=-EIO;}
 if(rgu)iounmap(rgu);
 if(mcu)iounmap(mcu);
 if(bt){iounmap(bt);release_mem_region(0x1100c000,0x1000);}
 if(buf){t=regmap_update_bits(spm,BUF,CONN_BIT,b&CONN_BIT);if(t)ret=t;}
 if(req){t=regmap_update_bits(spm,REQ,REQ_BIT,r&REQ_BIT);if(t)ret=t;}
 if(enabled){t=regulator_disable(rail);if(t)ret=t;}
 msleep(20);
 if(mapped){t=regmap_write(infra,0x320,0);if(t)ret=t;t=regmap_read(infra,0x320,&v);if(t||v)ret=-EIO;}
 if(mpu){writel(0,emi+0x1b8);writel(0,emi+0x190);if(readl(emi+0x1b8)||readl(emi+0x190))ret=-EIO;}
 if(emi)iounmap(emi);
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
module_init(lab_init);module_exit(lab_exit);MODULE_LICENSE("GPL");MODULE_DESCRIPTION("OpenStick guarded vendor CONSYS CPU startup probe");

#include <assert.h>
#include <stdio.h>
#include "../modules/lab-consys-start/stp_full.h"
/* Synthetic checksum only: tests framing, not vendor CRC compatibility. */
static unsigned int test_crc(const u8 *p,unsigned int n)
{
 unsigned int c=0;
 while(n--) c=(c*31+*p++)&65535;
 return c;
}
int main(void)
{
 u8 p[1005]={1,1,0xe9,3,2}, b[1011];
 struct stp_full_frame f;
 unsigned int s,a,i;
 for(s=0;s<8;s++)for(a=0;a<8;a++){
  assert(stp_full_encode(b,sizeof(b),s,a,p,sizeof(p),test_crc)==1011);
  assert(stp_full_decode(b,sizeof(b),&f,test_crc)==0);
  assert(f.seq==s && f.ack==a && f.len==sizeof(p) && !memcmp(f.payload,p,sizeof(p)));
 }
 for(i=0;i<sizeof(b);i++)assert(stp_full_decode(b,i,&f,test_crc)<0);
 b[1010]^=1; assert(stp_full_decode(b,sizeof(b),&f,test_crc)==-EBADMSG);
 assert(stp_full_encode(b,sizeof(b),0,7,NULL,0,NULL)==4);
 assert(!memcmp(b,(u8[]){0x87,0,0,0x87},4));
 assert(stp_full_decode(b,4,&f,NULL)==0 && f.ack==7 && !f.len);
 puts("PASS: 64 sequence/ACK pairs, 1011 truncated prefixes, CRC rejection, ACK-only golden frame");
}

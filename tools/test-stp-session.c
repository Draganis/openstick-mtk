#include <assert.h>
#include <stdio.h>
#include "../modules/lab-consys-start/stp_full.h"
int main(void)
{
 struct stp_session s={0};
 struct stp_full_frame f;
 u8 tx[32],rx[32],p[]={2,1,1,0,0};
 unsigned int i;
 assert(stp_vendor_crc((const u8 *)"123456789",9)==0xbb3d);
 assert(stp_vendor_crc(p,0)==0);
 for(i=0;i<24;i++){
  assert(stp_session_send(&s,tx,sizeof(tx),p,5)==11);
  assert(stp_session_send(&s,tx,sizeof(tx),p,5)==-EBUSY);
  assert(stp_full_encode(rx,sizeof(rx),0,(i+3)&7,NULL,0,NULL)==4);
  assert(stp_session_receive(&s,rx,4,&f)==-EPROTO && s.pending);
  assert(stp_full_encode(rx,sizeof(rx),0,i&7,NULL,0,NULL)==4);
  assert(stp_session_receive(&s,rx,4,&f)==0 && !s.pending);
  assert(stp_full_encode(rx,sizeof(rx),i&7,i&7,p,5,stp_vendor_crc)==11);
  assert(stp_session_receive(&s,rx,11,&f)==1);
  assert(stp_session_receive(&s,rx,11,&f)==-EPROTO);
  assert(stp_session_ack(&s,tx,sizeof(tx))==4 && (tx[0]&7)==(i&7));
 }
 puts("PASS: CRC-16/ARC golden vector, 24 transactions, three sequence wraps, invalid ACK and duplicate rejection");
}

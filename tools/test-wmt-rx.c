/* SPDX-License-Identifier: GPL-2.0-only */
#include <assert.h>
#include <stdio.h>
#include "../modules/lab-consys-start/wmt_rx.h"
static int feed(const u8 *b, unsigned int n) {
 struct wmt_rx r = {0}; unsigned int i; int ret=0;
 for(i=0;i<n;i++) { ret=wmt_rx_feed(&r,b[i]); if(ret<0)return ret; }
 return ret;
}
int main(void) {
 const u8 ack[]={0x80,0x40,5,0,2,1,1,0,0,0,0};
 const u8 ver[]={0x80,0x40,16,0,2,8,12,0,0,0,0,1,8,0,0,0x80,0x35,3,0,0,0,0};
 u8 bad[sizeof(ver)]; unsigned int i;
 assert(feed(ack,sizeof(ack))==1); assert(feed(ver,sizeof(ver))==1);
 for(i=0;i<sizeof(ver);i++) assert(feed(ver,i)==0);
 for(i=0;i<sizeof(ack);i++) assert(feed(ack,i)==0);
 const unsigned int offsets[]={0,1,2,3,4,6,7,20,21};
 for(i=0;i<sizeof(offsets)/sizeof(offsets[0]);i++) {
  memcpy(bad,ver,sizeof(ver)); bad[offsets[i]]^=0x80; assert(feed(bad,sizeof(bad))<0);
 }
 struct wmt_rx r={0}; for(i=0;i<sizeof(ack);i++) wmt_rx_feed(&r,ack[i]);
 assert(wmt_rx_feed(&r,0)==-EOVERFLOW);
 puts("PASS: strict STP parser, 33 truncated prefixes, 9 malformed frames, trailing byte refusal");
 return 0;
}

/* SPDX-License-Identifier: GPL-2.0-only */
/* Offline full-mode WMT framing; CRC implementation supplied by caller. */
#ifndef OPENSTICK_STP_FULL_H
#define OPENSTICK_STP_FULL_H
#include "wmt_rx.h"
typedef unsigned int (*stp_crc_fn)(const u8 *, unsigned int);
struct stp_full_frame { unsigned int seq, ack, len; const u8 *payload; };
static inline int stp_full_encode(u8 *out, unsigned int cap, unsigned int seq,
 unsigned int ack, const u8 *payload, unsigned int len, stp_crc_fn crc)
{
 unsigned int c, n = len ? len+6 : 4;
 if (seq>7 || ack>7 || len>2048 || cap<n || (len && (!payload || !crc))) return -EINVAL;
 out[0]=0x80|(seq<<3)|ack; out[1]=len ? 0x40|(len>>8) : 0;
 out[2]=len&255; out[3]=(u8)(out[0]+out[1]+out[2]);
 if (len) { memcpy(out+4,payload,len); c=crc(payload,len); out[len+4]=c&255; out[len+5]=(c>>8)&255; }
 return n;
}
static inline int stp_full_decode(const u8 *in, unsigned int n,
 struct stp_full_frame *f, stp_crc_fn crc)
{
 unsigned int len,c;
 if(n<4 || (in[0]&0xc0)!=0x80 || in[3]!=(u8)(in[0]+in[1]+in[2])) return -EPROTO;
 len=((in[1]&15)<<8)|in[2];
 if(len>2048 || n!=(len ? len+6 : 4) || (in[1]&0xf0)!=(len ? 0x40 : 0)) return -EPROTO;
 if(len) { if(!crc)return -EINVAL; c=crc(in+4,len); if(c!=(unsigned int)(in[len+4]|(in[len+5]<<8)))return -EBADMSG; }
 f->seq=(in[0]>>3)&7; f->ack=in[0]&7; f->len=len; f->payload=in+4;
 return 0;
}
#endif

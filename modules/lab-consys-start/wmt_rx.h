/* SPDX-License-Identifier: GPL-2.0-only */
/* Strict mandatory STP WMT reply parser, no I/O. */
#ifndef OPENSTICK_WMT_RX_H
#define OPENSTICK_WMT_RX_H
#ifdef __KERNEL__
#include <linux/types.h>
#include <linux/errno.h>
#include <linux/string.h>
#else
#include <stdint.h>
#include <errno.h>
#include <string.h>
typedef uint8_t u8;
#endif
struct wmt_rx { u8 bytes[128]; unsigned int n, target; };
/* Return 0 incomplete, 1 complete, negative malformed. Reset before reuse. */
static inline int wmt_rx_feed(struct wmt_rx *r, u8 b)
{
 unsigned int len;
 if (r->n >= sizeof(r->bytes) || (r->target && r->n >= r->target)) return -EOVERFLOW;
 r->bytes[r->n++] = b;
 if (r->n == 1 && b != 0x80) return -EPROTO;
 if (r->n == 2 && (b & 0xf0) != 0x40) return -EPROTO;
 if (r->n == 4) {
  len = ((r->bytes[1] & 15) << 8) | r->bytes[2];
  if (b || len < 4 || len > sizeof(r->bytes)-6) return -EPROTO;
  r->target = len + 6;
 }
 if (r->target && r->n == r->target) {
  if (r->bytes[r->n-1] || r->bytes[r->n-2] || r->bytes[4] != 2 ||
      (unsigned int)(r->bytes[6] | (r->bytes[7] << 8)) != r->target-10) return -EPROTO;
  return 1;
 }
 return 0;
}
#endif

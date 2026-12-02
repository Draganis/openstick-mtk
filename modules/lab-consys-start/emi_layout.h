/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef OPENSTICK_EMI_LAYOUT_H
#define OPENSTICK_EMI_LAYOUT_H
#ifdef __KERNEL__
#include <linux/types.h>
#include <linux/errno.h>
#else
#include <stdint.h>
#include <errno.h>
typedef uint32_t u32;
typedef uint64_t u64;
#endif
static inline int openstick_emi_layout(u64 base, u32 *region, u32 *remap)
{
 u32 first,last;
 if(base<0x48000000ULL || base>0x4ff00000ULL || (base&0x1fffffULL))return -ERANGE;
 first=(base-0x40000000ULL)>>16;
 last=first+15;
 *region=(first<<16)|last;
 *remap=0x1000|(u32)(base>>20);
 return 0;
}
#endif

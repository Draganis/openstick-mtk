/* SPDX-License-Identifier: BSD-3-Clause */
.text
.global _start
_start:
 msr daifset,#15
 ldr x0,=0x46015000
 mrs x1,CurrentEL
 str w1,[x0,#60]
 ldr w2,=0x41363421
 str w2,[x0,#56]
 dsb sy
 cmp x1,#12
 b.ne 1f
 mrs x1,sctlr_el3
 str x1,[x0,#64]
 ldr x2,=0x10200038
 ldr w1,=0x46014000
 str w1,[x2]
 dsb sy
 mov x1,#2
 msr rmr_el3,x1
 dsb sy
 isb
1: wfi
 b 1b
 .ltorg

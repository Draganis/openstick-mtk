/* SPDX-License-Identifier: BSD-3-Clause */
.text
.global _start
_start:
 ldr x0,=0x21f300
 mrs x1,esr_el3
 str x1,[x0,#96]
 mrs x1,elr_el3
 str x1,[x0,#104]
 ldr w1,=0x454c3321
 str w1,[x0,#88]
 dsb sy
 ldr x2,=0x10200038
 str wzr,[x2]
 dsb sy
 mov x1,#2
 msr rmr_el3,x1
 dsb sy
 isb
1: wfi
 b 1b
 .ltorg

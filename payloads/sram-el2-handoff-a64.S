/* SPDX-License-Identifier: BSD-3-Clause */
.text
.global _start
_start:
 msr daifset,#15
 ldr x0,=0x21f300
 mrs x1,CurrentEL
 str w1,[x0,#60]
 ldr w2,=0x41363421
 str w2,[x0,#56]
 dsb sy
 cmp x1,#12
 b.ne 1f
 ldr x1,=0x21e000
 msr vbar_el3,x1
 isb
 mov x1,#0x531
 msr scr_el3,x1
 isb
 mov x1,#0x80000000
 msr hcr_el2,x1
 mrs x1,sctlr_el2
 bic x1,x1,#1
 bic x1,x1,#4
 bic x1,x1,#0x1000
 msr sctlr_el2,x1
 isb
 ldr x1,=0x21f400
 msr elr_el3,x1
 mov x1,#0x3c9
 msr spsr_el3,x1
 dsb sy
 isb
 eret
1: wfi
 b 1b
 .ltorg

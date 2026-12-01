/* SPDX-License-Identifier: BSD-3-Clause */
.syntax unified
.arch armv7-a
.arm
.global _start
_start:
 cpsid if
 cps #0x13
 ldr r0,=0x46015000
 ldr r1,[r0,#52]
 ldr r2,=0x10200038
 str r1,[r2]
 ldr r1,[r0,#48]
 mcr p15,0,r1,c12,c0,0
 ldr r1,[r0,#44]
 mcr p15,0,r1,c1,c0,0
 dsb sy
 isb
 ldr r1,=0x41333221
 str r1,[r0,#72]
 dsb sy
 ldr r1,[r0,#40]
 msr cpsr_f,r1
 ldmia r0,{r4-r11,sp,lr}
 bx lr
 .ltorg

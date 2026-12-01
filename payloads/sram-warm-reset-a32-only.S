/* SPDX-License-Identifier: BSD-3-Clause */
.syntax unified
.arch armv7-a
.arm
.global _start
_start:
 ldr r0,=0x0021f300
 stmia r0,{r4-r11,sp,lr}
 mrs r1,cpsr
 str r1,[r0,#40]
 mrc p15,0,r1,c1,c0,0
 str r1,[r0,#44]
 mrc p15,0,r1,c12,c0,0
 str r1,[r0,#48]
 ldr r2,=0x10200038
 ldr r1,[r2]
 str r1,[r0,#52]
 ldr r1,=0x0021f200
 str r1,[r2]
 dsb sy
 mrc p15,0,r1,c12,c0,2
 bic r1,r1,#1
 mcr p15,0,r1,c12,c0,2
 dsb sy
 isb
 orr r1,r1,#2
 mcr p15,0,r1,c12,c0,2
 dsb sy
 isb
1: wfi
 b 1b
 .ltorg

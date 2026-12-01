/* SPDX-License-Identifier: BSD-3-Clause */
.syntax unified
.arch armv7-a
.arm
.global _start
_start:
 cpsid if
 ldr r0,=0x21f300
 ldr r1,=0x41333242
 str r1,[r0]
 ldr r2,=0x10200038
 ldr r1,=0x21f600
 str r1,[r2]
 dsb sy
 mrc p15,0,r1,c12,c0,2
 orr r1,r1,#1
 mcr p15,0,r1,c12,c0,2
 dsb sy
 isb
 mrc p15,0,r1,c12,c0,2
 orr r1,r1,#2
 mcr p15,0,r1,c12,c0,2
 dsb sy
 isb
1: wfi
 b 1b
 .ltorg

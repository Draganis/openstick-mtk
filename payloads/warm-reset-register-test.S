/* SPDX-License-Identifier: BSD-3-Clause */
.syntax unified
.arch armv7-a
.arm
.global _start
_start:
 adr r0,_start
 add r0,r0,#192
 ldr r2,=0x10200038
 ldr r1,[r2]
 str r1,[r0]
 ldr r3,=0x46013000
 str r3,[r2]
 dsb sy
 ldr r3,[r2]
 str r3,[r0,#4]
 str r1,[r2]
 dsb sy
 ldr r3,[r2]
 str r3,[r0,#8]
 mrc p15,0,r1,c12,c0,2
 str r1,[r0,#12]
 bic r3,r1,#2
 orr r3,r3,#1
 mcr p15,0,r3,c12,c0,2
 dsb sy
 isb
 mrc p15,0,r3,c12,c0,2
 str r3,[r0,#16]
 bic r1,r1,#2
 mcr p15,0,r1,c12,c0,2
 dsb sy
 isb
 mrc p15,0,r3,c12,c0,2
 str r3,[r0,#20]
 ldr r3,=0x52454721
 str r3,[r0,#24]
 dsb sy
 bx lr
 .ltorg

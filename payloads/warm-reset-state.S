/* SPDX-License-Identifier: BSD-3-Clause */
.syntax unified
.arch armv7-a
.arm
.global _start
_start:
 adr r0,_start
 add r0,r0,#128
 mrc p15,0,r1,c12,c0,2
 str r1,[r0]
 ldr r2,=0x10200038
 ldr r1,[r2]
 str r1,[r0,#4]
 mrc p15,0,r1,c12,c0,0
 str r1,[r0,#8]
 mrc p15,0,r1,c1,c0,0
 str r1,[r0,#12]
 mrc p15,0,r1,c1,c0,1
 str r1,[r0,#16]
 str sp,[r0,#20]
 mrs r1,cpsr
 str r1,[r0,#24]
 ldr r1,=0x52535431
 str r1,[r0,#28]
 dsb sy
 bx lr
 .ltorg

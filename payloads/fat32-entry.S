/* SPDX-License-Identifier: BSD-3-Clause */
.syntax unified
.arch armv7-a
.arm
.section .text.entry,"ax"
.global fat_entry
fat_entry:
 push {r4,lr}
 mov r4,sp
 ldr sp,=0x46013000
 bl entry
 mov sp,r4
 pop {r4,pc}
 .ltorg

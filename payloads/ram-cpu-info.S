/* SPDX-License-Identifier: BSD-3-Clause */
/* Read-only architectural CPU register probe; results in own scratch block. */
.syntax unified
.arch armv7-a
.arm
.global _start
_start:
    adr r0, _start
    add r0, r0, #128
    mrs r1, cpsr
    str r1, [r0, #0]
    mrc p15, 0, r1, c0, c0, 0
    str r1, [r0, #4]
    mrc p15, 0, r1, c0, c0, 5
    str r1, [r0, #8]
    mrc p15, 0, r1, c1, c0, 0
    str r1, [r0, #12]
    mrc p15, 0, r1, c0, c1, 1
    str r1, [r0, #16]
    ldr r1, marker
    str r1, [r0, #20]
    dsb sy
    bx lr
    .align 2
marker:
    .word 0x4f53544b

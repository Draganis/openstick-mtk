/* SPDX-License-Identifier: BSD-3-Clause */
/* AArch32 lab smoke test: write a marker in the same scratch block, return. */
.syntax unified
.arch armv7-a
.arm
.global _start
_start:
    adr r0, _start
    ldr r1, marker_value
    str r1, [r0, #64]
    dsb sy
    bx lr
    .align 2
marker_value:
    .word 0x4f53544b

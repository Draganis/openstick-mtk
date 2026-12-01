/* SPDX-License-Identifier: BSD-3-Clause */
/* FNV-1a checksum over a bounded RAM region, no writes to the region. */
.syntax unified
.arch armv7-a
.arm
.global _start
_start:
    push {r4-r6, lr}
    adr r0, _start
    add r0, r0, #128
    ldr r4, [r0]
    ldr r5, [r0, #4]
    ldr r1, =0x811c9dc5
    ldr r6, =0x01000193
1:  ldrb r2, [r4], #1
    eor r1, r1, r2
    mul r1, r1, r6
    cmp r4, r5
    blo 1b
    str r1, [r0, #8]
    ldr r1, marker
    str r1, [r0, #12]
    dsb sy
    pop {r4-r6, pc}
    .ltorg
marker:
    .word 0x4f53544b

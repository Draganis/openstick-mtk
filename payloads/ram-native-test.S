/* SPDX-License-Identifier: BSD-3-Clause */
/* CPU-local, reversible word test. No MMIO or flash access. */
.syntax unified
.arch armv7-a
.arm
.global _start
_start:
    push {r4-r10, lr}
    adr r0, _start
    add r0, r0, #192
    ldr r4, [r0, #0]       /* start */
    ldr r5, [r0, #4]       /* exclusive end */
    mov r6, #0             /* pattern errors */
    mov r7, #0             /* restore errors */
    mov r8, #0             /* first failing address */
    mov r9, #0             /* tested words */
1:  ldr r1, [r4]
    mvn r2, r1
    str r2, [r4]
    dsb sy
    ldr r3, [r4]
    cmp r2, r3
    addne r6, r6, #1
    bne 2f
    b 3f
2:  cmp r8, #0
    moveq r8, r4
3:  str r1, [r4]
    dsb sy
    ldr r3, [r4]
    cmp r1, r3
    addne r7, r7, #1
    beq 4f
    cmp r8, #0
    moveq r8, r4
4:  add r9, r9, #1
    add r4, r4, #4
    cmp r4, r5
    blo 1b
    str r6, [r0, #8]
    str r7, [r0, #12]
    str r8, [r0, #16]
    str r9, [r0, #20]
    ldr r1, marker
    str r1, [r0, #24]
    dsb sy
    pop {r4-r10, pc}
marker:
    .word 0x4f53544b

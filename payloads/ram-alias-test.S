/* SPDX-License-Identifier: BSD-3-Clause */
/* Simultaneously test 16 words, spaced 64 KiB apart, then restore. */
.syntax unified
.arch armv7-a
.arm
.global _start
_start:
    push {r4-r10, lr}
    sub sp, sp, #64
    adr r0, _start
    add r0, r0, #224
    ldr r4, [r0]
    mov r5, #0
    mov r6, #0
    mov r7, #0
    ldr r8, =0x4f530000
1:  ldr r1, [r4, r5, lsl #16]
    str r1, [sp, r5, lsl #2]
    add r5, r5, #1
    cmp r5, #16
    blo 1b
    mov r5, #0
2:  orr r1, r8, r5
    str r1, [r4, r5, lsl #16]
    add r5, r5, #1
    cmp r5, #16
    blo 2b
    dsb sy
    mov r5, #0
3:  orr r1, r8, r5
    ldr r2, [r4, r5, lsl #16]
    cmp r1, r2
    addne r6, r6, #1
    add r5, r5, #1
    cmp r5, #16
    blo 3b
    mov r5, #0
4:  ldr r1, [sp, r5, lsl #2]
    str r1, [r4, r5, lsl #16]
    add r5, r5, #1
    cmp r5, #16
    blo 4b
    dsb sy
    mov r5, #0
5:  ldr r1, [sp, r5, lsl #2]
    ldr r2, [r4, r5, lsl #16]
    cmp r1, r2
    addne r7, r7, #1
    add r5, r5, #1
    cmp r5, #16
    blo 5b
    str r6, [r0, #4]
    str r7, [r0, #8]
    ldr r1, marker
    str r1, [r0, #12]
    dsb sy
    add sp, sp, #64
    pop {r4-r10, pc}
    .ltorg
marker:
    .word 0x4f53544b

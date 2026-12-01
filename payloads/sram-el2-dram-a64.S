/* SPDX-License-Identifier: BSD-3-Clause */
.text
.global _start
_start:
 msr daifset,#15
 ldr x0,=0x21f300
 mrs x1,CurrentEL
 str w1,[x0,#84]
 ldr w1,=0x454c3221
 str w1,[x0,#80]
 dsb sy
 /* Check the same 256-byte pattern at all three provisional boot addresses. */
 ldr x2,=0x48000000
 ldr w3,=0x4b45524e
 bl check
 str w4,[x0,#112]
 ldr x2,=0x4a000000
 ldr w3,=0x494e4954
 bl check
 str w4,[x0,#116]
 ldr x2,=0x4a200000
 ldr w3,=0x44544221
 bl check
 str w4,[x0,#120]
 dsb sy
 smc #0
1: wfi
 b 1b
check:
 mov w4,#0
 mov w5,#64
2: ldr w6,[x2],#4
 cmp w6,w3
 cinc w4,w4,eq
 subs w5,w5,#1
 b.ne 2b
 ret
 .ltorg

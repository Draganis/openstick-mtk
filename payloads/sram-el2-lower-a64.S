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
 smc #0
1: wfi
 b 1b
 .ltorg

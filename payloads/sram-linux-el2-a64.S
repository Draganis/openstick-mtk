/* SPDX-License-Identifier: BSD-3-Clause */
.text
.global _start
_start:
 msr daifset,#15
 ldr x19,=0x21f300
 mrs x1,CurrentEL
 str w1,[x19,#16]
 ldr w1,=0x454c3242
 str w1,[x19,#20]
 ldr x1,=0x21d800
 msr vbar_el2,x1
 isb
 /* Only the zero-filled tail beyond the original Image file is touched. */
 .ifndef BOOT_IMAGE_END
 .equ BOOT_IMAGE_END,0x49284008
 .endif
 ldr x1,=BOOT_IMAGE_END
 ldr x2,=0x49320000
1: str xzr,[x1],#8
 cmp x1,x2
 b.lo 1b
 dsb sy
 ic iallu
 dsb sy
 isb
 ldr x0,=0x4a200000
 ldr w1,[x0]
 rev w1,w1
 ldr w2,=0xd00dfeed
 cmp w1,w2
 b.ne halt
 ldr x4,=0x48000000
 ldr w1,[x4,#56]
 ldr w2,=0x644d5241
 cmp w1,w2
 b.ne halt
 ldr w1,=0x4c4e5821
 str w1,[x19,#24]
 dsb sy
 mov x1,xzr
 mov x2,xzr
 mov x3,xzr
 br x4
halt: wfi
 b halt
 .ltorg

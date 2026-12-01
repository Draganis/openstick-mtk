/* SPDX-License-Identifier: BSD-3-Clause */
.text
.global _start
_start:
 ldr x16,=0x21f300
 mrs x17,esr_el3
 str x17,[x16,#32]
 mrs x17,elr_el3
 str x17,[x16,#40]
 str x0,[x16,#48]
 ldr w17,=0x454c3346
 str w17,[x16,#28]
 dsb sy
 mrs x17,esr_el3
 and w17,w17,#0xffff
 mov w16,#0x4f53
 cmp w17,w16
 b.eq fatal
 mrs x17,esr_el3
 lsr x17,x17,#26
 cmp x17,#0x17
 b.ne fatal
 ldr w17,=0x4f535452
 cmp w0,w17
 b.eq fatal
 mov x0,#-1
 eret
fatal:
 ldr x16,=0x10200038
 str wzr,[x16]
 dsb sy
 mov x17,#2
 msr rmr_el3,x17
 dsb sy
 isb
1: wfi
 b 1b
 .ltorg

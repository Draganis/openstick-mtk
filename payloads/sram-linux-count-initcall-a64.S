/* SPDX-License-Identifier: BSD-3-Clause */
/* EL3 handler for bounded initcall checkpoints. A53 PACIASP is a hint. */
.text
.global _start
_start:
 /* EL3 private stack, selected by SPSel at exception entry. */
 stp x16,x17,[sp,#-16]!
 mrs x16,esr_el3
 ldr x17,=0x5e004f53
 cmp x16,x17
 b.ne other
 mrs x16,elr_el3
 ldr x17,=0xffff8000800240e8
 cmp x16,x17
 b.ne other
 ldr x16,=0x21f300
 ldr w17,[x16,#128]
 add w17,w17,#1
 str w17,[x16,#128]
 str x0,[x16,#136]
 ldr w16,[x16,#132]
 cmp w17,w16
 b.hs terminal
 ldp x16,x17,[sp],#16
 eret
other:
 mrs x16,esr_el3
 lsr x16,x16,#26
 cmp x16,#0x17
 b.ne terminal
 ldr w16,=0x4f535452
 cmp w0,w16
 b.eq terminal
 mrs x16,esr_el3
 ldr x17,=0x5e004f53
 cmp x16,x17
 b.eq terminal
 mov x0,#-1
 ldp x16,x17,[sp],#16
 eret
terminal:
 ldr x16,=0x21f300
 mrs x17,esr_el3
 str x17,[x16,#32]
 mrs x17,elr_el3
 str x17,[x16,#40]
 str x0,[x16,#48]
 ldr w17,=0x454c3346
 str w17,[x16,#28]
 dsb sy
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

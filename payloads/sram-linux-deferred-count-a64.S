/* SPDX-License-Identifier: BSD-3-Clause */
/* Two SMC sites in the single-core deferred worker. Emulate displaced BL/MOV. */
.text
.global _start
_start:
 stp x16,x17,[sp,#-16]!
 mrs x16,esr_el3
 ldr x17,=0x5e004f53
 cmp x16,x17
 b.ne other
 mrs x16,elr_el3
 ldr x17,=0xffff8000805b932c
 cmp x16,x17
 b.eq entry
 add x17,x17,#4
 cmp x16,x17
 b.eq returned
 add x17,x17,#8
 cmp x16,x17
 b.eq locked
 add x17,x17,#8
 cmp x16,x17
 b.eq put_done
 b terminal
entry:
 ldr x16,=0x21f300
 ldr w17,[x16,#128]
 add w17,w17,#1
 cmp w17,#6
 b.hi terminal
 str w17,[x16,#128]
 str x0,[x16,#144]
 add x16,x16,x17,lsl #3
 str x0,[x16,#152]
 ldr x16,=0x21f300
 ldr w16,[x16,#136]
 tbnz w16,#31,entry_continue
 tbnz w16,#30,entry_continue
 tbnz w16,#29,entry_continue
 cmp w17,w16
 b.hs terminal
entry_continue:
 /* BL bus_probe_device: LR is the instruction following the original BL. */
 mrs x30,elr_el3
 ldr x17,=0xffff8000805b8590
 msr elr_el3,x17
 b resume
returned:
 ldr x16,=0x21f300
 ldr w17,[x16,#132]
 add w17,w17,#1
 cmp w17,#6
 b.hi terminal
 str w17,[x16,#132]
 str x20,[x16,#152]
 add x16,x16,x17,lsl #3
 str x20,[x16,#200]
 ldr x16,=0x21f300
 ldr w16,[x16,#136]
 tbz w16,#31,return_continue
 and w16,w16,#0x7fffffff
 cmp w17,w16
 b.hs terminal
return_continue:
 /* Reproduce MOV x0,x19 before continuing. */
 mov x0,x19
 b resume
locked:
 ldr x16,=0x21f300
 ldr w17,[x16,#140]
 add w17,w17,#1
 str w17,[x16,#140]
 ldr w16,[x16,#136]
 tbz w16,#30,lock_continue
 and w16,w16,#0xffff
 cmp w17,w16
 b.hs terminal
lock_continue:
 mov x0,x20
 b resume
put_done:
 ldr x16,=0x21f300
 ldr w17,[x16,#124]
 add w17,w17,#1
 str w17,[x16,#124]
 ldr w16,[x16,#136]
 tbz w16,#29,put_continue
 and w16,w16,#0xffff
 cmp w17,w16
 b.hs terminal
put_continue:
 ldr x17,=0xffff8000805b92b4
 msr elr_el3,x17
 b resume
other:
 mrs x16,esr_el3
 lsr x16,x16,#26
 cmp x16,#0x17
 b.ne terminal
 ldr w16,=0x4f535452
 cmp w0,w16
 b.eq terminal
 mov x0,#-1
resume:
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

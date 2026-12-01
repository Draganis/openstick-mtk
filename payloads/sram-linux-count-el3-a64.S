/* SPDX-License-Identifier: BSD-3-Clause */
.text
.global _start
_start:
 msr daifset,#15
 msr spsel,#1
 ldr x1,=0x220000
 mov sp,x1
 ldr x19,=0x21f300
 mrs x1,CurrentEL
 str w1,[x19,#4]
 ldr w2,=0x41363442
 str w2,[x19,#8]
 dsb sy
 cmp x1,#12
 b.ne halt
 ldr x1,=0x21e000
 msr vbar_el3,x1
 isb
 /* Reset-local GICv2 state. All implemented interrupts assigned to NS group 1. */
 ldr x1,=0x10221000
 str wzr,[x1]
 ldr w2,[x1,#4]
 and w2,w2,#31
 add w2,w2,#1
 cmp w2,#9
 b.ne halt
 mov w3,#-1
 add x4,x1,#0x80
 add x5,x1,#0x180
 add x6,x1,#0x280
1: str w3,[x5],#4
 str w3,[x6],#4
 str w3,[x4],#4
 subs w2,w2,#1
 b.ne 1b
 ldr x1,=0x10222000
 str wzr,[x1]
 mov w2,#255
 str w2,[x1,#4]
 dsb sy
 mov w1,#1
 str w1,[x19,#12]
 /* Quiesce only the already verified idle USB controller before Linux owns it. */
 ldr x1,=0x11200000
 strh wzr,[x1,#6]
 strh wzr,[x1,#8]
 strb wzr,[x1,#11]
 ldrb w2,[x1,#1]
 bic w2,w2,#0x40
 strb w2,[x1,#1]
 dsb sy
 mov w1,#2
 str w1,[x19,#12]
 /* Known DT timer frequency, one CPU, no PSCI dependency. */
 ldr x1,=13000000
 msr cntfrq_el0,x1
 msr cntvoff_el2,xzr
 mov x1,#3
 msr cnthctl_el2,x1
 msr cptr_el3,xzr
 mov x1,#0x33ff
 msr cptr_el2,x1
 msr hstr_el2,xzr
 msr mdcr_el2,xzr
 mov x1,#0x531
 msr scr_el3,x1
 mov x1,#0x80000000
 msr hcr_el2,x1
 mrs x1,sctlr_el2
 bic x1,x1,#1
 bic x1,x1,#4
 bic x1,x1,#0x1000
 bic x1,x1,#0x2000000
 msr sctlr_el2,x1
 ldr x1,=0x30d00800
 msr sctlr_el1,x1
 /* Cortex-A53 SMPEN: participate in cache coherency even with one boot CPU. */
 mrs x1,S3_1_C15_C2_1
 orr x1,x1,#0x40
 msr S3_1_C15_C2_1,x1
 dsb sy
 isb
 mov w1,#3
 str w1,[x19,#12]
 ldr x1,=0x21f400
 msr elr_el3,x1
 mov x1,#0x3c9
 msr spsr_el3,x1
 dsb sy
 isb
 eret
halt: wfi
 b halt
 .ltorg

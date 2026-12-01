/* SPDX-License-Identifier: BSD-3-Clause */
.text
.global _start
_start:
 ldr x16,=0x21f300
 mrs x17,esr_el2
 str x17,[x16,#64]
 mrs x17,elr_el2
 str x17,[x16,#72]
 mrs x17,far_el2
 str x17,[x16,#80]
 ldr w17,=0x454c3246
 str w17,[x16,#56]
 dsb sy
 ldr w0,=0x4f535452
 smc #0
1: wfi
 b 1b
 .ltorg

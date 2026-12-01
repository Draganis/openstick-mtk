/* SPDX-License-Identifier: BSD-3-Clause */
.text
.global _start
_start:
.rept 16
 movz x16,#0xfa00
 movk x16,#0x21,lsl#16
 br x16
 .space 116
.endr

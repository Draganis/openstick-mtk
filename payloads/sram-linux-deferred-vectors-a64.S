/* SPDX-License-Identifier: BSD-3-Clause */
.text
.global _start
_start:
.rept 16
 b _start+0x1b00
 .space 124
.endr

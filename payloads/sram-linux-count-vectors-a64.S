/* SPDX-License-Identifier: BSD-3-Clause */
/* Direct relative branches: preserve all incoming GPRs. */
.text
.global _start
_start:
.rept 16
 b _start+0x1500
 .space 124
.endr

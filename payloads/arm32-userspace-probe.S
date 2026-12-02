.syntax unified
.arch armv7-a
.arm
.global _start
.text
_start:
 mov r0,#1
 adr r1,msg
 mov r2,#msg_end-msg
 mov r7,#4
 svc #0
 mov r0,#0
 mov r7,#1
 svc #0
msg: .ascii "OPENSTICK_ARM32_SYSCALL_OK\n"
msg_end:

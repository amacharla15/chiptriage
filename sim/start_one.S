	.section .text
	.global _start
_start:
	li sp, 0x18000
	j TNAME
	.global TRET
TRET:
	li a0, 0x20000000
	li a1, 123456789
	sw a1, 0(a0)
	ebreak

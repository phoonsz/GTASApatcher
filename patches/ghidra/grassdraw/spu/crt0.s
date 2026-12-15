# SPU start for grass_spu.c: stack at the top of the local store; $3 (the control block address) goes to spu_main.
	.section .text.start,"ax"
	.global _start
_start:
	ila	$1, 0x3ffe0
	il	$2, 0
	stqd	$2, 0($1)
	brsl	$0, spu_main
	stop	0x2000

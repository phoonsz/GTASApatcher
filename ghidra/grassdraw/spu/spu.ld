ENTRY(_start)
SECTIONS
{
  . = 0;
  .text : { *(.text.start) *(.text*) }
  . = ALIGN(16);
  .rodata : { *(.rodata*) }
  . = ALIGN(16);
  .data : { *(.data*) }
  . = ALIGN(128);
  .bss : { *(.bss*) *(COMMON) }
  /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) }
}

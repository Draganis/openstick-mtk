ENTRY(entry)
SECTIONS {
 . = 0x46011000;
 .text : { KEEP(*(.text.entry)) *(.text*) *(.rodata*) }
 /DISCARD/ : { *(.comment) *(.ARM.attributes) *(.ARM.exidx*) *(.ARM.extab*) }
 ASSERT(SIZEOF(.text) <= 0x1000, "payload exceeds scratch code page")
}

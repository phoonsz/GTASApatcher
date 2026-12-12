"""Compile an SPU program with spu-gcc in WSL and turn it into a flat local-store image for sys_spu_image.

Compiler: GNU binutils 2.37 + GCC 9.5.0, --target=spu --enable-obsolete, built 2026-12-12 in WSL Ubuntu into ~/spu
(scripts: ~/build_spu.sh, ~/build_spu_gcc.sh; sources ~/spu-src). No libgcc: the program must not need it (the link
fails on an undefined symbol). Options: -O2 -ffp-contract=off (no fused multiply-add: same operation order as the PPU
code it copies; SPU single precision still truncates instead of rounding, as the PS2 VU does).

build(srcdir, workdir, name, headers) -> dict(image=bytes (LS 0 .. end of .data, padded to 128), bss=(start, size),
entry=0). headers = {file name: text} written into workdir first (generated tables)."""
import os, struct, subprocess

WSL = ["wsl", "-d", "Ubuntu", "--", "bash", "-lc"]


def wslpath(p):
    p = os.path.abspath(p).replace("\\", "/")
    return "/mnt/%s%s" % (p[0].lower(), p[2:])


def build(srcdir, workdir, name, headers):
    os.makedirs(workdir, exist_ok=True)
    for fn, text in headers.items():
        with open(os.path.join(workdir, fn), "w", newline="\n") as f:
            f.write(text)
    s, w = wslpath(srcdir), wslpath(workdir)
    cmd = ("set -e; cd '%s'; ~/spu/bin/spu-gcc -O2 -ffp-contract=off -ffreestanding -nostdlib -fno-builtin "
           "-Wall -Werror -I. -T '%s/spu.ld' '%s/crt0.s' '%s/%s.c' -o %s.elf; "
           "~/spu/bin/spu-objdump -d %s.elf > %s.dis" % (w, s, s, s, name, name, name, name))
    r = subprocess.run(WSL + [cmd], capture_output=True)
    if r.returncode:
        raise SystemExit("spu-gcc failed:\n" + r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace"))
    e = open(os.path.join(workdir, name + ".elf"), "rb").read()
    assert e[:4] == b"\x7fELF" and e[4] == 1 and e[5] == 2, "not a 32-bit big-endian ELF"
    shoff, = struct.unpack_from(">I", e, 32)
    shentsize, shnum, shstrndx = struct.unpack_from(">HHH", e, 46)
    secs = [struct.unpack_from(">IIIIIIIIII", e, shoff + i * shentsize) for i in range(shnum)]
    names = e[secs[shstrndx][4]:]
    nm = lambda s: names[s[0]:names.index(b"\0", s[0])].decode()
    image, bss = bytearray(), None
    for s in secs:
        label, kind, flags, addr, off, size = nm(s), s[1], s[2], s[3], s[4], s[5]
        if not flags & 2 or not size:        # SHF_ALLOC
            continue
        if kind == 8:                        # NOBITS
            assert label == ".bss" and bss is None, label
            bss = (addr, size)
            continue
        assert label in (".text", ".rodata", ".data"), "unexpected section " + label
        image.extend(bytes(max(0, addr + size - len(image))))
        image[addr:addr + size] = e[off:off + size]
    entry, = struct.unpack_from(">I", e, 24)
    assert entry == 0, "entry must be at LS 0 (crt0)"
    image.extend(bytes(-len(image) % 128))
    if bss is None:
        bss = (len(image), 0)
    start, size = bss
    assert start >= len(image) - 128 and start % 16 == 0, "bss overlaps the image"
    size = (size + 15) & ~15
    assert start + size <= 0x3E000, "local store too full for the stack (%#x)" % (start + size)
    return dict(image=bytes(image), bss=(start, size), entry=entry)


def c_float(x):
    """A C float literal for the double x (rounded to float by the compiler, as rustc does with the same repr)."""
    return float(x).hex() + "f"

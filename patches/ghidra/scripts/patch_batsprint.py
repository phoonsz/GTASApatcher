"""CJ sprints with a bat in his hands (2027-01-01). Args: IN.ELF OUT.ELF. NOT as on the PS2: optional.

The player may sprint only if his animation group has two different animations for run and sprint. The groups playerBBBat, playerBBBatf
(fat) and playerBBBatm (muscular) name the run twice. They belong to the bat, golf club, night stick, shovel, pool cue and the other weapons
that are held in the same way. Change: the sprint of each group is the one the game has for empty hands. No new file is needed."""
import struct, sys
import cavelib

GROUPS = ((0x7989B8, b"run_player", 0x71D080, b"SPRINT_civi"), (0x7989D0, b"fatrun", 0x71D0D0, b"fatsprint"),
          (0x7989E8, b"musclerun", 0x71D118, b"musclesprint"))


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    word = lambda a: struct.unpack_from(">I", d, cavelib.fileoff(d, a))[0]
    text = lambda a: bytes(d[cavelib.fileoff(d, a):cavelib.fileoff(d, a) + 24]).split(b"\0")[0]
    for run, old, to, new in GROUPS:
        assert text(word(run)) == text(word(run + 4)) == old and text(to) == new, hex(run)
        struct.pack_into(">I", d, cavelib.fileoff(d, run + 4), to)
    open(dst, "wb").write(d)
    print("batsprint: the three bat groups have a sprint")


if __name__ == "__main__":
    main(*sys.argv[1:3])

"""The radio plays every song of the PS2 disc again.   Args: IN.ELF OUT.ELF   (IN is never changed)

This version lost 15 songs to licences: their 122 tracks (song, intros, outros) are silent files of 0.15 s and
IsRemovedTrack (0x2ce6d8, Android AERadioTrackManager.cpp) keeps the radio (6 calls) and the stream thread (0x2e0420) from
them. The PS2 has no such test. Now it says no for every track. The game's lists and TRKHEAD.DAT still hold the songs.
The step ps2songs (patcher_app/soundmods.py) puts the tracks in mods\\audio from the user's PS2 game: with the stock files
the radio would play silence."""
import struct, sys

VA = 0x2CE6D8
OLD = [0x2C83012C, 0x2F030201, 0x2F830207, 0x2C030126, 0x41800008, 0x408500DC]
NEW = [0x38600000, 0x4E800020]                       # li r3,0; blr


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    o = VA - 0x10000
    assert list(struct.unpack_from(">%dI" % len(OLD), d, o)) == OLD, "not the original code"
    struct.pack_into(">2I", d, o, *NEW)
    open(dst, "wb").write(d)
    print("ps2songs: no track is refused")


if __name__ == "__main__":
    main(*sys.argv[1:3])

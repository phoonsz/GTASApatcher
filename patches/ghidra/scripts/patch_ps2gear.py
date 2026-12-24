"""PS2 gear change kick (2026-12-23). Args: IN.ELF OUT.ELF.

The nose of the player's car is pushed (turn force -0.008 * min(turn mass, 2500), PS3 0x557270, PS2 0x14bee0) in each frame in
which the engine sound says "changing gear": once per turn of the acceleration sound, when its position passes length - 120 ms
(CAEVehicleAudioEntity::JustFinishedAccelerationLoop, PS3 0x2e74a8, PS2 0x575530, the same in both, at least 10 frames apart).

When the throttle comes back within 1 s (also after the brake, the handbrake, wheels in the air or spinning) that sound restarts
where it was, up to 80% in. The PS2 reports the place in the sound (IOPAUDIO.IRX 0x1c74: voice address - start of the sound).
The mobile code reports OpenAL's place, which is already that, PLUS the place where the sound started: CAEStaticChannel::Play
(0x2ddc50) stores it with SetPlaybackPosition (0x2ddcd4 `stw r29, 0x20(r30)`) and GetPlaybackPosition (0x2b9994) adds it. So the
position stays beyond the end for most of each turn, and the car is pushed every 11 frames as if it changed gear all the time.
The field is for streams, which add the buffers already played; a sound channel starts with 0 there (0x2dd970).
Change: that store -> nop.

1.1.0, the main cause (measured in the running game: length -1, a push every 11 frames from the first moment of throttle):
CAEMP3BankLoader::UpdateVirtualChannels (0xd1184) gives the length and loop start of every sound in use. The PS3 build compares
the unsigned 16-bit "whole bank" and "no bank" marks (0xffff) with a signed -1, which is never true, so every sound of a whole
bank gets length -1 and "position > length - 120" is always true. The PS2 gets the real values from its IOP (0x5579c0, 0x557a40;
seen in save states). Changes:
  0xd1220 cmpwi r3, -1 -> cmplwi r3, 0xffff         no bank loaded
  0xd1234 cmpwi cr6, r4, -1 -> cmplwi cr6, r4, 0xffff   the whole bank is loaded
  0xd1254 bge -> ble                                 skip when number of sounds <= index (was the wrong way round, never reached)
  0xd129c clrldi r3, r3, 32 -> slwi r3, r3, 1        loop start: samples -> bytes, else half the PS2's time"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
EDITS = [(0x2DDCD4, 0x93BE0020, 0x60000000), (0xD1220, 0x2C03FFFF, 0x2803FFFF), (0xD1234, 0x2F04FFFF, 0x2B04FFFF),
         (0xD1254, 0x40800060, 0x40810060), (0xD129C, 0x78630020, 0x5463083C)]
for va, old, new in EDITS:
    o = cavelib.fileoff(d, va)
    assert struct.unpack_from(">I", d, o)[0] == old, "0x%x is not the stock word" % va
    struct.pack_into(">I", d, o, new)
open(dst, "wb").write(d)
print("ps2gear: sounds report their real length, loop start and position; one push per gear change, as on the PS2")

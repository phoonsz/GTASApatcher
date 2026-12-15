"""PS2 car reflections. Input is never changed. Args: IN.ELF OUT.ELF   (2026-12-11, owner: every car with the same
reflection as the PS2 cars; v2 (no reflections at all) was tested and approved as "no reflection").

Car reflections come from the DFF: each material's env map (MatFX texture, e.g. xvehicleenv128 / vehicleenvmap128)
and the Rockstar reflection material (scale, offset, intensity = shininess). PS2 (SkyGfx vehiclePipe.cpp
CustomPipeRenderCB_PS2, ps2CarFxVS): an extra additive pass of that env map texture, colour 192/128 x shininess x
light mult, for env map 1 and env map 2 ("x" textures) alike; no colour-based boost.
PS3 = mobile CCustomCarEnvMapPipeline (Android CustomCarEnvMapPipeline.cpp) with MobileSettings CarReflections = 3,
written by the two quality presets (0x7e53c8 + 0xe8: 0xfa560 and 0xfa8b4, both 3):
  - level >= 2: the reflection is the scene itself (SetReflMap: a 512x256 sphere-map render of the world around the
    player each frame, CMirrors::RenderReflections) instead of the material's env map texture;
  - level >= 2: a faint reflection (shininess 0.2) on every coloured specular-only material (0x12b0c8);
  - env map 2 ("x") shininess x 0.125 (0x12b1c0 fmuls f16,f16,f23);
  - non-alpha materials: shininess x max(1, (765 - R-G-B) x 2/255) or a light-colour boost (0x12b1cc..0x12b22c).
Level 1 takes SetEnvMapTexture (0x12b27c -> 0x127c78): the DFF's env map texture, scale and offset, shininess x 1.5
(= the PS2's 192/128). This patch:
  (v4 replaced 1. by two in-place branches in the car pipeline, 0x12b25c and 0x12b070, and keeps level 3 globally;
   v3 text follows)
  1. both presets write 1 instead of 3 (0xfa548 li r5,3 -> li r5,1; 0xfa8b4 stw r5,0xe8(r3) -> code that stores 1,
     because r5 = 3 is also the Visuals value at +8): DFF env map texture, no scene mirror render, no faint
     reflection (both > 1 tests fail);
  2. 0x12b1c0 -> nop: "x" env maps keep their full shininess, as on the PS2;
  3. 0x12b1c8 bne cr1 -> b 0x12b230: no colour boost.
Still mobile (shader, not data): the env map is blended toward the texture (lerp) instead of added, and the PS2
spec-dot texture pass is not drawn (SkyGfx 3.2: new shader programs, large).
Chrome-only (owner, for the future): chrome = white opaque material (255,255,255,255) with vehiclegeneric256, env
xvehicleenv128, intensity ~0.08; paint = marker colour recoloured at render; windows = alpha 128 (sabre.dff)."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

src, dst = sys.argv[1:3]
d = bytearray(open(src, "rb").read())
word = lambda va: struct.unpack_from(">I", d, cavelib.fileoff(d, va))[0]
put = lambda va, w: struct.pack_into(">I", d, cavelib.fileoff(d, va), w)
b = lambda at, to: 0x48000000 | ((to - at) & 0x03FFFFFC)
li = lambda r, v: 14 << 26 | r << 21 | (v & 0xFFFF)
stw = lambda r, off, a: 36 << 26 | r << 21 | a << 16 | (off & 0xFFFF)

# v4 (2026-12-11): the global CarReflections level stays 3 (the owner saw visual bugs in the Hydra and swimming with sun
# particles with v3's level 1; other code reads that level: 0x344d34, 0x5fbbf0, 0x5fc508, 0x5fd020). Only the car
# pipeline changes, in place.
assert word(0x12B25C) == 0x40810000 | ((0x12B27C - 0x12B25C) & 0xFFFC), "not ble 0x12b27c (level test)"
assert word(0x12B070) == 0x40810000 | ((0x12B0D0 - 0x12B070) & 0xFFFC), "not ble 0x12b0d0 (faint reflection test)"
assert word(0x12B1B8) == 0x2C1D0002 and word(0x12B1C0) == 59 << 26 | 16 << 21 | 16 << 16 | 23 << 6 | 25 << 1, \
    "not fmuls f16,f16,f23 (env map 2 x0.125)"
assert word(0x12B1C8) == 0x40860000 | ((0x12B230 - 0x12B1C8) & 0xFFFC), "not bne cr1,0x12b230 (colour boost)"

put(0x12B25C, b(0x12B25C, 0x12B27C))      # always SetEnvMapTexture (the DFF env map), never SetReflMap (scene mirror)
put(0x12B070, b(0x12B070, 0x12B0D0))      # no faint reflection on specular-only materials
put(0x12B1C0, 0x60000000)
put(0x12B1C8, b(0x12B1C8, 0x12B230))
open(dst, "wb").write(d)
print("car reflections: PS2 style (DFF env map in the car pipeline only, global level untouched, full x-map shininess, no colour boost)")

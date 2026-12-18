# PS2 building light on the PS3 (patch `ps2bld`, 2026-12-17)

How the PS3 port (BLUS31584) was made to light buildings with the PS2's formula, and what was found on the way.
PS3 addresses are BLUS31584 EBOOT addresses; PS2 addresses are SLUS_209.46 (v1.03).

## The PS2 formula

Per vertex, with `amb` = world ambient (0..1), `riots` = the riot ambient factor, `surfAmb` = the material's surface
ambient, `dn` = the day/night vertex colour mix (0..255), `mat` = material colour byte:

```
A   = trunc(min(255 * amb * riots, 255)) / 255.1 * surfAmb * 255.00001
col = trunc(min(A + dn * mat * K, 255))        K = 0.00197001 (textured), 1/255 (untextured)
pixel = texture * col / 128                     (the GS: 128 = 1.0, so the texture can reach 2x)
```

The PS3 draws buildings like the mobile game instead (`CustomBuildingDNPipeline`, `RQES2ShaderBuilder` in the Android
source): `saturate((ambient x MatAmbient + mix(day, night)) x MaterialDiffuse) x texture`, clamped at 1.

## How the patch works: the game's own shader path

- **Shaders are precompiled.** The PS3 reads vertex and fragment programs from `PS3Cache.dat` (records `[type, text
  hash, shader flags, size, blob]`). The patch never compiles anything: a script makes the new programs from the
  stock ones and verifies each one in an RSX microcode interpreter against a Python model of the formula.
- **Picking the new programs.** Before each building mesh the EBOOT sets shader flag `0x10000000` (unused by the game).
  The shader text hash is XORed with `0x50533242` when the flag is set (in the RQ shader create `0x4f918` and the cache
  lookup `0x53824`), so the game asks for a twin record `(type, hash ^ K, flags | 0x10000000)`. If the twin is
  missing, a wrapper around the lookup falls back to the stock program: a game without the new cache still draws.
- **Passing the values.** The PS2 values go through the game's own uniform table (`0x7db5e0`, 25 entries of 28 bytes,
  id -> register set at `0x4ea54`): ids 15/16/20 (registers c36..c38), which the game never sets for these draws.
  They are saved before the draw and restored after it.
- **Hook points.** Both building pipelines draw each mesh with `ori r3,r26,0; bl 0xce8dc (DrawStored); nop`:
  DN pipeline render callback `0x1287d0` (draw at `0x128a84`), plain building pipeline `0x129b18` (draw at
  `0x129cf8`). The patch replaces the `ori` with a branch to its glue: begin, the original draw, end, branch back.

### Pitfall: c39/c40 are not free

The first versions used c39/c40 for the new values and got black and flickering buildings. Those registers are
GreenGrade/BlueGrade (table ids 21/22), which the colour grade pass writes every frame. Always read the uniform table
before taking a vertex program register.

## Which atomics are buildings

- **PS2:** each atomic picks its pipeline through its Right To Render plugin (`0x1F`): plugin id `0x131` with
  pipeline id `0x53F20080`, `0x53F20082`, `0x53F2008C`, `0x53F2008E` or `0x53F20090` is a building (odd ids = day/night
  colours). Read in the EE at `0x4c03f0`.
- **PC and PS3:** only the pipeline plugin chunk `0x253F2F3` counts (`0x53F2009C` building, `0x53F20098` day/night),
  or night colours (`0x253F2F9`) in the geometry. The PS2's Right To Render is ignored.
- So a PS2 model converted as it is (keeping its Right To Render) is drawn by the generic pipeline on the PS3: no
  ambient, a different light. That was the two-tone floor of Caligula's casino. GTASAtool 1.3.0 adds
  `0x253F2F3 = 0x53F2009C` to PS2 building atomics when converting (DECISIONS 125).

## PS3Cache.dat lookup (`0x53824`)

- Table at `0x7e44d8` (+4 count, +8 pointer), entries of 0x18 bytes: type, hash, flags, ?, data, size, program.
- First loop: an entry with the same type and flags. If its hash also matches, it is returned. If the hash does not
  match and the flags are not -1, **that entry is loaded anyway** (`bl 0x53230` at `0x538c8`). So a new record that
  the game reaches by flags only needs the right flags; its hash only has to be unique.
- Second loop: by type and hash (fragment programs are found here; their text does not depend on the vertex flags).

## Open: UV animations on buildings (found 2026-12-17, a fix is being tested, not published)

With the PS2 map, water, neon and scrolling signs drawn as buildings do not move (for example `triad_lights2.dff`,
`vegaswaterfall02.dff`). The models are fine: their UV animation dictionaries and MatFX UV-transform materials match
the PS3's own files. The cause is in the PS3 code:

- `CEntity::PreRender` moves each material's UV matrix every frame (for atomics with MatFX on), on every platform.
- Only the generic MatFX draw uses it: `openglUVAnimRender` (`0x41808`) takes the matrix (MatFX material data pass 0,
  `+0`; skipped when missing or flagged identity, matrix flags `+0xc` bit `0x20000`), calls
  `emu_SetTextureMatrixEnabled(matrix, 1)` (`0x2bf6c`, sets shader flag `0x2000000` TEXMATRIX), draws, then
  `emu_SetTextureMatrixEnabled(0, 0)`.
- The two building pipelines never call it. The PS3's own copies of these models have neither the building pipeline
  plugin nor night colours, so they use the generic pipeline and move; the PS2 models (building pipeline id, night
  colours) use the building pipelines and stand still. The PS2's building pipeline does animate UVs.
- MatFX material data: `*(material + *(s32 *)0x7d9ac0)`, effect type at `+0x30` (5 = UV transform), as
  `RpMatFXMaterialGetEffects` (`0x45f80`) reads it.
- The stock cache has texture-matrix vertex programs only for a few generic flag sets (`0x202002a`, `0x2020030`, ...),
  none for building flags. A texture-matrix program differs from the plain one only in the UV output:
  `o7.x = dot((uv, 1), c16)`, `o7.y = dot((uv, 1), c17)` (NormalMatrix c16..c18 used as the texture matrix).

## UV animations on buildings (uvanimbld 1.0.0, 2026-12-17, tested in RPCS3)

- Both building pipelines draw with `bl 0xce8dc` at 0x128a88 / 0x129cfc and never set the material's UV matrix; the
  patch replaces those calls with a wrapper that does what openglUVAnimRender (0x41808) does around the draw:
  emu_SetTextureMatrixEnabled 0x2bf6c (matrix, 1), draw, (0, 0), for a textured mesh whose material has MatFX
  effect 5 (UV transform).
- The texture-matrix vertex programs for the building flags were never compiled into PS3Cache.dat; `patch_uvanimcache.py`
  adds a copy of each (flags | 0x2000000): o7.x = dot((u, v, 1), c16), o7.y = dot((u, v, 1), c17), like the stock ones.
- Matrix layout: NormalMatrix (id 3) is uploaded as 9 packed floats T[0,1,2,4,5,6,8,9,10] from c16 (0x4ef28 ->
  0x63b378, a contiguous constant load), so c16 = (T0,T1,T2,T4) and c17 = (T5,T6,T8,T9). With the stock store order
  (GL column order) the second coordinate was lost and every UV animation became a stretched stripe, in the game's own
  MatFX draw too. The patch makes 0x2bf6c store right.x, up.x, pos.x at T0..T2 and right.y, up.y, pos.y at T5, T6,
  T8, so u' = u*right.x + v*up.x + pos.x and v' = u*right.y + v*up.y + pos.y (RenderWare, as on the PS2 and PC).
  0x4ef28 packs by table entry instead of by the shared count (written by two threads).

## GS truncation in the pixel (ps2bld 1.1.0, 2026-12-18)

The GS modulates in integers and drops the remainder: `pixel = (T x C) >> 7`. The RSX gets a float and rounds when
it writes the 8-bit target, so 1.0.0 could be one colour step brighter. Now each textured building fragment twin does:

```
T = floor(tex * 255 + 0.5)            ; the texture byte (read before the modulate: some programs write over it)
C = floor(COL0 * 255 + 1/256)         ; the vertex byte, read again from COL0 in fp32 (the H copy is fp16)
rgb = min(floor(T * C / 128), 255) / 255
```

All integers stay exact in fp32 (T x C <= 65025); /128 is exact; P/255 converts back to P. Verified per program: run
the program up to the modulate, replace rgb with the integer result, run the rest; the new program must match (400
cases each). 59 of 62 textured twins; 3 detail-texture programs keep rgb in other lanes (`MUL R2.xyw, H1.xyzz, ...`)
and stay as 1.0.0. Alpha is not truncated (PS2 alpha is on a 0..128 scale; blending is done by the ROP, which rounds).
Limits: colour interpolation inside a triangle is perspective-correct on the RSX and affine on the GS; blending rounds.
Cars and peds do not get it yet: their programs are shared and their vertex maths is still the mobile one.
FLR (0x11) and FRC (0x10) added to rsxfp's interpreter, and run(..., init=state).

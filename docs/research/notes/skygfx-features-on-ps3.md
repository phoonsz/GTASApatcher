# SkyGfx on the PS3: what it adds, feature by feature

Source read: github.com/aap/skygfx (master, last push 2021-05-08): `src/*.cpp`, `shaders/*.hlsl`.
SkyGfx is a PC (D3D9) plugin. It does not add new content; it puts the PS2's way of drawing back into the PC game.
Only its PS2 options are listed as targets. Its other modes (Xbox, mobile, Leeds/VCS, "Neo", "Spec", "Env" car
pipelines, VCS trails) are not PS2 behaviour and are listed at the end as out of scope.

PS3 status words: **done** (built and tested by the owner), **built** (installed, not judged yet), **exists** (the PS3
has the code, off or different), **new** (needs new code), **unknown** (not checked yet).

## 1. Screen effects (post-processing)

| # | Feature | What the PS2 does (SkyGfx) | PS3 status | How on PS3 |
|---|---------|---------------------------|------------|------------|
| 1.1 | Colour filter, PS2 formula | Picture = picture × colour 1 × 2, then + picture × colour 2 × alpha 2 (`ColourFilter_PS2`, 2× modulate) | **done**: `patch_ps2colour.py` makes the PS3 multiply equal the PS2's | - |
| 1.2 | Colour filter blur | The second filter pass is drawn with its texture shifted by `blurLeft/Top/Right/Bottom` (default 4000/16 px): a slight double image, a soft look | **exists?** PS3 `stream.ini` has `pe_leftx/topy/rightx/bottomy 16`; not checked if the PS3 filter uses them after our patch | Read 0x5e6d18 for the offsets; patch to match |
| 1.3 | Radiosity | Shrinks the picture (2 filter passes), keeps what is above a limit (`c*2 - limit`), adds it back × intensity 35 × passes | **built** (2026-12-08, build L): the PS3 routine 0x5e33a8 was a broken port (never drew a glow); `patch_radiosity.py` rewrites it with the SkyGfx rule, always on | Owner to judge; tune limit/intensity if needed |
| 1.4 | Night vision, PS2 | Flash of +8 grey quads when switching on, then the PS2 filter with one colour | **unknown** | Compare PS3 night vision code with the PS2 one |
| 1.5 | Infrared vision, PS2 | 4 shifted additive copies (a blur), then the PS2 filter | **unknown** | Same |
| 1.6 | Grain, PS2 | 64×64 noise from the VU random generator, tiled 5×7, blended dest×src | **built** (2026-12-08, build J): `patch_grain.py --ps2`, SkyGfx Grain_PS2 rule (refilled each call, dest × (1 + 2a)), after night vision and thermal; build I was the PC style | Rain grain not done |
| 1.7 | YCbCr correction | Converts to YCbCr, scales luma 219/255 + 16, chroma × 1.23: the PS2's TV output | **new** | A final full-screen pass; optional, it imitates the TV signal, not the game |

## 2. World (buildings) - the biggest change

| # | Feature | What the PS2 does | PS3 status | How on PS3 |
|---|---------|-------------------|------------|------------|
| 2.1 | PS2 building lighting | Vertex colour = day colour × (1 - balance) + night colour × balance, × material colour, **+ ambient × surface ambient**; then texture × colour × 255/128 (`ps2BuildingVS`, `simplePS`) | **exists, different**: PS3 uses the mobile shader (`(Lighting + prelit × 1.5) × MaterialDiffuse` family). This is the likely reason the PS3 world is brighter (measured 1.6× ground, blue 3×) | Change the building shader programs in `PS3Cache.dat`, or feed different constants. Needs the PS3 building draw path read first |
| 2.2 | PS2 modulate (×2) | Texture × vertex colour × 2 (PS2 128 = 1.0) for buildings, grass, others | **done for grass**; world unknown | Part of 2.1 |
| 2.3 | Building reflections | Materials with the reflection bit get an env-map pass: colour 192/128 × shininess × light mult (`ps2BuildingFxVS`) | **unknown** | After 2.1 |
| 2.4 | Lightning lights the world | During a lightning flash the building ambient becomes white | **unknown** | Small patch once 2.1 is understood |
| 2.5 | Dual pass (alpha) | Objects with alpha are drawn twice: alpha ≥ 128 with depth writes, then alpha < 128 blended without depth writes. Fixes see-through edges on trees/fences, like the PS2's alpha test that keeps colour | **new**. We met this on the grass (alpha test cut the soft edges; alphamode 3 patch) | Hook the PS3 draw for alpha materials; draw twice with the states above |

## 3. Vehicles

| # | Feature | What the PS2 does | PS3 status | How on PS3 |
|---|---------|-------------------|------------|------------|
| 3.1 | PS2 car lighting | Prelit + ambient + up to 7 directional lights, saturated, × material colour (`vehicleVS`) | **exists, different** (mobile car shader) | Shader cache change, like 2.1 |
| 3.2 | PS2 car reflections | Env map (sphere-like, from the normal) × 192/128 × shininess × light mult, plus a specular dot texture × 96/128 × specularity; "x" env map variant shifts by the second UV (`ps2CarFxVS`, `ps2EnvSpecFxPS`) | **exists, different** (mobile env map) | New shader programs + a second pass; large |
| 3.3 | Sun glare on cars | Calls `CVehicle::DoSunGlare` (PC skips it) | **unknown**: check if the PS3 still calls it | Small patch if missing |
| 3.4 | PC car light fix | Zeroes the PC's extra car-env light; PS2 has none | **unknown** | Small patch if the PS3 has it |

## 4. Grass

| # | Feature | PS2 | PS3 status |
|---|---------|-----|-----------|
| 4.1 | Grass shape/models (grass2/3) | | **done** |
| 4.2 | Colour × 255/128 (ps2ModulateGrass) | | **done** |
| 4.3 | Add ambient to grass | colour + ambient, clamped | **done** (in `grass_ps2.rs`) |
| 4.4 | No backface culling | | **done** |
| 4.5 | Placement fix | PC seeds/places differently | **done** (counts and placement matched the PS2 save state) |
| 4.6 | Dual pass for grass | as 2.5 | **built** in another form: alphamode 3 = blend all texels |
| 4.7 | Wind, fade, opacity | | **done** (wind, fade), opacity tuned by eye (1.5) |

## 5. Small fixes

| # | Feature | What it does | PS3 status |
|---|---------|--------------|------------|
| 5.1 | Corona z-test off | PS2 draws coronas without a depth test | **unknown** |
| 5.2 | Shadow z-offset 0 | PC lifts shadows by 0.06; PS2 does not | **unknown** |
| 5.3 | Ped and stencil shadows on | PC ties them to FX quality | **unknown** (PS3 has no FX quality menu?) |
| 5.4 | Transparent lock-on | Removes the black background of the lock-on siphon | **unknown** |
| 5.5 | Disable clouds / gamma | PC-only switches | not PS2 behaviour; skip |
| 5.6 | Timecycle choice | PS2 vs PC timecyc.dat | **done** (PS2 timecyc.dat installed) |

## Out of scope (not PS2)
Xbox/mobile/Leeds/VCS/Neo/Spec/Env car pipelines, Xbox building pipeline, detail maps (mobile/Xbox), VCS trails,
VCS radiosity, Neo water/blood drops, the debug menu, the ini reloader.

## Suggested order (biggest visible difference first, smallest risk first)
1. Judge radiosity (1.3), installed now.
2. Colour filter blur (1.2): data exists, small.
3. Building lighting (2.1 + 2.2): the main reason the PS3 looks brighter. Read the PS3 building draw and its shader first.
4. Dual pass (2.5): trees and fences.
5. Small fixes (section 5), each a byte patch.
6. Car lighting and reflections (3.1, 3.2): largest, last.

## Note 2026-12-09: PS2 alpha test, measured in the GS dump (work\gsdump\ps2.gs.zst, one scene, 39611 primitives)
Every alpha-tested primitive has ABE=1 (blending on) and AFAIL = FB_ONLY (1) or RGB_ONLY (3), never KEEP: **no texel is discarded**.
The test only decides the depth write: alpha >= AREF (GEQUAL 0x40 = 0.5 for 31.4k prims, grass GEQUAL 63 RGB_ONLY 12.5k, GREATER with
object-specific AREF 8..62 for 6k prims) -> colour blended AND Z written; below -> colour blended, no Z. ATE=0 (no test) ~1.5k prims.
PS3 mobile: alphamode != 0 -> shader discards alpha < 0.2 (no blend unless mode 2). Faithful translation = two passes per alpha
material (>= ref with Z write, < ref blended without Z write); alphamode 3 (blend all, no test) is the one-pass approximation.
The code in SLUS that sets AREF/AFAIL (RenderWare PS2 render state) was not read yet.

### Same note, from the PS2 executable (SLUS_209.46, tools: ps2code\mips.py dis/func/refs; gp = 0x66b870)
RenderWare PS2 keeps the GS TEST_1 value in a 64-bit global at gp-14272 and sends it as an A+D packet (register 0x47) after each change.
- Init (0x3597bc): TEST |= 0x140b = ATE on, ATST GEQUAL (5), AREF 0x40, **AFAIL = FB_ONLY (1)**. Nothing in the render-state code ever sets AFAIL again.
- RwRenderStateSet cases (0x3507d8 switch, 0x350800..0x350884): alpha test function 1..8 -> ATE|ATST<<1 = 1,5,9,7,13,15,11,2
  (NEVER, LESS, EQUAL, LEQUAL, GREATER, NOTEQUAL, GEQUAL, ALWAYS); if ATE is on at that moment AFAIL is cleared to KEEP (mask ~0x3000 at 0x3508a0).
- Alpha test ref (0x3508f0): AREF = (int)(ref x 0.50196 [gp-32696]) << 4, i.e. RW 0..255 -> GS 0..128 (PS2 alpha 128 = 1.0).
- ATE follows the "alpha blend" flag gp+4388: every pipeline (0x38e080, 0x3aa984, 0x4ac7fc, 0x48c24c, 0x58a8b4 ...) does
  TEST = flag ? TEST | 1 : TEST & ~1. The same flag sets PRIM.ABE (0x3506c0: |= 64). So alpha test and blending are on together, which is why every alpha-tested primitive in the dump is blended.
- Depth-off variants use TEST = (TEST & 0xfff8ffff) | 0x50000 / 0x30000 (0x35b988, 0x3502b4).
So the PS2 rule is: blend when alpha is enabled; the test never discards (AFAIL FB_ONLY/RGB_ONLY), it only keeps the Z buffer clean of texels under the ref.
The grass RGB_ONLY (3) is not in this code; the plant renderer builds its own packet (not read yet).

### More from the executable (2026-12-09)
- TEST low 16 bits setter = case 3 of the state function at 0x350da0 (0x350f24: TEST = (TEST & 0xffff0000) | (value & 0xffff)); callers:
  0x292598 / 0x292648 (function 0x292360, entity draw with fade alpha s4): s4 != 255 -> ref = max(s4,32)>>2, value = 0x100C | ref<<4 =
  ATE off, GREATER, AFAIL FB_ONLY, then draws (0x290ce0) and restores the saved TEST (0x35b008 saves into gp+2608). This is the per-object
  GREATER AREF 8..63 seen in the dump = fading entities (ATE is then switched on by the pipeline's 4388 flag).
  0x4c2320 (function 0x4c2220, atomic draw with alpha from 0x290c10): value = 0x0D | ((255-a)>>1)<<4 = ATE on, GREATER, AFAIL KEEP, but the same
  function clears the blend flag gp+4388 (0x4c2354), so the pipelines turn ATE off again: not seen in the dump; KEEP (real discard) is the only path
  in the whole executable that could discard, and it looks unused in practice (not verified at runtime).
- Grass TEST 0x533fb (ref 63, AFAIL RGB_ONLY) is not an immediate in the code (no 0x33fb/0x533fb constant, nor in the data): built another way, still open.

### Grass TEST found (2026-12-09, PCSX2 debugger: write breakpoint on the global gp-14272 = 0x6680B0 with condition on the registers)
The grass TEST 0x533fb is written at **0x48C2D0** (`sd v0,-14272(gp)`) inside the pipeline instance callback **0x48C110..0x48C86C**
(registered in the pipeline table at 0x89d9e4, near the plant code 0x489870). The value is built from compile-time constants:
`TEST = (old & 0xFFFF0000) | 1 (ATE) | 10 (ATST GEQUAL<<1) | 1008 (AREF 63<<4) | 12288 (AFAIL 3 = RGB_ONLY)` = low16 0x33FB.
It is sent as a TEST_1 A+D packet right after, so every draw through this pipeline keeps blending (ABE) and only skips the Z write (and alpha write)
for texels with alpha < 63 (0.49). It is not in PLANTS.DAT; the only grass-related alpha in that file is the vertex colour alpha (129-255).
Other 0x350F40 writers use FB_ONLY (the default 0x140b).

### Dual pass plan for the PS3 (2026-12-09, not built)
Goal = the PS2 rule: blend always; Z written only where texel alpha >= ref. Order that keeps the depth test right: pass B (Z only: colour write off,
alpha test on, Z write on) then pass A (colour: Z write off, alpha test off, blend src-alpha, depth func LEQUAL).
Known on the PS3: texture bind 0x240b8 sets blend (GL_BLEND 0xbe2, via 0x339c0 enable / 0x33d1c disable) and alpha test (0xbc0) from the texdb alphamode;
the enable bit for alpha test is bit 0 of DAT_007d9938 (set by 0x339c0, cleared by 0x33d1c); the draw is 0x379ec -> 0x37538 (PSGL context DAT_0077ec60,
primitive draw 0x594c0 / 0x59308). RW render states go through 0x73d2c (RwEngineInstance[8]): ZWRITEENABLE = 8, SRCBLEND = 10, DESTBLEND = 11
(ZERO 1, ONE 2, SRCALPHA 5, INVSRCALPHA 6), VERTEXALPHAENABLE = 12.
Missing: the emu functions for depth func and colour write mask (no names left in the EBOOT; no call found with GL_LEQUAL). Without a colour mask, pass B can use
blend src ZERO / dst ONE; the depth function in use must be read first (LESS would reject pass A against pass B's own Z).

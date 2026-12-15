# PS2 grass pipeline (SLUS_209.46) — exact decode for the PS3 port

Started 2026-12-11. Goal (owner): the PS3 grass must be drawn exactly as the PS2 draws it (order, no pop-in, colour,
soft blending), like the car work. Sources: PS2 executable (`ps2code\mips.py`), VU1 microcode (`ps2code\vu.txt`, DMA chain
0x5d2600, disassembler `vu.py`), PS2 save states and GS dumps (`work\gsdump`: frame dump + `ee.bin` = EE RAM at dump
time, 20:40 under the Grove St bridge). VU1 interpreter: `ps2code\vu1sim.py`.

## 1. CPU side: CPlantMgr::Render 0x489870

Render states: 8 (ZWRITE) = 1?? see below, 6 = 1, 12 = 1, 10 = 5 (SRCBLEND srcalpha), 11 = 6 (DESTBLEND invsrcalpha).
(state 8 is set to 1 at the start and again at the end; check before porting.)

For slot s = 0..3 (`0x841240 + 4*s`, the PS2 list heads; PS3 equivalent `USED_LISTS` 0x78f8e8):
- if the list is non-empty: texture raster `0x846970[s]` (state 1), state 2 = 1, state 9 = 2. One texture per slot
  (txgrassbig0/1), so the PS2 draws slot by slot.
- walk the list in list order (next pointer at tri+76). **No sorting, no budget, no per-plant cull.**
- skip the triangle unless `byte tri+72 & 1` (createsPlants).
- surface entry = `0x48e030(tri+70)` = `*(0x8485e0 + 4*surface)` (surface < 178); 3 kinds x 48 bytes.
- per kind k = 0..2:
  - sphere cull: centre tri+36, radius tri+48, transformed by the camera matrix 0x6ffad0; culled if
    `y + r < near (gp+240, 0.3)` or `y - r > far (gp+244, 450)` or outside the 4 side planes (0x6ffb90..). The mirror camera
    (0x6ffb10) is tested too when byte 0x6ffa00 is set. near/far are the camera clip planes: **no extra distance cull**.
  - skip if model id (entry+4) == 0xffff.
  - build an 84-byte record, queue it with `0x48cc80(rec, slot)`.

Record (stack 128..211):

| Off | Content |
|---|---|
| 0-35 | the 3 triangle vertices (tri+0..35) |
| 36 | u16 model id (entry+4) |
| 38 | u16 count = (tri u16 +64+2k + 8) & ~7 |
| 40, 44 | entry+24, +28 (scale xy, scale z) |
| 48, 52 | entry+8, +12 (UV offset) |
| 56-58 | colour r,g,b = min(255, entry rgb (entry+16..18) * light >> 8 + ambient byte (gp+4916..4918)) |
| 59 | entry+19 (plants.dat alpha) |
| 60, 61 | entry+20, +21 (intensity, intensity variation) |
| 64 | float seed tri+52+4k |
| 68, 72 | entry+32, +36 (scale variation xy, z) |
| 76, 80 | entry+44, +48 (wind bend scale, bend variation) |

light = (int)(255 * ((day nibble * 0.5 / 15) * (1 - night) + (night nibble * 0.5 / 15) * night)) & 255, nibbles of
tri+71 (low = day), night = float gp+5232.

Triangles are kept in the lists within **80 m (xy, 6400 = 80²)** of the camera (0x48ab84, 0x48afec...). Mobile/PS3:
PLANTS_NEAR_DIST 100 m. The fade (below) ends at 78 m, so the visible set is the same.

Count per triangle: mobile CPlantLocTri::Add = area * density (same as PC); PS2 0x48b490 (Add, sphere radius 1.75 at
0x48b6c8) — not yet compared line by line.

## 2. Instance upload (pipeline built at 0x89d5b0)

Six clusters per record, in VU memory order (6 qwords per record):

| qw | cluster | content |
|---|---|---|
| 0 | PS2xyzw | v0.xyz, w = e48 (bend variation) |
| 1 | PS2uv2 | v1.xyz, w = int (modelIndex*48 << 11 | count) |
| 2 | PS2rgba | r, g, b, a (V4-8, unsigned) |
| 3 | PS2user1 | v2.xyz, w = e44 (bend scale) |
| 4 | PS2user2 | e24, e28, e8, e12 (scale xy, scale z, UV offset) |
| 5 | PS2user3 | seed, e32, e36 (scale var xy, z), w = int (intensity | variation << 11) |

Fill callback 0x48be10; per-batch callback 0x48c110 (uploads 1018..1020: GIF tag, colour scale, ...).
Batch constants (0x48bfa0, uploaded to 733..735, then the model buffer to 736):

- 733 = GIF tag template: PRIM 0x7c = triangle strip, Gouraud, textured, fog, alpha blend; PACKED; 9 regs
  (ST, RGBAQ, XYZF2, then 3 x (ST, XYZF2)): one colour and 4 vertices = one quad per GIF loop.
- 734 = [F/(F-N), -1/(F-N), wind, 1] with N = 5², F = 78² (0x89cdf0: 48cdf0(5, 78)); wind = gp+4940.
- 735 = [camera x, y, z, 1] (0x847590); w = 1 tells the VU to convert the model buffer (L224).
- 736..927 = model buffer: 4 models of the slot, 48 qwords each (8 quads x 6 qwords), V4-16 fixed point / 4096.
  Per quad: 0 = pos0, 1 = pos1, 2 = (st0, st1), 3 = pos2, 4 = pos3, 5 = (st2, st3).
- 1019 = material colour * scale: rgb * 0.00197 (= 128/255²) for textured meshes (0x38e6e8, f12 = 0x3b011b50),
  alpha * the same. **Only rgb uses 1019 in the grass program.**

## 3. VU1 program

Header L000-L02f: matrix 1008-1011 prepared for the guard band, output buffers 144 / 433 (double buffered), input base
from TOP, record count from ITOP. L224 converts the model buffer once.

Placement loop L030-L101, per record: `rinit R, seed`; per pass 8 plants (software pipelined), written to the plant
buffer at 928 (3 qwords per plant), drawn by L10d after 16 plants (and at the end of the record).

Per plant (to be confirmed with vu1sim.py):
- position: square-root triangle sampling with two random numbers from R (rnext; R = LFSR of PCSX2's VU).
- q0 = (position, model offset = modelIndex*48), q1 = record qw4 (scale xy, scale z, UV offset),
  q2 = (r*k, g*k, b*k, a) with k = min(1, I/256 + var/256 * rand).

Per plant vertex stage L136 (4 plants per GIF packet, 8 quads each):
- d² = |camera - position|², fade = clamp((F - d²) / (F - N), 0, 1).
- sxy = scale_xy + r1 * var_xy, sz = scale_z + r3 * var_z (r1, r3 from R).
- bend = wind * e44 * (1 + e48 * (2 * r2 - 1)).
- vertex = position + ((mx + mz * bend) * sxy, (my + mz * bend) * sxy, mz * sz).
- ST = model st + UV offset (e8, e12).
- colour (one per quad) = q2.rgb * 1019.rgb, alpha = a * fade (**not** scaled by 1019).

### What this says about the GS values

- RGB reaching the GS = colour * matcol * 128/255², i.e. at most ~128 = 1.0 in the GS: **the PS2 grass is never
  brightened 2x**. PS3 equivalent: vertex colour = record colour * k (0..255 = 0..1), texture unchanged. The current PS3
  code (grass_ps2.rs, `shape.gain` + brightened atlas, grass_texgain_ps2.json) doubles it: too bright. (To be confirmed
  against the dump; material colour of the PS2 grass models not yet checked.)
- Alpha reaching the GS = plants.dat A * fade, GS scale 128 = opaque. The night dump shows alpha 31..40 (GRASS_SHORT_LUSH
  A = 40): matches, so the cards are 25..31% opaque.

## 4. Current PS3 code vs PS2 (grass_ps2.rs v15)

Not PS2: own LCG random (PS2: VU LFSR seeded with the triangle seed float), far-to-near shell sort (PS2: list order,
slot by slot), BUDGET 1500 m² (drops far triangles: pop-in), per-plant view-cone cull (PS2: only the triangle sphere
against the frustum), rgb doubled (gain), skips faded plants (no visible effect).

## 5. Verification plan

`work\grassvu`: run the CPU model + vu1sim on `work\gsdump\ee.bin`, compare plant by plant (colour, alpha, ST, positions
through a fitted projection) with the grass primitives of the same frame dump (`work\gsdump\prims.pkl`, PRIM 0x7c,
textures TBP 0x533fb / ...).

## 6. Random stream (confirmed with vu1sim.py, trace of real records, 2026-12-11)

R = the VU's LFSR (PCSX2 rule: x = bit 4, y = bit 22, R = ((R << 1) ^ x ^ y) & 0x7fffff | 0x3f800000), set per record by
`rinit R, seed` (R = 0x3f800000 | seed bits & 0x7fffff). Every `rnext` = one draw; a draw's value r = float(R) - 1.0
(0..1). Draws are counted in this order per record (any count 8, 16, 24 ... checked):

1. start: 12 draws. Plant 0 of pass 0: a = draw 6, b = draw 12.
2. per pass of 8 plants (passes = count / 8):
   - prologue: 2 draws; when 16 plants are already queued: 2 more draws, then the vertex stage of those 16
     (queue emptied).
   - body: 96 draws. Plant i = 1..7 of this pass: a = body draw 6 + 12*(i-1), b = a + 6. Plant 0 of the NEXT pass:
     a = body draw 90, b = body draw 96 (drawn even when there is no next pass).
3. end: 2 draws, then the vertex stage of the queued plants.

Vertex stage: 274 draws per plant, in queue order: r1 = draw 6, r3 = draw 12, r2 = draw 18 (1-based).

Per plant:
- P = (1 - sqrt b) * v0 + a * sqrt b * v1 + (1 - a) * sqrt b * v2 (v0, v1, v2 = tri+0, +12, +24).
- k = min(1, I/256 + var/256 * a) (the SAME draw a as the position); colour = rgb * k.
- sxy = scale_xy + r1 * var_xy; sz = scale_z + r3 * var_z; bend = wind * bendScale * (1 + bendVar * (2 r2 - 1)).
- Draw order = placement order (queue order), triangle list order, kinds 0..2, slots 0..3.

## 7. Frame dump facts (work\gsdump, 20:40, under the bridge)

- The dump holds 2 frames; per frame **208 plants** (each plant = one 32-vertex strip, 8 quads), not 390 as written
  before. The EE image ee.bin gives exactly 208 plants after the cull, but it is NOT the same frame (triangle order and
  light differ slightly), so only frame-independent checks were possible: ST of every vertex matches; alpha = A * fade
  in range; colour magnitude matches the 1/255 colour scale (untextured material path, 0x48c450), i.e. the GS gets
  rgb*k (0..255) and doubles it (128 = 1.0): **the 2x overbright is real** (keep the gain split).
- GS state of the grass draws: TEST = alpha test GEQUAL 63, fail = RGB only (no Z), depth test GEQUAL with Z write;
  ALPHA = (Cs - Cd) * As + Cd; TEX1 linear min/mag, no mipmaps (MXL 0); TEX0 T8 64x256, TCC 1, MODULATE.
  The PS2 grass palette alpha is 0..128, vertex alpha <= 50, so texel alpha * vertex alpha / 128 < 63 always:
  **the grass never writes depth**, every texel is blended.
  **WRONG (corrected 2026-12-12, see the end): ZBUF 0x10000d2 has ZMSK = 0; pixels with alpha >= 63 DO write depth.**
- PS3 build of 2026-12-07 drew 393 plants at this spot vs the PS2's 208 (the PS3 view-cone test is far wider than
  the PS2 frustum: PS2 side planes at about 35 degrees from the view axis).
- PS3 RwCameraFrustumTestSphere = 0x5d29c: planes at camera + 0x98, 6 planes x 20 bytes (normal, distance), outside when
  dot(centre, n) - d > radius. Same planes as the PS2 test (near, far, 4 sides).

## 8. PS3 port v17 (grass_ps2.rs, build ps2_grass_1, 2026-12-11) - untested in game

Done literally: LFSR stream and draw layout of section 6; position with sqrt(b); k from draw a; sizes and bend from the
vertex-stage draws; order slot -> list -> kind -> queue; culling = triangle sphere against the PS3 camera's 6 frustum
planes (RwCamera + 0x98); triangles only with "creates plants" (PS3 +0x48 bit 0x80 = PS2 +72 bit 0; PS3 bits: 0x80
plants, 0x40 objects, 0x20 objects made); fade/alpha/colour as before. Removed (not PS2): LCG random, far-to-near sort,
BUDGET 1500, per-plant view cone, 1 m gap. Speed-only: a triangle whose sphere is wholly past 78 m is skipped (all its
plants would have alpha 0; records share no random state).
Checked: a Python copy of the new stream code against vu1sim.py for 8/16/24/40 plants: sizes and bend equal to 1e-7,
roots to 0.0002 m (float precision at x ~ 2000).
Not done / differs: the PS2 sends alpha-0 plants (invisible) - skipped here; sqrt by Newton (VU SQRT may differ in the
last bit); the PS3 frustum is the PS3 camera's (wider screen), which is what a PS3 screen shows.
Tools: ps2code/vu1sim.py (VU1 interpreter, `rlog` = random log), ps2code/grass_ps2_model.py (CPU side + VU run),
work/grassvu (save-state extract, traces).

## 9. Speed (2026-12-11, build ps2_grass_2, grass_ps2.rs v18)
- Owner: v17 dropped RPCS3 from 30 to 20 fps. Earlier tests (README "Grass atlas build"): the computing alone (no submit)
  kept good fps; submitting (Im3D) and the pixels cost. v17 removed the BUDGET (more plants drawn), the likely cause.
- v18: the random register's skips (2, 4, 5, 256 steps) are 23x23 GF(2) jump matrices made at compile time
  (identical values, checked against single steps in Python). Diagnostic builds with the same patch set:
  ps2_grass_2_semdesenho (PATCH_DIAG=grass-nosubmit) and ps2_grass_2_tamanhozero (PATCH_DIAG=grass-degenerate);
  engine.py puts PATCH_DIAG into the cache key.
- SPU: worth it only if the CPU part is the cost; needs an SPU compiler (LLVM has no SPU target) plus starting an SPU
  thread from the EBOOT. Decide after the diagnostic fps numbers.
- v19 (build ps2_grass_3): owner: still 10 fps at times. Cause found in the submit: the mobile Im3D submit node 0x6a70c
  (nodeOpenGLSubmitNoLight) sends every INDEX as emu_glColor4ubv 0x2e490 + emu_glTexCoord2fv 0x2f30c + emu_glVertex3fv
  0x30c64, then emu_glEnd 0x2c61c (flags 0x7d9938 shader / 0x7d993c emulator, AssignShader 0x3c690, glEndInternal 0x2c484):
  ~150 calls per plant. Now: emu_glMatrixMode 0x32eb0(MODELVIEW), emu_ArraysReset 0x36554, Indices 0x36588, Vertex
  0x365d8, VertexAttrib 0x36634 (pos 0 / colour 3 ubyte norm @0x18 / uv 1 @0x1c, stride 36), DrawCurrent 0x379ec
  (ArrayState::Draw 0x37538: SetupDrawState picks the shader from the attributes; RQVertexBuffer::Set copies the data).
- 2026-12-12: owner: both v19 diagnostic EBOOTs (no submit, zero-size plants) lag the same as v19, so the cost is not
  the submit. RPCS3 TTY.log GFRM: 272 samples, plants drawn per frame median 524, p90 1833, max 2946 (PS2 frame dump at
  the bridge: 208). Owner asked for the SPU. Comparison EBOOTs left in experiments\ps2_grass_3\diagnostico:
  EBOOT_semgrama (same patches without grassdraw) and EBOOT_ps2_final_1_grama_antiga (v16 with the budget).

## 10. SPU (grass_ps2.rs v20 + grassdraw/spu/grass_spu.c, build ps2_grass_4, 2026-12-12) - untested in game
The PS2 makes its plants on the VU1 while its CPU goes on; on the PS3 the same work now runs on an SPU. The game itself
starts no SPU program (no SPU system calls in the EBOOT, no cellSpurs import), so all six are free.
- Compiler: GNU binutils 2.37 + GCC 9.5.0 `--target=spu --enable-obsolete` (GCC 10 dropped SPU), built in WSL Ubuntu
  into ~/spu (scripts ~/build_spu.sh, ~/build_spu_gcc.sh). No libgcc (it needs newlib); the program needs none: float
  division is inline (frest + Newton). Options -O2 -ffp-contract=off. scripts/spubuild.py compiles and makes the image.
- SPU program (grass_spu.c): the same code as vertex_stage / draw_plant / emit_kind. Tables generated by
  patch_grassdraw_ps2.py into spu_table.h (MODELS order: verts, gain, slot, band; JUMP_2/4/5/VERTEX_REST). LS: image at 0
  (crt0: stack 0x3ffe0, $3 = control block), .bss filled with zero by the image's FILL segment.
- Protocol (control block from the game's malloc 0x653b68, 128-aligned, 0x90200 bytes): header 0..128 (PPU: camera,
  fade 25 / 6084, records address and count, frame, 4 ring addresses, line and consumed addresses, cap 8000), line
  128..256 (SPU, one 128-byte DMA put fenced after the vertices: produced, done = frame on the last, frame, plants,
  counts[4]), consumed 256..384 (PPU: chunks drawn, frame), records 384.. (4096 x 96 bytes), ring 4 x 64 plants x 32
  vertices x 24 bytes (x, y, z, RGBA, u, v). Per frame the PPU writes the records (same list walk, frustum and fade tests,
  same order), the header, consumed = 0, then sys_spu_thread_write_spu_mb(thread, frame); it draws each chunk as it is
  produced (emu_Arrays as in v19, stride 24, colour @12, uv @16) and publishes consumed; the SPU waits for a free slot.
  Reads of the line: frame, lwsync, done, lwsync, produced (done is only set on the frame's last line).
- Start (once, first grass frame): sys_spu_initialize 169 (6, 0; result ignored), sys_spu_thread_group_create 170
  (1 thread, priority 100, "grassvu"), sys_spu_thread_initialize 172 (user image: COPY 0..image, FILL .bss; argument 1 =
  control block), sys_spu_thread_group_start 173. Syscalls through a stub at CAVE+0x80 (sync; mr r11,r9; sc; blr),
  lwsync stub +0x90, mftb stub +0xA0.
- State: 256 bytes at 0xC2FF00 (patch_grassmem.py, order 99, extends the data segment .bss to 0xC30000): status (0 not
  started, 1 running, 2 start failed, 3 stopped answering), thread id, frame, control block, error (step << 24 | code:
  1 malloc, 2 group create, 3 thread init, 4 group start, 5 mailbox, 6 no answer). Status 2/3 -> the v19 PPU code draws.
- GFRM log (every 128 frames): clock, camera xyz, plants, records, status, error, time of grass_render in time-base ticks
  (79.8 MHz: 79800 = 1 ms).
- Checked: the SPU source built natively (gcc x86, fake DMA that also plays the PPU's ring loop) gives byte-identical
  vertices to an independent float32 model with single LFSR steps, for 0, 1, 40, 300 and 2000 random records (ring
  wrapping, 8000 cap): scratch g4\mock\check.py. On the SPU itself single precision truncates (as the PS2 VU does), so
  values may differ from the PPU code in the last bit. The PPU side was read back with capstone (syscall arguments,
  structures, image address 0xC35280 = 128-aligned copy of grass_spu.bin).
- cavelib.py: the code section reserve without slots went 0x10000 -> 0x20000 (the grass code with the SPU image is
  about 55 KB; the section ends at about 0xC40900).
- 2026-12-12, ps2_grass_4 in RPCS3: GFRM status 2, error 0x03010002 = sys_spu_thread_initialize EINVAL. Cause:
  sys_spu_segment is 24 bytes (type, ls, size, then a union {u32 addr/value; u64 pad} at +16), I wrote 16. The PPU
  fallback (v19 code) took median 25.6 ms, max 41 ms per frame for the grass alone (1248 plants): the grass IS the lag.
  RPCS3 checks (rpcs3 sys_spu.cpp, copy in gtasas\refs\rpcs3src): user image entry <= 0x3fffc, 1..32 segments, COPY
  addr 4-aligned, ls and size multiples of 16, no overlap, at least one COPY. Fixed in ps2_grass_5 (also on the PS3).
- 2026-12-12, real PS3: ps2_grass_5_only (SPU) freezes the game when the grass first draws (game clock 0xA77DF0 stops);
  ps2_grass_5_only_nospu (same code, SPU never started) works -> the v19 GPU path is fine. webMAN read of the trace build
  (getmem.ps3mapi, read-only): step 2 (malloc ok, 0x32C23D10), never step 3 -> syscall 169 sys_spu_initialize(6, 0)
  never returns on the console (RPCS3 accepts it). Next build ps2_grass_5_only_noinit skips it.
- 2026-12-12, ps2_grass_5_only_noinit (no sys_spu_initialize): black screen again; webMAN read: step 3, malloc 0x341529F0
  -> now syscall 170 sys_spu_thread_group_create(&id, 1, 100, attr) never returns. So it is not one call: the first SPU
  syscall we make hangs the console game, while sys_tty_write (403) from the same stub works. Next: compare with a disc
  game that uses SPUs (owner offered an EBOOT) - the order, values and thread of their SPU setup.
- 2026-12-12, BLUS31156 EBOOT (owner's copy, decrypted to refs\other_eboot): it calls sys_spu_initialize(6, 0) directly
  (li r11,0xa9; li r3,6; li r4,0; sc at 0xa43414) from its start-up code, once; everything else goes through SPURS.
  ps2_grass_5_only_startinit: the grass script now hooks the entry routine 0x62B844 (first word li r2,0) and calls
  sys_spu_initialize(6, 0) there, before anything else, keeping r3..r7; the render-time call stays removed.
- 2026-12-12: ps2_grass_5_only_startinit (sys_spu_initialize at program start) does not boot on the PS3: syscall 169
  hangs for our process wherever it is called. SELF difference found: BLUS31156 capability flags 0x7B (+SYSDBG) with
  unknown_7 0x00020000; GTA SA (original and our builds) 0x3B with 0x00040000. Test build
  EBOOTS\ps2_grass_5_only_startinit_cap7b_hen.BIN = same ELF signed with 7B/00020000 (on the console, untested).
- 2026-12-12: cap7b build also fails at boot (process gone, back to XMB). SPU route stopped for now; console back on
  ps2_final_1_hen. Untested idea: trace markers around the start-up sc to tell a hang in LV2 from a crash in the hook.
- 2026-12-12 ROOT CAUSE of the SPU freezes on the real PS3: the syscall stub was "sync; mr r11,r9; sc; blr". LV2's sc
  clobbers LR (PSL1GHT ppu-lv2.h lists "r0","r12","lr","ctr","xer",cr0/1/5/6/7 as clobbered); RPCS3 keeps LR. So
  after the first SPU syscall blr jumped to a garbage address (render-thread crash = black screen with the process
  alive; at program start = the process died). sys_tty_write worked because the print stub saves LR around sc.
  The other game does the same: its sc sits inside a function that saved LR. Fix (ps2_grass_6_only): the stub saves
  LR in the caller's LR slot (std r0,16(r1)) and restores it after sc; stub moved to CAVE+0xB0; sys_spu_initialize
  back in spu_start; start-up hook removed (script kept as patch_grassdraw_ps2.py.startinit).
- 2026-12-12: ps2_grass_6_only WORKS on the PS3 (owner): SPU status 1, no error; webMAN sample: 155 grass frames in 5151 ms of game clock = 30 fps. Full build EBOOTS\ps2_grass_6_hen.BIN made (not uploaded).
- 2026-12-12, ps2_grass_6 on the PS3 in the wheat (CORNFIELD): ~18 fps (webMAN: 96 grass frames in 5.1 s), SPU status 1,
  78 records, ~1433 plants (23 chunks of 64) per frame. Owner: far stalks drawn over the tops of near ones.
  Likely cause: CORNFIELD A = 70 (> AREF 63): on the PS2 the solid texels (texel alpha >= ~115/128) pass the alpha test
  and WRITE DEPTH (AFAIL = RGB only for the rest), so near stalks hide far ones; ours never writes depth. To confirm with
  the owner's PS2 GS dump of the wheat (TEST/ZBUF of the grass draws, vertex alpha, plant count vs our 1433).
  Possible PS3 form: per chunk, pass 1 alpha >= 63/128 with Z write, pass 2 alpha < 63/128 colour only.
- 2026-12-12, PS2 GS dump of the wheat (work\gswheat, 09:00): per frame ~1548 plants (two textures: 3040 = 760 plants
  with vertex alpha <= 25, 30c0 = ~788 CORNFIELD plants with vertex alpha 60..70) - the same amount as ours (~1433).
  Grass TEST 0x533fb = alpha test GEQUAL 63, AFAIL RGB only, Z test GEQUAL; [WRONG, see the correction at the end] ZBUF 0x10000d2 has ZMSK = 1: the PS2
  grass NEVER writes depth, even where the alpha test passes. So the depth hypothesis was wrong; ours (no Z write,
  blend, list order) matches the PS2 states. ALPHA 0x44 = (Cs - Cd) * As + Cd.
- ps2_grass_7 (+ diagnostics): grass time per frame at STATE+0x40 (ticks, 79800 = 1 ms), max at +0x44, plants at
  +0x48, for webMAN reads. ps2_grass_7_tamanhozero (SPU path too: plants collapsed to a point before drawing) and
  ps2_grass_7_semdesenho (no draw calls). Built, not uploaded (experiments\ps2_grass_7).
- 2026-12-12 night, ps2_grass_7 on the PS3, wheat (owner standing still): ~15 fps (108 frames / 7.2 s), grass_render
  52-58 ms per frame (STATE+0x40), max 156 ms, ~1650 plants. NEXT (tomorrow): upload ps2_grass_8 (built, signed: adds
  +0x4C PPU prep, +0x50 PPU draw, +0x54 SPU busy, +0x58 SPU ring wait, all in timebase ticks) and read it in the same
  spot; if the SPU is the cost, split records over several SPU threads (6 free). Then: the PS3-only overlap defect at
  the wheat tops (PS2 states match ours; needs a PS3 photo), and volumetric clouds on the SPU (owner request).

## 2026-12-12: the wheat field is GPU bound (ps2_grass_8 measured on the PS3, ps2_grass_9 built, NOT yet tested)
- ps2_grass_8 in the wheat: 15.1 fps, 1,634 plants, grass 48..59 ms: draw calls 41..51 ms, preparation 0.1 ms, rest about
  7 ms (by subtraction: the SPU's own times read 0, its decrementer was never started).
- The 41..51 ms are waiting, not work. Render queue on the console (object *0x77ef5c: +0x27c multithread, +0x284/288
  start/end, +0x28c read pointer, +0x290 flush asked, +0x294 write pointer, +0x298 work pointer; 1 MB): "flush asked" is
  set in 34 of 60 samples and the render thread sits at command 0x2f (swap buffers) in 30 of 60, waiting for the GPU. The grass sends
  26 x 55,488 bytes = 1.4 MB per frame, so the queue fills and the game waits inside the draw call. More SPUs would
  not help.
- Pixel work, from the PS2 wheat dump clipped to 640x448: 30 full screens of grass per frame (28 of wheat with vertex
  alpha 10..70) = 28 M pixels at 1280x720, before the depth test. 37..64 % of the atlas texels have alpha 0. The pixel program
  (key 0x430) is only 8 slots.
- The PS3 game makes no tiled region at all: cellGcmSetTileInfo / BindTile / SetTile are not imported. Buffer pool
  0x7ccd60 (size, align, used, address): depth C0300000 + 3C0000; colour 5 x 384000 from C06C0000; pitch 0x1400.
- v22 (ps2_grass_9): patch_gputile.py (two tile regions over those buffers, imports taken from two unused timing calls in
  the flip handler); grass alpha test GEQUAL 1 (skip_empty_pixels + wrapper of handler 0x53fc8): a pixel with alpha 0
  blends to itself, so the picture does not change; SPU decrementer started.
  State for webMAN: C2FF60/64/68/70 tile results (0 = ok), C2FF78 = 1 layout matched, C2FF74 alpha lock.
- Variant without tiles: ps2_grass_9_semtile.
- 2026-12-12 11:05: ps2_grass_9 (sha1 3be4aaab) uploaded to the PS3 at the owner's request; previous EBOOT (ps2_grass_8) in
  backups\console\20261212-110558. Wheat screenshot received from the owner at the same time. Timing on the PS3 not read yet.

## 2026-12-12, CORRECTION: the PS2 grass writes depth (v23, ps2_grass_10)
- Owner, RPCS3 with ps2_grass_9: wheat behind is seen over the nearer wheat, over the whole plant (not only the tops).
- ZBUF was misread twice: 0x10000d2 has 7 digits, bit 24 is the format (PSMZ24); ZMSK is bit 32 and is 0. Draws with ZMSK = 1
  show as 0x1010000d2. All 92,862 wheat and 12,480 Grove St grass triangles have ZMSK = 0.
- So with TEST 0x533fb: every pixel is blended; pixels with alpha (texel * vertex / 128) >= 63 also write depth.
  Grove St grass: no vertex alpha >= 63, so it never writes (why the old note looked right). Wheat (A = 70): the plants
  within about 25 m, 4,056 triangles per frame = about 135 plants.
- v23: draw_solid_split in grass_ps2.rs, on the render thread, in place of the draw at 0x4e26c while the grass holds the alpha
  lock. Plants with alpha < 126 (63 * 255 / 128) go out together as before; the others card by card in the PS2's order, each
  card twice with no shared pixel: alpha >= 126 with depth, alpha < 126 without. Solid plants counted at 0xC2FF7C.
- The 30 screens of overdraw above counted the strip triangles between two cards too (30 per plant, of which 16 are cards):
  it is an upper bound.

## 2026-12-12: ps2_grass_9 hangs the real PS3 (black screen after loading); RPCS3 runs it
- webMAN: tile calls all returned 0 and the layout matched (C2FF60..78), SPU status 1, no grass frame yet. The render thread is in
  the swap command waiting for label 0x46 = 1 (DAT 0x7cbeb4) while the label is still 0: the GPU stopped before finishing the first
  game frame. The flip counter label 0x41 had reached 0x3DD, so the loading screens/movies before it worked.
- Suspect, not proven: the tile regions (some surface, copy or the depth buffer + Zcull in them). patch_gputile is marked
  experimental. ps2_grass_11 = ps2_grass_10 without it. To isolate later: colour tile only, depth tile only.
- 2026-12-12: v23 in ps2_grass_10/11 used 0x6381b8 as "depth mask": it is the depth TEST enable (method 0xA74), so wheat beyond
  the player was painted over them (owner, RPCS3). The depth mask is 0x637194 (0xA70). Fixed in ps2_grass_12; 10 and 11 deleted.
- 2026-12-12: owner: ps2_grass_12 is perfect in RPCS3 (depth rule approved there). Uploaded to the PS3 (sha1 a7df29be), replacing the hanging ps2_grass_9. Not yet
  seen running on the PS3.

## 2026-12-12: ps2_grass_12 on the PS3 (owner: "it lags but looks amazing")
- webMAN, same wheat field (view not identical: 1,925 plants): 12.6 fps (ps2_grass_8: 15.1 with 1,634 plants). Grass on the main thread 11.7 ms
  (was 48..59): drawing 1.8..2.5 ms, SPU 11.5 ms busy (its clock now works; ring wait 0), preparation 0.1 ms. 320 solid plants per frame.
- The render thread is in the dynamic vertex copy (commands 3 and 8) in 61 of 80 samples: 0x194b8 waits for the GPU to catch up every 1.5 MB.
  So the frame (79 ms) is GPU time. Which part of it is not known yet.
- FIFO: io offset 0 = 0x30200000; GCM control register 0x40100040 put, +4 get (context *0xc255a8 = 0xd3e4cc).
- webMAN stopped answering while the control register was being sampled in a loop (130 fast reads): do not loop on it.
- ps2_grass_12_medir (PATCH_DIAG=grass-measure, built, not run): changes the way of drawing every 40 frames and adds up the frame time per way at
  0xC2FF80 (8 x (ticks/64, frames)); read it with scripts\tools\grass_measure_read.py.
- 2026-12-12 RESULT (PS3, owner standing still, 1,792 plants, 60 s; times snap to the 60 Hz vblank, 33.3 / 50 ms):
  normal 50.2 ms | no grass 33.8 | one draw, no depth 50.0 | vertices only 34.1 | pixels computed, none written 33.9 |
  empty pixels blended too 50.0 | one draw WITHOUT blending 34.8 | solid plants per plant instead of per card 50.2.
  So the cost is the blend (reading the screen back), not vertices, shader, texture or the card-by-card depth rule.
- Scene target on the console: *0x7e4670 = colour 0x14D0000 (the 5th screen buffer), depth 0x5B08AC0 (outside the pool, no Zcull), 1280x720, pitch 0x1400.
  The v1 tile region ended at 0x1850000, 16 KiB inside that buffer: the likely cause of the ps2_grass_9 hang (not proven until v2 runs).
- patch_gputile v2 (ps2_grass_13, built, untested): buffers allocated on 64 KiB (hook 0x178d8), one region of 0x390000 each, depth linear.
  webMAN: 0xC2FF60 result codes ORed, 0xC2FF78 regions set (5 expected).
- 2026-12-12: ps2_grass_13 on the PS3: no hang at the start screen; 5 regions set, no error codes, buffers at C06C0000, C0A50000, C0DE0000, C1170000,
  C1500000, frames advancing and the game clock started. Owner: small rectangles top left and bottom right on the "press X" screen
  after the logo (new). In-game result pending.
- CORRECTION 2026-12-12 (owner): ps2_grass_9 froze right AFTER LOADING A NEW GAME. ps2_grass_13 was closed by the owner on the "press X" screen,
  before that point, so it says NOTHING about the hang: the cause stays unproven and v2 is not shown to fix it. v2 also adds the rectangles glitch.
  Tiled memory is dropped for the console (owner worried about the hardware); reduce the blending cost another way. ps2_grass_13 is still installed there.
- 2026-12-12 cause of the rectangles (found by reading, fits what the owner saw, NOT tested): tiled surfaces in video memory need a height that is a
  multiple of 32 rows (CELL_GCM_TILE_LOCAL_ALIGN_HEIGHT = 32, RPCS3 gcm_enums.h; main memory 64, Zcull 64). 720 is 22.5 blocks, so a buffer needs
  736 rows = 0x398000 -> region 0x3A0000. v2 gave 0x390000: the last half block (bottom of the picture) spills up to 0x8000 bytes past the region into the
  START of the next buffer (top left). After the 5th buffer it would land in whatever is allocated next (0xC1890000). v1 broke the same rule, and
  its buffers also did not start on a block. cellGcmSetTileInfo does not check this (returns 0) and RPCS3 does not show it.
  Whether this also explains the ps2_grass_9 hang is unknown. Not built: the owner decides if tiled memory is ever tried again.
- Owner's photo of the glitch (ps2_grass_13): bottom right rectangle ~257 x 15 px, blinking. Predicted by the 32-row rule: the 0x8000 spilled bytes =
  one 256 px x 32 row block, 16 rows of it visible (704-719). Strong match; a corrected build was not run. Next buffer's top left gets the same bytes.
- 2026-12-12 11:49: ps2_grass_12 back on the console (sha1 a7df29be) and in ps3testesrpcs3. Next: cheaper blending without tiled memory.

## 2026-12-12: can the wheat blend fewer pixels? (work\gswheat\layers.py, one PS2 dump frame drawn on the CPU at 1280x720)
- 24,763 card triangles cover about 14.6 screens: 7.7 have alpha 0 (already skipped, GEQUAL 1), 2.4 are hidden by nearer wheat (already
  rejected by the depth rule), 4.5 are really blended (no terrain depth, so an upper bound). Deepest pixel 102 layers. Replaces the "30 screens".
- No exact saving is left: vertex alpha is at most 70/128, so no wheat pixel is opaque and every layer needs the screen read back.
  Skipping faint pixels (128 = 1.0): alpha < 2: 4.4 screens, max difference 8/255 | < 4: 3.9, mean 0.23, max 16 | < 8: 3.6, mean 0.30, max 33.
  13..20 % fewer pixels for a visible-in-places change: against the core rule, not done.
- So the cost PER pixel has to fall: (a) tiled colour memory with the 32-row rule (region 0x3A0000; depth stays linear), same picture; or (b) grass drawn at the PS2's
  640x448 and scaled up, about 3.2x fewer pixels, softer grass, new depth and composite passes. Blending on the SPU: no, it needs the screen copied out of video memory and back.
- The 60 s measurement snaps to vblank: grass costs somewhere between just above 0 and 33 ms in that view. Flip mode HSYNC (0x77e5f4 = 0, stock switch in 0x18f7c)
  in a measuring build would give real times.
- 2026-12-12: owner chose both ways, tiled memory first, PS2-resolution grass after it. patch_gputile v3 = ps2_grass_14 (sha1 in EBOOTS; in ps3testesrpcs3, NOT run
  anywhere yet): buffers allocated and tiled as 0x3A0000. Checked in the finished ELF: 5 regions of 0x3A0000, allocation hook, no other stock code changed
  against ps2_grass_12. Render targets (0x555c4) take colour AND depth from this pool, same size and pitch. Console stays on ps2_grass_12.
- 2026-12-12: ps2_grass_14 (dbfaab61): owner says RPCS3 looks right; uploaded to the PS3 at the owner's request, result pending. Fallback ps2_grass_12.
- 2026-12-12 RESULT ps2_grass_14 on the PS3: new game loads (v1 froze there), owner: "now we are at 20fps, which is faaaaaaaaaar better". 5 regions, no error codes,
  scene target C1540000 (tiled), its depth CA9B0700 (linear). Two 26 s readings: 24.0 fps (owner moving, 2,311 -> 1,972 plants); then 20.0 fps steady, 1,972
  plants: grass 16.0 ms on the game thread (drawing 7.6, SPU busy 15.7 of which 3.3 waiting for a free buffer). ps2_grass_12 gave 12.6 fps with 1,925 plants,
  not known to be the same view. 20.0 = 3 vblanks, so the true time is 33..50 ms. Next: grass at PS2 resolution (asked for by the owner), not started.
- 2026-12-12 goal from the owner: 30 fps AND good looking grass. Order chosen: first what keeps the picture identical, PS2 resolution only if still needed.
  Step 1 = gputile v4 (ps2_grass_15, in ps3testesrpcs3, NOT run yet): the game reserves 5 screen buffers but uses 6 while playing, so the scene's depth was linear
  (CA9B0700). Count at 0x77e62c 5 -> 6; the pool has 106 places and the counts add up to 106 now (full). webMAN: regions (C2FF78) must be 6, and in game
  *0x7e4670 + 0x3c must lie in 0x6C0000..0x1C80000.
  Step 2 candidates after measuring: the game thread waits about 12.4 ms per frame for the SPU (start it earlier or use two SPUs); then PS2 resolution.
- Paused: the scene targets go back to the pool (*0x7e4670 = 0), the clock stops, the STATE grass values stay at the last frame: readings taken while
  paused say nothing about the wheat. Check that 0xA77DF0 advances first.
- 2026-12-12: ps2_grass_15 (42ab449a): owner says RPCS3 looks ok; uploaded to the PS3 at the owner's request, result pending. Fallback ps2_grass_14.
- 2026-12-12 RESULT ps2_grass_15 (depth tiled too) on the PS3: owner "AWESOME the fps is awesome"; 29.9 fps (the 30 fps limit), 1,506 plants, grass 9.2 ms, SPU 8.8, 6 regions,
  no errors, scene depth C18E0000 (tiled). Other plant count than before, so another view.
- Owner wants the grass SOFTER, by texture. work\grass\make_soft.py: each PS2 band blurred (gaussian 0.5 texel, alpha < 16/255 emptied), same atlas layout and gains,
  DXT5, same size -> work\grass\txd_soft; undo = txd_atlas. An approximation the owner asked for, not a PS2 rule.
  Chosen with work\gswheat\soft.py (wheat dump, bilinear): mean pixel step x/y = PS2 640x448 scaled up 1.10/0.83; exact texture at 1280x720 2.02/1.21; soft 1.17/0.78.
  Cost: blended pixels 7.17 -> 8.43 screens (+18 %). The installed DXT5 atlas differs from the PS2 texels by up to 17 in alpha, 2..8 mean in colour. The game has an RGBA8888
  path (record 0x1401 -> type 0 -> 0x85/0xA5 in 0x545c8), not tried.
- 2026-12-12: soft grass texture (txd_soft) uploaded to the PS3 at the owner's request, with ps2_grass_15; result pending. Undo: work\grass\txd_atlas.
- 2026-12-12: first start with the soft texture (ps2_grass_15 + txd_soft) CRASHED at the end of loading (owner). webMAN, three reads 3 s apart, nothing moves: flip 819, label 818,
  render queue empty (read = write = work), ring label = wanted (0): the GPU is not stuck, the game's main thread stopped feeding it. Clock 300, no scene target, SPU not started
  (status 0): before any grass code ran. 6 regions, no tile errors. Process still listed.
  Files: console copies verified by SHA-1; toc/sz identical to the old ones, TMB walks to the exact end (543 records), DAT changed only inside the txgrass0_0 pixels.
  Nothing found that explains it. ps2_grass_15 loaded once before with the old texture. Open: one-off / intermittent load crash, the texture, or the sixth buffer's
  extra VRAM. The main thread's stack could not be read through webMAN. The owner skipped the RPCS3 check of this texture.

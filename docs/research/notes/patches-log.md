# EBOOT patches done so far (2026-12-09)

Current build: `EBOOTS\EBOOT_modsmem_postfxW_hen.BIN`. Chain, in order, on the original EBOOT:
skin group -> loose files -> grass -> PS2 colour/light -> post effects -> distance -> 1080p -> sun group.
Scripts are in `ghidra\scripts`. "Data" = a file in `mods\` or `PARAM.SFO`, not EBOOT code.

## Groups (what the future selector should show as one entry)

| Group | Scripts (in order) | What it does | Needs |
|---|---|---|---|
| Player skin | patch_skin, patch_cutscene, patch_skinbones, patch_skinface, patch_cutsceneanim | Player model from `mods/skin.txt`; same skin in cutscenes, with own bones, face/chest and cutscene animation | Loose files; inactive without skin.txt |
| Loose files | patch_modsmem (patch_override is no longer used) | Files in `USRDIR/mods/` replace archive files, original letter case | Base of everything else |
| Grass | patch_plants, patch_grassdraw_ps2 | PS2 grass (plant table + drawing); data: PLANTS.DAT, surfinfo, grass models in gta3.img | Loose files |
| PS2 colour and light | patch_ps2colour, patch_alphamode3, patch_ps2brightness | Screen colour filter formula, alphamode 3 (blend without alpha test), brightness only changes ambient | |
| Post effects | patch_postfx_render (--gpu-copy), patch_grain (--ps2), patch_radiosity, patch_ps2blur | Calls CPostEffects::Render again, PS2 grain, bloom, colour filter blur | Order matters: blur needs radiosity/render |
| Distance | patch_farclip + data | No mobile far-clip cap; data: PS2 timecyc.dat, seabed.ipl boxes, PS2 .ide draw distances, fog cache (patch_fogcache) | Loose files |
| 1080p | patch_1080p (+ PARAM.SFO 63) | 1920x1080 output and scene | PARAM.SFO |
| Sun | patch_coronaz, patch_sundim | Glow over everything, scene dims while the sun is in view (patch_coronapost tried, made it green, rejected) | |
| PS2 data | (data only) | handling, object, popcycle, weapon, decision files, effects.fxp, stream.ini, timecyc | statdisp.dat removed (build U/V) |

## Not in the current build
- patch_pad (L1/R1/L2/R2 order fix) - made for the original EBOOT, never added to the chain.
- patch_ps2menu (PS2 menu) - shelved. patch_shadercache_light - data patch, no visible effect on the world.
- Older or test only: patch_miku (replaced by patch_skin), patch_modsdir, patch_modsorig, patch_lowercase, patch_casetest,
  patch_grassprobe, patch_grassload, patch_grassdraw (PC grass, replaced by the PS2 one).

## Moving the code to the end of the EBOOT
- Build S proved the idea: `patch_1080p.py --new-segment` makes the empty program header 2 an R+X code segment at 0xC30000.
  Signed and round trip identical; NOT booted yet on RPCS3 or the console.
- Every script above puts its code in the free space after the text (only 136 bytes left). They need a shared allocator
  that hands out space in the new segment; the hook branches in the original text stay (a jump is always needed).
- Selector plan: each patch becomes a module with a manifest (name, group, needs, conflicts, data files); one builder
  starts from the original EBOOT, applies the chosen modules and signs.


## Patch builder (2026-12-09)
`scriptsuild_patches.py OUT.ELF [--only skin,sun] [--without grass] [--legacy]` applies the chosen patches to the ORIGINAL
`<work>\EBOOT.ELF` (list: `--list`). Every patch puts its code in the new segment at 0xC30000 (`scripts\cavelib.py`; `--legacy`
= old gap after .text, byte-identical to build V). Group `skin` = skin + cutscene + skinbones + skinface + cutsceneanim (one unit).
Needs are pulled in automatically. Build X = all patches except coronapost: `builds\elf\EBOOT_modsmem_postfxX.ELF`,
`EBOOTS\EBOOT_modsmem_postfxX_hen.BIN`, test folder `experiments\postfx_test_X`. Verified: legacy chain = V byte for byte;
X differs from V only by relocated branches / absolute addresses (compare script in the session scratchpad). Not yet tested in game.

Build Y (2026-12-09): patch_modsmem now hooks the original call at 0x13CD4 itself; patch_override is dropped from the builder
(15 patches). `EBOOTS\EBOOT_modsmem_postfxY_hen.BIN`, test folder `experiments\postfx_test_Y` (skin.txt = claude). Not tested in game.

## alphadual (build Z2, 2026-12-09, boots in RPCS3, visuals untested)
patch_alphadual.py replaces alphamode3 (`build_patches.py OUT --with alphadual --without alphamode3`). PS2 rule: blend always, alpha test only gates Z.
Build Z froze ("Dead FIFO"): it wrote RSX state directly from the producer thread. The PS3 game is a producer/consumer: GL emulation and the
draw 0x37538 only append commands to a render queue (ctx *0x77ef5c, write ptr +0x298, tail +0x294, table built at 0x579f0: rqDrawIndexed 0xe,
rqEnableDepthWrite 0x22, rqBlendFunc 0x24, rqDepthFunc 0x25 ...); a consumer runs them. Z2 only appends commands.
Bind (0x240e8): blend = mode 2|3, alpha test bit = mode != 0. Draw 0x37538 -> wrapper: if the alpha test bit is set: pass 1 = game draw (discard <0.2),
queue cmd 0x30 ENTER (saves cached depth/blend state, depth write off, depth func LESS, blend SRCALPHA/INVSRCALPHA; NEVER if depth was off),
pass 2 = same draw, alpha test bit cleared (only texels rejected in pass 1 pass the LESS test), queue cmd 0x31 LEAVE (restores). Commands 0x30/0x31
(rqDebugMarker/rqShutdown, no producers) have their function descriptors 0x7528c8/0x752898 pointed at ENTER/LEAVE. Save area 0xc27e00.
Test: grass under the Grove St bridge, fences, trees (PS2 emulator = reference). Risks: equal-depth rejection (LESS) must hold between the two shaders,
double draw cost, UI draws with alpha test are drawn twice (pass 2 NEVER when no depth test).

Build Z2 gave a dark red world in game (Y, same patches with alphamode3, was fine). Cause: 0x3c164 clears bit 0x200 of DAT_007d9938 (a lighting key bit)
whenever bit 0 is clear, and the wrapper only set bit 0 again. Z3 snapshots DAT_007d9938 / 993c after pass 1 and restores both after pass 2.
Y = the 15 builder patches with alphamode3 (skin, plants, grassdraw, ps2colour, alphamode3, modsmem, ps2brightness, postfx, grain, farclip, radiosity, ps2blur, 1080p, coronaz, sundim); Z2/Z3 = same with alphadual instead of alphamode3.

Bisect of Z3 (2026-12-09): bind-only (plain) and ENTER/LEAVE-only (states) look normal, double draw without state (twice) is too bright, full Z3 too dark.
Cause: pass 2 cleared bit 0 (shader variant without 0x200 lights differently) and relied on equal-depth rejection. Z4 keeps bit 0 and instead inverts the HW alpha
function for pass 2: 0x3c690 queues rqSetAlphaTest(func 4 = GREATER, ref) at 0x3c920 (`li r5,4`); that li is replaced by r5 = 4 - [0xc27e10] and the wrapper
sets the byte to 1 for pass 2 (LEQUAL). ENTER/LEAVE now only save/set depth write off + blend SRC_ALPHA/INVSRC. Bind: blend = alpha test = mode != 0.
Z4 (blend = mode != 0 at bind) gave a very dark red fresh-game scene (06:34, Grove St alley). Z5 = Z4 with the bind blend back to mode 2|3 (mode 1 stays a pure cut-out).
Z5 still dark red (06:34 alley, cutscene). Z6 = Z5 + snapshot/restore of DAT_007d9938/993c around pass 2 (pass 1 side effects on flags).

## Patcher window (2026-12-10)
`gtasas\patcher\` = window (`patcher.pyw`, launcher `San Andreas Patcher.bat`) + `engine.py` + one JSON per patch in
`patcher\patches\`. Same steps as build_patches.py (default set = build Y, byte-identical), plus step cache, scetool signing
with round-trip check, optional install into a test folder. See patcher\README.md.

## alphadual on the render thread (build AD, 2026-12-10, WORKS in RPCS3: now the default, alphamode3 off)
Z2..Z6 repeated the game's draw 0x37538 on the producer side; every variant with a second call was dark/red. patch_alphadual.py now leaves
the producer alone and wraps the render-thread handlers rqDrawIndexed 0x4e184 / rqDrawNonIndexed 0x4e35c (descriptors 0x7527f0 / 0x7527f8):
pass 1 as the game; if the cached alpha func (0x77ee3c) is GREATER and depth test is on: ENTER (depth write off, blend SRC_ALPHA/INV),
AlphaFunc(LEQUAL, same ref) via 0x636abc, the same handler again with its argument pointer rewound, LEAVE, AlphaFunc(GREATER) back.
Old version kept as scripts\patch_alphadual.py.z6. Save area 0xc27e00 is past the data segment end (0xc271a0) but in the same 64 KB page.
Build AD = Y without 1080p, alphadual instead of alphamode3: EBOOTS\EBOOT_modsmem_postfxAD_hen.BIN, test folder experiments\postfx_test_AD
(copy of postfx_test_Y, 720p PARAM.SFO).

## 1080p performance: scene scale (2026-12-10, not tested yet)
patch_scenescale.py IN OUT PERCENT: `lwz r30,0x28(r30)` at 0x3457d4 (settings entry 0x7e53f0, default 100) -> `li r30,PERCENT`.
Scene width = 640 + (1920-640)*PERCENT/100, height = 1080*width/1920; the game's final blit stretches it, HUD/text stay 1080p.
Patcher entries scene75 (1600x900) and scene50 (1280x720), need 1080p. Builds: EBOOTS\EBOOT_ps2look_1080_scene75_hen.BIN and
_scene50_hen.BIN = ps2look set + 1080p + scene scale (each one word from plain 1080p). Test folder experiments\postfx_test_AE
(copy of AD, 1080p PARAM.SFO 63, scene75 EBOOT). Still at full 1920x1080: the post effects (front buffer = RsGlobal size, about
10 full-screen passes: copies, radiosity, blur, final blit) -> next candidate if 1080p is still slow.

## 1080p speed (2026-12-10, PS3 tests by the owner)
- Full set at 1080p: 15 fps locked (vsync) -> patch_novsync.py (0x77e5f4 1->0: cellGcmSetFlipMode HSYNC): 18 fps.
- No effects: 30 fps (the game also caps at 30 another way). No bloom (E2): 30, dips to 24 -> the bloom is the cost.
- Grass alone: unplayable near grass on the PS3 (open).
- patch_radiosity.py --rt (patcher 'radiosityfast'): same steps/maths, but pass 1 draws into S's target, pass 2 and the
  limit steps into F's corner (Select 0x5685c(raster+*(0x7cdae0)+24, 1) + Viewport 0x5a42c, as the copy routine), then
  back to the saved scene target (0x7e4670) and viewport 0x7d694c/50; glow reads F. Removes copy->S x2 and the
  full-screen scene restore (6 -> 3 full-screen passes). Without --rt the output is byte-identical to before.
  Build EBOOT_ps2look_1080nv_bloomfast_hen.BIN on the console; untested.
- Render-target select (RQ 0x1c handler 0x55ac4 -> 0x55938) resets viewport + scissor to the full target; RQ scissor
  = cmd 0x20 (x, y, w, h; all 0 = off), producer 0x105820(CRect). Surface window origin = 1 (bottom).

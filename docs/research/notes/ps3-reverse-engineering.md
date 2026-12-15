# GTA SA PS3 / Android reverse engineering notes

## Files (do not modify the originals)
- `..\EBOOT.ELF` decrypted PS3 executable, PowerPC 64 big-endian. File offset = address - 0x10000 (code). TOC (r2) = 0x7855e8.
- `..\builds\elf\EBOOT_miku.ELF` patched copy (see below).
- `..\apk-libs\1.06|1.08\libGTASA.so` Android libraries with function names; `symbols.tsv` beside each.
- `grass.gpr` Ghidra project of libGTASA 1.08. `eboot.gpr` Ghidra project of EBOOT.ELF.
- `eboot-names.tsv` PS3 functions identified so far, with how sure we are.
- `decompiled\` full C output of both files, with `index.tsv` (address, name, size, file). `out\` single decompiles.
- `scripts\` Ghidra scripts (*.java), `patch_miku.py`, and `tools\` (helper Python scripts from the work sessions).

## Running Ghidra (command line only)
Ghidra 12.1.4, `support\analyzeHeadless.bat`, with JAVA_HOME = JDK 25 (the system Java 11 is too old).
`analyzeHeadless <this folder> eboot -process EBOOT.ELF -noanalysis -scriptPath scripts -postScript <Script> <args>`
Scripts: DecompileAt (OUT ADDR...), DecompileByName (OUT TEXT...), RefsTo (ADDR...), NameFromTsv (TSV), ExportAll (OUTDIR).

## Findings
### Executable patches (patch_miku.py)
- Space after the code segment is free: file 0x7390d0..0x740000. Extend the first PT_LOAD's filesz/memsz to use it.
- CPlayerPed constructor 0x46a8f8 calls SetModelIndex(player, 0) at 0x46a960: redirected to a routine at 0x749100 that does
  RequestSpecialModel(299, "miku", 0x1A), LoadAllRequestedModels(1), SetModelIndex(player, 299).
- CClothes::RebuildPlayer 0x3cfcb8 first instruction = blr. Result: confirmed working on RPCS3 (Miku replaces CJ).

### Data
- 0xa2a344 model info pointers by id; 0x81e6fc streaming info (20 bytes per id); 0x89f0ac directory of models without info.
- `models\MINFO.BIN` matches DFF entries by position: after adding or removing DFF entries make it again with `gtatool game minfo USRDIR OUT` (gtatools DECISIONS 59, 64).

### Grass
- Android and PS3 both have the PC grass system emptied (Render, LoadPlantsDat, renderer init are stubs by size);
  CGrassRenderer::DrawTriPlants (968 bytes) survives on Android. Current grass is built from procedural objects.

## Function matching (scripts/tools/match.py)
Pairs PS3 functions with Android names by shared text and call graph. Needs out/features-*.tsv (DumpFeatures.java) and
decompiled\. Results: `eboot-matched.tsv` (with evidence); the "likely" ones are in the project as `Name_auto`
(`eboot-names-auto.tsv`). Treat every _auto name as a lead: read the function before patching. Accuracy is not measured
(without the hand seeds it recovered 1 of 16 hand names and missed the rest). `decompiled\eboot` was written before
these names were applied; search by address.

## Not done / unknown
- Real PS3 hardware not tested. Saved games and cutscenes with the Miku patch not tested.
- Original release layout (user, 2026-12-05): EBOOT.BIN, PS3Data.obb(+.idx), PS3DataMain.obb(+.idx), PS3DataText.zip(+.idx), PS3DataText2.zip(+.idx). The user deleted the .idx files and works from unpacked loose files (exact method to confirm). All our .orig backups are of the unpacked files.

### PS3 .obb / .zip archives (2026-12-05; gtatools DECISIONS 61)
- Disc copy with the packed files: `..\ps3obb\PS3_GAME\USRDIR` (do not modify). Archives are zips, all entries stored.
- 0x33cee8 opens DataText, DataText2, Data, DataMain (searched in that order); 0x194acc loads `<archive>.idx`, or scans the
  zip itself when there is none. No size of an archive or idx found as a constant (scripts\tools\obbrefs.py).
- Rebuild an index: `gtatool obb idx ARCHIVE` (`obb check` compares). Matches all four disc indexes byte for byte.
- 2026-12-05, confirmed on RPCS3: `..\mods\ps3obb_miku` (disc layout, archives rebuilt by `gtatool game pack`: miku.dff and
  textures added, MINFO.BIN removed, new idx; the signed Miku EBOOT.BIN) runs and Miku is CJ.

### Skin chosen by mods\skin.txt (2026-12-05; scripts\patch_skin.py -> ..\builds\elf\EBOOT_skin.ELF; NOT tested yet)
- USRDIR\mods\skin.txt: one model name (max 19 chars). Read in the CPlayerPed ctor (call at 0x46a960 -> 0x749100); model must be
  in the extra directory 0x89f0ac (IMG entry without an IDE line). RebuildPlayer guard at 0x749238: returns only for model 299.
- No/empty file or unknown name -> CJ with clothes. Replaces patch_miku.py.
- Game file calls: open 0x13b14(0,&h,name,0) (0 = ok; archives, then disk), size 0x13620(h), read 0x134b0(h,buf,n), close 0x12704(h).

### Loose files on real PS3 (2026-12-05; scripts\patch_lowercase.py after patch_skin.py -> ..\builds\elf\EBOOT_loose.ELF; NOT tested)
- Likely cause (unconfirmed): PS3 file names are case-sensitive; gta.dat asks DATA\MAPS\..., archives are searched ignoring case.
- Hook at 0x13cc4 in the file open (0x13b14, read modes 0/3/4) lower-cases the path after the game folder (code at 0x749300).
- scripts\lowercase_names.py renamed everything in ps3\PS3_GAME\USRDIR except EBOOT.BIN; undo list: ps3-lowercase-renames.tsv.
- Not covered: opens that skip 0x13b14 (functions 0x1508c, 0x156bc call cellFsOpen too; no direct callers found).
  2026-12-08 checked: neither has a bl caller, a stored pointer to its descriptor (0x750ac8 / 0x750b20) or a lis/addi
  building it -> dead code. 0x1508c = cellFsOpen(path, flags, &fd) with the disc-error hang (0x8001002B/0x8001003A ->
  DAT_007cacc1=1, loop forever); 0x156bc = file size by name (prefix "UserStorage/" when type 1, then fstat; never
  closes). 0x13b14 (48 callers) is the only file open that matters.

### Skin in cutscenes (2026-12-05; scripts\patch_cutscene.py, now part of ..\builds\elf\EBOOT_loose.ELF; NOT tested)
- User on RPCS3: with the skin active, CJ was invisible in the first cutscene. Cutscene actor "csplay" is model 1, built from
  clothes (0x3d0bfc, called by 0x2b6148/0x2b61b0). Loader 0x3e15c0 now gives csplay model 299 while the player uses it
  (0x3e2458); deletion (0x3e2668, call 0x3e2c40) keeps model 299. FindPlayerPed = 0x361574, RemoveModel = 0x197f70.
- Rebuild order: patch_skin.py, patch_lowercase.py, patch_cutscene.py.

### PC grass rebuild (started 2026-12-05)
- Survives on PS3: update 0x12ef30 (per frame, called at 0x3418fc), full update 0x12f108 (from 0x3e06f0), entity scan
  0x12e788, loc-triangle add 0x12dbb8 / 0x12d4b8, shutdown 0x12d920. Four 4-byte stubs at 0x12d910..0x12d91c.
  Entry list 0x78f8e0 (next +0xc), free triangles 0x78f8e4, used lists 0x78f8e8..0x78f8f4 (next +0x4c). Names inferred.
- Stage 1 probe: scripts\patch_grassprobe.py (after skin, lowercase, cutscene) -> ..\builds\elf\EBOOT_grassprobe.ELF, code at 0x749500.
  Writes "GRASS n= cols= tris=" to the TTY every 128 update calls.
  Run 1 on RPCS3: cols reaches 0x14, tris stays 0. Probe 2 (..\builds\elf\EBOOT_grassprobe2.ELF) adds free= and surf=; awaiting run.
- Run 2: free=0x100, surf=0x62, tris=0. Plant table 0x7c87c8 (per surface id) is zeroed by 0x12f4c8 and never filled;
  the allocator 0x12f458(id, 0) survives (0x7c bytes: u16 slot, 3 entries of 0x28 from +4; density at +0x20/+0x48/+0x70).
- Stage 2: scripts\patch_plants.py IN OUT plants.dat surfinfo.dat (after the probe), code at 0x749900, values baked in.
  Output EBOOT_grass2.ELF; awaiting run (expect tris above 0; nothing drawn yet).
- Stage 2 confirmed on RPCS3 (2026-12-05): tris 0x13..0x17, free 0xe9..0xed, no crash.
- Stage 3: scripts\tools\grassmodels.py added PC grass{0,1}_{1..4} to gta3.img as ids 1194-1201 (IDE lines in
  procobj.ide, backups *.stage3, minfo remade). scripts\patch_grassload.py (code 0x749d00) requests them and logs "GMOD".
  Output EBOOT_grass3.ELF; awaiting run. Streaming info state byte: 0x81e70c + id*20 (1 loaded, 2 requested).
- Stage 3 confirmed: info=FF load=FF. Model's RwObject is at model info +0x34 (from 0x2a0fe0).
- Stage 4 (first drawing): grassdraw\grass.rs + scripts\patch_grassdraw.py (Rust target powerpc64-unknown-linux-gnu,
  installed 2026-12-05 with the user's OK). RenderScene = 0x344b20; its call of the empty CPlantMgr::Render 0x12f27c (at
  0x344e40) now runs our code (0x74b000..). RwFrame matrices +0x10/+0x50, atomic frame +4, render callback +0x48
  (assumed from Android). Output EBOOT_grass4.ELF; logs "GDRAW drawn="; NOT run yet.
- EBOOT_grass4 run on RPCS3: grass draws (drawn=0xd0), every plant with the leaf texture. Fix: scripts\grassvar.py +
  tools\grassvariants.py make one model per (shape, texture, colour), 25 models gr00.., ids from 6526 (backups *.stage4);
  the drawing code now requests them itself. EBOOT_grass5.ELF = grass2 + patch_grassdraw.py; not run yet.
- EBOOT_grass5 crashed at load: atomic model store (0x92cdac, 56 bytes each, count 0x92cda8) holds 14000; 25 new IDE
  models overflow it (8 fitted). Fix: tools\grassvariants.py now takes over 25 unused procobj models instead (ids in
  scripts\grass_ids.json); no new models. EBOOT_grass6.ELF; not run yet.
- EBOOT_grass6 run: right models; near grass missing in dense fields (800 draw cap hit, 256 slots exhausted by far
  triangles) and poor look. EBOOT_grass7: nearest-first up to 1600 plants, triangle radius 100 -> 65 units (floats at
  0x12dbb0, 0x12e008); txd.txt txgrass flags (from the old mod) removed, previous file txd.txt.stage6. Not run yet.

### PC grass drawing, read from the PC exe (2026-12-05; pc\gta-sa.exe, project `pc`, pc\grassrender.c and pc\plants.c)
- Render 0x5f7860 -> batch add 0x5f6e80 (32 triangles, 0x5c bytes each) -> DrawTriPlants 0x5f68d0. Init 0x5f9900 calls
  0x5f67a0(3.0, 60.0): draw distance 60, alpha fades to 0 between 60 and 80 (FX below high: distance halved).
- Render states: z-write off, z-test on, vertex alpha on, blend srcalpha/invsrcalpha, fog on, alpha test ALWAYS ref 0
  (restored after: z-write 1, alpha test GREATEREQUAL).
- Triangle drawn if visible (flag +0x48 bit 0) and its sphere is on screen. Count = (n + 8) & ~7. srand(seed), rand/32767.
  Plants closer than 1.0 to the camera are skipped.
- Colour = surface rgb * light >> 8 * intensity >> 8, light from the triangle's day/night nibbles (+0x47) mixed by the
  day-night balance (0x943ff0); set with the texture on every material (RpGeometryForAllMaterials).
- Scale: right.x, up.y *= scaleXY + varXY*rand; at.z *= scaleZ + varZ*rand. Wind: at.x = at.y = bend * wind(0x5f70c0) *
  (var*rand + 1).
- Surface entry (0x28 each from +4): +0 model, +2 uv offset, +4 rgba, +8 intensity, +9 variation, +0xc scaleXY,
  +0x10 scaleZ, +0x14 var xy, +0x18 var z, +0x20 wind bend, +0x24 wind var.
- EBOOT_grass8 (= grass2 + patch_grassdraw.py; previous sources kept as *.grass7; NOT run yet): PC render states, draw
  to 80 m with fade from 60, triangle radius back to the stock 100 m, count (n+8)&~7, 1 m skip, back-to-front bands,
  material colour = day light (tri +0x47 low nibble * 127/15) and fade alpha, off-view triangles skipped (camera from
  *(0x786fb0) -> curCamera, frame +4, LTM at +0x70/pos +0x80). Not done: wind, day/night balance. Unverified on screen:
  RW struct offsets for geometry/materials, light brightness, speed. No game files changed.
- EBOOT_grass8 crashed (illegal opcode at 0x74cb48): rust-lld sends direct calls between our functions to their ELFv1
  descriptors instead of the code. Every function but the entry is now #[inline(always)], and patch_grassdraw.py refuses
  a build with a branch leaving .text. EBOOT_grass9 = that fix, otherwise the same as grass8; NOT run yet.
- 2026-12-05: EBOOT_grass9 run on RPCS3. User: the grass looks like the PC version (the goal), though they do not find that look good in itself. It is the installed build. Real PS3 untested; wind and day/night balance not done.

- Menu analysis (2026-12-06): see MENU-ANALYSIS.md (PS3 uses the mobile menu; classic CMenuManager mostly dead code).

## C++ source tree of the EBOOT (2026-12-06)
`..\eboot_cpp\` (see its README): `scripts\ExportProject.java` via `scripts\tools\exportproject.bat` writes the whole decompile as
src\<Class>.cpp / unk_<addr>.cpp + include\ (types, prototypes, globals) + functions.tsv. Readable source, not a rebuildable PS3 project.
Menu: `MENU-ANALYSIS.md` experiments 6 (highlight, tested) and 7 (New Game flow, built as EBOOT_ps2menu7.ELF, untested).

### Naming variables (2026-12-06)
`eboot-globals.tsv` (data labels with evidence, applied by `scripts\NameDataFromTsv.java`) and `eboot-names.tsv` (functions) are applied together
by `scripts\tools\nameall.bat` (saves the project). "guess" rows are skipped for data. Android globals cannot be read straight from the
libGTASA decompile (ARM code reaches them through GOT-relative pool entries, so they show as DAT_), so global names come from reading the
PS3 code and from tests; a name from the Android symbol table needs the GOT slot resolved first (not done). Next: define a CMenuManager struct
(+0x38 entry, +0x3d highlight, +0x120 textures loaded, +0x121 page, +0x122 previous page) so field offsets become names.
Automation: `scripts\tools\pipeline.ps1` (names -> export -> lint -> report; see eboot_cpp\README.md).

### Mods folder, any case (2026-12-08; scripts\patch_modsdir.py on the approved build -> ..\builds\elf\EBOOT_modsdir.ELF = EBOOTS\EBOOT_modsdir_hen.BIN)
- The override call at 0x13cd4 now goes to 0x7499d0: builds <game folder>/mods/<path after it>, lower case, '/' separators,
  tries cellFsOpen; found -> handle, else 0x13924 as before. Loose USRDIR files no longer override archives.
  Changed bytes: program header sizes, the hook word, the new code. Old override code 0x749280 left unused.
- Installed on RPCS3 with mods/texdb/gta3.img, mods/texdb/gta3/*, mods/models/minfo.bin, mods/skin.txt. NOT tested yet.

## Mods folder with original case (patch_modsorig.py, 2026-12-08)

- Base: EBOOTS/aprovado_skin_cutscene/EBOOT.ELF. Output: builds/elf/EBOOT_modsorig.ELF,
  EBOOTS/EBOOT_modsorig_hen.BIN (sha1 1078ff6e50457214dec575c7fa93b3ad8f6bc970).
- Hook 0x13cd4 -> new code at 0x7499d0 (end 0x749b88). The name asked is looked up in the archives (0x196f90, ignores
  case); the archive's own spelling (entry +8) builds USRDIR/mods/<name>. A name in no archive is used as asked.
  No index, no folder listing. Names starting with mods/ skip the lookup.
- Checked: only header sizes, hook and new code differ from the base; the new code was run in a small simulator
  (original spellings produced, registers preserved); SELF decrypts back to the ELF.
- Test folder: experiments/modsorig (Miku + BMX in mods/ with original names). NOT yet tested in RPCS3 or on the PS3.
  RPCS3 on Windows is lenient about case; the PS3 is the real case test.
- 2026-12-08: owner confirmed on RPCS3; uploaded to the PS3, console test pending.

## Why a full copy in mods/ loads slowly (read from code, 2026-12-08; not measured)

- 0x33cee8 opens the four archives and calls 0x196bc0 on PS3DataText.zip (flag 0) and PS3DataText2.zip (flag 1): every
  entry (324 + 6 files, about 21 MB of dat/ide/ipl/...) is read into memory, pointer at entry +0xc (flag at +0x10:
  free the buffer on close). 0x196e58 then returns a memory handle and 0x130a8 reads it by memcpy.
- A disk file handle (loose, mods/, or an entry of the .obb) is read through the I/O thread queue (0x134b0 ->
  0x12c0c, then wait), one round trip per read call.
- patch_modsorig opens mods/ before the archives, so a mods copy of those files is read from disk.
- Possible fix (not built): in 0x196bc0 load mods/<name> into the entry buffer (and set its size) when it exists,
  and let the open hook skip mods/ for entries that already have a buffer. An index file would not help: it only
  saves failed lookups.
- BUILT 2026-12-08: patch_modsmem.py (= patch_modsorig + the fix above, as a second pass after 0x196bc0) ->
  builds/elf/EBOOT_modsmem.ELF, EBOOTS/EBOOT_modsmem_hen.BIN (sha1 ae09067b38061325f9e20fcf7ff53b5c35c96174).
  Simulated and diffed; not yet run. Test folder experiments/modsmem (330 data files + Miku/BMX in mods/, car
  colours all pink as the marker).
- 2026-12-08: EBOOT_modsmem_hen + pink carcols.dat uploaded to the PS3 (backup backups/console/20261208-115508); console test pending.
- 2026-12-08: owner tested modsmem on the PS3: worked, "seems perfect". Use patch_modsmem for mods builds.
- 2026-12-08 videos: RPCS3 played mods/movies/Logo.bik (GTAtitles content put under that name; log: opened from mods/,
  7.25 MB read). movies/GTAtitles.bik was not requested in that session. Not tried on the console.

## Share package (2026-12-08): gtasas/share

mods_folder.py (override + modsmem) and player_skin.py (skin, cutscene, skinbones, skinface, cutsceneanim) apply to the
original EBOOT in either order. Both together equal EBOOT_modsmem.ELF except the unused override code at 0x749280.
Each one alone has not been run in the game. The old per-step scripts stay in ghidra/scripts.
- 2026-12-08: test game folders experiments/casetest, modsorig, modsmem deleted (owner asked; rebuildable). EBOOTs and
  logs kept. Current tests: experiments/dm_empty (PS3DataMain.obb with the same names, empty files, matching .idx) and
  experiments/dm_gone (no PS3DataMain at all), both with all DataMain files in mods/. Not yet run.
- 2026-12-08 dm_gone ran fine on RPCS3, but its log shows 31 requests that differ from the files only in case
  (mods/AUDIO/..., mods/DATA/CLOTHES.DAT, mods/DATA/PATHS/CARREC.IMG, mods/MODELS/CINFO.BIN, MINFO.BIN): the PS3 would
  not find them. So DataMain cannot just be removed. 34 of its 64 exclusive files were requested in that session.

### Grass on the mods-folder build (2026-12-08)
- builds\elf\EBOOT_modsmem_grass.ELF = EBOOT_grass_ps2_colour_am3.ELF + patch_modsmem.py (code areas do not overlap);
  signed EBOOTS\EBOOT_modsmem_grass_hen.BIN. Test folder experiments\grass_mods (disc archives hard-linked from
  ps3testesrpcs3; mods\ = Miku/BMX, grass models rebuilt into that gta3.img via work\grass_miku, procobj.ide, PS2
  timecyc.dat, texdb\txd with alphamode=3, stream.ini with pe_bRadiosity 1). Not run yet.
- 2026-12-08 EBOOT_modsmem_grass2 (source before: grassdraw\grass_ps2.rs.v11): grass colour back to 1x (GS_TO_PS3 = 1.0)
  and every grass triangle sorted far to near (shell sort of up to 1024, stack ~10 KB) instead of 5 distance bands, so
  blended plants layer like on the PS2. Installed in experiments\grass_mods.

### Brightness setting, PS2 vs PS3 (2026-12-08)
- PS2 (SLUS_209.46 0x27a9cc, inside the time-cycle colour calculation; value at 0x7004e0, default from STREAM.INI
  def_brightness_ntsc 256, saved by MC.NM; menu entry FED_BRI action 14 on the Display page; owner's PCSX2 states: 231):
  only the AMBIENT light colour changes. B < 256: ambient *= 0.2 + 0.8*B/256. B >= 256: k = 1 + 2*(B-256)/256,
  ambient += max(r,g,b)*(k-1) on every channel, then at least 0.06*(k-1); the added amount is kept at gp+2320..2328.
- PS3 (scale 0..100?, 60 = neutral, value 0x7e55d0): the same ambient formula rescaled (0x378000 area: 0.2+0.8*B/60;
  1 + 0.05*(B-60)), PLUS the screen colour filter (0x5e6d18): B > 60 adds (B-60)*0.003125 to every channel (grey
  lift), B < 60 multiplies the picture by 0.75 + B/240. The PS2 has no screen step. Test at 0x5e78f0
  (cmpwi r3,60; beq +0x9c at 0x5e78f4): making the beq a plain b would give the PS2 behaviour.
- PS2 STREAM.INI differs: pe_lightchangerate 0.0008 (PS3 0.0005), pe_lightingbasemult 0.4 (0.5), pe_left/top/right/
  bottom 8 (16), pe_bRadiosity 1, memory 13550. mods\mod_ps2_data\stream.ini = PS2 values with PS3 memory, no def_brightness.
- 2026-12-08: scripts\patch_ps2brightness.py (after patch_modsmem) -> EBOOT_modsmem_grass3: screen step of the brightness skipped. In experiments\grass_mods.

### Ambient light on the PS2 (2026-12-08, SLUS_209.46; values from the owner's PCSX2 state .01 at 20:40)
1. Time cycle 0x278290 (CalcColoursForPoint) writes the current colour set 0x707340: +0 ambient RGB (world),
   +12 Amb_Obj RGB (peds, cars, objects), +24 ambient before brightness. Floats 0..1 (timecyc value / 255).
   The brightness step (see above) changes only +0. Night vision / infrared (0x27b1f0) override them.
2. Getters 0x27b350.. (ambient, x a global), 0x27b3b0.. (Amb_Obj, as is), 0x27b3e0.. (before brightness).
3. Per frame 0x111330 (SetLightsWithTimeOfDayColour): ambient x lights mult (gp-17576) -> 0x679c10 (world),
   Amb_Obj x mult -> 0x679c20 (peds/cars/objects); flag gp+3228 (lightning flash) makes both white; then the
   directional light from timecyc +0x1a4 (29668) / 256 x mult -> 0x679c30. 0x111a60 SetAmbientColours = world value
   into the RW ambient light (0x37d398 RpLightSetColor), 0x111a70/80 = other colours (peds/cars).
4. Users: the RW ambient light (buildings via the VU1 building pipeline, SkyGfx ps2BuildingVS: (prelit day/night
   + ambient x surface ambient) x material colour, then x2 modulate); 0x4a1510 builds per-entry colours as
   ambient*255 + colour byte x factor (CPU side); grass adds the ambient (0x489650).
State .01: world ambient 0.0795 0.0831 0.0759 (= before-brightness 0.0863.. x 0.922, brightness 231),
Amb_Obj 0.7765 0.7137 0.6941; frame copies equal (mult 1).
PS3 shader text (EBOOT 0x702870..0x702c00): LightingColor = saturate(Ambient x MatAmbient [x1.5] + directional
lights); prelit models: DiffColor = (LightingColor + prelit x 1.5) x MaterialDiffuse. Programs in PS3Cache.dat are
precompiled; which of them buildings use is NOT verified.

### PS3 building lighting (2026-12-08)
- The PS3 draws buildings like the mobile game (gtasa-android-matching-main: CustomBuildingDNPipeline.cpp,
  RQES2ShaderBuilder.cpp; same shader text in the EBOOT 0x702870..). Lighting on, colour material on, so the vertex
  colour is NOT multiplied separately: colour = clamp((ambient x MatAmbient + mix(day, night, DN balance)) x MaterialDiffuse)
  x texture. The x1.5 lines are for camera-normal objects and plain vertex colours; the fragment "x1.5" (GAMMA flag)
  is only for HUD and text (Main.cpp). That is why editing the 1.5 in PS3Cache.dat changed nothing on the world.
- The models differ: every mobile/PS3 map model's day AND night vertex colours = PC value + 18, capped at 255
  (lae2_bigblock, lae2_blockn, lae2_ground04: 28432 of 28432 channel values below 237 are exactly +18). PS2 night
  colours equal the PC's byte for byte (day colours in PS2 native data not decoded). PS2 GS dump at 20:40: world
  vertex colours median 29, 0.3% above 128, i.e. the PS2 draws prelit + ambient at about 1x like the PC.
- So the brighter, bluer PS3 world (measured +14.5/255 additive, blue x3 at night: night blue 7 -> 25) comes from the
  +18 baked into the models. Fix candidate: subtract 18 from vertex colour attributes 3 and 6 of every map model
  (gta3.img, gta_int.img), sizes unchanged.
- 2026-12-08 scripts\tools\prelit_restore.py PS3.img PC.img OUT.img: puts the PC colours back (per colour set: exact
  match left, PC+18 restored; rebuilt models lowered by 18 when their average is 16..20 above the PC's). gta3.img (from
  grass_mods: Miku/BMX/grass): 11506 restored + 13 lowered, 432 + 384 already PC, 78 left; gta_int.img: 1184 restored.
  Outputs work\prelit\gta3.img, gta_int.img (validated, sizes unchanged), copied into experiments\grass_mods\...\mods\texdb.

## Post effects on the PS3 (2026-12-08)
- 0x344f08 = RenderEffects (Android Main.cpp RenderEffects); it ends with `bl 0x5e6d18` (at 0x345048) = CPostEffects::MobileRender:
  no drawing, only a 3x4 colour matrix handed to 0x35c00 (final blit). patch_ps2colour.py (0x5e7470-0x5e75b0) and
  patch_ps2brightness.py (0x5e78f4) both edit MobileRender.
- 0x5e5a80 = CPostEffects::Render (PC/PS2 chain: ColourFilter 0x5e52ac, Radiosity 0x5e33a8, night vision 0x5e44b0,
  infrared 0x5e4058, speed FX 0x5e4a30, heat haze/underwater 0x5e2158/0x5e18b8, CCTV 0x5e1498) has NO caller: no bl,
  its .opd entry 0x779d68 is never referenced (the five lis 0x7d/0x9d68 matches load data 0x7c9d68). So none of those
  effects run on the PS3, and pe_bRadiosity in stream.ini has never had any effect.
- Colour filter blur (PS2 STREAM.INI pe_leftx/rightx/topy/bottomy = 8; SkyGfx postfx.cpp ColourFilter_PS2):
  second pass UV += field*(W/640)/16/rasterW -> U = field/10240 = 1/1280, V = field*W/(10240*H) = 1/720 at 1280x720.
  The PS3 reads the keys (0x7c9c50..5c) but nothing uses them. ColourFilter's quad: buffer 0xbd3d88, 28-byte vertices,
  UV at +0x14/+0x18, set once in 0x5e0d38. A blur patch there only works if Render is called.
- Correction (same day): the PS3 post-effect buffer is only 64x64. 0x5e0d38 = SetupBackBufferVertex (Android
  PostEffects.cpp:193): it destroys any front buffer that is not 64x64, creates a 64x64 camera texture (0x64f70) and
  makes the ColourFilter quad 64x64 px at screen 0,0 (UV 0.5/64 .. 1+0.5/64). PC makes it screen-sized (power-of-two
  raster, quad = screen, UV up to screen/raster). So calling Render alone would copy and filter only a 64x64 corner;
  bringing Render back first needs SetupBackBufferVertex restored to the PC sizes, and it is unknown whether the PS3
  renderer can copy the camera raster into a texture (RwRasterRenderFast) at all.
- Built (2026-12-08): scripts\patch_postfx_render.py on EBOOT_modsmem_grass3.ELF -> builds\elf\EBOOT_modsmem_postfx.ELF
  (sha1 bf191a6f...), signed EBOOTS\EBOOT_modsmem_postfx_hen.BIN (sha1 a85deaec...), in experiments\grass_mods.
  PC-sized front buffer + full-screen quad (cave 0x74f180), RenderEffects calls Render then MobileRender (cave
  0x74f330), Render's colour filter skipped, MobileRender's CCTV call removed. Verified with llvm-mc disassembly and
  scetool decrypt == ELF. Not run yet. Undo: EBOOTS\EBOOT_modsmem_grass3_hen.BIN.
- RPCS3 result (owner, 2026-12-08): the full postfx EBOOT crashed ~3 s into gameplay. Log: MainThread allocated 0x900000
  twice (the 2048x1024 buffer), then RenderQueue asked sys_memory_allocate(0xe600000 = 230 MB) -> ENOMEM -> write to 0
  at 0x55200. Bisect builds: patch_postfx_render.py --only-setup (A: PC buffer, Render not called) and --only-render
  (B: Render called, 64x64 buffer); EBOOTS\EBOOT_modsmem_postfxA/B_hen.BIN, folders experiments\postfx_test_A/B
  (hard links of grass_mods; grass_mods is back on grass3).
- Bisect result (owner, 2026-12-08): A (buffer only) runs, B (Render only) crashes. The game's own abort report
  (tty) shows the path: Render 0x5e5b00 -> RwRasterRenderFast 0x64988 (camera raster -> front buffer) -> 0x2682c ->
  0x25e58 -> 0x648b8 -> FUN_00022b40 (raster lock/unlock on the CPU, "RasterUnlock", CPU mipmaps) -> indirect call ->
  0x62aef8 -> 0x653b3c -> 0x650594 -> abort (most likely a failed allocation; the full build's 230 MB request fits).
  So the PS3 driver copies the screen into a texture on the CPU, and every effect in Render needs that copy. To
  bring Render back, the copy has to be done on the RSX instead (the scene is already a render target texture: the
  final blit 0x35c00 samples it with MobileRender's matrix).
- GPU copy search (2026-12-08). Mobile driver source (apk src RWMBR/SDK/driver/mbr/baintogl.cpp): a camera-texture
  raster (type 5, our front buffer) is an RQRenderTarget with its own texture; there is no GPU RasterRenderFast, so
  RW falls back to lock (glReadPixels row by row) + unlock (CPU mipmaps) = the crash. PS3 pieces found:
  render-queue command names at 0x703894 (index = command id: 0x1c rqTargetSelect, 0x19 rqSelectTexture, 0x0f
  rqDrawNonIndexed, 0x21/0x23 depth/blend); 0x5685c = RQRenderTarget::Select(rt, force) (current target in
  0x7e4670); 0x34238 = emu_IsAltRenderTarget (alt RT object 0x77ec04); 0x35318 = emu_FlushAltRenderTarget: selects
  target 0, contrast shader 0x7d68e4 with mult 0x7d68e8 / add 0x7d68f8 (or grading shader if 0x7d6940), binds the alt
  RT texture (vcall +0x18), draws a full-screen quad (0x2c1c4 begin, 0x30b4c/0x2f214 per vertex, 0x2c61c end),
  sets flushed flag 0x7d6954. Blit shader text at 0x701454 (out = tex*ContrastMult + ContrastAdd).
  Plan: replace Render's bl RwRasterRenderFast (0x5e5b00) with a copy that runs the flush into the front buffer's
  render target with mult 1 / add 0 (front buffer = exactly screen size, UVs 0..1, 0x5e0998's U2/V2 = 1), then
  reselects the alt RT. Still to find: where the raster extension keeps rt (PS3 RasterCreate).
- GPU copy builds (2026-12-08): patch_postfx_render.py --gpu-copy [--flip-v] on EBOOT_modsmem_grass3.ELF ->
  builds\elf\EBOOT_modsmem_postfxC.ELF (e0a6b394) / postfxD.ELF (6f0f60d8, v flipped), signed
  EBOOTS\EBOOT_modsmem_postfxC_hen.BIN (eade2244) / postfxD_hen.BIN (74da547d), scetool decrypt == ELF, folders
  experiments\postfx_test_C / _D (hard links of grass_mods). Raster ext (PS3 RasterCreate 0x2367c): ext =
  raster + *(0x7cdae0); type 5 -> ext+0x18 = RQRenderTarget (0x56360(w,h,1,1)), ext+0 = its texture. Camera
  BeginUpdate 0x21e50 selects ext+0x18 and sets the viewport (0x5a42c x,y,w,h) only for camera-texture rasters;
  the alt RT (0x77ec04, size 0x7d694c/0x7d6950) is selected at frame start (0x346a8). Flush 0x35318 uses only
  r0/r3 before its li r3,0 / li r4,1 / bl Select at 0x35364, draws the quad with constants 0x3530c (0,-1,1), saves
  and restores depth/blend/texture itself. Patch: front buffer exactly W x H, UV 0..1 (D: v 1..0), U2/V2 = 1.0
  before each Render, Render skipped unless emu_IsAltRenderTarget, the three bl RwRasterRenderFast (0x5e5b00 Render,
  0x5e1514 CCTV, 0x5e25b4 heat haze) -> copy cave 0x74f360 (Select front rt + viewport, flush with r11='PFX!',
  r12=rt, reselect old target + alt viewport, restore flags/uniforms), 0x35364 -> cave 0x74f4f0 (r3 = r12 when
  r11 is the magic). Caves 0x74f180..0x74f510. Not run yet. C vs D: which way up the copied picture reads is not
  visible in the code (GL render targets are stored bottom-up; the flush shader flips v for the screen).
- Owner test of C/D (2026-12-08, RPCS3): C boots; speed and water FX work, but the Hydra/jetpack heat haze turns the
  screen white with colour stains. D: speed/water fine, but once the screen went blue for a while when a burning car
  was near (not repeated on a police bike with sirens). Reading: HeatHazeFX (android PostEffects.cpp, PS3 0x5e2158;
  alpha-mask mode = fx heat haze from Hydra/jetpack/fire) computes its own uv = scan / front buffer size with v = 0 at
  the top, so it samples the copy upside down in both builds (sky drawn over the screen); D's flipped quad 0xbd3d88
  only fixes the effects that use that quad. Fix E: patch_postfx_render.py --gpu-copy --flip-copy: quad as in C,
  the flush's four uv calls (0x357dc/0x35800/0x35824/0x35848 -> bl 0x2f214) go to cave 0x74f510, which sets
  v = 1 - v (f30 = 1.0 there) when the current target 0x7e4670 is not the back buffer (only our copy), so the front
  buffer is stored the RW way for every effect. builds\elf\EBOOT_modsmem_postfxE.ELF (deb36767),
  EBOOTS\EBOOT_modsmem_postfxE_hen.BIN (d35c899f), decrypt == ELF, experiments\postfx_test_E. Not run yet.
- Owner test of E (2026-12-08): heat haze, speed FX and underwater all upside down, jetpack still white. So the copy
  in C/D is already the right way up and the 0xbd3d88 quad is not what those effects sample (E's flip is dropped;
  D's orientation stays). The jetpack white is not orientation (C and E both). HeatHazeFX mask mode: camera clear Z
  (0x5e222c), full-screen black quad (0x5e2464, raster 0) and the FX heat particles (black, SRCALPHA/ONE) only
  write the stencil; the PS3 code matches android. Next suspect: the stencil path (used only when the camera
  raster depth is not 16; the PS2 has no stencil). Build F: --gpu-copy --flip-v --no-heat-stencil (0x5e21f4 bne ->
  nop, r30 = 0 always), D + that one word. builds\elf\EBOOT_modsmem_postfxF.ELF (c30abb5f),
  EBOOTS\EBOOT_modsmem_postfxF_hen.BIN (bf378ae5), decrypt == ELF, experiments\postfx_test_F. Not run yet.
- Goggles for testing (2026-12-08, owner asked for one at Grove Street): the goggle pickups exist only in mission
  scripts (MAF4 thermal, HEIST9 night vision, FINALEA thermal; same in PC main.scm). IPL 'pick' section
  (android CFileLoader::LoadPickup: "type x y z", 52 = MODEL_NVGOGGLES, 53 = MODEL_IRGOGGLES, 54 = jetpack,
  PICKUP_ON_STREET): mods\mod_goggles\data\maps\LA\LAe.ipl = stock LAe.ipl (same in PS3DataMain.obb and
  PS3DataText.zip) + "53 2495.0 -1669.0 13.5" and "52 2497.0 -1669.0 13.5"; hard-linked into experiments\grass_mods,
  postfx_test_D, postfx_test_F under mods\data\maps\LA\LAe.ipl. Not run yet.
- Goggles, second try (2026-12-08): the IPL pick lines did not appear (owner, also on a new game), although the
  PS3 loader 0x3e94b4 maps 52/53 to models 368/369 and calls 0x209be0 (GenerateNewOne, type 2); cause not found.
  Also: loading a save replaces the whole pickup array (CPickups::Load). Script route instead:
  mods\mod_goggles\data\script\mainPS3.scm = stock (f5e8dcb2, same in PS3Data.obb and PS3DataText.zip) with two
  in-place CREATE_PICKUP 0213 edits: 0x4db4a brass knuckles 331 -> 369 thermal (2428.50, -1679.27, 13.1633, under
  the bridge); 0x4cef5 shovel 337 (2459, -1708, 13.6) -> 368 night vision at (2430.50, -1679.27, 13.1633).
  11 bytes differ. The game asks for mods/data/script/mainPS3.scm (RPCS3 log). Needs a new game (main script
  creates these at the start). Linked into grass_mods, postfx_test_D, postfx_test_F; LAe.ipl removed there.
- Goggles, third try (2026-12-08): with the 0213 knuckles edit the owner picked the thermal goggles up, they showed
  in the HUD for a split second and were gone. Cause: CREATE_PICKUP (0213) street pickups give
  AmmoForWeapon_OnStreet[type] ammo, which is 0 for 44/45 (android pickups.cpp line 129); a non-melee current weapon
  with 0 ammo is switched away at once and weapon cycling skips slots without ammo (CPlayerPed::ProcessWeaponSwitch).
  Not a PS3 removal: PS3 ClearWeapon 0x435f28 is only called by script 0555, used for goggles only in a mission.
  The PC missions use CREATE_PICKUP_WITH_AMMO (032B) with ammo 1. New mainPS3.scm (97732ec3): stock knuckles and
  shovel; 032B at 0x4dd84 (Tec-9 372, Grove roof 2529.7,-1678.6,19.4) -> 369 thermal, ammo 1, at (2428.50,
  -1679.27, 13.1633); 032B at 0x4cbc1 (Micro-SMG 352, 2551.3,-1740,6.49) -> 368 night vision, ammo 1, at
  (2430.50, -1679.27, 13.1633). Linked into grass_mods, postfx_test_D, postfx_test_F. Needs a new game.
- Owner test with goggles (2026-12-08, F): night vision normal, thermal upside down, no grain in either, jetpack
  still white (so the stencil was not the cause). Reading (android PostEffects.cpp): pe_vertex (0xbd3d88, the quad
  C/D change) is used only by SetFilterMainColour (thermal main picture) and ColourFilter (skipped); speed, water,
  heat haze, night vision and the thermal filter quads use ms_imf UVs with v = 0 at the top, which match the copy.
  So C's quad was right (D's flip only turned the thermal picture over). Grain: CPostEffects::Grain is EMPTY in the
  mobile code (removed by the port); needs a rewrite. Jetpack: Render's only mask-mode call is HeatHazeFX(1, true)
  at 0x5e67ec (li r4,1 at 0x5e67e8, gate g_fxMan.m_foundHeatHazeInfo); weather heat haze (li r4,0) works.
  Build G: --gpu-copy --no-heat-stencil --heat-no-mask (C + 0x5e21f4 nop + 0x5e67e8 li r4,0).
  builds\elf\EBOOT_modsmem_postfxG.ELF (c09d3a99), EBOOTS\EBOOT_modsmem_postfxG_hen.BIN (99125603), decrypt == ELF,
  experiments\postfx_test_G (with the goggles script). Not run yet.
- Owner test of G (2026-12-08): thermal right way up but too saturated. MobileRender (PS3 0x5e6d18) also grades for
  infrared: r3 = 0x5e6c90, lfs f6,56(r3) = 0.125 (green coefficients), lfs f7,76(r3) = 6.0 (red/blue) at 0x5e7798 /
  0x5e77a0, on top of Render's InfraredVision. Build H = G + --thermal-single (both loads -> lfs fN,-24416(r3) =
  1.0 at 0x5e0d30). Night vision is graded twice too (red/blue x0.125 in both) but looked normal; left alone.
  builds\elf\EBOOT_modsmem_postfxH.ELF, EBOOTS\EBOOT_modsmem_postfxH_hen.BIN, decrypt == ELF,
  experiments\postfx_test_H. Not run yet.

- 2026-12-08: owner tested G/H: jetpack white screen FIXED (heat haze non-mask path, --heat-no-mask). Goggles still have no grain (Grain is empty in mobile code; rewrite pending). Thermal saturation fix (H) not yet reported.
- Grain (2026-12-08, owner: "Rewrite grain", "check pc grain", "use android"): android 1.08 Grain 0x54f458 is empty
  and the PS3 Render has no Grain calls. PC (gta-reversed PostEffects.cpp, 0x7037C0): 256x256 32-bit texture of
  random grey bytes (R = G = B = A), full-screen DrawQuad colour 255,255,255 alpha = strength, SRCALPHA/INVSRCALPHA,
  address WRAP, filter LINEAR, UVs 0..1.5W/640 x 0..1.5H/640; called with m_NightVisionGrainStrength (48) after
  NightVision, m_InfraredVisionGrainStrength (64) after InfraredVision, plus rain and m_bGrainEnable (not done).
  PS3 addresses: NightVision 0x5e44b0 (bl at 0x5e653c), InfraredVision 0x5e4058 (bl at 0x5e65d4), strengths
  0x7c9cac / 0x7c9cb4, DrawQuad 0x5e11dc (f1-f4 x,y,w,h; r7-r10 rgba; raster at caller sp+116), ms_imf 0xbd466c
  (quad at +136, u +20 v +24), RwRasterCreate 0x64f70, RwRasterLock 0x650d4, RwRasterUnlock 0x64878,
  RwRenderStateSet 0x73d2c / Get 0x73dac, RsGlobal 0xb8927c. 0x5e5028 is DarknessFilter, not NightVision.
  scripts\patch_grain.py IN OUT: bss + 0x10 (grain raster at 0xc271a0); raster made and filled once (LCG) through
  lock/unlock (android unlock uploads to an RQTexture with repeat wrap); each call draws PC's quad with a random UV
  offset (time base hash) instead of refilling (no 256 KB upload per frame). Build I = H + patch_grain.py:
  builds\elf\EBOOT_modsmem_postfxI.ELF (79397dca), EBOOTS\EBOOT_modsmem_postfxI_hen.BIN (28431277), decrypt == ELF,
  experiments\postfx_test_I. Not run yet.
- PS2 grain (2026-12-08, owner: "match the ps2"): SkyGfx postfx.cpp Grain_PS2: 64x64 texture refilled each call from
  the VU random generator (R = 0x3F800000 | seed & 0x7FFFFF; advance x = bit 4, y = bit 22, R <<= 1, R ^= x ^ y,
  keep 23 bits | 0x3F800000), rgb = low byte, alpha = R & strength; quad white, UVs 5W/640 x 7H/448, WRAP, LINEAR,
  SRCBLEND DESTCOLOR, DESTBLEND SRCALPHA, colour op SELECTARG2 (vertex colour), alpha MODULATE2X: dest * (1 + 2a).
  patch_grain.py --ps2: texels rgb 255, alpha min(255, 2 * (R & strength)) (the PS3 shader cannot pick the vertex
  colour; same result), seed = time base, refilled through lock/unlock at every call (16 KB). Without --ps2 the
  script still gives build I. Build J = H + patch_grain.py --ps2: builds\elf\EBOOT_modsmem_postfxJ.ELF (76006869),
  EBOOTS\EBOOT_modsmem_postfxJ_hen.BIN (186470fb), decrypt == ELF, experiments\postfx_test_J. Not run yet.
- 2026-12-08: owner asked to delete old test folders: experiments\postfx_test_A..I removed (only their EBOOT.BIN was unique; each is kept in EBOOTSBOOT_modsmem_postfx<X>_hen.BIN). postfx_test_J stays.
- 2026-12-08: owner: build J grain works (PS2 style approved).
- Draw distance and bloom (2026-12-08, owner: "restore the ps2 render distance fog and bloom"; grain J approved).
  Far clip: mobile caps the timecyc far clip (android TimeCycle.cpp:243-276: 450/625/700/800 by visuals setting,
  plane/heli); PS3 at 0x37c88c (lfs f1,80(r29); fsub; fsel f1,f2,f29,f1 at 0x37c894; stfs), caps at 0x37c03c.
  scripts\patch_farclip.py: fsel -> nop (far clip = timecyc, PS2 timecyc in mods). LOD multiplier left alone
  (mobile 70/FOV x scale x 0.8 vs PS2 70/FOV). Build K = J + patch_farclip.py: builds\elf\EBOOT_modsmem_postfxK.ELF
  (8da70769), EBOOTS\EBOOT_modsmem_postfxK_hen.BIN (d197466f), experiments\postfx_test_K.
  Radiosity: the PS3 0x5e33a8 is the broken mobile port (no copies between passes, glow never added); m_bRadiosity
  0xbd4815 is also loaded from the save (savegame_overlay.cpp). SkyGfx fixed-function rule: 2 downsample passes
  (UV (2+0.5)/W..(dw+0.5)/W), c = 2*max(0, c - limit*128/255), glow = small picture stretched, SRCALPHA/ONE alpha 35.
  scripts\patch_radiosity.py writes a new routine over the old body (0x5e33a8..0x5e3eb4; no room after the text
  segment): second raster S (bss 0xc271a4), work in the top-left corner, X step with plain blends (invert, +X,
  invert, double), scene put back from F, glow added, front buffer updated; m_bRadiosity test 0x5e65e4 removed
  (always on), darkness-filter call 0x5e62e0 removed. Build L = K + patch_radiosity.py:
  builds\elf\EBOOT_modsmem_postfxL.ELF (74f7b8fa), EBOOTS\EBOOT_modsmem_postfxL_hen.BIN (37a20001),
  experiments\postfx_test_L. Neither run yet.
- Fog (2026-12-08, owner: RPCS3 shot vs reference, "the buildings far away shouldnt appear"): the PS3 vertex shaders
  clamp the fog at 0.90 (gen.c line 275: clamp((dist - FogDistances.x) * FogDistances.z, 0.0, 0.90)), so distant
  map models always show at 10%; PS2 fog reaches 1.0 at the far clip. PS3Cache.dat (PS3Data.obb root, stock CRC
  6a114788 = work\shader\PS3Cache.dat): 133 vertex programs use fog, each has the 0.9 as an internal-constant
  default (the other 108 declare FogDistances unused). scripts\patch_fogcache.py: 0.9 -> 1.0 in those defaults
  (399 bytes). mods\mod_ps2_fog\PS3Cache.dat (801ba818), hard-linked as mods\PS3Cache.dat into postfx_test_K / _L.
  Not run yet; whether the game opens mods/PS3Cache.dat must be checked in RPCS3.log.
- 2026-12-08 RPCS3.log: the game asks for /dev_bdvd/PS3_GAME/USRDIR/mods/PS3Cache.dat (RenderQueue thread, at start-up) and mods/scache.txt, so the loose cache route works; the owner's L run (~21:05) was before the fog cache existed (21:10), so it was not tested yet.
- Build M (2026-12-08, owner on L: bloom "looking pixelated", far buildings still visible). Fog cache confirmed loaded
  (RPCS3.log 21:2x: mods/PS3Cache.dat opened, 1.72 MB read). Bloom blocky because PS3 texture bind (0x54a78) samples
  an RQ texture with mip mode (+0x60) 0 as NEAREST/NEAREST (android: always linear); the filter render state
  (setter near 0x24ef0) only changes textures with mips (+0xc). patch_radiosity.py now stores 2 (LINEAR_LINEAR /
  LINEAR) in *(raster + *(0x7cdae0)) + 0x60 for S and F each call. M = K + new patch_radiosity: ELF ce556d04,
  BIN 3c0f79fe (EBOOTS\EBOOT_modsmem_postfxM_hen.BIN), experiments\postfx_test_M (L's files + new EBOOT).
  Fog: PS3 fog setup (0x3ab68, called from render state 14) = fogPlane .. farPlane, same as android; LA timecyc far
  clip is 800 in every hour; no depth clamp found. So towers drawn with texture are inside 800 units and only part
  fogged; the PC reference was 14:34 hazy weather vs RPCS3 sunset. Needs a same time/weather comparison (PS2 emu).
- Fog vs SkyGfx (2026-12-08, owner: "multiple types of fog on the ps2?"): SkyGfx has one distance-fog formula,
  fog = clamp((far - dist) / (far - fogPlane)) (shaders/ps/simpleFogPS.hlsl, buildingPipe.cpp 416), = PS3's
  (dist - fogStart) / (far - fogStart). Other "fog" in SA is separate effects (CClouds::MovingFogRender,
  VolumetricCloudsRender, RenderBottomFromHeight; SkyGfx only names them). ps2\DATA\TIMECYC.DAT is byte-identical
  to the mods timecyc (LA far clip 800/700). PS3 projection (0x21xxx, camera begin update) uses camera far at
  BeginUpdate, same as android. Still no code difference found for the far towers.
- Build N (2026-12-08, owner: "Bloom first"; PC SkyGfx 06:53 vs RPCS3 M 06:33: glow barely visible). PS2 order is
  ColourFilter then Radiosity; the PS3 filters only in the final blit, so the limit was applied to the unfiltered,
  darker picture. patch_radiosity.py: corner *= m/2 (m = final blit multiplier at 0x7d68e8, set by 0x35c00), limit/4,
  x4, glow tinted 255/m. Quad drawing moved to a shared subroutine (routine fills the old body exactly, 2828 bytes).
  N = K + patch_radiosity: ELF 36a8a571, BIN 6bf3fdf9 (EBOOTS\EBOOT_modsmem_postfxN_hen.BIN),
  experiments\postfx_test_N. Not run yet.
- N did not load for the owner (2026-12-08 22:35 run). RPCS3.log: no crash/access violation/trap; last file open 1:13
  (clothes.dat), then MainThread in sys_event_flag_wait for 30 s until closed at 1:43. scripts\sim_radiosity.py
  ELF WORKDIR (stubbed calls) runs N's routine: returns (903 steps), stack and r14-r31 kept, draw arguments as
  designed. So no CPU-side loop found; GPU side not testable. Cause unknown; to isolate: retry N, then M, same save.
- 2026-12-08: the owner edited postfx_test_M (removed miku.dff, new gta3 db) -> crash; N was linked from it, so the N "did not load" report is likely from that data, not the EBOOT. Rebuilt as experiments\postfx_test_M2 / _N2 (mods = real copies, gta3.img = work\prelit\gta3.img, db from L, skin miku). J, K, L, grass_mods, M, N still share the edited gta3.img and an empty skin.txt (hard links). Never hard-link mods/ files into test folders.
- Map draw distances (2026-12-08, checked): PS3 .ide = PC except 36 models; PS2 DATA\MAPS differs in 1863 (1452 farther on PS3). LA LODs are 1500 on PS3/PC vs 400-800 on PS2 (e.g. LAE.IDE lodlaeidlewood01 400 vs 1500). Likely why far buildings show vs PS2. Not yet tested; offered a PS2 draw-distance test.
- Test O (2026-12-08): experiments\postfx_test_O = N2 + 23 .ide with PS2 draw distances (mods\mod_ps2_drawdist, scripts\ps2_drawdist.py USRDIR ps2\DATA\MAPS OUT; 1863 distances). Not run yet.
- 2026-12-08: P = N bloom + PS2 colour filter blur (scripts/patch_ps2blur.py N.ELF P.ELF; BIN 5dca259e), folder postfx_test_P (from O). P2 = P + mods/data/maps/leveldes/seabed.ipl with the 8 PS2 tcyc far clip boxes the PS3 file lacks (LS capped at 450; mods/mod_ps2_farclip; owner spotted it). Neither run yet. O confirmed: loads, far towers gone.
- 2026-12-08: owner: P2 is great (PS2 colour filter blur + seabed far clip boxes approved).
- 2026-12-08: Q = P + scripts/patch_1080p.py (ask 1080p mode first, else as before; 3D scene cap 0xfa410 1280->1920), folder postfx_test_Q (= P2 + PARAM.SFO RESOLUTION 55->63, copy in mods/mod_1080p). Not run yet. At 1080p: blur scales (fraction of width); bloom offsets are fixed pixels (relatively 2/3 as wide); PS2 grain dots stay 2 px. ~+41 MB VRAM for screen buffers (estimate).
- 2026-12-08: owner asked to remove Miku and the modded bmx (removing by hand crashed: mods/models/MINFO.BIN was made for the extra miku.dff). Clean data: work\clean\gta3.img (= prelit/grass image minus miku.dff, bmx.dff stock); no mods skin.txt, models/MINFO.BIN or texdb/gta3/ db. Folders postfx_test_R (P2 base) and postfx_test_R_1080 (Q base). Not run yet.
- 2026-12-09: new code segment test. PHDR 2 (empty PT_LOAD) -> R+X segment at 0xC30000, file offset 0x7C0000, section header table moved after it (patch_1080p.py P.ELF S.ELF --new-segment; without the option = Q). scetool roundtrip identical. S = Q behaviour with the 1080p routine at 0xC30000, folder postfx_test_S. Not booted yet (RPCS3 and console to be tried). Plan if it boots: move all our routines there, one script on the original EBOOT.
- 2026-12-09: owner: black bar on the sea + setting sun drawn over the sea (suspects fog / draw distance / seabed boxes). Android WaterLevel: sea surface has ZWRITE off, seabed segments write depth; sun corona at 0.95 x far clip. Bisect folders from postfx_test_R: R_nobox (no seabed.ipl override) and R_nofog (stock PS3Cache.dat). Not run yet.
- 2026-12-09: owner: black bar on the sea + setting sun drawn over the sea (suspects fog / draw distance / seabed boxes). Android WaterLevel: sea surface has ZWRITE off, seabed segments write depth; sun corona at 0.95 x far clip. Bisect folders from postfx_test_R: R_nobox (no seabed.ipl override) and R_nofog (stock PS3Cache.dat). Not run yet.
- 2026-12-09: owner (PS2 vs PS3 shot, sun in view): PS2 haze covers whole screen, PS3 glow only in open sky. CCoronas::Render 0x5ca148 forces ZTEST TRUE (bl 0x73d2c at 0x5ca520) before each textured corona; SkyGfx PS2 mode nops it. patch_coronaz.py Q.ELF T.ELF (1 word), BIN postfxT_hen, folder postfx_test_T (= R_1080 data + T). Not run yet. Sun over sea and black bar still open (R_nobox / R_nofog).
- 2026-12-09: PS3 lighting (0x60c400, 0x37d60c) reads LightsMult 0x7c95f8 (always 1.0) while the corona code writes ScreenMult 0x7c95fc (0.6 when sun in view): the PS2 sun dimming never reached the lights. patch_sundim.py T.ELF V.ELF (8 offsets), BIN postfxV_hen, folder postfx_test_V (= U without statdisp + V). Not run yet.
- 2026-12-09: V screenshot vs PCSX2 state .01 (06:30): PS3 colour filter values equal the PS2 (mult 1.456/.952/.546 vs 1.389/.909/.527, same timecyc), so the filter is not missing. PS2 sky (248,248,152) is impossible after a x(1.39,.91,.53) filter => PS2 glow is added after the filter; PS3 multiplies the glow by m in the final blit. patch_coronapost.py V.ELF W.ELF: corona RGB / m (clamp 255) at 0x5ca6d0, 128-byte cave at 0x74ff80. BIN postfxW_hen, folder postfx_test_W. Not run yet.
- 2026-12-09: owner: W (glow divided by the filter multiplier) makes the screen green: yellow glow over orange scene raises G. PS2 frame (state .01 screenshot) stays warm orange. W rejected; V (no coronapost) is the best sun build. patch_coronapost.py kept but not in the chain.
- alphadual rework (2026-12-10): second pass moved to the render thread (wrap rqDrawIndexed/rqDrawNonIndexed handlers, rewind args,
  LEQUAL alpha func via 0x636abc, ENTER/LEAVE cached depth/blend). Producer-side repeat of 0x37538 was the cause of Z2..Z6 dark/red.
  Build AD (no 1080p) -> experiments\postfx_test_AD. Owner: works (2026-12-10); alphadual is now the default in the patcher. Details: PATCHES.md.

## Grass batched + PS2 brightness (2026-12-10, source before: grassdraw\grass_ps2.rs.v12)
- Owner: 1080p dropped (720p only); grass lags a lot even at 720p; PS2 grass is lighter in places, ours visibly darker.
- Colour: PS2 0x489dd4 light = nibble * 0.5 / 15 * 255 (f6 0.5, f4 15, f1 255, night balance gp+5232) = ours (8.5);
  ambient bytes gp+4916..4918 written by 0x489650 = timecycle ambient getters 0x27b350.. (0x707340.. * gp-20424) * 255
  = ours. So the formula matched; the darkness was GS_TO_PS3 = 1.0 (set 12-08 for the 2x brighter MixMods pack).
  With the PS2 textures it is 255/128 again (PS2 GS: colour 128 = 1x).
- Lag: one RpAtomic render per plant (up to 4000/frame) through the render queue. Now RwIm3D (PS3 0x69514 Transform,
  0x69684 RenderIndexedPrimitive, 0x69620 End; TempBufferVertices 0xbe6868 36-byte vertices, colour RGBA bytes +0x18,
  u +0x1c, v +0x20; TempBufferIndices 0xc06868 u16), texture = model's material 0 raster (render state 1). The models'
  16 triangles come from PS2 GRASS2_x/GRASS3_x.DFF at build time (all 8 files identical; models differ by texture).
  Same random order, sizes, wind, fade, colour. Sorted triangles drawn in groups of 8, texture by texture inside a group.
  Link script: .data.rel.ro* (LLVM merged globals) goes to .rodata.
- Build EBOOTS\EBOOT_ps2look_grassbatch_hen.BIN (720p default set) on the console with the 720p PARAM.SFO. Untested.

## Grass placement PS2 vs PS3 compared (2026-12-10)
- Owner: "procedural grass of some ground types is different on the PS2". Every step of the placement matches:
  - entity scan PS2 0x489fe0 / PS3 0x12e788: same area check (current or 13), model flag 0x200, radius 340 (115600 sq),
    full scan every 32 frames on PS2;
  - triangle add PS2 0x48acc0 -> 0x48b490 / PS3 0x12dbb8 -> 0x12d4b8: within 80 m, surface "creates plants/objects"
    from surfinfo, objects-only triangles get no plants, count_i = 0.5*|cross| * density_i (truncated), 256-tri pool;
  - PS2 plants.dat loader 0x89d2d8: density = column 17 as written (no scaling), same as patch_plants.
  - Data: SURFINFO.DAT identical; we use the PS2 PLANTS.DAT; collision surfaces 190 of 1,050,240 faces differ.
- So placement is identical; differences left are in drawing (colour fixed 12-10) or a spot-specific case.
- --mode3-single in patch_alphadual (grass one blended pass, PS2 ZMSK) -> EBOOT_ps2look_grassbatch2_hen.BIN on console.

## Grass fix 2026-12-10b (owner: fps awful, colour wrong, far grass drawn over near grass)
- Far over near: --mode3-single (no Z write for grass) taken out again -> grass back to the dual pass (pass 1 writes Z).
- Colour: imported PS2 textures checked = PS2 bands (work\grass\ps2bands, alpha already 0..255). The wrong colour was the
  vertex colour: PS2 GS = texture * colour / 128 (up to 2x); we doubled the colour and clamped at 255, so bright plants lost
  up to half and changed hue. tools\grasstex_gain.py brightens each txgrass{slot}_{uv} by 255/brightest texel (no texel
  clamp) -> work\grass\txd_gain (copy mods\mod_grass_ps2_gain), vertex gain (255/128)/that per model (grass_texgain_ps2.json,
  Model.gain in table.rs). On the console in mods/texdb/txd.
- FPS diagnostics (same set otherwise): EBOOT_ps2look_grassfix (on console), _grassdiag_nosubmit (computed, nothing sent to
  the GPU: CPU cost of our code), _grassdiag_nograss (grass drawing patch off). Untested.

## Grass atlas build 2026-12-10d (EBOOT_grassatlas_nofx, no post effects, skin kept)
- Owner tests: nosubmit = good fps, degenerate (submitted, zero size) = better but still drops -> both the Im3D submit and the
  pixels cost. Wind is not it (nosubmit computes it). Note: grass render states are z-write off, alpha func ALWAYS, so the
  alphadual wrapper never runs a second pass on grass; the "far over near" came from drawing texture by texture inside
  groups of 8 triangles.
- Now: txgrass0_0 = 128x256 atlas (column slot, row band = PS2 txgrassbig layout, bands brightened per tools\grasstex_gain.py
  --atlas) -> work\grass\txd_atlas (copy mods\mod_grass_ps2_atlas), on console mods/texdb/txd. All plants use model
  ATLAS_MODEL's raster; one stream strictly far to near (sorted triangles), flush every 113 plants (vertex buffer full),
  constant index table INDICES (no per-frame index writes), per-plant view-cone cull. Previous source grass_ps2.rs.v14.

## Grass soft 2026-12-10e (EBOOT_grasssoft_nofx on console, atlas txd unchanged)
- PS2 grass (SKYGFX-DISSECTION 1.x): TEST GEQUAL AREF 63/128, AFAIL RGB_ONLY, vertex alpha = plants.dat A (16..70 of 128):
  fragment alpha = texel * A/128 stays under the ref for almost all grass -> PS2 grass = translucent cards (12..55%) blended,
  no Z writes, drawn unsorted. Overlaps melt together because each card is faint.
- Ours had SOLIDITY 1.5 (cards up to ~80% opaque, every overlap visible) -> 1.0 (PS2). PS3 alpha test is always GREATER
  with its own ref (0x3c690), RW states 29/30 are ignored; with the test on, the alphadual wrapper drew all grass twice
  (pass 2 = texels at alpha 0, invisible). --mode3-single back on: one pass, test off, blend on.

## Grass budget 2026-12-10f (EBOOT_grassbudget_nofx on console)
- Owner: wheat field (= plants.dat CORNFIELD: our grass, cards 2-3.4 m tall, up to 1.5+ m wide) 10 fps; PS2 drops the
  farthest grass when there is a lot, and shows one plantation at a time.
- Procedural objects (procobj.dat) checked: PS2 0x510ba0 / PS3 0x3ce... same caps (pool 512, 128 defs, no slope objects
  over 200 live, 0x95 dummies) -> already identical, nothing to change.
- No count cap found in the PS2 grass CPU code (batch 48 records, flush 0x48ce10) nor obviously in VU1 (count masked 2047).
  Implemented the owner's described behaviour: triangles sorted by distance, nearest kept while sum of
  count * (SclXY + VarXY/2) * (SclZ + VarZ/2) <= BUDGET (1500 m^2 of cards), farther ones dropped (tri_cost).
  Replaces the 5 distance bands (RINGS). Source before: grass_ps2.rs.v15.
- 2026-12-11 specular (owner: remove it from objects and people): vertex programs add specAmt * DirLightDiffuseColor
  when dir light 0x2000 and skin/env map (gen.c 395-409). Skinned: pow(.,4)*0.125 (46 programs, 0.125 unique in the
  vertex text); env map: pow(.,10)*EnvMapCoefficient.x*2 (24 programs, 10.0 unique; shared by map objects AND cars).
  scripts\patch_nospeccache.py: 0.125 -> 0, 10 -> 10000 in the internal-constant defaults (118 bytes);
  mods\mod_nospec (stock base cb93a4ab) and mods\mod_nospec_fog (fog base 2aa86962). Not tested in game yet.
- 2026-12-11 car reflections: env map + shininess and specular come from the DFF materials. The mobile car pipeline
  (FUN_0012acc0 = CCustomCarEnvMapPipeline render) adds a faint reflection (shininess 0.2) to specular-only materials
  that are not white/black/interior when CarReflections (+0xe8) > 1. patch_carrefl.py: 0x12b070 ble -> b (skip).
- 2026-12-11 (owner): no reflections at all on cars, body nor chrome; remember chrome to re-enable it later.
  patch_carrefl.py now nops 0x12b0d8 (every material takes the no-env-map path). Chrome vs paint vs windows in the
  DFF (sabre.dff): paint = marker colour (60,255,0 etc., recoloured at render), chrome = white 255,255,255,255
  vehiclegeneric256, windows = alpha 128; all three use env xvehicleenv128 (EnvMap2, x0.125) intensity 0.08-0.09.
  Chrome-only later: keep the env map when the render-time material colour (r30) is R,G,B >= 240 and A = 255.
- 2026-12-11 PS2 car reflections (patch_carrefl.py v3): PS3 MobileSettings CarReflections (0x7e53c8+0xe8) = 3 from
  both quality presets (0xfa560, 0xfa8b4) -> live scene sphere-map mirror (SetReflMap 0x127e6c), faint reflection,
  x-map x0.125, colour boost. Set to 1 -> SetEnvMapTexture (0x127c78, DFF env texture, shininess x1.5 = PS2 192/128);
  also nop 0x12b1c0 and b at 0x12b1c8. Left mobile: lerp instead of additive, no spec-dot pass.

## 2026-12-11 PS2 car fx in PS3Cache.dat (patch_carfxcache.py, mods/mod_ps2carfx)
- RSX fragment microcode: words stored with 16-bit halves swapped; opcode bits 24..29 of word 0 (MOV 1, ADD 3, MAD 4,
  TEX 0x17, unit bits 17..20); dest bits 1..6, half-register bit 7; sources words 1..3 (type bits 0..1: 0 temp,
  1 input, 2 inline constant in the next 16 bytes; bit 17 negate). Vertex: vec op bits 22..26 of word 1, sca op 27..31,
  const index bits 12..21.
- Env lerp compiled as ADD t = env - cur ; MAD out = t*k + cur. ADD -> MOV t = env makes it additive (PS2 ONE/ONE pass).
- EnvTex float2 (type 0x416) = DFF env map; float3 (0x417) = scene mirror. Only float2 programs changed (13 fp, 15 vp).
- Spec: pow 10 -> 5 matches the PS2 vehiclespecdot64 disc energy (disc radius 0.70 = 44 degrees, 96/128 x specularity).
- Whole game: no SPURS / SPU imports in the EBOOT (only cellSync, cellGcmSys...): all game code runs on the PPU, the
  GPU work on the RSX. Our patches are PPU code + RSX data.

## 2026-12-11 (v2) per-pixel PS2 spec disc: patch_carfxcache.py + rsxfp.py
- PS3Cache.dat is a record stream: u32 count, u32 1, then [key][kind][size][blob][trailer u32 (none after the last)].
  The fragment ucode is the last part of the blob, so programs can grow (update total size, ucode size, instruction
  count, register count). rsxfp.py has the NV40 decoder/encoder and an interpreter (verifies edits against a formula).
- NV40 fp word0: end 0, dest 1..6, half 7, mask 9..12, input 13..16 (1 COL0, 4+n TEXCOORDn), unit 17..20, prec 22..23,
  opcode 24..29 (MOV 1 MUL 2 ADD 3 MAD 4 TEX 0x17 TXB 0x31), no_dest 30, saturate 31. Sources: type 0..1, reg 2..7,
  half 8, swizzle 9..16, neg 17; type 2 = inline constant in the next 16 bytes. Vertex: D3 bit0 last, bits 2..6 output
  register (12 = TEXCOORD5), D0 bit 30 vec_result.
- The PS2 disc is cut per pixel from an interpolated uv; here the vertex program gives cos(s) = R.L and the pixel shader
  does saturate(10 s - 6.6) x In.Effects.x (= EnvMapCoefficient).
- Not done: PS2 lightmult (spec/env dim at night); EBOOT unchanged by this step.

### PS2 car base lighting measured (2026-12-11, GS dump work\gscar\ps2.gs.zst, state resume.p2s, 07:37-07:53)
- Car body draws: tex 256x256 (vehiclegrunge), TFX=0 MODULATE, TCC=1, vertex colour bytes 28..125 (128 = 1.0), ratio of the
  darkest colour 28:26:25 = Amb_Obj 0.788:0.749:0.722 (RAM 0x70734c / frame copy 0x679c20; directional 0x679c30 = 0.996).
  So the PS2 maps the light FLOAT to byte x128 (not x255): effective brightness = the float light, no extra x2 and no 1.5.
  The PS3 multiplies Amb_Obj and directional by 1.5 (0x60c3e8) -> cars 1.5x brighter than the PS2 before the saturate.
  => patch_carlight.py K = 2/3 (variant A, experiments\carlight_test_a). Not yet judged in game.
- Env pass: tex 128x128 additive (ALPHA 0x7f00000068), constant colour 9 (= 192/128*shininess 0.08*lightmult ~0.5-0.6);
  spec pass: tex 256x256 additive, colours 0..10. lightmult ~0.5-0.6 here = the car Mult (SetFxEnvMapLightMult), which the
  PS3 cache programs ignore (night/shade dimming of reflections still to do).

### Weather (2026-12-11, weather_test_1, untested)
- PS2 RenderEffects calls CWaterLevel::RenderWaterFog, CClouds::MovingFogRender, CClouds::VolumetricCloudsRender after
  CWaterCannons::Render; mobile dropped them. PS3: RenderWaterFog 0x5c1620, MovingFogRender 0x5c93f8,
  VolumetricCloudsRender 0x5c8490 (no callers), CWaterCannons::Render 0x604510 (bl at 0x344fac). patch_weatherfx.py.
- Rain grain: PS2 0x515fc8 (counter gp+5772, Grain 0x51aee0 (strength, 1), CamNoRain 0x3078f0, PlayerNoRain 0x307900,
  UnderWaterness gp+3168, currArea gp+1912, TheCamera 0x6ff090, z <= 900). PS3 counter 0x7c9d24, remnant at 0x5e6670,
  CamNoRain 0x609ffc, PlayerNoRain 0x60a020, UnderWaterness 0xc09754, currArea 0xa66068, TheCamera 0xa5eac0 (matrix
  ptr +0x14). patch_raingrain.py (needs patch_grain.py).
- PS2 RenderRainStreaks 0x2beb20 = mobile 0x607228 (same start). PS2 RenderReflections 0x297f10 called between
  RenderRoads 0x26f9b0 and RenderEverythingBarRoads 0x26fb60, same as PS3 0x5cabd0 (IDE road flags equal PS2).
- Reference: refs\gta-sa-ps2-recompiled (src/game/sa_addr.h names PS2 functions, but for SLUS 1.03: addresses differ).
- Distance fog: every PS3Cache.dat edit must end with patch_fogcache.py (PS3 clamps fog at 0.90). Car cache v5 lacked
  it; v6 = v5 + fogcache (mods\mod_ps2carfx\PS3Cache.dat.v6, sha1 228f49d2).
- Wet road reflections checked: lamppost 2dfx lights REFL=1 on PS2 and PS3, CWeather::WetRoads written at 0x606308
  with the PS2 rule (rainy types 8, 16), RenderReflections 0x5cabd0 = Android code, called at 0x344cb4 unless
  0xbe67f8 == 3. Cause of the owner not seeing them: unknown.

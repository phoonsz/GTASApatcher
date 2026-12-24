# Handover for agents and contributors

Read this before changing anything. Portuguese or English: answer the owner in the language they wrote in.

## Goal and core rule

GTA San Andreas PS3 (BLUS31584) behaving and looking like the PS2 (SLUS_209.46), by EBOOT patches plus files in
`USRDIR/mods`. **Replicate the PS2 code literally to get the same result: no approximations, no tuning by eye.** The
reference is the PS2 (emulator), not the PC.

## The owner's rules (do not break them)

- A patch is "working" only when the owner says so after testing it. Publish only what the owner approved. A patch that
  is not confirmed has `"release": false` in its JSON.
- Never publish game files, game artwork, game data, decompiled or disassembled game code, signing tools, keys,
  `gtatool` or any other program the owner did not authorise, local paths or personal data. Run
  `python tools/check_repo.py` before every commit: it must print `0 problem(s)`.
- Do not rewrite published history without the owner's yes.
- Console (real PS3): upload only when asked. Never delete game archives or the EBOOT on the console.
- Do not install packages or run third-party code without asking. Never change input files; keep earlier versions.
- The owner launches the emulator and judges pictures.
- Every address you find is written down (`docs/ADDRESSES.md`, or the patch script's docstring) with how you found it.

## What is in this repository

| Path | What |
|---|---|
| `patches/*.json` | one patch each (list in `patches/README.md`): id, version, texts (`good`, `bad`, `contribute`, `pt`), `tab`, `scripts`, `args`, `needs`, `conflicts`, `rank`, `order`, `addresses`, `release`, and `replaces`, `options`, `recipe`... (class `Patch` in `app/engine.py`) |
| `patches/ghidra/scripts/` | the patch scripts (`IN.ELF OUT.ELF`), `cavelib.py` (code slots), `spubuild.py`, `gamedata.py` |
| `patches/ghidra/grassdraw/` | PS2 grass renderer: `grass_ps2.rs` (PPU), `spu/grass_spu.c` (SPU) |
| `patches/steps/` | the game folder steps (what makes the files in `USRDIR/mods`): `gamesteps.py`, `grassmods.py`; downloaded and SHA-1 checked like the scripts |
| `patches/layout.json` | tabs, groups, statuses and folders of the window (format: `app/layout.py`) |
| `patches/toolcache/` | recorded compiler output, so users build without compilers |
| `patches/frozen/` | recorded result of the grass patches with all game data blanked |
| `patches/slots.json`, `patches/manifest.json` | fixed code address per script; files and SHA-1 the program downloads |
| `app/` | SA_Patcher: `app.pyw` (window), `engine.py` (build, sign, install, update), `steploader.py` (checks and loads `patches/steps`; describes the step API), `layout.py`, `strings.py`, `art.py`, `toolcache.py` |
| `docs/` | tutorial, `ADDRESSES.md`, `research/` (names, notes, address index) |

## How a build works

1. `engine.py` takes the user's original EBOOT (chosen, or the game folder's `EBOOT.BIN.bak` / `EBOOT.BIN`), decrypts
   it with the user's `scetool.exe`, and checks SHA-1 `bc1f89226bcab22d4bef2277de918e53b55e2b7f`.
2. Scripts of the chosen patches run in `order`, each with its code at the fixed address in `slots.json`.
3. Signs (key revision 0A, firmware 3.55, capability flags `...3B...`: the settings that boot on PS3HEN), checks by
   decrypting again, saves `EBOOTs/<name>/`, and optionally replaces the game folder's `EBOOT.BIN` (original kept as
   `.bak`), sets `PARAM.SFO` APP_VER 99.99 (no update prompt) and writes the grass files into `mods`.

## Adding patches without a new program

From SA_Patcher 3.12.0 the program only runs what comes in `patches/`. Every field of a patch JSON is described at the class
`Patch` in `app/engine.py`; `python tools/check_patches.py` checks all of this.

**The info buttons of Game folders** show which patches use a folder and what they read there. This comes from the patches:
`"files": {"ps2": ["DATA/X.DAT"]}` in the JSON, or `STEP_FILES` in `patches/steps/gamesteps.py` for what a step reads. A folder
that is only there, and not in `"folders"` (or `STEP_NEEDS`), is shown as optional.

**Files for the game folder.** When reading a file, running GTASAtool and writing the result is enough, a recipe in the JSON does
it without code: `"steps": ["recipe"]`, `"folders": ["ps2", "gtatool"]` and

```
"recipe": [
  {"fetch": "texdb/menu/menu.txt"},
  {"run": ["txd", "export", "@ps2/MODELS/HUD.TXD", "@work/hud"]},
  {"put": "texdb/menu/menu.txt", "from": "@work/new/menu.txt"},
  {"put_folder": "texdb/menu", "from": "@work/new"}]
```

Allowed commands and paths: "recipes" in `patches/steps/gamesteps.py`. Anything more is a step, in the same file:

1. write `def mystep(s)`: `s.fetch(rel)` copies a game file (mods first, then the archives) and returns its path,
   `s.put(rel, path)` or `s.put(rel, data=...)` writes a mods file, `s.script(name, in, out, ...)` runs a script of
   `patches/ghidra/scripts`, `s.run(...)` runs GTASAtool, `s.ctx` has everything else;
2. add `"mystep"` to `ORDER` (where it runs) and to `STEP_NEEDS` (the user's folders it needs), its texts to `TEXTS`;
3. put `"steps": ["mystep"]` in the patch's JSON.

What a step may use (`STEP_API` 1: the fields of `ctx` and the Python modules that are always in the program) is at the top of
`app/steploader.py`.

**Merging or renaming patches.** `"replaces": ["old_id"]` in the new JSON, and delete the old JSON. List every earlier id too (what
the old one itself replaced): users who skipped a version still have it. The new patch is on when one of the old ones was on.

**What the user chooses.** `"options"` in the JSON: a choice, an on/off or a text, shown on the patch's card while the patch is on (`note`, `note_pt`: a line below it). The value goes to a script
as `"@OPT:<id>"` in `args`, and to a step in `s.ctx.options`.

**The window.** `patches/layout.json`: order and names (English, Portuguese) of tabs and groups, statuses, and further folders the user
can pick. The format is at the top of `app/layout.py`. A patch goes under the group its JSON names.

**When a patch does need a newer program**, put `"min_app": "3.13.0"` in its JSON: older programs leave out only that patch and say
so. That is needed for: a new kind of option or window part, a new `@NAME` in `args`, a new field of `ctx` or Python module for
steps (then also raise `API` in `app/steploader.py` and `STEP_API` in `gamesteps.py`, which holds back the whole set), a change of
how the EBOOT is built or signed, of the update itself, or a GTASAtool command that writes outside its output.

A file of `patches/` is used only when its SHA-1 is the one in `patches/manifest.json`, so a changed file must go through `publish`.

## Facts that cost time to learn

- File offset = virtual address - 0x10000 (text). TOC `r2` = 0x7855e8. Our code goes in a new R+X segment at
  0xC30000; conditional branches from there cannot reach the game's text (16-bit range).
- `patch_modsmem.py` (mods folder, loaded into RAM) is the base of everything that needs files in `mods`. Paths in
  `mods` keep the archives' original upper/lower case; the console's file system is case-sensitive.
- Game files are in zip-compatible `.obb` / `.zip` archives. Data that a script needs from the game is read from the
  user's files at build time (`gamedata.py`), never stored in the repository.
- RPCS3 does not show GPU hangs: a build can run there and freeze the console. Tiled memory heights must be multiples
  of 32 rows (`patch_gputile.py`). The PS2 grass writes depth where pixel alpha >= 63.
- The grass needs three things together: the EBOOT patch, `mods/texdb/gta3.img` + `procobj.ide` (ten PS2 models in
  unused slots, ids 806 855 818 819 821 822 823 824 826 827) and the atlas texture `txgrass0_0` (128x256).
  `patches/steps/grassmods.py` makes the files; its output was compared with the approved set (same models and texture pixels).
- A change to a code size can move a patch out of its slot; moving slots invalidates the frozen grass records.
- A new edit of `PS3Cache.dat` (shaders) must be followed by the fog fix, or far objects show through storms.

## Maintainer workflow

Sources live in a private work folder: `patcher/patches/*.json` (texts from `patcher/texts.py`), `ghidra/scripts`,
`patcher_app/`. From `patcher_app`:

```
python prepare.py sync       # copy patches and steps into the local program folder
python prepare.py record     # compile and record; every combination must replay identically
python prepare.py addresses  # list the patched addresses per patch
python engine.py build NAME id1,id2,...
python prepare.py publish    # assemble this repository (then tools/check_repo.py, commit, push)
python prepare.py exe        # SA_Patcher.exe (never includes the resigner or gtatool)
```

In this repository `tools/prepare.py` is a copy of that tool (it expects the private work layout). Anyone can build
the program with `python tools/build_exe.py`. A release is a tag `vX.Y.Z` (= `APP_VERSION` in `app/engine.py`) with the exe
attached; make one only when the owner asks.

`docs/research` is generated by `patcher/research.py`; `patches/frozen/` needs rustc (target powerpc64-unknown-linux-gnu) and
a Cell SPU GCC to be made again.

## Layout note

SA_Patcher 3.1.1 and later download from `patches/`. The `manifest.json` in the top folder only tells 3.1.0 to get the
new program; `publish` writes it.

## Status (2026-12-17, SA_Patcher 3.5.0 + patch update)

- 2026-12-17 (patches only, program still 3.5.0): `uvanimbld` 1.0.0 (UV animations on buildings: both building
  pipelines set the material's UV matrix like the MatFX draw; texture-matrix copies of the vertex programs in
  mods/PS3Cache.dat, step `uvcache`; 0x2bf6c stores the matrix in the layout the shaders read, the game's packed
  3x3 upload had made every UV animation a stretched stripe). Tested by the owner in RPCS3. Removed: `alphamode3`
  (replaced by `alphadual`) and `mapcache` (crashed at the end of loading with the PS2 map on a console; GTASAtool's
  CINFO.BIN replaces it).
- New in 3.5.0: `ps2bld` 1.0.0 (PS2 building light: the PS2 formula in the game's own shader system, extra shaders
  in mods/PS3Cache.dat, step `bldcache`). Tested by the owner in RPCS3 with the PS2 map; all UV animations were
  frozen in that test. `ps2map` 1.2.0 needs GTASAtool 1.3.0 (building pipeline marker, DECISIONS 125 there).
- Confirmed by the owner on the console: the PS2 grass set (`plants`, `grassdraw`, `grassmem`, `gputile`, 30 fps,
  "99 % done"), the mods folder loader, the custom skin, PS2 film grain.
- New in 3.3.0: `ps2map` (the whole PS2 map from the user's PS2 game, built by GTASAtool 1.2.0 `game build` with the
  list option `whole-map`; needs `minfo`, `modsmem`). Tested by the owner in RPCS3 ("loaded and looks
  fine"); on a console it loads with GTASAtool's CINFO.BIN.
- Published but not all confirmed one by one; the SA_Patcher 3.x program itself has not been tried on a console.
- EBOOT.BIN is decrypted and signed only by the user's own scetool (`resigner\`); the program has no decryptor.
- Open: with one grass card right in front of the camera, distant grass can seem in front of the ground next to it;
  wet-road light reflections not found.
- GTASAtool (called gtatool in the code here) is public: https://github.com/phoonsz/GTASAtool (its own repository; not copied here).

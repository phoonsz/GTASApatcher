# Classic (PC-style list) menu on the PS3 EBOOT — shelved notes

Status: **shelved 2026-12-06** (owner: the PS2 game never had this menu, so it is not worth finishing). Last build: `EBOOT_ps2menu41`
(44 = same + Rockstar-logo skip). The original mobile flow was restored with `EBOOT_grass9`. Everything below was found with TTY hooks
and RPCS3, not guessed. Script: `scripts/patch_ps2menu.py` (backups `.bak28`..`.bak41`, archived copies in `scripts/ps2menu_archive/`).

Build / install: `NOEPI=1 NOTIMER=1 python -I patch_ps2menu.py ../../builds/elf/EBOOT_grass9.ELF ../../builds/elf/EBOOT_ps2menuN.ELF`, then `bash ps3inst.sh N`
(resigner option 2). Env switches: NOLAYOUT, NODELEGATE, NOGATE, NOHANDLERS, NOMOB, KEEPLOGO, EXP=A/C (diagnostics), HOOKS=0x..,0x.. (TTY trace).

## How the PS3 build is laid out
- ELF PPC64 BE; file offset = VA - 0x10000; TOC r2 = 0x7855e8. The patch needs free space: code cave 0x74D000.. (main routine),
  hooks 0x74E000, input gate 0x74F000, New Game stub 0x74FA00, Back stub 0x74FB00, setting remap 0x74FC00 (+ control scheme stub).
  The segment size field (phdr at +0x60/+0x68) must be raised to cover the caves.
- Two menu systems live in the binary: the **mobile menu** (object 0x7e5274, screen stack count 0x7e5298, array 0x7e529c, update
  FUN_000f46b0, draw FUN_000f3be8) and the old **CMenuManager** (FrontEndMenuManager 0xa9ba00; +0x38 cursor, +0x3d, +0x120 textures
  loaded, +0x121 page; Process 0x392dd0, DrawFrontEnd 0x3972f0, DrawBackground 0x396c20, DrawStandardMenus 0x393b88,
  ProcessMenuOptions 0x398660, SwitchToNewScreen 0x39257c, DrawControllerSetupScreen 0x39ceb0). The patch calls the classic one from
  the 3 call sites of the mobile draw and keeps the mobile one alive underneath (New Game needs its update).

## Page table (data, no code needed for layout work)
- Pages at 0x7bd95c, 226 bytes each: name 8, prev u8, start u8, then 12 entries x 18 bytes.
- Entry: action u8, name 8 (text key), +9 flags (0x0e button, 0x0f setting row, 0x0d, 0x0c list), +10 target page, +12 x s16 BE,
  +14 y s16 BE (640x448 space), +16 align (1 left + value on the right, 3 centred). x = y = 0 -> placed below the previous entry.
- Pages: 34 main, 33 options, 37 controller, 3 audio, 4 display, 42 pause, 1 game (New/Load/Delete/Save), 9/10/16 load/delete/save.
- Helpers in the script: entries / set_entries / remove / insert / row. Removing keeps column spacing.
- Mobile-setting rows (actions 71..82) are drawn by `FUN_0068ef30(action-71)` from the table at 0x7e53c8 (32 bytes x 36; +8 value,
  +16 min, +20 max, +28 type 0 list / 1 slider) and toggled at 0x39cd94. Settings outside 71..82 are reachable by remapping the
  `addic rX,rY,-71` at 0x3956d4 and 0x39cd94 (done for Vibration=29, Invert Look=15, Control Scheme=34 using spare actions 71/74/75).
  Actions 72/73 are sliders and never reach those paths. A slider action in a list page crashes (0x3956e0) - Options->Game page removed.

## Things that had to be fixed to make it usable
1. **Mobile input under the classic menu**: the five button queries FUN_000de9b4/dec1c/deca0/deda8/dee2c (Start = dec1c(0x11)) are
   gated to return 0 while the classic menu drew within the last 100 ms (stamp 0x7c0028 vs timer 0xa77e0c). Mobile load-screen handlers
   0x66BB30/0x66B974 (+0xEEFB4, 0xF6228) are `blr`ed.
2. **Legal screen** (mobile vtable 0x73c07c) must auto-dismiss (0x676E88 -> b 0x676F0C) or `StartGameSlot(9)` fails.
3. **New Game** = mobile callback FUN_00674000 (called from site 0x398C6C). `StartGameSlot(9)` loads the autosave and fails at the title.
4. **Back** entry only stored a byte; stub at 0x399030 calls SwitchToNewScreen(menu,-2).
5. **Pause**: Resume = CGame__ResumeSavedGame 0x674cc8; Start closes the pause via ungated dec1c(0x11); Map/Stats/Brief open the mobile
   screens (map flag 0x7e52e5, StatsScreen 0x66ee98, briefs 0x66e9e0) and the cave delegates draw+input to the mobile menu while open.
6. 8 save rows (last two cloud slots) trimmed on pages 9/10/16.

## Pad findings (independent of the menu, still true)
- Cheats read CControllerState shoulders. FUN_00629a70 packs the pad into bits 0x10 L1, 0x20 R1, 0x40 L2, 0x80 R2 but the PC joystick
  code FUN_0032d664 reads buttons 5-8 as L2,R2,L1,R1, so L1/L2 and R1/R2 were swapped (cheats wrong). Fix: swap the immediates at
  0x629c5c(32->128), 0x629c88(16->64), 0x629d68(16->64), 0x629d7c(32->128), 0x629df4(64->16), 0x629e04(128->32). Verified: the jetpack
  cheat (Left Right L1 L2 R1 R2 Up Down Left Right) works.
- Gameplay mapping tables (CHID, 100 entries): FUN_000e5a78 "Standard"; FUN_000e4e80 / FUN_000e6670 "Original"/Xbox (R2 accelerate->Cross,
  L2 brake->Square, L1 grab/phone). Choice = setting 34 (value at 0x7e5810), applied only when the HID object is created
  (CHID::CheckForInputChange 0xdddcc) - the patch recreated it after the toggle (stub at 0x39cdc8). PS2 "Setup 1-4" (FEC_CF1..4) are not in
  the PS3 code; they would be new tables built from the PS2 executable (ps2/SLUS_209.46, page table 0x501e40, dump in ..\notes\ps2_menu_pages.txt).
- Rockstar logo: FUN_00628398 state 1 plays movies/Logo.bik; nop the bl at 0x628444 to skip (state 2 setup still runs).

## Open visual issue when it was shelved
Entries below about y>410px (Quit, Save Game, Back) draw brighter than the ones above (Start, Options, Load, Delete, rows). Diagnostic
EXP=A (reorder) showed the brightness follows screen position, not the entry. Cause not found in DrawStandardMenus colour code
(unselected 0x4a5a6b, selected 0xaccbf1); unexplained.

## PS2 menu (for reference)
PS2 has no list menu: it is a tab UI (FEH_STA/MAP/LOA/BRI/DIS/GAL/CON/AUD, 4 orders at 0x5668d0). The controller page (24 FEH_CON) is
Configuration (FEC_CDP), Vibration (FEC_VIB), Invert Look (FEC_ILU).

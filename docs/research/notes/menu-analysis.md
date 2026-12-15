# PS3 EBOOT: how the menu works, and what a PS2-style menu needs (2026-12-06)

Question from the owner: can the PS2 menu and controls be ported to the PS3 game? Analysis only so far; no game file and
no EBOOT was changed. (EBOOT.ELF: PPC64 BE, code file offset = address - 0x10000, TOC r2 = 0x7855e8.)

## What the PS3 runs today
- The PS3 menu is the **mobile (Android) menu**: classes MainMenuScreen (ctor 0x661f44, OnSettings 0x675464), MenuScreen,
  MobileMenu (Load 0xf2858, InitForRetry 0xf3ae8). Its manager object is at 0x7e5274; the frame function 0x345778 draws it
  when 0x7e5298 / 0x7e52a0 are non-zero (game rendering is skipped then). Entries are built in code as pairs
  (icon texture, text key): menu_mainplay/FEP_STG, menu_mainresume/FEP_RES, menu_mainsettings/FEP_OPT,
  menu_mainstats/FEH_STA, menu_mainbriefs/FEH_BRI, menu_maindisplay/FEO_DIS, menu_mainaudio/FEO_AUD, ... (strings near
  0x73bf00..0x73c100). Backgrounds are texdb\menu: mobilesc0-6, menu_main1-4, menu_char0-8, menu_bg*.
- The **classic CMenuManager** (PC/PS2 code) is also in the EBOOT, object FrontEndMenuManager = 0xa9ba00 (+0x121 = current
  page). It is NOT the main menu: Process 0x392dd0, DrawStandardMenus 0x393b88, DrawBackground 0x396c20, DrawFrontEnd
  0x3972f0 and LoadAllTextures 0x3973f8 have no direct callers and no TOC slot holds their descriptors (tools\callsin.py,
  tools\tocrefs.py). Only helpers are called from outside: 0x39362c (set text/message), 0x392ee0, 0x3920a0 (UnloadTextures,
  from game init 0x341c2c), 0x397798, 0x399260, 0x392e40/88 (StretchY/X). Save/load result pages (FES_DEL, FET_LG, FET_SG,
  FES_CMP...) are still driven by 0x39292c.
- The page table of the classic menu IS present but cut down, like on Android: at 0x7bd900.. it has the pages Stats
  (FEP_STA: FES_PLA, FES_MON, FES_WEA, FES_CRI, FES_GAN, FES_ACH, FES_MIS, FES_MSC), Load (FEH_LOA: FES_NGA, FES_LOA, FES_DEL),
  Brief (FEH_BRI). The Android 1.08 lib has the same text keys (FEE_ none in either; FEC_ 108 vs 109). The pages of the PS2
  menu (Map, Options, Display/Audio setup, Controller setup, Language, Radio, Game, Quit, mission pack...) are not there.
- Game loop: 0x342150 (frame/reinit), 0x341c2c (game init incl. UnloadTextures(FrontEndMenuManager)).

## PS2 side (ps2\ , SLUS_209.46, not yet opened in Ghidra)
- Menu art: MODELS\FRONTEN1.TXD (arrow, CONTROLLER_PS2, 11 radio logos), FRONTEN2.TXD (back2..back8, map), FRONTEN3.TXD
  (back8_top, back8_right), PS2BTNS.TXD (cross, circle, square, triangle, L1/L2/L3, R1/R2/R3, arrows) and FONTS.TXD.
  Exported PNGs: scratchpad ps2menu\ (re-export: `gtatool txd export ps2\MODELS\X.TXD OUT`).
- Text: TEXT\AMERICAN.GXT is 8-bit (version 4, 8 bits); the PS3 GXT is 16-bit (04 00 10 00). The PS2 FE_* keys would have to
  be re-encoded for the PS3 file; the PS3 file already holds the keys the mobile menu uses.

## What a PS2-style menu on the PS3 would take (stages)
1. Make the classic path run: a hook where the frame function (0x345778) / pad start press opens the mobile menu would call
   FrontEndMenuManager.Process + DrawFrontEnd instead, with its textures (LoadAllTextures 0x3973f8 expects fronten1/2/3 TXDs
   through the TXD store; PS3 loads textures from texdb, so the PS2 art has to go into texdb\menu or loose TXDs).
2. Rebuild the missing pages as data (page + entry layout of the PS2 SLUS table, read from the PS2 ELF) in the free space
   after the code segment (file 0x7390d0..0x740000), as the Miku/grass patches do (scripts\patch_*.py).
3. PS2 button icons: PS2BTNS.TXD into the texdb used for help text ("BTN" tokens near 0x73c248).
4. Controls: CControllerConfigManager 0x32b860.. holds the action->button tables; the PS2 default scheme would be copied
   from the SLUS table once both tables are located (not done).
Risk: every step needs an RPCS3 run by the owner; there is no way to test the drawing from here.

## Tools added (scripts\tools)
- `tocrefs.py EBOOT.ELF ADDR...` users of a descriptor / data address through the TOC.
- `callsin.py EBOOT.ELF LO HI` direct calls into a range from outside it.
- Ghidra project path for headless runs must be absolute (`<home>/Documents/gtasas/ghidra`; a leading `.` fails).

## Test setup on this PC (2026-12-06, RPCS3 run by Claude with the owner's OK)
- RPCS3: <home>/Downloads\Compressed\rpcs3-v0.0.43-20663-0ca5eb0e_win64_msvc\rpcs3.exe; the game BLUS31584 is the folder
  gtasas\ps3. Boot straight: `rpcs3.exe "C:\...\gtasas\ps3\PS3_GAME\USRDIR\EBOOT.BIN"`. Resigner: Downloads\TrueAncestor_SELF_Resigner_v1.98\resigner.exe
  (interactive; not driven yet).
- No XInput pad was connected ("PLEASE RECONNECT WIRELESS CONTROLLER"). Keyboard config saved as
  config\input_configs\global\Default.yml.keyboard-claude (WASD stick, IJKL right stick, arrows, Z=Cross X=Circle C=Square
  V=Triangle, Q/E=L1/R1, 1/3=L2/R2, Return=Start, Tab=Select). The owner's XInput file was put back as Default.yml.
- The shader mode "Async Recompiler with Shader Interpreter" precompiles 6650 variants on a fresh cache (hours). With
  "Async Recompiler (multi-threaded)" the game reaches the menu in about 2 minutes (config.yml.nointerp-claude; the
  owner's config.yml was restored, original kept as config.yml.orig-claude).
- Alt+Enter toggles full screen. The game's Cross (Z) confirms; the computer-use screenshot of a full-screen Vulkan window can be a
  stale frame: a PowerShell CopyFromScreen capture showed the real screen.
- Seen on screen: main menu = mobile icon menu ("Start Game", "Settings" gear), Settings > "Redefine Controls" page (mobile list:
  Control Scheme STANDARD, Invert Look, X/Y Sensitivity, Auto Climb, Restore Defaults). Confirms the mobile menu is live.

## Experiment 1/2: the classic menu runs on the PS3 (2026-12-06, owner chose "faithful to PS2")
- Page table decoded (scripts\tools\menutable.py): 226-byte pages at 0x7bd95c, 18-byte entries, as the PC game. It is complete:
  0 Stats, 1 Load, 2 Brief, 3 Audio, 4 Display, 5 Map, 6.. new game / save / load dialogs, 26 radio, 27 advanced display,
  28 Language, 33 Options, 34 Main menu (FEM_MM), 35 Quit, 36 Game (mobile entries MOB_*), 37 Controller setup (FET_CTL),
  38 Redefine, 39, 40 Mouse, 41 Joypad, 42 Pause (FET_PAU), 45..49. Mobile-only actions: 74-86 (MOB_*, FEH_SHP, FEH_SC, rate).
- Process 0x392dd0 = ProcessStreaming(0x392c18) + UserInput(0x39b2e0) + ProcessFileActions(0x39292c): the real classic Process.
- scripts\patch_ps2menu.py (IN OUT): the three calls of the mobile menu draw (0xf3be8 at 0x345250, 0x345c60, 0x345efc) go to a
  routine at 0x74d000: first time LoadAllTextures(0x3973f8) + page 34, then CPad::UpdatePads(0x349bb8), Process, DrawFrontEnd
  (0x3972f0), with FrontEndMenuManager = 0xa9ba00. The two calls of 0x341a38 inside LoadAllTextures (tidy-up over pools that
  do not exist yet; crash at 0x341a50, DAT_007bcf34 == NULL) became `li r3,0`.
- Result on RPCS3 (EBOOTS\EBOOT_ps2menu1.BIN / ps2menu2.BIN, built from EBOOT_grass9.ELF): the classic "Main Menu" is drawn with
  the PS3 GXT texts (START GAME, OPTIONS, SHOP ROCKSTAR, SOCIAL CLUB, QUIT GAME, v1.01), 60 FPS, no crash. Not working yet:
  keyboard (Down) and the emulated mouse (click on OPTIONS) did not change the selection; no backgrounds (the PS3 has no
  FRONTEN1/2/3 art; empty loose models\fronten1/2/_pc.txd were added in USRDIR only so the load does not fail).
- Next: find which input the classic UserInput really reads (CPad 0x3489e0 offsets +0x10/+0x12 dpad, +0x20/+0x50 cross; keys
  0x4f/0x50; mouse +0x80/+0x84 filled from 0xa8/0xa4), feed it from the PS3 pad; put the PS2 art into texdb (texdb import-txd of
  ps2\MODELS\FRONTEN*.TXD, names back2..8, map, radio_*, arrow); enter page 42 on Start in game; port PS2BTNS icons;
  controller page 37/38 + CControllerConfigManager tables.
- Testing notes: ps3test.sh ELF LABEL SECONDS signs (resigner option 2, NON-DRM) + installs + restarts RPCS3 + captures. Do not use
  `sleep` over ~60 s in Bash (blocked); use the computer-use wait. The installed EBOOT.BIN was put back to grass9
  (EBOOTS\EBOOT_grass9_installed.BIN); the experiments are EBOOTS\EBOOT_ps2menu*.BIN. ELF copies in the resigner folder restored.

## Experiment 5 (2026-12-06): the classic menu is driven by the PS3 pad and navigates
- ps2menu3 dropped the extra CPad::UpdatePads call (the frame already updates the pad once; a second call erases the "just pressed" edge).
- ps2menu4/5 add a TTY probe (only while pad0 Down != 0): "MENU dn= od= cur= pg= mm=" = CPad(0xa6657c)+0x12 new / +0x42 old, FrontEnd
  +0x38 entry, +0x121 page, +0x7c mouse mode. First probe crashed: it clobbered r13 (thread pointer) and r14-r16 (non-volatile). Use only
  r3-r12 in cave code. Log: RPCS3 log\TTY.log.
- Result: Down => dn=00FF, cur 0 -> 1; Cross (Z) on OPTIONS opened page 33 "Options" (GAME, CONTROLLER SETUP, AUDIO SETUP,
  DISPLAY SETUP, LANGUAGE, BACK) drawn by the classic code with PS3 texts. EBOOTS\EBOOT_ps2menu5.BIN holds it.
- Seen: the selected entry's highlight is not visible (SOCIAL CLUB is always the brightest line, an action-85 entry); no backgrounds,
  no radio/arrow art; START GAME was not tried (it would start the game through classic code, untested).
- RPCS3 test config (owner's originals restored afterwards): config\input_configs\global\Default.yml.keyboard-claude, config\config.yml.nointerp-claude
  (also "Start games in fullscreen mode: false"; do NOT press Alt+Enter, the owner does not want fullscreen).
- To try it: copy gtasas\EBOOTS\EBOOT_ps2menu5.BIN over gtasas\ps3\PS3_GAME\USRDIR\EBOOT.BIN (grass9 is EBOOT_grass9_installed.BIN).

## Experiment 6 — highlight fixed (EBOOT_ps2menu6.ELF / EBOOTS\EBOOT_ps2menu6.BIN)
- Why entries looked dim: DrawStandardMenus (0x393b88) paints the selected entry light blue (0xac,0xcb,0xf1) only when
  `fm+0x3d != 0`; otherwise every entry is (0x4a,0x5a,0x6b). On the PS3 only the mobile code writes +0x3d (part_008.c), so the
  classic menu never had it set. The cave routine now does `li r0,1; stb r0,0x3d(r31)` before ProcessMenuOptions and DrawFrontEnd.
- Input: classic code reads CPad (pad0 0xa6657c, dpad new/old state) — Down/Up move `fm+0x38`, Cross enters. Tested on RPCS3:
  START GAME is highlighted with the PS2 star cursor and Down moves it to OPTIONS.
- Still open: START GAME flow, pause menu (page 42), controller pages, PS2 art in texdb.
- Test setup restored afterwards (owner configs, EBOOT.BIN = grass9, captures deleted).

## Experiment 7 — START GAME flow (static analysis; EBOOT_ps2menu7.ELF built, NOT tested yet)
- Main menu (page 34): START GAME -> page 1 (New Game / Load / Delete / Save) -> New Game = action 10 (FUN_00399464): scans
  MPACK//MPACK%d//MPACK.DAT; none found -> page 6 "are you sure" (FEM_YES action 14), else page 7 (mission pack list).
- Action 14 ("YES") at 0x398c6c only does `DAT_00a66060 = 0` (menu flag). The mobile menu instead calls FUN_00674cc8 after
  `DAT_00788e24 = 8` (slot 8 = new game): it checks 0x4161a8(slot,1), then 0x0f5d0c(slot) sets DAT_007e52c8 = slot,
  DAT_007e52c5 = 1 (start request) and DAT_00a66060 = 0, resets pools (0xed860, 0xf6070).
- Patch: 0x398c6c `lis/li/stb` -> `bl 0x74d400; nop; nop`; the routine at 0x74d400 stores 8 into 0x788e24 and calls 0x674cc8.
  The classic load path (0x39292c, action 12) already does 0x4161a8 + DAT_007e52c5 = 1 itself.
- Pause (page 42, Start in game) and controller pages: not hooked yet.

## Experiments 7-10 — New Game, pause (tested on RPCS3, 2026-12-06; best build EBOOT_ps2menu10.ELF = EBOOTS\EBOOT_ps2menu10.BIN)
- Exp 7 (slot 8 + FUN_00674cc8): YES did nothing (slot 8 = "menu_mainresume", needs a saved game).
- Exp 8 (call FUN_000eefb4, the mobile "are you sure" callback): crash, access violation reading 0x8 inside FUN_00595664 (called by the
  re-init FUN_002138b8): the pool pointer DAT_007bcf30 is NULL at the title (first labelled "ped pool"; corrected: item size 0xa28 = Android CPools::GetVehicle, so it is the VEHICLE pool; the ped pool is 7bcf2c).
- Exp 9 (call FUN_000f5d0c(9) only: 0x4161a8(9,1), DAT_007e52c8 = 9, DAT_007e52c5 = 1, DAT_00a66060 = 0): WORKS — opening cutscene
  plays, Cross skips it, CJ in Grove Street with HUD. Whole path PS2 menu -> START GAME -> NEW GAME -> YES -> game confirmed.
- Exp 10 (vehicle pool DAT_007bcf30 exists => page 34 becomes 42): Start in game shows the classic "Pause Menu" (Resume, Start new game, Map, Brief,
  Options, Save game, Shop Rockstar, Social Club, Quit game); RESUME returns to the game. Known gaps: after leaving through Options the
  menu reopens on the last page, not on 42 (only page 34 is redirected); Controller Setup shows the mobile touch options
  (Configuration TOUCH, Touch layout, Touch steering, Redefine controls, Change button position, Mouse settings) — the PS2 controller
  pages (37-41) and CControllerConfigManager defaults are the next step.
- RPCS3 screenshots lag behind the keys by a few seconds; wait before judging a state.

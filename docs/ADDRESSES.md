# Known addresses, PS3 EBOOT (BLUS31584) / Endereços conhecidos

Addresses are virtual addresses in the decrypted original EBOOT.ELF (SHA-1 `bc1f89226bcab22d4bef2277de918e53b55e2b7f`),
free to use in any decompilation project. Names follow the public Android decompilation; "?" means inferred.
See also `research/address-index.tsv` (every address cited anywhere in this work), `research/names/` (function and
global names with how each was identified) and `research/notes/`.

File offset = VA - 0x10000 (text). TOC r2 = 0x7855e8. Data segment ends 0xc271a0; patcher code segment 0xC30000
(slots in `SA_Patcher\patches\slots.json`). Free text gap 0x7390d0..0x740000 (legacy builds). Names follow the
Android source; "?" = inferred. Detail and history: `gtasas\ghidra\README.md`, `PATCHES.md`, `SKYGFX-DISSECTION.md`,
the docstring of each `scripts\patch_*.py`. Add every new find here with the patch or note that showed it.

## Input / controls
- CHID::CheckForInputChange 0xdddcc; control-scheme setting 0x7e5810 (1 classic "ButtonsPS3" table FUN_000e4e80,
  0 standard FUN_000e5a78, table entry = FUN_000e0730(this, button, mapping)); six readers `lwz r3,0x448(r3)`
  0xdde48 0xde6c4 0xdf1bc 0xdf3ec 0xdffb4 0xe0894 (patch_controls.py).
- CHID input type 0xddf20 (0/1 pad, 2 keyboard). CHID::IsReleased(mapping) 0xdec1c, pressed-style check 0xde9b4,
  analog-mapping check 0xdea20. Mapping ids = position in android `FrontEnd\HID.h` enum (RADIO_PREV 0xc, RADIO_NEXT
  0xd, VITAL_STATS 0xe, VEHICLE_BOMB 0x25, GANG_IGNORE 0x2b, FLIGHT_DESCEND 0x57). Button ids 0 Cross 1 Circle
  2 Square 3 Triangle 4 Start 5 Select 6 L1 7 R1 8-11 d-pad U/D/L/R 12 L3 13 R3, axes 0x40-0x45 (L2 0x44, R2 0x45).
- CPad::UpdatePads 0x349bb8. CPad::AimWeaponLeftRight 0x34f058 / AimWeaponUpDown 0x34f350 (aircraft test at
  0x34f0d4 / 0x34f3c0). GetCarGunUpDown-style 0x34aa08, pad from vehicle 0x3489e0. ChangeStationUpJustDown 0x120250,
  Down 0x1202d8 (touch fallback 0x104684). Cheat shoulder li words 0x629c5c 0x629c88 0x629d68 0x629d7c 0x629df4
  0x629e04 (patch_controls.py).
- Real controller in the vehicle: L1/R1 (modern) = plane rudder, not look left/right.

## Camera
- CCam::Process_FollowCar_SA 0x30f5d0 (r31 = vehicle, f26 = 0.0): stick reads 0x310698/0x3106c0 (pad 0x310724/
  0x31073c), aircraft/"fix alpha" model list 0x3107f8.., beta blend 0x310af8 `fmadds f2,f25,f29,f27`
  (f27 = string pull, f25 = stick), pitch pull stored 0x1d8(r1) at 0x310694, used 0x310cc0. CARCAM_SET rows by
  nType*0x3c at 0x7bbae8... f27 = (target - Beta) / max(1, step) at 0x3102cc..0x3102e0 (target f29); f1 = pow(fDiffBetaRate, step)
  read at 0x310b00 (do not clobber). Row select: nType r29 (heli 2, plane 3, car 0, bike 1, boat 4, RC 5/6) ->
  r20 = 0x7bbad4 + nType*0x3c. Keyboard-only statics 0xa5fbd0/0xa5fbe0 (guard bytes) and 0xa5fbd8/0xa5fbe8
  (floats): patch_vehcam.py uses 0xa5fbd8 (last Hydra), 0xa5fbe0 (camera vehicle), 0xa5fbe8 (look offset).
  String point (m_aTargetHistoryPos[0]/[1]) is placed from Beta at 0x3110e0/0x311100 and 0x31117c/0x31119c
  (sin/cos 0x62e2bc(angle, r4 1 cos / 0 sin)); the view itself reads Beta at 0x310fa4/0x310fd0.
- AimWeapon also returns 0 when the vehicle has hydraulics (+0x38c & 0x20000, tests 0x34f148 / 0x34f42c); the
  game sets that flag on the Hydra.

## Vehicles / player
- Vehicle: model id +0x22 (u16), matrix ptr +0x14 (right +0, forward +0x10, up +0x20, pos +0x30), move speed
  +0x44/0x48/0x4c, type +0x5a0 (3 heli, 4 plane), +0x59c sub-type, Hydra nozzles +0x87c (u16, 0 jet .. 5000),
  old value +0x87e. Hydra = model 520 (0x208).
- CPlane::ProcessControlInputs 0x5885a8 (Hydra nozzle input 0x588cb8, keyboard nozzle branch 0x588e48; statics:
  direction/lever 0x7c7f18 (int, 1), nozzle limits 0x7c7f04 = 5000 / 0x7c7f06 = 3000, rate 0x7c7ee8 = 25.0).
  Plane PreRender 0x58a118, plane physics with Hydra hover switch 0x589210 (FlyingControl 0x59e8d0), plane setup
  0x587bb0.
- CTimer::ms_fTimeStep float 0xa77e1c.
- FindPlayerVehicle(-1, 0) 0x361354, FindPlayerPed 0x361574. CPlayerPed ctor 0x46a8f8 (SetModelIndex call 0x46a960).
  CClothes::RebuildPlayer 0x3cfcb8. Model info pointers 0xa2a344, streaming info 0x81e6fc (20 bytes/id, state byte
  0x81e70c + id*20), models without info 0x89f0ac, RemoveModel 0x197f70; model RwObject at info +0x34.
- Cutscenes: loader 0x3e15c0 (csplay model at 0x3e2458), delete 0x3e2668 (remove call 0x3e2c40), anim associations
  0x2aa6b4 (model lookup call 0x2aa8b8). RpAnimBlendClumpUpdateAnimations 0x2af640 (skin calls 0x2af8a4/0x2af9a8,
  frame update call 0x2afa88), bone callbacks 0x2b0568 / 0x2b0d50.

## Files
- File open 0x13b14(0,&h,name,0) (archive/cache open call 0x13cd4 -> 0x13924), size 0x13620, read 0x134b0 (I/O
  thread 0x12c0c), close 0x12704, memory read 0x130a8. Archive search 0x196f90(name,&archive) (entries 20 bytes at
  *(archive+0xc), name ptr +8); archives opened 0x33cee8 (.idx 0x194acc; text zips loaded 0x196bc0, handle 0x196e58).
  cellFsOpen with disc-error hang 0x1508c (dead code).

## Rendering
- RenderScene 0x344b20, RenderEffects 0x344f08 (ends bl MobileRender at 0x345048). CPostEffects::MobileRender
  0x5e6d18 (colour matrix -> final blit 0x35c00; brightness test 0x5e78f0/0x5e78f4), CPostEffects::Render 0x5e5a80
  (no caller in the original; ColourFilter 0x5e52ac, Radiosity 0x5e33a8, night vision 0x5e44b0, infrared 0x5e4058,
  speed FX 0x5e4a30, heat haze 0x5e2158, underwater 0x5e18b8, CCTV 0x5e1498), SetupBackBufferVertex 0x5e0d38
  (64x64 buffer), RwRasterRenderFast 0x64988.
- Render queue: ctx *0x77ef5c (write ptr +0x298); draws 0x37538; texture bind 0x240b8/0x240e8 (alphamode
  (flags+0x14)>>8&15); handlers rqDrawIndexed 0x4e184 / rqDrawNonIndexed 0x4e35c (descriptors 0x7527f0/0x7527f8);
  command names 0x703894; RQRenderTarget::Select 0x5685c (current 0x7e4670), viewport 0x5a42c, alt RT 0x77ec04
  (size 0x7d694c/0x7d6950), emu_FlushAltRenderTarget 0x35318, raster ext offset *(0x7cdae0), RasterCreate 0x2367c.
  Shader generator 0x50bb8 (shaders precompiled in PS3Cache.dat), lighting key 0x7d9938, shader text 0x702870...
- Lighting: SetLightsWithTimeOfDayColour 0x111330, lighting 0x60c400, ambient setters 0x679c10/0x679c20/0x679c30,
  RpLightSetColor 0x37d398, sun dim value 0x7c95fc (0x7c95f8 read by mistake, patch_sundim.py), brightness setting
  0x7e55d0. Time cycle far-clip cap 0x37c774..0x37c88c (patch_farclip.py).
- Coronas: CCoronas::Render 0x5ca148 (forced z test call 0x5ca520), RwRenderStateSet 0x73d2c.
- Grass: CPlantMgr::Render 0x12f27c (called 0x344e40), update 0x12ef30, reset 0x12f4c8 (called 0x12f678), allocator
  0x12f458, plant table 0x7c87c8; grass draw 0x5f7860 -> batch 0x5f6e80 -> DrawTriPlants 0x5f68d0, init 0x5f9900.
- Frame end / vsync: 0x18f7c, flip-mode setting 0x77e5f4 (patch_novsync.py). Scene-scale setting 0x7e53f0 read at
  0x3457d4.

### PS3 car/ped/object light colours (2026-12-11, patch_carlight.py)
- SetLightsWithTimeOfDayColour 0x60c400 (PS3; 0x111330 is the PS2): Amb_Obj and directional x LightsMult (0x7c95f8) x 1.5
  (constant 0x60c3e8 = LIGHTS_FRAME_BRIGHTNESS_MULT); world ambient has no 1.5. Frame copies: world ambient 0xc10348,
  Amb_Obj 0xc10358, directional 0xc10368. 0x60d0e0 = SetLightColoursForPedsCarsAndObjects(f1 = Mult) -> 0xc10388 (ambient)
  / 0xc10398 (directional), then RpLightSetColor 0xb9398 on pAmbient (0x7d-0x5ef4) / pDirect (0x7d-0x5ef0).
- SetupLighting wrappers (opd): CEntity 0x36e278 (0x767c80), vehicles 0x36e358 (0x767c90; 11 vehicle vtables
  0x746748..0x7472e8), CObject 0x36e4d0 (0x767ca0), 0x36e698 (0x767cb0, 1 vtable), 0x36e810 (0x767cc0, 5 vtables).
  Mult = pointLights * (lightingFromCol*0.95 + 0.05): literals 0x36e34c (0.95) / 0x36e350 (0.05), private to the vehicle one.

- 2026-12-11 carlight v2: 0x36e450 `fmr f1,f31` (Mult for SetLightColoursForPedsCarsAndObjects, bl 0x36e454) is the
  hook for scaling car paint light only; 0x36e448 bl SetFxEnvMapLightMult gets the unscaled Mult. Env constants on
  mobile: ImplShader Select uploads EnvMapCoefficient as 1 float; texture matrix goes to NormalMatrix only with
  SHADERFLAG_TEXMATRIX 0x2000000, so SetEnvMapTexture's scale/offset matrix never reaches the env UV.
- 2026-12-11 carfx_ps2: shader constants go through a game-thread table 0x7db5e0 (id*28: reg, dirty, xyzw, count),
  setter 0x5006c (vtable +8 of RQShader, no program check), flushed into the render queue (0x4f0d0 executes,
  raw write 0x63b378(ctx *0xc255a8, reg, nfloats, data)). EmuShader::Select 0x3acd8 (this r29, epilogue 0x3b8bc).
  Car pipeline draw call 0x12b3fc (atomic r17, mesh r28). Spec plugin offset 0x78f8c8, env 0x78f8b4, GetAtomicId
  = *(u16*)(atomic + *0x7ca15c + 2), RwFrame LTM = frame + 0x50. C code can be built with msys clang -m32 (see
  patch_carfxps2.py link32).
- 2026-12-11: CVisibilityPlugins::RenderWheelAtomicCB 0x612c74 (descriptor 0x77aed0, set at 0x2a6e80);
  SetAtomicRenderCallback 0x613784 (atomic+0x48); AtomicDefaultRenderCallBack 0xb3700; RpMatFXMaterialGetEffects
  0x45f80 (plugin offset 0x7d9ac0, effects at +0x30, 2 = envmap); car material setup 0x12aa40 (pass bits at mat+0x10);
  car pipe env decision 0x12b00c (flags & 3; patch_carspeconly.py).
- 2026-12-11 env2: RpGeometry flags +8, vertexBuffer (ArrayState*) +0x54; ArrayState: vertexPtr +0x10, isCopy +0x20,
  desc +0x30 (20 bytes per attribute: enabled u8 +0, normalized +1, count +4, stride +8, offset +0xc, format +0x10;
  type 0 pos, 1 uv, 2 normal, 3 colour, 4 weight, 5 index, 6 colour2); static array state 0x7d6958;
  emu_ArraysVertexAttrib 0x36634, emu_ArraysVertex 0x365d8. RSX inputs: ATTR0 pos, ATTR1 weight, ATTR2 normal,
  ATTR3 colour, ATTR7 index, ATTR8 uv. Skin shader only with weights AND indices.
- 2026-12-11 glass: RwRenderStateGet 0x73dac (RwRenderStateSet 0x73d2c); _rwOpenGLLightsSetMaterialProperties
  0xce068 (material, flags); _rwOpenGLLightingEnabled 0x7e5098; DrawStored 0xce8dc; emu_EnableAlphaModulate 0x32cc8,
  emu_DisableAlphaModulate 0x32c98. Car pipe 0x12acc0: r27 = vertex alpha on, r28 = mesh, flags at 0x70(r1).
- 2026-12-11 weather: RenderBottomFromHeight 0x5c6e78, RenderRainStreaks 0x607228, RenderSunReflection 0x5cb260,
  CClouds::Render 0x5c5270, RenderWaterFog 0x5c1620, MovingFogRender 0x5c93f8, VolumetricCloudsRender 0x5c8490,
  CCoronas::RenderReflections 0x5cabd0, CWaterCannons::Render 0x604510, CamNoRain 0x609ffc, PlayerNoRain 0x60a020,
  CWeather::Rain 0xc09760, WetRoads 0xc09740, UnderWaterness 0xc09754, currArea 0xa66068, TheCamera 0xa5eac0,
  ImmediateModeRenderStatesStore 0x5e13c0 / Set 0x5e1304, rain grain counter 0x7c9d24. GOTCHA: code in the new
  segment 0xC30000 cannot use conditional branches back into the game text (16-bit range): branch to a local label.
- 2026-12-11 grass v19: Im3D submit node 0x6a70c (per-index emu_glColor4ubv 0x2e490 / TexCoord2fv 0x2f30c / Vertex3fv
  0x30c64, glEnd 0x2c61c; shader flags 0x7d9938, emulator flags 0x7d993c, AssignShader 0x3c690, glEndInternal 0x2c484).
  Fast path: emu_glMatrixMode 0x32eb0, emu_ArraysReset 0x36554, emu_ArraysIndices 0x36588, emu_ArraysDrawCurrent 0x379ec
  (ArrayState::Draw 0x37538, curSelectedShader *0x77ec60). PS3 plant tri +0x48: 0x80 plants, 0x40 objects, 0x20 made.
- malloc(size) 0x653b68 (game heap: lwz r3,-0x75c0(r2) then 0x6513cc; needs the game TOC 0x7855e8). 1418 callers.
- SPUs: the game starts NO SPU program (no SPU syscalls, no cellSpurs) -> all free. LV2 syscalls used by grass v20 (sc with
  r11 = number): sys_spu_initialize 169, sys_spu_thread_group_create 170, sys_spu_thread_initialize 172 (user image =
  {type 0, entry, segs, nsegs}; segment {1 copy / 2 fill, ls, size, addr|value}), sys_spu_thread_group_start 173,
  sys_spu_thread_write_spu_mb 190. Worked example: gtasas\ghidra\GRASS-PS2-PIPELINE.md section 10.
- Grass state 0xC2FF00..0xC30000 (patch_grassmem.py extends the data .bss to 0xC30000; data .bss end before it: 0xC2A230
  with grain + radiosity + carfxps2).
- GPU (2026-12-12): render queue object *0x77ef5c (+0x27c multithread, +0x284/288 start/end, +0x28c read, +0x290 flush asked,
  +0x294 write, +0x298 work); queue-full flush 0x57a70; handler table order = RQCommands.inl but shifted by one from 0x10
  (descriptors 0x7527xx); rqSetAlphaTest 0x53fc8 (descriptor 0x752ac0), swap 0x19430 (command 0x2f). Screen set-up 0x17410 (called 0x17e10),
  buffer pool 0x7ccd60 (size, align, used, address), free VRAM allocator 0x10a90. Import slots cellGcmSys FNIDs 0x6fdd08..,
  stubs 0x6fd18c + 0x20 n. The import stub saves r2 at 0x28(r1): if you remove a call, remove the `ld r2,0x28(r1)` after it too.
- RSX state setters (ctx *0xc255a8, value): depth func 0x637104 (0xA6C), depth WRITE 0x637194 (0xA70), depth TEST 0x6381b8 (0xA74), alpha test
  0x637e34 (0x304), alpha func+ref 0x636abc (0x308), blend 0x637ec4 (0x310), colour mask 0x636f54 (0x324), cull 0x638098 (0x183C). Read the method number in
  the function (`*puVar1 = 0x4....`) before using one; do not guess from the call order.

## Map cache (CColAccel, models/CINFO.BIN) - 2026-12-16
- startCache 0x3e3c..: opens CINFO.BIN; uses it when open and bDontBuildPaths (byte 0x8b6540, ini "dontbuildpaths")
  is on (test at 0x3e3cf4 bne -> load branch 0x3e3da8). State 0xababa0 (1 saving, 2 loading). Tables: col items
  0x7c1b94 (0x30 each, count 0xababa4), IPL items 0x7c1b98 (0x14 each), sections 0xababb0, ipl defs 0xababb8 (0x3400),
  col bounds 0xababbc (0x18 each). endCache 0x3e42b0 writes the file when state 1. cacheLoadCol 0x3e44b0.
- CAtomicModelInfo store 0x92cdac (count 0x92cda8), 14000 x 56 bytes; ms_modelInfoPtrs 0x9f0990. LoadObject 0x3e88e8.
- patch_mapcache.py turns the cache off (DECISIONS 104 in gtatool for the limit).

## Mods image (USRDIR/mods/MODS.IMG) - patch_modsimg.py - 2026-12-16
- ms_files (CStreaming image list) 0x89f0e4, 8 x 0x30: name +0 (0x28), bRegister +0x28, m_lsn +0x2c (= CdStream handle
  << 24). AddImageToList 0x19f820(name, bRegister) (index calls it "CdStream__Open"); CdStreamOpen 0x127088 -> handles
  0x80ab78 (32); InitImageList 0x19f8e0; gta.dat IMG lines 0x3ed4e0/0x3ed4f4 (LoadLevel 0x3ed22c); CClothes::Init
  (in "CClothesBuilder__Initialise" 0x3d12b8, call 0x3d1340) adds TEXDB\PLAYER.IMG with bRegister 0, id 0xab3e2c.
- CStreaming::Init2 0x3eb4c0: MInfo Load 0x2a4b5c(&0xa3dbc8, "MODELS\MINFO.BIN") call 0x3eb8e4; image loop
  0x3eb920..0x3eb99c (LoadCdDirectory_all 0x3eb3b8 has no caller); MInfo SaveAndFree 0x2a4ba8 call 0x3eb9c0;
  ms_streamingBufferSize 0x89f0a4 read at 0x3eb9cc.
- LoadCdDirectory(name, img) 0x3eacfc: OpenFile 0x33d274(name, "rb" 0x729e80), CFileMgr::Read 0x33d488 (VER2),
  raw read 0x134b0(fid, buf, n) = 0 when ok, entries malloc'd in r28/r29, swapped 0x3eae40..0x3eae80, CloseFile
  0x33d7fc at 0x3eae8c (r29 entries, r30 image, count 0x80(r1)). Bases: TXD 20000, COL 25000, IPL 0x62a7, DAT 0x63a7,
  IFP 0x63e7, RRR 0x649b, SCM 0x6676. DFF not in MINFO -> extra objects CDirectory *0x89f0ac (posn |= img << 24,
  AddItem 0x331a94). CStreamingInfo 0x81e6fc (20 bytes, 26316): next +4, flags +6, image +7, posn +8, size +0xc.
  GetCdPosnAndSize 0x197980, Set 0x1979d0.
- CDirectory: entries +0, size +4, count +8; Init 0x331a7c, ReadDirFile 0x331b38(dir, name), FindItem(name)
  0x331e60, FindItem(key) 0x331f50. Clothes dir gPlayerImageDir 0xab8320 read at 0x3d4b50, 0x3d4c10; RequestFile
  0x1a1074(id, posn, size, image, flags) at 0x3d2bd0 0x3d2cf0 0x3d2d8c (image = lwz 0x3e2c from 0xab0000).
- Cutscenes: ms_pCutsceneDir *0xa4f528 read at 0x2b6228, 0x3e2614 ("ANIM\CUTS.IMG"); .CUT loader 0x3e15c0, .IFP
  0x3e0fa0; RwStreamOpen 0x788b4(2, 1, name), RwStreamSkip 0x78584 (calls 0x3e19a8 .CUT, 0x3e1074 .IFP), RwStreamRead
  0x780cc, RwStreamClose 0x78740(s, 0); stream file pointer +0xc. Cutscene .DAT = loose "anim/cuts/%s.DAT".
- anim/anim.img: only in the system-cache list 0x77e358 (0x13924); never read; its IFPs come from gta3/gta_int.
- File open 0x13b14: modsmem hook 0x13cd4, then the 7 IMG cache 0x13924, archives 0x1970d0, cellFsOpen.
- patch_modsimg.py: hooks the 12 calls above (all `bl` + nop), state in MODS.IMG's ms_files slot (+0x20 dir,
  +0x24 count). Code in its slot 0xc4e300.

## Controls tables, per-vehicle buttons, sprint taps, Hydra camera (patch_controls 3.0 / patch_vehcam 1.8) - 2026-12-16
- CHID wrappers (mapping in r3): Implements 0xde9b4 (vt+0), Replaces 0xdea20 (vt+4), DoubleTapped 0xdea8c,
  IsJustPressed 0xdeb10, IsPressed(m, float*) 0xdeb94, IsReleased 0xdec1c, Released/Pressed Pos/Neg 0xdeca0 0xded24
  0xdeda8 0xdee2c, MappingIsAnalog 0xdeeb0, Weight 0xdef20, DrawHelpIcon 0xdef94. (Older lines above call 0xde9b4
  "pressed-style" and 0xdea20 "analog": they are Implements / Replaces.) CHID::Update 0xdf2c4 (once a frame).
- Tables: classic ctor 0xe4e80 (vtable 0x73b158, icons vt21 0xe56b0, epilogue 0xe5678), Standard ctor 0xe5a78
  (vtable 0x73b1b8, icons 0xe62a8, epilogue 0xe6270); 100 x AddMapping 0xe0730(this, button, mapping); entries 20 bytes
  {button, mapping, u8, u8, float, float} at this+0xc, count this+8. Buttons 0 X 1 O 2 Sq 3 Tri 4 Start 5 Select 6 L1
  7 R1 8-11 dU dD dL dR 12 L3 13 R3, axes 0x40-0x43 sticks, 0x44 L2, 0x45 R2. Lookups (this r3, mapping r4): df898
  Implements, df8e8 Replaces (id list returns 0), dfa68, dfbe4, dfd38 IsPressed, e0058 IsReleased, e0228 e0310 e03f8
  e0488, e0514 IsAnalog, e0878 InternalUpdate.
- Aim-lock fire button (lock-on ped+0x71c or camera 0x2d counts an extra button as ATTACK): raw axis read 0x16a10
  (li r4,0x44 at 0xdf400 0xdffc4 0xe08ac), raw button 0x1969c4 (li r4,6 at 0xdf438 0xdffe8 0xe08dc).
- patch_controls context byte 0xa5fbd0 (was a keyboard-only static of Process_FollowCar_SA): 0 foot, 1 car/other,
  2 heli/plane, 3 bicycle; set by the hook at 0xdf2d0; mapping id becomes ctx<<8|id when the context's bit is set.
  3.0: the masks are per scheme (setting 0x7e5810 read live: 1 classic, else standard), both constructors edited, the
  six setting reads left alone. CVehicle driver = +0x460 (CBmx::ProcessControl 0x575c88 -> IsPlayer 0x430018); 2.0 read
  +0x464 so every vehicle was "car" (bicycle ACCELERATE stayed on R2). Vehicle type +0x5a0 (3 heli 4 plane 9 bike
  10 bmx), base class +0x59c, ped type +0x598.
- Control scheme menu row "FEA_CSC" (key 0x70ac28), value list 0x788fa8 = {"MOB_STD" 0x70aa68, "MOB_ORG" 0x70aa70, ""}
  (only these pointers). CText::Get(this, key) 0x54c7e8 (missing key -> empty GxtErrorString); GXT text is UTF-16
  big-endian in memory (loader 0x54c3e0 swaps the little-endian file). patch_controls 3.0 hooks Get to answer the two
  keys with "Definitive" / "Classic". Settings table rows 0x1c bytes {.., type, name, values, ..} near 0x7893b0 (file
  0x7793b0); values 0x7e53d0 + 0x20*n (n 34 = scheme, +8 = 0x7e5810). The settings apply switch 0x666150 / 0x66a408
  calls CheckForInputChange for row 34 (0x666808 / 0x66abb4), so a menu change rebuilds the table at once.
- Swimming dive = WIDGET_BUTTON_DIVE, mapping ATTACK (android TouchInterface.cpp); aircraft guns = FLIGHT_PRIMARY
  (WIDGET_AIR_GUN) / FLIGHT_SECONDARY (rocket widget); drive-by = LOOK_LEFT/RIGHT held + ATTACK (WidgetButtonVehicleShoot).
- Vehicle look-behind (WidgetRegionLook::IsHeldDown, also 0x119d38): PED_DRIVING -> LOOK_LEFT+LOOK_RIGHT both, or
  VEH_LOOK_BACK 0x15; on foot PED_LOOK_BACK 0x12.
- Sprint: CPad::SprintJustDown 0x34e320 (vehicle test 0x34e34c, swim test 0x34e380, widget release 0x34e3b4), GetSprint
  0x34e1a8 (widget part 0x34e268, return 0x34e30c), CBmx bSprint `li r30,1` 0x5761ec, ControlButtonSprint 0x46e780.
- CPad::GetFreeAimAssistance 0x34edc8 (NULL ped -> 0). CTimer ms time 0xa77df0.
- Process_FollowCar_SA stick sum 0x310af8 `fmadds f2,f25,f29,f27` (stick*fStickMult + string pull), cap 0x7bbaf8 row
  field; f1 live to 0x310b00; f0 r11 r12 unused in the function. vehcam 1.8 Hydra stick-time word 0xa5fbd4 (no refs).
- CCamera::GetCamDirectlyBehind 0x30a1f0 (mobile: true for any heli/plane/RC flyer; else byte +0x1a). Process_FollowCar_SA
  calls it at 0x30fe74 (true -> Beta = heading, BetaSpeed 0 each frame), 0x310948, 0x310bac (true -> Beta += stick
  once), 0x310e9c. vehcam 1.8 makes it return the flag for the Hydra (0x30a230).

## Touch widgets / mobile icons (patch_noicons.py, 2026-12-16)
- CTouchInterface::m_pWidgets 0x789428 (0xbd entries; android enum up to 0x9e, then one lower: WIDGET_REPLAY missing,
  0x9f PLAYER_INFO, 0xa0 RADAR, 0xa1 HELP_TEXT, 0xa2 TAP_METER ... 0xba PARACHUTE, 0xbb TATTOO_PREVIEW, 0xbc SAVE_NOTIF).
  Texture names 0x78971c + id*0x80 (filled by 0xffa30, "Adjustable.cfg"). CreateAll 0xfc428; CWidgetButton ctor
  0x105bf0 (this, tex, pos, buttonFlags, flags, mapping); MissionStart ctor 0x108190, MissionCancel 0x109cf8,
  CWidgetRegion 0x117850. Widget: +4 HID mapping, +0x80 flags (0x10 after fade, 0x400 render with pad, 0x800 help
  icon), +0x4d enabled, +0x4e cached, vtable +0x14 Draw, +0x24 used by 0xfb188.
- CTouchInterface::DrawAll(bAfterFade) 0x100318 (callers 0x345144, 0x3a3a50): Replaces 0xdea20 test, flag 0x400 test,
  stock index exclusions 0x100428..0x1004ac (0x25-0x29, 0x2b, 0x30, 0x31, 0x69-0x6f, 0xa2), Draw call 0x1004b0,
  no-draw 0x1004d8. noicons hooks 0x100428 with a 0xbd-bit table.

## Moon phases (patch_moon.py) - 2026-12-16
- CClouds::Render 0x5c5270 moon: black sprite call 0x5c55ac, lunarm raster *0xbb0548 (0x5c55c4), mask draw `bl
  RenderOneXLUSprite 0x5fd730` at 0x5c5680 (stack args at caller 0x70 intensity, 0x80 alpha, 0x88/0x90 flips),
  moon DESTALPHA at 0x5c5688, coronamoon raster *0x7c8f18. Clock: days byte 0xa5fc99 (1..31), hours 0xa5fc9a,
  minutes 0xa5fc9b; moon only while |minutes since midnight - 220| < 220 (00:00..07:20).
- RW renderstate (PS3 _rwOpenGLSetRenderState) 0x243c8; RenderState 0x7cdae8 (+0x24 srcBlend, +0x28 destBlend);
  RW->RQ blend tables src 0x77ea04, dst 0x77ea34 (RQ: 0 ZERO 1 ONE 4 SRC_ALPHA 6 DST_ALPHA). RQ command ids =
  Android RQCommand + 1 from 0x10: rqBlendFunc 0x24, rqSetAlphaTest 0x28, rqTargetCreate 0x1b; RenderQueue
  commands[] at +0 (handler descriptors 0x7527xx, rqBlendFunc 0x752a98 -> 0x53d24, rqTargetCreate 0x752b68 -> 0x558d8).
- RQ blend: handler 0x53d24 (RQ->GCM map 0x53a00), pending 0x7e44fc {+0 src, +4 unused, +8 dst, +0xc unused},
  current 0x7e44e8, enable 0x7e450c/0x7e44f8, dirty 0x77ee1c, force 0x77ee2a (set by 0x5440c); flush 0x540c4 calls
  cellGcmSetBlendFunc 0x636cac(ctx, src, dst, src, dst) at 0x541ac (alpha factors = colour). cellGcmSetBlendEquation
  0x636c08 (FUNC_ADD both), colour mask 0x636f54 always 0x1010101 (0x16ebc, 0x1722c, 0x17e40).
- Surfaces: cellGcmSetSurface 0x630f04 (wrapper 0x6311ec, target select 0x55938); display surfaces A8R8G8B8 (0x172c0);
  RQRenderTarget create 0x56360(w, h, colour, depth) -> 0x555c4: colour 1 = A8R8G8B8, 0 = R5G6B5; alt RT made with 1.
- patch_moon.py: 0x5c5680 -> wrapper (alpha test bit 0 of 0x7d9938 off, rqBlendFunc with separate alpha ONE/ZERO
  in source-word bits 8-23, draw, plain SRCALPHA/ONE, bit back), 0x53d24 -> handler copy filling +4/+0xc
  (factor|0x10000 = separate, 0 = as colour), 0x541a4 -> bl alpha-factor pick, 0x541a8 nop. Slot 0xc4f300.
- UV animation / texture matrix (2026-12-17): emu_SetTextureMatrixEnabled 0x2bf6c(r3 = float* GL matrix, r4 = enable;
  sets shader flag 0x2000000 TEXMATRIX in 0x7d9938, matrix at 0x7e461c + dirty byte +0x40). openglUVAnimRender 0x41808
  (r6 = MatFX uv data: matrix = *(r6+0), skipped when its flags +0xc have 0x20000 identity; 0x2bf6c(m,1), draw
  0x418c0, 0x2bf6c(0,0)). MatFX material data = *(material + *(s32*)0x7d9ac0) (RpMatFXMaterialGetEffects 0x45f80),
  effect at +0x30 (5 = UV transform), pass 0 data at +0 (entries 0x18 bytes).
- Building pipelines: DN render CB 0x1287d0, plain 0x129b18; r26 = mesh instance data (material +0x30), r28 = geometry
  flags (textured test & 0x84). Draw `ori r3,r26,0; bl 0xce8dc` at 0x128a84/88 and 0x129cf8/fc. ps2bld owns the `ori`
  words (glue), uvanimbld owns the `bl` words (uvdraw wrapper); ps2bld calls whatever its bl names.
- Shader cache lookup 0x53824: table 0x7e44d8 (+4 count, +8 ptr, entries 0x18: type, hash, flags, ?, data, size,
  prog). A (type, flags) match with another hash is loaded anyway (bl 0x53230 at 0x538c8); then by (type, hash).
- Matrix uniforms: table 0x7db4a0 (4 entries x 0x50: reg, dirty, 4x4, count at +0x4c); SetMatrixConstant 0x50240
  (vtable +0xc); queue 0x504e8 (id 3 = NormalMatrix -> count 9); render side 0x4f0d0 -> 0x4ef28 (count 9 = packed
  3x3 of T[0,1,2,4,5,6,8,9,10]) -> 0x63b378 (contiguous constant load from the register). Only texture-matrix VPs read
  NormalMatrix (c16.xyz, c17.xyz). uvanimbld 0.2.0 reorders the 0x2bf6c stores for that.

## Places each patch changes

Generated from the built EBOOT (addresses in the game's own code and data).

| patch | addresses |
|---|---|
| controls | `0xDF2D0` (4 B), `0xDF400` (4 B), `0xDF438` (4 B), `0xDF898` (4 B), `0xDFA68` (4 B), `0xDFBE4` (4 B), `0xDFD38` (4 B), `0xDFFC4` (4 B), `0xDFFE8` (4 B), `0xE0058` (4 B), `0xE0228` (4 B), `0xE0310` (4 B), `0xE03F8` (4 B), `0xE0488` (4 B), `0xE0514` (4 B), `0xE08AC` (4 B), `0xE08DC` (4 B), `0xE5064` (4 B), `0xE51B8` (24 B), `0xE5678` (4 B), `0xE56B0` (4 B), `0xE5B44` (24 B), `0xE5B80` (44 B), `0xE5C48` (44 B), `0xE5CAC` (4 B), `0xE5DB0` (24 B), `0xE5E78` (24 B), `0xE6134` (24 B), `0xE6170` (4 B), `0xE6270` (4 B), `0xE62A8` (4 B), `0x34E268` (20 B), `0x34E34C` (4 B), `0x34E380` (4 B), `0x34E3B4` (16 B), `0x54C7E8` (4 B), `0x5761EC` (4 B), `0x629C5C` (4 B), `0x629C88` (4 B), `0x629D68` (24 B), `0x629DF4` (20 B) |
| vehcam | `0x120250` (4 B), `0x1202D8` (4 B), `0x30A230` (4 B), `0x30F840` (4 B), `0x310818` (4 B), `0x310AF8` (4 B), `0x34F0D4` (4 B), `0x34F148` (4 B), `0x34F3C0` (4 B), `0x34F42C` (4 B), `0x588CB8` (4 B) |
| noicons | `0x100428` (4 B) |
| skin | `0x2AA8B8` (4 B), `0x2AF8A4` (4 B), `0x2AF9A8` (4 B), `0x2AFA88` (4 B), `0x2B0804` (4 B), `0x2B0FD4` (4 B), `0x3CFCB8` (4 B), `0x3E2458` (4 B), `0x3E2C40` (4 B), `0x46A960` (4 B) |
| plants | `0x12F678` (4 B) |
| grassdraw | `0x4E26C` (4 B), `0x12DBB0` (4 B), `0x12E008` (4 B), `0x344C94` (4 B), `0x344E40` (4 B), `0x752AC0` (4 B) |
| ps2colour | `0x3F4F54` (4 B), `0x5E7470` (8 B), `0x5E7580` (4 B) |
| alphadual | `0x240E8` (4 B), `0x7527F0` (12 B) |
| modsmem | `0x13CD4` (4 B), `0x33CF28` (4 B), `0x33CF60` (4 B) |
| ps2brightness | `0x5E78F4` (4 B) |
| postfx | `0x35364` (4 B), `0x345048` (4 B), `0x5E0DE8` (4 B), `0x5E1514` (4 B), `0x5E21F4` (4 B), `0x5E25B4` (4 B), `0x5E5B00` (4 B), `0x5E6248` (4 B), `0x5E653C` (4 B), `0x5E65D4` (4 B), `0x5E67E8` (4 B), `0x5E78C8` (4 B) |
| grain | `0x5E653C` (4 B), `0x5E65D4` (4 B) |
| rotorblur | `0x5847E4` (260 B), `0x58A9A4` (264 B), `0x3C684` (4 B), `0x3C89C` (60 B) |
| ps2audio | `0x103D0` (4 B), `0x1042C` (4 B), `0x10450` (4 B), `0x104E4` (4 B), `0x10518` (8 B), `0x105A0` (4 B), `0x16EE50` (4 B), `0x16EEA0` (100 B), `0x170164` (36 B), `0x18B504` (8 B), `0x18BB7C` (4 B), `0x2BA1A8` (4 B), `0x2BA1DC` (8 B), `0x2BA3A0` (8 B), `0x2BA3DC` (4 B), `0x2BA678` (4 B), `0x2BA948` (4 B), `0x2BAC90` (4 B), `0x2BB718` (4 B), `0x2BB87C` (24 B), `0x2D97B0` (92 B), `0x2D98A8` (4 B), `0x2D98EC` (4 B), `0x2D9940` (12 B), `0x2DE734` (24 B), `0x2DE820` (24 B), `0x2DECF4` (4 B), `0x2DED4C` (4 B), `0x2DED78` (4 B), `0x2DEDC0` (4 B), `0x2DF140` (8 B), `0x2DF88C` (8 B), `0x2DFE6C` (4 B), `0x65FFC0` (12 B), `0x66010C` (4 B), `0x66014C` (4 B) |
| ps2songs | `0x2CE6D8` (8 B) |
| widescreen | `0x30D394` (4 B), `0x30F540` (4 B), `0x30D730` (4 B), `0x30FD60` (4 B), `0x30FE30` (52 B), `0x328298` (4 B), `0x5C6490` (8 B), `0x5C64A0` (8 B), `0x5C64B0` (4 B), `0x5C6B8C` (4 B), `0x5D0228` (4 B) |
| ps2water | `0x3CB60` (4 B), `0x5B8E08` (8 B), `0x5B8E38` (12 B), `0x5B90E4` (164 B), `0x5B9844` (12 B), `0x5B98E4` (240 B), `0x5B99EC` (4 B), `0x5BA710` (4 B), `0x5BA9B4` (8 B), `0x5BBCA4` (12 B), `0x5BBE74` (4 B), `0x5BD0EC` (4 B), `0x5BECBC` (12 B), `0x5BEF80` (452 B), `0x5BF398` (4 B), `0x5BF4C8` (4 B), `0x5BFAB0` (4 B), `0x5C0050` (4 B), `0x5C0D78` (4 B) |
| ps2swim | `0x52EC6C` (4 B), `0x52EFAC` (4 B), `0x581884` (132 B) |
| ps2pace | `0x18FD8` (4 B), `0x19940` (4 B), `0x37F4A0` (4 B), `0x581908` (160 B), `0x628804` (180 B), `0x777E88` (16 B) |
| ps2boat | `0x579CB4` (4 B) |
| ps2gear | `0x2DDCD4` (4 B), `0xD1220` (4 B), `0xD1234` (4 B), `0xD1254` (4 B), `0xD129C` (4 B) |
| ps2stick | `0x16908` (4 B), `0xDFD2C` (4 B), `0x30D3D8` (8 B), `0x30E860` (240 B), `0x310748` (156 B), `0x3155C8` (148 B), `0x3161E4` (4 B), `0x3161F8` (4 B), `0x316A38` (128 B), `0x317E5C` (124 B), `0x34A584` (4 B), `0x34A7D0` (4 B), `0x34F050` (4 B), `0x34F348` (4 B), `0x52C318` (4 B) |
| ps2chute | `0x249FCC` (20 B), `0x24A0B8` (16 B) |
| ps2jetpack | `0x364C40` (4 B), `0x364CBC` (4 B), `0x51F3D0` (4 B) |
| ps2cinema | `0x321E04` (4 B), `0x322084` (4 B), `0x3222F0` (4 B), `0x322588` (4 B), `0x32289C` (4 B), `0x322FC0` (4 B), `0x323268` (80 B), `0x327B50` (4 B), `0x34EA78` (40 B) |
| ps2intro | `0xF2E4C` (4 B), `0x416AEC` (4 B), `0x417074` (4 B), `0x417930` (4 B), `0x417A38` (4 B), `0x417D40` (4 B), `0x417DFC` (4 B), `0x4183EC` (4 B), `0x418554` (4 B), `0x4189F4` (4 B), `0x4190FC` (4 B), `0x628448` (4 B), `0x6284E4` (8 B), `0x6284F0` (12 B), `0x628500` (32 B), `0x628524` (32 B), `0x628548` (24 B), `0x628590` (4 B), `0x6285D8` (8 B), `0x6285E8` (44 B), `0x628618` (32 B), `0x62863C` (24 B), `0x62871C` (28 B), `0x62873C` (20 B), `0x628754` (28 B), `0x628D1C` (8 B), `0x76AD28` (4 B) |
| ps2loadsc | `0x3A49B8` (4 B), `0x3A4B18` (4 B), `0x3A51EC` (4 B), `0x3A5298` (4 B), `0x3A5794` (4 B), `0x62877C` (4 B), `0x6287E0` (4 B), `0x6289F0` (4 B) |
| ps2tabs | `0xF3BE8` (4 B), `0xF486C` (4 B), `0xF489C` (4 B), `0xF48A4` (4 B), `0xF5E64` (4 B), `0x244F14` (4 B), `0x345040` (4 B), `0x34504C` (4 B), `0x3457AC` (4 B), `0x34F018` (8 B), `0x3A0ED8` (4 B), `0x3A0FCC` (4 B), `0x3A38EC` (8 B), `0x3A4B18` (4 B), `0x3A9FE8` (4 B), `0x3AB7C8` (4 B), `0x3AC4AC` (4 B), `0x3AC938` (4 B), `0x3AD138` (4 B), `0x416DF0` (4 B), `0x416DF8` (4 B), `0x416E20` (4 B), `0x41783C` (4 B), `0x417AD0` (12 B), `0x417B50` (4 B), `0x417C54` (12 B), `0x418A38` (4 B), `0x5E7990` (8 B), `0x629918` (4 B), `0x6FCFF4` (4 B), `0x6FD014` (4 B), `0x6FD034` (4 B), `0x6FD054` (4 B), `0x6FD074` (4 B), `0x6FD094` (4 B), `0x6FD0B4` (4 B), `0x6FD0D4` (4 B), `0x6FD0F4` (4 B), `0x6FD114` (4 B), `0x6FD134` (4 B), `0x6FDCD4` (44 B), `0x7528B8` (4 B) |
| ps2hud | `0x10AF58` (4 B), `0x10C150` (4 B), `0x1120B8` (4 B), `0x112D44` (4 B), `0x114300` (4 B), `0x114FAC` (20 B), `0x1248F0` (4 B), `0x1E18BC` (8 B), `0x230440` (4 B), `0x39F028` (4 B), `0x39F3B8` (4 B), `0x39F9C0` (4 B), `0x3A0360` (4 B), `0x3A0FA0` (4 B), `0x3A0FD0` (4 B), `0x3A1BD4` (4 B), `0x3A2044` (4 B), `0x3A20E8` (4 B), `0x3A212C` (4 B), `0x3A2170` (4 B), `0x3A21B0` (4 B), `0x3A29EC` (4 B), `0x3A2A8C` (4 B), `0x3A2AC8` (4 B), `0x3A2BD8` (4 B), `0x3A2BE4` (4 B), `0x3A2C00` (4 B), `0x3A2C10` (4 B), `0x3A2CE0` (4 B), `0x3A3860` (4 B), `0x3A3F30` (4 B) |
| ps2health | `0x378770` (4 B) |
| ps2menus | `0x10C6B0` (4 B), `0x10D890` (4 B), `0x10DCE4` (4 B), `0x1104D0` (4 B), `0x1116D0` (4 B), `0x115570` (4 B), `0x116188` (4 B), `0x116DE8` (4 B), `0x11C848` (4 B), `0x121B90` (4 B), `0x121F28` (4 B), `0x125978` (4 B), `0x21B54C` (4 B), `0x21B5B8` (4 B), `0x21C874` (4 B), `0x234374` (4 B), `0x2346AC` (4 B), `0x24DE20` (4 B), `0x3A0B40` (4 B), `0x3A0BD8` (4 B), `0x3A2B78` (4 B), `0x3A39E4` (4 B), `0x3A3A50` (4 B), `0x3A7038` (4 B), `0x5D440C` (4 B), `0x5D4E98` (4 B), `0x5D5CD0` (4 B) |
| skinweights | `0x481D0` (132 B), `0x48EC4` (188 B), `0x3D29D4` (148 B) |
| ps2aimpoint | `0x3141AC` (4 B), `0x314AF8` (4 B), `0x314B24` (4 B), `0x31EB24` (4 B), `0x31EB44` (4 B) |
| drownpose | `0x61AC38` (4 B) |
| lcssprint | `0x798974` (4 B), `0x79898C` (4 B), `0x7989A4` (4 B) |
| ps2coop | `0x1E2CF0` (16 B), `0x208E8C` (160 B), `0x208F30` (24 B), `0x249EFC` (24 B), `0x24A0B8` (4 B) |
| lowclouds | `0x5C5C78` (8 B) |
| vceffects | `0x5C5D44` (4 B), `0x7C8FEC` (12 B) |
| shadercopy | `0x4ED98` (4 B), `0x4EDAC` (24 B), `0x4EDD4` (4 B) |
| weaponlight | `0x613D54` (4 B) |
| fastdraw | `0x1986C` (4 B), `0x2246C` (4 B), `0x22564` (4 B), `0x2492C` (4 B), `0x24AB4` (4 B), `0x24BCC` (4 B), `0x24D04` (4 B), `0x24DFC` (4 B), `0x25068` (4 B), `0x25530` (4 B), `0x25620` (4 B), `0x25738` (4 B), `0x25824` (4 B), `0x259F0` (4 B), `0x261A4` (4 B), `0x262A8` (4 B), `0x263A0` (4 B), `0x264BC` (4 B), `0x26A68` (4 B), `0x273A8` (4 B), `0x2BCF0` (4 B), `0x33ACC` (4 B), `0x33BE4` (4 B), `0x33E24` (4 B), `0x33F3C` (4 B), `0x34AF8` (4 B), `0x34BFC` (4 B), `0x34D24` (4 B), `0x34E14` (4 B), `0x35014` (4 B), `0x35128` (4 B), `0x35238` (4 B), `0x354FC` (4 B), `0x355FC` (4 B), `0x356F8` (4 B), `0x358F8` (4 B), `0x35A04` (4 B), `0x35B14` (4 B), `0x3BBD0` (4 B), `0x3BCF4` (4 B), `0x3BDF4` (4 B), `0x3C328` (4 B), `0x3C784` (4 B), `0x3C9E0` (4 B), `0x3CAF8` (4 B), `0x4E618` (4 B), `0x4E7BC` (4 B), `0x4F4A8` (4 B), `0x4F5D4` (4 B), `0x503E8` (4 B), `0x505A0` (4 B), `0x509C8` (4 B), `0x5617C` (4 B), `0x562E4` (4 B), `0x56548` (4 B), `0x567C8` (4 B), `0x56924` (4 B), `0x56A34` (4 B), `0x56B28` (4 B), `0x56C58` (4 B), `0x56D5C` (4 B), `0x57BC4` (4 B), `0x57E88` (4 B), `0x580AC` (4 B), `0x58218` (4 B), `0x583E0` (4 B), `0x5853C` (4 B), `0x586B0` (4 B), `0x587F4` (4 B), `0x588EC` (4 B), `0x58A3C` (4 B), `0x58C2C` (4 B), `0x58DA0` (4 B), `0x58EF4` (4 B), `0x5902C` (4 B), `0x59124` (4 B), `0x59260` (4 B), `0x5943C` (4 B), `0x595F4` (4 B), `0x59B8C` (4 B), `0x59D30` (4 B), `0x59E9C` (4 B), `0x5A564` (4 B), `0x5A748` (4 B) |
| ringfence | `0x194B8` (4 B) |
| glassdepth | `0x12AF68` (4 B), `0x12B378` (4 B), `0x12B414` (4 B), `0x5A94C0` (4 B) |
| ps2weapons | `0x36B7C4` (4 B) |
| skipempty | `0x7527F0` (4 B), `0x7527F8` (4 B) |
| halfclouds | `0x4F170` (4 B), `0x54138` (4 B), `0x344E40` (4 B), `0x36BF90` (4 B), `0x5C8710` (4 B), `0x5C8E24` (4 B), `0x752A98` (4 B), `0x752AC0` (4 B) |
| fastglow | `0x3536C` (4 B), `0x26D0A4` (4 B), `0x5E3660` (8 B), `0x5E3794` (4 B), `0x5E3A4C` (4 B), `0x5E3AE0` (4 B), `0x5E3C14` (4 B), `0x5E4250` (4 B), `0x5E5B00` (4 B), `0x5E62C4` (4 B), `0x5E649C` (4 B), `0x5E64A4` (4 B), `0x5E653C` (4 B), `0x5E65D4` (4 B), `0x5E6778` (4 B), `0x5E67A0` (4 B), `0x5E67C8` (4 B), `0x5E67EC` (4 B) |
| ps2ped | `0x40CB4` (4 B), `0x40F18` (4 B), `0x4F968` (4 B), `0x4F9EC` (4 B), `0x4FAAC` (4 B), `0x4FB2C` (4 B), `0x53844` (4 B), `0xCEB88` (4 B), `0xCEC1C` (4 B), `0x36E274` (4 B), `0x36E608` (4 B), `0x36E790` (4 B), `0x36E908` (4 B) |
| noautoclimb | `0x34DCB0` (260 B), `0x51DA88` (4 B), `0x51DA98` (8 B), `0x51DAF8` (4 B), `0x51DB08` (8 B), `0x52C74C` (4 B), `0x669464` (12 B), `0x34E088` (88 B), `0x34E0F4` (4 B), `0x34DDB8` (132 B) |
| ps2fog | `0x5DFEDC` (4 B), `0x5E021C` (4 B), `0x5E0298` (4 B), `0x5E02DC` (4 B), `0x5E02E8` (4 B) |
| ps2planes | `0x1C12C8` (4 B), `0x3297D0` (4 B), `0xA5FBEC` (4 B) |
| farclip | `0x37C894` (4 B) |
| radiosity | `0x5E33A8` (2824 B), `0x5E62E0` (4 B), `0x5E65E4` (4 B) |
| ps2blur | `0x5E6248` (4 B), `0x5E6284` (4 B) |
| coronaz | `0x5CA520` (4 B) |
| farlights | `0x344F84` (4 B), `0x37EBFC` (4 B), `0x5CAB40` (4 B) |
| ps2lockcam | `0x326820` (20 B), `0x326BF8` (20 B), `0x5D0220` (4 B) |
| ps2stealth | `0x529E3C` (4 B) |
| sundim | `0x37D60C` (4 B), `0x60C454` (24 B), `0x60C480` (4 B), `0x60C498` (4 B), `0x60C4C0` (4 B), `0x60C4DC` (4 B), `0x60C56C` (4 B) |
| ps2cars | `0x3B8BC` (4 B), `0x4F968` (4 B), `0x4F9EC` (4 B), `0x4FAAC` (4 B), `0x4FB2C` (4 B), `0x53844` (4 B), `0x12B00C` (4 B), `0x12B070` (4 B), `0x12B1C0` (12 B), `0x12B25C` (4 B), `0x12B3F8` (4 B), `0x36E450` (4 B) |
| moon | `0x53D24` (4 B), `0x541A4` (8 B), `0x5C5680` (4 B) |
| uvanimbld | `0x2BFD4` (36 B), `0x4EF38` (8 B), `0x128A88` (4 B), `0x129CFC` (4 B) |
| ps2bld | `0x4F968` (4 B), `0x4F9EC` (4 B), `0x4FAAC` (4 B), `0x4FB2C` (4 B), `0x53844` (4 B), `0x128A84` (4 B), `0x129CF8` (4 B) |
| weatherfx | `0x344FAC` (4 B) |
| raingrain | `0x5E6718` (4 B) |
| gputile | `0x178D8` (4 B), `0x17E10` (4 B), `0x19954` (20 B), `0x6FDD18` (24 B), `0x77E62C` (4 B) |
| radarahead | `0x3A95F4` (4 B), `0x3AAE40` (32 B) |
| batsprint | `0x7989BC` (4 B), `0x7989D4` (4 B), `0x7989EC` (4 B) |
| ps2rifle | `0x529AE0` (4 B), `0x52B020` (4 B) |
| sniperwalk | `0x316720` (4 B), `0x34AE34` (4 B), `0x34AF2C` (4 B), `0x52C968` (16 B) |
| maplist | `0x3EBA64` (4 B), `0x3EBA78` (4 B), `0x3EBA94` (4 B) |
| skyload | `0x36D72C` (4 B), `0x36AE48` (4 B), `0x19CA48` (4 B), `0x80514` (4 B), `0x68ECDC` (4 B), `0x19F268` (4 B), `0x19F2F8` (4 B), `0x36E1D8` (4 B), `0x36E1F0` (4 B) |
| fartrees | `0x344D40` (4 B), `0x36CEE4` (4 B), `0x36D200` (4 B), `0x6112EC` (4 B), `0x611160` (4 B), `0x3CE810` (4 B), `0x37EBFC` (4 B), `0x7C9008` (8 B), `0x610A54` (4 B), `0x610A74` (4 B), `0x610A90` (4 B), `0x3339F0` (4 B), `0x332580` (4 B), `0x36AF98` (4 B) |
| boxaim | `0x3A29C8` (4 B), `0x3A21CC` (4 B) |
| ps2clouds | `0x5C6F08` (4 B), `0x5C6F74` (4 B), `0x5C6F88` (4 B), `0x5C714C` (8 B), `0x5C77E4` (4 B) |
| depthfog | `0x5BEF80` (452 B) |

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

## Places each patch changes

Generated from the built EBOOT (addresses in the game's own code and data).

| patch | addresses |
|---|---|
| controlsmodern | `0xDDE48` (4 B), `0xDE6C4` (4 B), `0xDF1BC` (4 B), `0xDF3EC` (4 B), `0xDFFB4` (4 B), `0xE0894` (4 B), `0x629C5C` (4 B), `0x629C88` (4 B), `0x629D68` (24 B), `0x629DF4` (20 B) |
| controlsclassic | `0xDDE48` (4 B), `0xDE6C4` (4 B), `0xDF1BC` (4 B), `0xDF3EC` (4 B), `0xDFFB4` (4 B), `0xE0894` (4 B), `0x629C5C` (4 B), `0x629C88` (4 B), `0x629D68` (24 B), `0x629DF4` (20 B) |
| vehcam | `0x120250` (4 B), `0x1202D8` (4 B), `0x30F840` (4 B), `0x310818` (4 B), `0x34F0D4` (4 B), `0x34F148` (4 B), `0x34F3C0` (4 B), `0x34F42C` (4 B), `0x588CB8` (4 B) |
| skin | `0x2AA8B8` (4 B), `0x2AF8A4` (4 B), `0x2AF9A8` (4 B), `0x2AFA88` (4 B), `0x2B0804` (4 B), `0x2B0FD4` (4 B), `0x3CFCB8` (4 B), `0x3E2458` (4 B), `0x3E2C40` (4 B), `0x46A960` (4 B) |
| plants | `0x12F678` (4 B) |
| grassdraw | `0x4E26C` (4 B), `0x12DBB0` (4 B), `0x12E008` (4 B), `0x344E40` (4 B), `0x752AC0` (4 B) |
| ps2colour | `0x5E7470` (4 B), `0x5E7580` (4 B) |
| alphadual | `0x240E8` (4 B), `0x7527F0` (12 B) |
| alphamode3 | `0x240E8` (4 B) |
| modsmem | `0x13CD4` (4 B), `0x33CF28` (4 B), `0x33CF60` (4 B) |
| ps2brightness | `0x5E78F4` (4 B) |
| mapcache | `0x3E3BAC` (4 B), `0x3E3CF4` (4 B), `0x3E42D4` (4 B) |
| postfx | `0x35364` (4 B), `0x345048` (4 B), `0x5E0DE8` (4 B), `0x5E1514` (4 B), `0x5E21F4` (4 B), `0x5E25B4` (4 B), `0x5E5B00` (4 B), `0x5E6248` (4 B), `0x5E653C` (4 B), `0x5E65D4` (4 B), `0x5E67E8` (4 B), `0x5E78C8` (4 B) |
| grain | `0x5E653C` (4 B), `0x5E65D4` (4 B) |
| farclip | `0x37C894` (4 B) |
| radiosity | `0x5E33A8` (2824 B), `0x5E62E0` (4 B), `0x5E65E4` (4 B) |
| ps2blur | `0x5E6248` (4 B), `0x5E6284` (4 B) |
| radiosityfast | `0x5E33A8` (2828 B), `0x5E62E0` (4 B), `0x5E65E4` (4 B) |
| radiosityultra | `0x5E33A8` (2828 B), `0x5E62E0` (4 B), `0x5E65E4` (4 B) |
| novsync | `0x77E5F4` (4 B) |
| coronaz | `0x5CA520` (4 B) |
| sundim | `0x37D60C` (4 B), `0x60C454` (24 B), `0x60C480` (4 B), `0x60C498` (4 B), `0x60C4C0` (4 B), `0x60C4DC` (4 B), `0x60C56C` (4 B) |
| carrefl | `0x12B070` (4 B), `0x12B1C0` (12 B), `0x12B25C` (4 B) |
| carlight | `0x36E450` (4 B) |
| carspeconly | `0x12B00C` (4 B) |
| carfxps2 | `0x3B8BC` (4 B), `0x12B3F8` (4 B) |
| weatherfx | `0x344FAC` (4 B) |
| raingrain | `0x5E6718` (4 B) |
| gputile | `0x178D8` (4 B), `0x17E10` (4 B), `0x19954` (20 B), `0x6FDD18` (24 B), `0x77E62C` (4 B) |

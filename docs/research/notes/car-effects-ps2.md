# Car FX exactly as the PS2 (plan, 2026-12-11)

Rule: replicate the PS2 code literally (memory replicate-ps2-code). Source formula: SkyGfx ps2CarFxVS.hlsl /
ps2EnvSpecFxPS.hlsl + vehiclePipe.cpp CustomPipeRenderCB_PS2 (Downloads\skygfx-master).

## PS2 formula (per material, FX pass added ONE/ONE on top of the base pass)
- flags = material surfaceProps.specular bits: 1 env1, 2 env2 ("x"), 4 spec (not on wheels).
- envmat = LTM(clump frame) x inverse(env1Frame); env1Frame = rotX 33, then rotY -33, then rotZ 50 (env2Frame = identity).
- envNormal = envmat3x3 * N (object-space normal).
- env1: uv = (envNormal.xy - envXform.xy) * -scale.xy; envXform.xy = frac(envmat.pos.xy / (transScale.xy*50)).
- env2: uv = ((envNormal.xy - xf.xy) with y *= xf.y, + UV2) * -scale; xf from Env2Xform (stateful per atomic).
- env colour = 192/128 * shininess * lightmult (lightmult = m_EnvMapLightingMult, PS3 global 0x78f8bc).
- spec: N' = specmat * N (specmat = LTM(atomic) x view), V = L - 2N'(N'.L), L = pDirect at in view space;
  uv = (V.xy+1)/2, colour = 96/128 * specularity * lightmult only when V.z < 0; texture vehiclespecdot.
- pixel = tex(env,uv1)*envcolour + tex(spec,uv2)*speccolour, added.

## PS3 facts found
- Shader registers are fixed (gen.c): c0 Proj, c4 View, c8 CameraPosition, c12 ObjMatrix, c20-c27 lights,
  c28 EnvMapCoefficient, c30 DetailTilingFactor, c31-c35 material/global, Bones c50+. Internal literals c466/c467.
  c36..c49 are FREE in all 32 env vertex programs of cache v2.
- Raw vertex constant write: 0x63b378(ctx = *(u32*)0xc255a8, startReg, countFloats, data). SetVectorConstant
  (0x4efe4) always writes 4 floats.
- Shader Select uploads EnvMapCoefficient at 0x3ae60.. (bl 0x3a940 reads global 0x77ec38 set by emu_SetEnvMap 0x3a960).
- SetEnvMapTexture 0x127c78(f1 shininess, r3 tex, f2/f3 scale?, r7 = offset x,y) builds a GL texture matrix that never
  reaches the env shader (only SHADERFLAG_TEXMATRIX programs read it, via NormalMatrix).
- Car pipeline 0x12acc0 (carrefl v4 always takes SetEnvMapTexture; hook 0x12b27c used by carlightmult).

## Plan
1. CPU (car pipeline, per material, before the draw): compute envmat, envXform, fxParams(switch, shininess,
   specularity, lightmult), specmat, lightdir; write c36..c44 with 0x63b378.
2. Cache: rewrite the env vertex programs (EnvTex, Effects.x, spec uv/colour outputs) and fragment programs
   (add env*colour + specdot*colour) to the formula above; verify in rsxfp vp_run / fp interpreter against a
   Python model of the PS2 formula.
3. env2 needs UV2 in the vertex stream: check the PS2-imported DFFs and the PS3 vertex format.
4. Each piece a separate patch (cache file + EBOOT script) so the owner can turn them off.

## Built (2026-12-11, ps2cars_test_4, not tested in game yet)
- patch_carfxps2.py + carfx\carfx.c (clang -m32 PPC, relocated in Python; host test vs Python model: 480 cases, 2.5e-5).
  Hooks: car draw 0x12b3f8 (atomic r17, mesh r28), Select epilogue 0x3b8bc (r29). State = .bss end + 0x70.
  Registers: c28 = (stock coef, scaleX, scaleY, 0.5), c29 = (envmat col1, speccol), c23 = (envmat col0, envcol),
  c30 = (envXform.xy, 0, 1). Stock env draws: c28 = (coef,0,0,0), c23 = c29 = c30 = 0.
  Constant table: 0x7db5e0 + id*28 = [reg, dirty, x, y, z, w, count]; game-thread setter 0x5006c (no program check).
- patch_carfxcache.py v4 (cache v4 sha1 fa80db9e): 15 vertex programs, 13 fragment programs, verified in rsxfp.
- Gaps: env2 (UV2 + Env2Xform), spec-only materials, wheels (renderingWheel), glass alpha, matfx effect check.

## Test 5 (2026-12-11, not tested): wheels no spec (atomic+0x48 == 0x77aed0, RenderWheelAtomicCB 0x612c74),
MatFX envmap required (*(*(mat+[0x7d9ac0])+0x30) == 2) and noFx -> zero colours, patch_carspeconly.py (0x12b00c).
Open: glass = PS2 second pass ONE/ONE (single-pass /alpha is not exact: RSX clamps before blend);
env2 = PS2 DFF UV set 2 (sadler geometry 2 has sets=2) lost by gtatool import, no VP input, Env2Xform state.

## Test 6 (2026-12-11, not tested): env2. carfx.c v3 (Env2Xform port, per-atomic table 512x24 at state+0x80,
stamp at +0x70, .bss +0x3080), c28.x = UV2 switch, c30.z = m (env1 1, env2 X.y); cache v5 (VP reads ATTR1 =
BLENDWEIGHT, input mask bit 1; spec SLT without constant). gtatool --uv2-in-weights (DECISIONS 95): second UV set
in attribute 4 (float pair). UV2 used only when geometry+0x54 ArrayState desc attribute 4 (+0x80) is enabled float2.

## Car base light (2026-12-11): PS2 0x111a90 = SetLightColoursForPedsCarsAndObjects: amb_obj*mult, dir*mult (frame
copies = timecyc, no x1.5), + gp+2320 (BrightnessAddedToAmbient), no interior minimum. Callers (0x270538..) mult =
lights(0x2a3e90) * (0.95*x + 0.05), same as mobile CVehicle::SetupLighting. So carlight x0.667 is literal. Test 7 adds
the PS2 colour filter (patch_ps2colour.py + PS2 TIMECYC.DAT), which the car tests lacked.

## Test 8 (2026-12-11, not tested): glass. patch_carfxps2.py v3 car glue: vertex-alpha mesh (r27) with FX, geometry
MODULATE, lighting on -> pass 1 envcol/speccol 0; pass 2 RwRenderStateSet 0x73d2c SRC/DEST ONE, fog colour 0 (re-set
FOGENABLE 0/1), material colour rgb 0 + SetMaterialProperties 0xce068 (base = 0, alpha kept), draw, restore all
(RwRenderStateGet 0x73dac). Car pipe: flags at frame 0x70, r30 = material colour, mesh+0x30 = material.

## Car base light, PS2 vs PS3 maths (2026-12-18)

PS2, VU1 program 0xce54 (CVCarPipe; pairs 0x5ce540..0x5d1d78, light loop at VU 0x2c0..0x323, read with ps2code\vu.py):
```
col  = 0
dir  (type 1, 0x2ee): col += lightCol * d1020.z * max(N . -L, 0)      ; L into object space with rows 976..978 * s
amb  (type 2, 0x312): col += ambCol * d1020.x
end  (0x2d8..0x2eb):  col = min(col, 255) * d1019                      ; d1019 = material * K (K = 0.00197001 textured)
out:                  FTOI0 (truncate); GS: pixel = (T * col) >> 7
```
d1020 = surfaceProps * 255.00001 (ambient x, diffuse z), as the building pipeline. Point/spot lights types 0x80..0x82.
So per channel: col = trunc(min(255 * (amb*sA + sum D*sD*max(N.L,0)), 255) * mat * K); the material colour multiplies
the clamped light ONCE.

PS3 / mobile (shader text 0x6f2870.., _rwOpenGLLightsSetMaterialProperties, ImplShader.cpp):
```
AmbientLightColor (c20) = white;  MaterialAmbient = sA * mat * ambLight (mat only with MODULATE and a non-white colour)
MaterialDiffuse = sD * mat;       LightingColor = c20 * MaterialAmbient * 1.5 + sum max(dot,0) * DirDiffuse (+ back light -0.2 L)
DiffColor = saturate(LightingColor) * MaterialDiffuse
```
Differences: (1) ambient x1.5 in the shader (carlight 2/3 only removes the CPU x1.5, so car ambient is 1.5x PS2);
(2) coloured materials (car paint) get the ambient times mat twice (mat^2) - the PS2 once; (3) sD outside the clamp on
PS3, inside on PS2; (4) back light (-0.2 * L) on PS3; (5) no truncation (vertex FTOI0, GS >> 7).
Port plan: car draws flagged like ps2bld (own shader flag bit + hash key, twins from the carfx cache), PS2 values in
spare uniforms from carfx.c (amb, dir colour/direction, sA, sD, mat*K), vertex twin = the formula above with floor,
fragment twin = the GS truncation of ps2bld 1.1.0.

### Done 2026-12-18: ps2cars 2.1.0 (testing)
- EBOOT (patch_carfxps2.py + carfx.c carlight_begin/carlight_end): around each car mesh draw the uniform table
  entries 15/16/20 (c36..c38) get c36 = (pAmbient colour * sA*255.00001, sD*255.00001/1.5), c37 = material colour
  * K (alpha * 0.00197001), c38 = (255, 1/255, 0.5, 0); shader flag 0x20000000; restored after the draw. Glass
  pass 2 calls begin again after the colour is zeroed. Hash wrapper XORs "PS2C" 0x50533243 only when the flags
  are lit (0x2) without 0x400380 (= patch_ps2carcache.car_flags), for fragment and vertex alike: a twin fragment
  (colour x 255/128) never meets a stock vertex program. Lookup wrapper falls back without the bit. Both wrappers
  chain onto whatever the call sites call; patch_ps2bld.py chains too, so order does not matter.
- Cache (patch_ps2carcache.py, step carfxcache after fog): 126 vertex twins (88 with directional lights, 38
  ambient only), 69 fragment twins (62 GS-truncated, 3 detail-texture programs only scaled, 7 untextured with
  alpha x 255/128). Each checked in the RSX interpreter against the PS2 formula (and a negative test).
- Known differences left: point/spot lights (PS3 has none), the 1.5 in the light setter cancelled by /1.5 (ulp),
  blending and perspective interpolation in the RSX.

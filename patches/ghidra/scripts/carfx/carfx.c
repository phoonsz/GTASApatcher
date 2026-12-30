/* PS2 car FX values for one car mesh (2026-12-11). Built by patch_carfxps2.py with clang -m32 (PPC32, no TOC,
   absolute addresses) and placed in the code cave; runs on the PS3 in 64-bit mode (32-bit pointers zero-extended).

   PS2 car FX pass, checked against the PS2 v1.03 code on 2026-12-24 (EE 0x506cf0 draw, 0x506460 SetupEnv, 0x506600
   Env2Xform, 0x506ae0 SetupSpec; VU1 program 0x5ce53c, env1 at 0x629, env2 at 0x66a, spec at 0x6b5). Where SkyGfx
   (vehiclePipe.cpp, the first source of this file) differs, the PS2 code is used:
     noFx       = CVisibilityPlugins::GetAtomicId(atomic) & 0x6000
     flags      = material surfaceProps.specular bits: 1 env1, 2 env2, 4 spec
     envmat     = LTM(clump frame, or atomic frame) x inverse(env1Frame)
     envNormal  = N x envmat (object normal, row vector)   -> only .x .y used: columns 0 and 1 of envmat
     envXform   = -(pos - (int)(pos/scl)*scl)/scl, scl = transScale*50, pos = envmat.pos (negated at 0x507290 and
                  0x5072c0, the VU subtracts it: MSUBw 0x639); zw = env scale
     envcolour  = trunc(min(192 x lightmult x shininess, 255)) / 128;  speccolour = trunc(min(96 x specularity x
                  lightmult, 255)) / 128 (MINIi 255, FTOI0 at 0x63e/0x642 and 0x6c7/0x6cb)
   env2 ("x" map, flags 2 without 1): envmat = LTM (env2 frame = identity), envXform from Env2Xform (below, per atomic
     state trans/posx/posy kept in the game's atomic plugin), uv = ((envN.xy - X.xy) * (1, X.y) + UV2) * -scale.
     UV2 = the second UV set, stored by gtatool --uv2-in-weights in the bone weight attribute (RSX ATTR1); used only
     when the mesh's vertex description has that attribute (float pair), else 0.
   Normals: the PS2 has byte / 128, the RSX gets that / NSCALE (patch_ps2carcache.py), so envmat's columns are sent times
     NSCALE and the glint, quadratic in the normal, gets its 2 n (n.L) times NSCALE^2.
   Output st[] (16 floats, uploaded as vertex constants by the Select hook):
     c28 = (UV2 switch s, scaleX, scaleY, 2 NSCALE^2)
     c29 = (envmat col1, speccolour)   c23 = (envmat col0, envcolour)   c30 = (envXform.x, envXform.y, m, 1)
     env1: s = 0, m = 1; env2: s = 1 (0 without UV2), m = envXform.y
   st[24] = 1 when the values are for the mesh about to be drawn. noFx, no MatFX envmap (the PS2 sets the material up
   for this pipeline only with that effect, 0x3c8cf0): colours 0 (no FX, as the PS2), not the stock maths. Wheels get
   their spec like every part: neither the PS2 draw 0x506cf0 nor its wheel callback 0x290c00 leaves it out (SkyGfx
   does), and a savestate holds the spec packet of a wheel rim (2026-12-24). */
#include "env1frame.h"

typedef unsigned int u32;
typedef unsigned short u16;
typedef unsigned char u8;
typedef signed char s8;

#ifndef P
#define P(a) ((unsigned long)(a))
#endif
#define W(a) (*(volatile u32 *)P(a))
#define FL(a) (*(volatile float *)P(a))

#define ENV_PLUGIN_OFFSET 0x78f8b4u  /* CCustomCarEnvMapPipeline::ms_envMapPluginOffset */
#define SPEC_PLUGIN_OFFSET 0x78f8c8u /* ms_specularMapPluginOffset (stored by 0x12bd84) */
#define LIGHTMULT 0x78f8bcu          /* m_EnvMapLightingMult (SetFxEnvMapLightMult 0x1273e0) */
#define VIS_PLUGIN_OFFSET 0x7ca15cu  /* CVisibilityPlugins atomic plugin offset (GetAtomicId 0x611f78) */
#define MATFX_PLUGIN_OFFSET 0x7d9ac0u /* RpMatFXMaterialGetEffects 0x45f80: *(*(mat + off) + 0x30) */

#define NSCALE (1.0f + 1.0f / 255.0f)

/* get absolute fractional part of pos/scl, or 1 - fractional part (SkyGfx scaledfract) */
static float scaledfract(float pos, float scl)
{
    int i;
    float f;
    if (scl == 0.0f)
        return 0.0f;
    i = (int)(pos / scl);
    f = ((float)i * scl - pos) / scl;
    if (f < 0.0f)
        f = -f;
    return (i & 1) ? f : 1.0f - f;
}

/* Per-atomic env2 data (PS2 CustomEnvMapPipeAtomicData: trans, posx, posy), in the game's own atomic plugin 0x253f2f4, which the
   PS3 registers (0x12bc04) and never uses: this is AllocEnvMapPipeAtomicData 0x12bdb4 with CPool::New 0x67a5b4 written out
   (a call from this 32-bit code would write into its frame). A new part starts at 0, 0, 0 and the plugin's destructor
   (0x12a2ac) gives the data back, as on the PS2. Up to 2.5.0 a table by the atomic's address stood here: a new car's parts
   got what a deleted car's parts had left there, so its door and its body showed different places of the reflection.
   pool: objects, flags (0x80 = free), size, last index. Full pool: zeros for this draw. */
#define ENV2_PLUGIN_OFFSET 0x78f8c0u /* ms_envMapAtmPluginOffset */
#define ENV2_POOL 0x78f8c4u          /* m_gEnvMapPipeAtmDataPool */
static float *env2data(float *st, u32 atomic)
{
    u32 slot = atomic + W(ENV2_PLUGIN_OFFSET), data = W(slot), pool = W(ENV2_POOL), n, k;
    float *d;
    if (data != 0)
        return (float *)P(data);
    d = st + 28;
    if (pool != 0) {
        n = W(pool + 8);
        k = W(pool + 12);
        for (data = 0; data < n; data++) {
            volatile u8 *f;
            k = k >= n - 1 ? 0 : k + 1; /* starts at 0xffffffff: + 1 would leave the 32 bits */
            f = (volatile u8 *)P(W(pool + 4) + k);
            if (*f & 0x80) {
                *f = (*f + 1) & 0x7f;
                d = (float *)P(W(pool) + 12 * k);
                W(slot) = W(pool) + 12 * k;
                break;
            }
        }
        W(pool + 12) = k;
    }
    d[0] = d[1] = d[2] = 0.0f;
    return d;
}

/* the PS2's vertex colour: float 0..255 to an integer, 128 = 1.0 */
static float fxcolour(float c)
{
    if (c > 255.0f)
        c = 255.0f;
    return (float)(int)c * (1.0f / 128.0f);
}

static float fracscl(float pos, float scl)
{
    if (scl == 0.0f)
        return 0.0f;
    return (pos - (float)(int)(pos / scl) * scl) / scl;
}

void carfx_compute(u32 atomic, u32 inst, float *st)
{
    u32 *flag = (u32 *)(st + 24);
    u32 mat, flags, env, spec, clump, frame;
    float shin = 0.0f, specy = 0.0f, lm, px, py;
    const float *L;
    int i;

    *flag = 0;
    mat = W(inst + 0x30);
    flags = W(mat + 0x10);
    env = W(mat + W(ENV_PLUGIN_OFFSET));
    spec = W(mat + W(SPEC_PLUGIN_OFFSET));
    if (env == 0)
        return; /* the PS3 pipeline takes no env path without env data */
    lm = FL(LIGHTMULT);
    {
        u32 fx = W(mat + W(MATFX_PLUGIN_OFFSET));
        int nofx = (*(volatile u16 *)P(atomic + W(VIS_PLUGIN_OFFSET) + 2) & 0x6000) != 0;
        int envmap = fx != 0 && W(fx + 0x30) == 2; /* PS2: no FX unless the MatFX effect is ENVMAP */
        if (!nofx && envmap) {
            if (flags & 3)
                shin = (float)*(volatile u8 *)P(env + 4) * (1.0f / 255.0f);
            if ((flags & 4) && spec)
                specy = FL(spec);
        }
    }

    clump = W(atomic + 0x3c);
    frame = clump ? W(clump + 4) : W(atomic + 4);
    L = (const float *)P(frame + 0x50); /* RwFrame ltm: right 0, up 4, at 8, pos 12 (floats) */

    if (!(flags & 1) && (flags & 2)) {
        /* env2: CCustomCarEnvMapPipeline::Env2Xform (PS2 0x506600) with envmat = LTM */
        float *a = env2data(st, atomic);
        float sclx = (float)*(volatile s8 *)P(env + 2) * 0.125f * 50.0f;
        float scly = (float)*(volatile s8 *)P(env + 3) * 0.125f * 50.0f;
        float val1 = scaledfract(L[12], sclx) + scaledfract(L[13], scly);
        float val2 = scaledfract(a[1], sclx) + scaledfract(a[2], scly);
        float dx = L[12] - a[1], dy = L[13] - a[2], d = val2 - val1, trans, ty;
        u32 geom = W(atomic + 0x18), vb = geom ? W(geom + 0x54) : 0;
        if (d < 0.0f)
            d = -d;
        /* PS2 0x506950, 0x5069a8: back only when the car moved AND moved against its up (front) axis; SkyGfx has
           "or". The PS2 normalizes both vectors first, which does not change the sign */
        if (dx * dx + dy * dy > 0.0f && dx * L[4] + dy * L[5] < 0.0f) {
            trans = a[0] - d;
            if (trans < 0.0f)
                trans += 1.0f;
        } else {
            trans = a[0] + d;
            if (trans >= 1.0f)
                trans -= 1.0f;
        }
        a[0] = trans;
        ty = L[8] + L[9];
        if (ty > 0.1f)
            ty = 0.1f;
        if (ty < 0.0f)
            ty = 0.0f;
        if (L[10] < 0.0f)
            ty = 1.0f - ty;
        a[1] = L[12];
        a[2] = L[13];
        for (i = 0; i < 3; i++) {
            st[8 + i] = L[4 * i + 0];
            st[4 + i] = L[4 * i + 1];
        }
        /* ArrayState (geometry +0x54): description at +0x30, 20 bytes per attribute, bone weight = attribute 4:
           enabled u8 +0, count +4, format +0x10 (0 float) */
        st[0] = (vb && *(volatile u8 *)P(vb + 0x80) && W(vb + 0x84) == 2 && W(vb + 0x90) == 0) ? 1.0f : 0.0f;
        st[12] = trans;
        st[13] = ty;
        st[14] = ty;
    } else {
        for (i = 0; i < 3; i++) {
            const float *row = L + 4 * i;
            st[8 + i] = row[0] * R[0][0] + row[1] * R[0][1] + row[2] * R[0][2]; /* envmat[i][0]: column 0 */
            st[4 + i] = row[0] * R[1][0] + row[1] * R[1][1] + row[2] * R[1][2]; /* envmat[i][1]: column 1 */
        }
        px = L[12] * R[0][0] + L[13] * R[0][1] + L[14] * R[0][2];
        py = L[12] * R[1][0] + L[13] * R[1][1] + L[14] * R[1][2];
        st[0] = 0.0f;
        st[12] = -fracscl(px, (float)*(volatile s8 *)P(env + 2) * 0.125f * 50.0f);
        st[13] = -fracscl(py, (float)*(volatile s8 *)P(env + 3) * 0.125f * 50.0f);
        st[14] = 1.0f;
    }
    st[1] = (float)*(volatile s8 *)P(env + 0) * 0.125f;
    st[2] = (float)*(volatile s8 *)P(env + 1) * 0.125f;
    st[3] = 2.0f * NSCALE * NSCALE;
    for (i = 0; i < 3; i++) {
        st[4 + i] *= NSCALE;
        st[8 + i] *= NSCALE;
    }
    st[7] = fxcolour(96.0f * specy * lm);
    st[11] = fxcolour(192.0f * lm * shin);
    st[15] = 1.0f;
    *flag = 1;
}

/* ---- PS2 car base light (2026-12-18). Values for the car light twins of patch_ps2carcache.py, through the game's
   uniform table like ps2bld\ps2bld.c (ids 15, 16, 20 = c36, c37, c38, never set by EmuShader::Select; the old
   contents are saved and written back after the draw). Shader flag 0x20000000 selects the twins.
   PS2 car VU1 code 0xce54 (ghidra\CARFX-PS2-PLAN.md), per vertex:
     col = toByte(min(sum_dir lightCol * d1020.z * max(N.-L, 0) + ambCol * d1020.x, 255) * d1019)
     d1020 = surfaceProps * 255.00001 (ambient x, diffuse z); d1019 = material colour * K (alpha * 0.00197001),
     K = 0.00197001 with a texture, 1/255 without; colour white unless geometry flag 0x40 (helper 0x38e6e8).
   PS3: ambCol = pAmbient's RpLight colour (*0x7ca10c, colour at +0x18, used when its flag 1 is set);
   the directional colours stay in the shader's DirLight*DiffuseColor, which the light setter multiplies by 1.5
   (0x3249c, constant 0x32328), so the diffuse scale goes as d1020.z / 1.5.
   Light and normal (2026-12-24): the PS2 turns each light direction d into object space, L = d x inverse(LTM) x s with
   s = |row 2 of the inverse| (0x391f08; rows sent with w = s by 0x3919e8, multiplied in the VU at 0x84..0x86), and takes
   N . -L with the vertex normal as it is. An orthonormal LTM (flags & 3 = 3) uses its transpose and s = 1. So a wheel
   scaled by k gets the sun times 1 / k^2. The same number for every light: (N x NM) . -d, NM[j][i] = s inverse[i][j].
   NM goes times NSCALE (see above) by columns: c39.xyz, c40.xyz, (c39.w, c40.w, c38.z).
   c36 = (amb * d1020.x, d1020.z / 1.5)   c37 = d1019   c38 = (255, 1/255, NM[2][2], 0)
   c39 = (NM[0][0], NM[1][0], NM[2][0], NM[0][2])   c40 = (NM[0][1], NM[1][1], NM[2][1], NM[1][2])
   ids 15, 16, 20, 21, 22; no program of the game reads c39 / c40 (GreenGrade, BlueGrade).
   state (0x100 bytes): [0..19] values, [20..39] saved floats, [40..44] saved counts, [45] active */
#define CL_N 5u
#define CL_SAVED 20u
#define CL_COUNTS 40u
#define CL_ACTIVE 45u
#define CL_TABLE 0x7db5e0u
#define CL_SFLAGS 0x7d9938u
#define CL_SELDIRTY 0x77eb90u
#define CL_AMBIENT 0x7ca10cu  /* pAmbient */
#define CL_DIRECT 0x7ca110u   /* pDirect */
#define CL_BIT 0x20000000u
#define B8(a) (*(volatile u8 *)P(a))

static float clbits(u32 w)
{
    union { u32 u; float f; } x;
    x.u = w;
    return x.f;
}

static u32 clentry(u32 k)
{
    return CL_TABLE + 28u * (k < 2 ? 15u + k : 18u + k);
}

static void clput4(u32 e, const volatile float *v)
{
    u32 i, diff = 0;
    for (i = 0; i < 4; i++)
        if (FL(e + 8 + 4 * i) != v[i])
            diff = 1;
    if (W(e + 0x18) != 4)
        diff = 1;
    W(e + 0x18) = 4;
    if (diff) {
        for (i = 0; i < 4; i++)
            FL(e + 8 + 4 * i) = v[i];
        B8(e + 4) = 1;
    }
}

/* NM of the frame's LTM m (right, up, at: 4 words each, flags in the first w) */
static void clnormal(const volatile float *m, volatile float *st)
{
    float c[9], s = NSCALE;
    u32 i, j;
    if ((((const volatile u32 *)m)[3] & 3) == 3) {
        for (j = 0; j < 3; j++)
            for (i = 0; i < 3; i++)
                c[3 * j + i] = m[4 * j + i];
    } else {
        float a = m[0], b = m[1], d = m[2], e = m[4], f = m[5], g = m[6], h = m[8], k = m[9], l = m[10], det;
        c[0] = f * l - g * k;             /* inverse[i][j] = c[3 j + i] / det */
        c[1] = g * h - e * l;
        c[2] = e * k - f * h;
        c[3] = d * k - b * l;
        c[4] = a * l - d * h;
        c[5] = b * h - a * k;
        c[6] = b * g - d * f;
        c[7] = d * e - a * g;
        c[8] = a * f - b * e;
        det = a * c[0] + b * c[1] + d * c[2];
        det = det != 0.0f ? 1.0f / det : 0.0f;
        for (i = 0; i < 9; i++)
            c[i] *= det;
        s *= (float)__builtin_sqrt((double)(c[2] * c[2] + c[5] * c[5] + c[8] * c[8]));
    }
    for (j = 0; j < 3; j++) {
        st[12 + j] = c[3 * j] * s;
        st[16 + j] = c[3 * j + 1] * s;
    }
    st[15] = c[2] * s;
    st[19] = c[5] * s;
    st[10] = c[8] * s;
}

/* a burnt part's material is already darkened by the glue (colour / 8, surface ambient and diffuse 0), as Android
   draws it. called before the draw, and again before the PS2's second (FX only) pass of a glass mesh, whose material colour
   the glue has set to 0 by then: the values follow the material, the saved table contents stay the first ones */
void carlight_begin(u32 mat, u32 flags, volatile float *st, u32 atomic)
{
    volatile u32 *sw = (volatile u32 *)st;
    int textured = (flags & 0x84) != 0 && W(mat) != 0; /* rpGEOMETRYTEXTURED|TEXTURED2 and material->texture */
    float k = textured ? clbits(0x3B011B50u) : clbits(0x3B808081u);
    float ka = clbits(0x3B011B50u);
    float sa = FL(mat + 0xC) * 255.00001f;
    float sd = FL(mat + 0x14) * 255.00001f;
    u32 amb = W(CL_AMBIENT), dir = W(CL_DIRECT), i, c[4];

    for (i = 0; i < 3; i++)
        st[i] = (amb != 0 && (B8(amb + 2) & 1)) ? FL(amb + 0x18 + 4 * i) * sa : 0.0f;
    /* a wreck (WorldReplaceNormalLightsWithScorched 0x60c880, from SetupVehiclePedLights 0x36e3b8): ambient 0.18 grey
       and pDirect's flags 0, so on the PS2 no light but the ambient reaches the car; the shader's directional slots
       may still hold the last lights, so their scale goes to 0 */
    st[3] = (dir != 0 && (B8(dir + 2) & 1)) ? sd / 1.5f : 0.0f;
    for (i = 0; i < 4; i++)
        c[i] = (flags & 0x40) ? B8(mat + 4 + i) : 255u;
    st[4] = (float)c[0] * k;
    st[5] = (float)c[1] * k;
    st[6] = (float)c[2] * k;
    st[7] = (float)c[3] * ka;
    st[8] = 255.0f;
    st[9] = clbits(0x3B808081u);
    st[11] = 0.0f;
    clnormal((const volatile float *)P(W(atomic + 4) + 0x50), st);

    for (i = 0; i < CL_N; i++) {
        u32 e = clentry(i), j;
        if (!sw[CL_ACTIVE]) {
            for (j = 0; j < 4; j++)
                sw[CL_SAVED + 4 * i + j] = W(e + 8 + 4 * j);
            sw[CL_COUNTS + i] = W(e + 0x18);
        }
        clput4(e, st + 4 * i);
    }
    B8(CL_SELDIRTY) = 1;
    W(CL_SFLAGS) = W(CL_SFLAGS) | CL_BIT;
    sw[CL_ACTIVE] = 1;
}

void carlight_end(volatile float *st)
{
    volatile u32 *sw = (volatile u32 *)st;
    u32 i;

    if (!sw[CL_ACTIVE])
        return;
    sw[CL_ACTIVE] = 0;
    W(CL_SFLAGS) = W(CL_SFLAGS) & ~CL_BIT;
    for (i = 0; i < CL_N; i++) {
        u32 e = clentry(i), j, diff = 0;
        if (sw[CL_COUNTS + i] == 0)  /* never set before: keep ours */
            continue;
        for (j = 0; j < 4; j++)
            if (W(e + 8 + 4 * j) != sw[CL_SAVED + 4 * i + j])
                diff = 1;
        if (W(e + 0x18) != sw[CL_COUNTS + i])
            diff = 1;
        if (diff) {
            for (j = 0; j < 4; j++)
                W(e + 8 + 4 * j) = sw[CL_SAVED + 4 * i + j];
            W(e + 0x18) = sw[CL_COUNTS + i];
            B8(e + 4) = 1;
        }
    }
    B8(CL_SELDIRTY) = 1;
}

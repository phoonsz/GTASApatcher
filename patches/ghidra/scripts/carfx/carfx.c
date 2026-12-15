/* PS2 car FX values for one car mesh (2026-12-11). Built by patch_carfxps2.py with clang -m32 (PPC32, no TOC,
   absolute addresses) and placed in the code cave; runs on the PS3 in 64-bit mode (32-bit pointers zero-extended).

   PS2 (SkyGfx vehiclePipe.cpp CustomPipeRenderCB_PS2 + ps2CarFxVS.hlsl, the PS2 car FX pass):
     noFx       = CVisibilityPlugins::GetAtomicId(atomic) & 0x6000
     flags      = material surfaceProps.specular bits: 1 env1, 2 env2, 4 spec
     envmat     = LTM(clump frame, or atomic frame) x inverse(env1Frame)
     envNormal  = N x envmat (object normal, row vector)   -> only .x .y used: columns 0 and 1 of envmat
     envXform   = frac-like (pos - (int)(pos/scl)*scl)/scl, scl = transScale*50, pos = envmat.pos; zw = env scale
     envcolour  = 192/128 x shininess x lightmult;  speccolour = 96/128 x specularity x lightmult
   env2 ("x" map, flags 2 without 1): envmat = LTM (env2 frame = identity), envXform from Env2Xform (below, per atomic
     state trans/posx/posy kept in a table after the state), uv = ((envN.xy - X.xy) * (1, X.y) + UV2) * -scale.
     UV2 = the second UV set, stored by gtatool --uv2-in-weights in the bone weight attribute (RSX ATTR1); used only
     when the mesh's vertex description has that attribute (float pair), else 0.
   Output st[] (16 floats, uploaded as vertex constants by the Select hook):
     c28 = (UV2 switch s, scaleX, scaleY, 0.5)
     c29 = (envmat col1, speccolour)   c23 = (envmat col0, envcolour)   c30 = (envXform.x, envXform.y, m, 1)
     env1: s = 0, m = 1; env2: s = 1 (0 without UV2), m = envXform.y
   st[24] = 1 when the values are for the mesh about to be drawn. noFx, no MatFX envmap: colours 0 (no FX, as the
   PS2), not the stock maths. Wheels (render callback RenderWheelAtomicCB): no spec. */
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
#define WHEEL_CB 0x77aed0u           /* descriptor of CVisibilityPlugins::RenderWheelAtomicCB 0x612c74 (set at 0x2a6e80) */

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

/* Per-atomic env2 data (PS2 CustomEnvMapPipeAtomicData: trans, posx, posy; new = 0, 0, 0), in a table of
   ENV2_SLOTS entries {atomic, stamp, trans, posx, posy, pad} at st + 0x80; st + 0x70 = stamp counter. Probe 8 slots
   from a hash of the atomic; a full probe evicts the oldest stamp. */
#define ENV2_SLOTS 512u
static float *env2data(float *st, u32 atomic)
{
    volatile u32 *stamp = (volatile u32 *)((char *)st + 0x70);
    volatile u32 *tab = (volatile u32 *)((char *)st + 0x80);
    u32 h = ((atomic >> 4) * 2654435761u) >> 23, k, best = 0, oldest = 0xffffffffu, freeslot = 0xffffffffu;
    *stamp += 1;
    for (k = 0; k < 8; k++) {
        volatile u32 *e = tab + 6 * ((h + k) & (ENV2_SLOTS - 1));
        if (e[0] == atomic) {
            e[1] = *stamp;
            return (float *)(e + 2);
        }
        if (e[0] == 0 && freeslot == 0xffffffffu)
            freeslot = (h + k) & (ENV2_SLOTS - 1);
        if (e[1] < oldest) {
            oldest = e[1];
            best = (h + k) & (ENV2_SLOTS - 1);
        }
    }
    {
        volatile u32 *e = tab + 6 * (freeslot != 0xffffffffu ? freeslot : best);
        float *d = (float *)(e + 2);
        e[0] = atomic;
        e[1] = *stamp;
        d[0] = d[1] = d[2] = 0.0f;
        return d;
    }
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
        int wheel = W(atomic + 0x48) == WHEEL_CB; /* PS2 renderingWheel: no spec on wheels */
        if (!nofx && envmap) {
            if (flags & 3)
                shin = (float)*(volatile u8 *)P(env + 4) * (1.0f / 255.0f);
            if ((flags & 4) && spec && !wheel)
                specy = FL(spec);
        }
    }

    clump = W(atomic + 0x3c);
    frame = clump ? W(clump + 4) : W(atomic + 4);
    L = (const float *)P(frame + 0x50); /* RwFrame ltm: right 0, up 4, at 8, pos 12 (floats) */

    if (!(flags & 1) && (flags & 2)) {
        /* env2: SkyGfx CCustomCarEnvMapPipeline__Env2Xform with envmat = LTM */
        float *a = env2data(st, atomic);
        float sclx = (float)*(volatile s8 *)P(env + 2) * 0.125f * 50.0f;
        float scly = (float)*(volatile s8 *)P(env + 3) * 0.125f * 50.0f;
        float val1 = scaledfract(L[12], sclx) + scaledfract(L[13], scly);
        float val2 = scaledfract(a[1], sclx) + scaledfract(a[2], scly);
        float dx = L[12] - a[1], dy = L[13] - a[2], d = val2 - val1, trans, ty;
        u32 geom = W(atomic + 0x18), vb = geom ? W(geom + 0x54) : 0;
        if (d < 0.0f)
            d = -d;
        /* PS2: if (dot(diff,diff) > 0 || (normalize, dot(diff, up) < 0)): the second test only runs for diff = 0,
           where it is false */
        if (dx * dx + dy * dy > 0.0f) {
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
        st[12] = fracscl(px, (float)*(volatile s8 *)P(env + 2) * 0.125f * 50.0f);
        st[13] = fracscl(py, (float)*(volatile s8 *)P(env + 3) * 0.125f * 50.0f);
        st[14] = 1.0f;
    }
    st[1] = (float)*(volatile s8 *)P(env + 0) * 0.125f;
    st[2] = (float)*(volatile s8 *)P(env + 1) * 0.125f;
    st[3] = 0.5f;
    st[7] = 96.0f / 128.0f * specy * lm;
    st[11] = 192.0f / 128.0f * shin * lm;
    st[15] = 1.0f;
    *flag = 1;
}

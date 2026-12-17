/* PS2 building lighting for one building mesh (v4, 2026-12-17). Built by patch_ps2bld.py with clang (PPC32, no
   TOC, absolute addresses, no writable data); runs on the PS3 in 64-bit mode (32-bit pointers zero-extended).
   Main thread only (the building render callbacks); nothing here touches the GPU.

   PS2 (VU1 building code and its EE feed, docs\PS2-BUILDING-LIGHTING.md):
     ambient byte = min(trunc(255 * m_fAmbient * gfLaRiotsLightMult), 255)        (PS2 0x4c0650, 0x4c07b8)
     A            = byte / 255.1 * (surfaceProps.ambient * 255.00001)            (d975 x d1020.x)
     M            = material colour * K, alpha * 0.00197001                       (d1019, helper 0x38e6e8)
     K            = 0.00197001 (0x3B011B50) with a texture, 1/255 (0x3B808081) without
   Material colour only with geometry flag 0x40 (rpGEOMETRYMODULATEMATERIALCOLOR), else white.

   The values go to the shaders the way the game sends its own: the uniform table 0x7db5e0 (25 entries of 28 bytes:
   register, dirty byte at +4, 4 floats at +8, float count at +0x18; RQShader::SetVectorConstant 0x5006c fills it,
   0x504e8 queues the dirty entries with the next shader select). Ids 15, 16, 20 (registers c36, c37, c38:
   ContrastMult, ContrastAdd, RedGrade) are never set by EmuShader::Select 0x3acd8, so nothing overwrites them
   between here and the draw. Their previous contents are saved and written back after the draw, so the
   post-effect shaders that own them get their values again (through the same table, so the GPU follows).
   0x77eb90 = 1 makes Select queue the table even when the shader did not change (as the matrix setters do).
   Shader flag 0x10000000 (curShaderStateFlags 0x7d9938) selects the PS2 programs (patch_ps2bldcache.py twins).
   Only prelit geometry (flag 8): the twins read the vertex colour. */
typedef unsigned int u32;
typedef unsigned char u8;

#define P(a) ((unsigned long)(a))
#define W(a) (*(volatile u32 *)P(a))
#define B(a) (*(volatile u8 *)P(a))
#define FL(a) (*(volatile float *)P(a))

#define AMBIENT 0xa7756cu  /* CTimeCycle::m_fAmbientRed, Green +4, Blue +8 (GetAmbientRed 0x37ecf4) */
#define RIOTS 0x7bc7a8u    /* gfLaRiotsLightMult (GetAmbientRed multiplies by it) */
#define TABLE 0x7db5e0u    /* uniform table */
#define SFLAGS 0x7d9938u   /* curShaderStateFlags */
#define SELDIRTY 0x77eb90u /* Select queues the uniforms when set */
#define BIT 0x10000000u

/* state (floats/words, 0x80 bytes): [0..11] values for ids 15, 16, 20; [12..23] saved floats; [24..26] saved
   counts; [27] active */
#define ST_SAVED 12
#define ST_COUNT 24
#define ST_ACTIVE 27

static float bits(u32 w)
{
    union { u32 u; float f; } x;
    x.u = w;
    return x.f;
}

static u32 entry(u32 k)
{
    return TABLE + 28u * (k == 0 ? 15u : k == 1 ? 16u : 20u);
}

/* SetVectorConstant 0x5006c for 4 floats: count = 4; copy and mark dirty only when a value differs */
static void put4(u32 e, const volatile float *v, u32 count)
{
    u32 i, diff = 0;
    for (i = 0; i < 4; i++)
        if (FL(e + 8 + 4 * i) != v[i])
            diff = 1;
    if (W(e + 0x18) != count)
        diff = 1;
    W(e + 0x18) = count;
    if (diff) {
        for (i = 0; i < 4; i++)
            FL(e + 8 + 4 * i) = v[i];
        B(e + 4) = 1;
    }
}

void ps2bld_begin(u32 mat, u32 flags, volatile float *st)
{
    volatile u32 *sw = (volatile u32 *)st;
    int textured = (flags & 0x84) != 0 && W(mat) != 0; /* rpGEOMETRYTEXTURED|TEXTURED2 and material->texture */
    float k = textured ? bits(0x3B011B50u) : bits(0x3B808081u);
    float ka = bits(0x3B011B50u);
    float riots = FL(RIOTS);
    float surf = FL(mat + 0xC) * 255.00001f;
    u32 i, c[4];

    sw[ST_ACTIVE] = 0;
    if (!(flags & 8))
        return;
    for (i = 0; i < 3; i++) {
        float a = FL(AMBIENT + 4 * i) * riots;
        int b = (int)(a * 255.0f);
        if (b > 255)
            b = 255;
        st[i] = (float)b / 255.1f * surf;
    }
#ifdef PS2BLD_DIAG /* diagnostic build: every mesh drawn through the patch turns red */
    st[0] = 255.0f; st[1] = 0.0f; st[2] = 0.0f;
#endif
    st[3] = 1.0f;
    for (i = 0; i < 4; i++)
        c[i] = (flags & 0x40) ? B(mat + 4 + i) : 255u;
    st[4] = (float)c[0] * k;
    st[5] = (float)c[1] * k;
    st[6] = (float)c[2] * k;
    st[7] = (float)c[3] * ka;
    st[8] = 255.0f;
    st[9] = bits(0x3B808081u);
    st[10] = 0.5f;
    st[11] = 0.0f;

    for (i = 0; i < 3; i++) {
        u32 e = entry(i), j;
        for (j = 0; j < 4; j++)
            sw[ST_SAVED + 4 * i + j] = W(e + 8 + 4 * j);
        sw[ST_COUNT + i] = W(e + 0x18);
        put4(e, st + 4 * i, 4);
    }
    B(SELDIRTY) = 1;
    W(SFLAGS) = W(SFLAGS) | BIT;
    sw[ST_ACTIVE] = 1;
}

void ps2bld_end(volatile float *st)
{
    volatile u32 *sw = (volatile u32 *)st;
    u32 i;

    if (!sw[ST_ACTIVE])
        return;
    sw[ST_ACTIVE] = 0;
    W(SFLAGS) = W(SFLAGS) & ~BIT;
    for (i = 0; i < 3; i++) {
        u32 e = entry(i), j, diff = 0;
        if (sw[ST_COUNT + i] == 0)  /* never set before: keep ours (table = register, the owner's set will differ) */
            continue;
        for (j = 0; j < 4; j++)
            if (W(e + 8 + 4 * j) != sw[ST_SAVED + 4 * i + j])
                diff = 1;
        if (W(e + 0x18) != sw[ST_COUNT + i])
            diff = 1;
        if (diff) {
            for (j = 0; j < 4; j++)
                W(e + 8 + 4 * j) = sw[ST_SAVED + 4 * i + j];
            W(e + 0x18) = sw[ST_COUNT + i];
            B(e + 4) = 1;
        }
    }
    B(SELDIRTY) = 1;
}

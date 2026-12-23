/* PS2 ped light for one skinned mesh (2026-12-21). Built by patch_ps2ped.py with clang (PPC32, no TOC, no writable
   data). The PS2 skinned ped VU1 program shares the car light code (patch_ps2pedcache.py), so the values are the
   car's (carfx\carfx.c carlight_begin / carlight_end, copied here with the ped flag):
     c36 = (pAmbient colour * surfAmbient * 255.00001, surfDiffuse * 255.00001 / 1.5)  (0 when the light is off)
     c37 = material colour * K (0.00197001 textured, 1/255 untextured), alpha * 0.00197001
     c38 = (255, 1/255, 0.5, 0)
   Set for every mesh of the default render callback 0xce998; only skinned lit shaders pick a twin (hash wrapper),
   the rest never read c36..c38, which are put back after the draw. */
typedef unsigned int u32;
typedef unsigned char u8;
#define P(a) ((unsigned long)(a))
#define W(a) (*(volatile u32 *)P(a))
#define FL(a) (*(volatile float *)P(a))
#define CL_TABLE 0x7db5e0u
#define CL_SFLAGS 0x7d9938u
#define CL_SELDIRTY 0x77eb90u
#define CL_AMBIENT 0x7ca10cu  /* pAmbient */
#define CL_DIRECT 0x7ca110u   /* pDirect */
#define CL_BIT 0x08000000u
#define B8(a) (*(volatile u8 *)P(a))

static float clbits(u32 w)
{
    union { u32 u; float f; } x;
    x.u = w;
    return x.f;
}

static u32 clentry(u32 k)
{
    return CL_TABLE + 28u * (k == 0 ? 15u : k == 1 ? 16u : 20u);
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


#ifdef PS2PED_DIAG
/* Diagnostic build only (PS2PED_DIAG=1 at build time): the game clock and the weather are held at DG_HOUR:DG_MIN,
   weather DG_WEATHER (old = new = forced), like the PCSX2 cheat for the PS2, and every 10 s of play the distinct
   light inputs of the ped meshes drawn (pAmbient colour, pDirect colour, surface ambient / diffuse, material colour)
   go to /dev_hdd0/tmp/pedlight.txt. State words 32.. of the 0x400-byte block. */
#define DG_HOUR 14
#define DG_MIN 42
#define DG_WEATHER 11            /* EXTRASUNNY_VEGAS */
#define CLK_H 0xa5fc9au          /* CClock::ms_nGameClockHours (u8), minutes +1, seconds u16 at 0xa5fc9c */
#define WX_OLD 0xc09730u         /* CWeather::OldWeatherType, NewWeatherType +2, ForcedWeatherType +4 (s16) */
#define TIMER_MS 0xa77df0u
#define DG_N 12
#define DG_W 11
typedef unsigned long long u64;
static long dsc(u32 num, u32 a, u32 b, u32 c, u32 d)
{
    register long r3 __asm__("r3") = a;
    register long r4 __asm__("r4") = b;
    register long r5 __asm__("r5") = c;
    register long r6 __asm__("r6") = d;
    register long r7 __asm__("r7") = 0;
    register long r8 __asm__("r8") = 0;
    register long r11 __asm__("r11") = num;
    __asm__ volatile("sc" : "+r"(r3), "+r"(r4), "+r"(r5), "+r"(r6), "+r"(r7), "+r"(r8), "+r"(r11) : : "r0", "r9",
                     "r10", "r12", "cr0", "ctr", "memory");
    return r3;
}
static char *ds(char *o, const char *t) { while (*t) *o++ = *t++; return o; }
static char *dd(char *o, int v)
{
    char b[12];
    int n = 0;
    u32 u = v < 0 ? (u32)-v : (u32)v;
    if (v < 0) *o++ = '-';
    do { b[n++] = (char)('0' + u % 10); u /= 10; } while (u);
    while (n) *o++ = b[--n];
    return o;
}
static char *df(char *o, float f)          /* value with 4 decimals */
{
    int i = (int)(f * 10000.0f + (f < 0 ? -0.5f : 0.5f)), a = i < 0 ? -i : i, k;
    if (i < 0) *o++ = '-';
    o = dd(o, a / 10000);
    *o++ = '.';
    for (k = 1000; k; k /= 10) *o++ = (char)('0' + (a / k) % 10);
    return o;
}
static void dg_hold(void)
{
    B8(CLK_H) = DG_HOUR;
    B8(CLK_H + 1) = DG_MIN;
    *(volatile unsigned short *)P(CLK_H + 2) = 0;
    *(volatile short *)P(WX_OLD) = DG_WEATHER;
    *(volatile short *)P(WX_OLD + 2) = DG_WEATHER;
    *(volatile short *)P(WX_OLD + 4) = DG_WEATHER;
}
static void dg_note(volatile float *st, u32 mat, u32 amb, u32 dir, u32 flags)
{
    volatile u32 *sw = (volatile u32 *)st;
    float v[DG_W];
    u32 i, j, n = sw[33];
    for (i = 0; i < 3; i++) {
        v[i] = amb ? FL(amb + 0x18 + 4 * i) : -1.0f;
        v[3 + i] = dir ? FL(dir + 0x18 + 4 * i) : -1.0f;
    }
    v[6] = FL(mat + 0xC);
    v[7] = FL(mat + 0x14);
    v[8] = (flags & 0x40) ? (float)B8(mat + 4) : 255.0f;
    v[9] = (flags & 0x40) ? (float)B8(mat + 5) : 255.0f;
    v[10] = (flags & 0x40) ? (float)B8(mat + 6) : 255.0f;
    for (i = 0; i < n; i++) {
        for (j = 0; j < DG_W && st[40 + DG_W * i + j] == v[j]; j++)
            ;
        if (j == DG_W) { sw[40 + DG_W * DG_N + i]++; return; }
    }
    if (n >= DG_N) { sw[34]++; return; }
    for (j = 0; j < DG_W; j++) st[40 + DG_W * n + j] = v[j];
    sw[40 + DG_W * DG_N + n] = 1;
    sw[33] = n + 1;
}
static void dg_flush(volatile float *st)
{
    volatile u32 *sw = (volatile u32 *)st;
    u32 now = W(TIMER_MS), i, j, fd = 0;
    u64 nw = 0;
    char buf[1400], *o = buf;
    if (sw[32] == 0) { sw[32] = now; return; }
    if (now - sw[32] < 10000u) return;
    sw[32] = now;
    o = ds(o, "pedlight diag: clock held 14:42, weather 11 (old=new=forced)\r\n");
    o = ds(o, "amb_r amb_g amb_b | dir_r dir_g dir_b | surfAmb surfDiff | mat_r mat_g mat_b | meshes\r\n");
    for (i = 0; i < sw[33]; i++) {
        for (j = 0; j < DG_W; j++) {
            o = df(o, st[40 + DG_W * i + j]);
            o = ds(o, j == 2 || j == 5 || j == 7 ? " | " : " ");
        }
        o = ds(o, "| ");
        o = dd(o, (int)sw[40 + DG_W * DG_N + i]);
        o = ds(o, "\r\n");
    }
    o = ds(o, "more distinct sets not kept: ");
    o = dd(o, (int)sw[34]);
    o = ds(o, "\r\n");
    if (dsc(801, (u32)"/dev_hdd0/tmp/pedlight.txt", 1 | 0x40 | 0x200, (u32)&fd, 0x1B6) == 0) {
        dsc(803, fd, (u32)buf, (u32)(o - buf), (u32)&nw);
        dsc(804, fd, 0, 0, 0);
    }
    sw[33] = 0;
    sw[34] = 0;
}
#endif

void ps2ped_begin(u32 mat, u32 flags, volatile float *st)
{
    volatile u32 *sw = (volatile u32 *)st;
    int textured = (flags & 0x84) != 0 && W(mat) != 0; /* rpGEOMETRYTEXTURED|TEXTURED2 and material->texture */
    float k = textured ? clbits(0x3B011B50u) : clbits(0x3B808081u);
    float ka = clbits(0x3B011B50u);
    float sa = FL(mat + 0xC) * 255.00001f;
    float sd = FL(mat + 0x14) * 255.00001f;
    u32 amb = W(CL_AMBIENT), dir = W(CL_DIRECT), i, c[4];

#ifdef PS2PED_DIAG
    dg_hold();
    dg_flush(st);
    /* flags are the geometry flags (no skin bit): note every mesh of the two ped callbacks */
        dg_note(st, mat, (amb != 0 && (B8(amb + 2) & 1)) ? amb : 0, (dir != 0 && (B8(dir + 2) & 1)) ? dir : 0, flags);
#endif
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
    st[10] = 0.5f;
    st[11] = 0.0f;

    for (i = 0; i < 3; i++) {
        u32 e = clentry(i), j;
        if (!sw[27]) {
            for (j = 0; j < 4; j++)
                sw[12 + 4 * i + j] = W(e + 8 + 4 * j);
            sw[24 + i] = W(e + 0x18);
        }
        clput4(e, st + 4 * i);
    }
    B8(CL_SELDIRTY) = 1;
    W(CL_SFLAGS) = W(CL_SFLAGS) | CL_BIT;
    sw[27] = 1;
}
void ps2ped_end(volatile float *st)
{
    volatile u32 *sw = (volatile u32 *)st;
    u32 i;

    if (!sw[27])
        return;
    sw[27] = 0;
    W(CL_SFLAGS) = W(CL_SFLAGS) & ~CL_BIT;
    for (i = 0; i < 3; i++) {
        u32 e = clentry(i), j, diff = 0;
        if (sw[24 + i] == 0)  /* never set before: keep ours */
            continue;
        for (j = 0; j < 4; j++)
            if (W(e + 8 + 4 * j) != sw[12 + 4 * i + j])
                diff = 1;
        if (W(e + 0x18) != sw[24 + i])
            diff = 1;
        if (diff) {
            for (j = 0; j < 4; j++)
                W(e + 8 + 4 * j) = sw[12 + 4 * i + j];
            W(e + 0x18) = sw[24 + i];
            B8(e + 4) = 1;
        }
    }
    B8(CL_SELDIRTY) = 1;
}

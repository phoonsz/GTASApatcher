/* vceffects: the fluffy clouds and the light of explosions of GTA Vice City (PS2, SLUS-20552) for the PS3's San Andreas.
   CClouds::Render 0x32ae00 (0x32b684..0x32c1f4) and CExplosion::Update 0x146610. PPC32 code without globals; the game's functions are
   reached through the stubs of patch_vceffects.py. Order, constants and tables are Vice City's. */
typedef unsigned char u8; typedef unsigned short u16; typedef short s16; typedef unsigned int u32; typedef int s32; typedef float f32;
#define U8(a) (*(u8 *)(a))
#define U16(a) (*(u16 *)(a))
#define U32(a) (*(u32 *)(a))
#define S32(a) (*(s32 *)(a))
#define F32(a) (*(f32 *)(a))
#define FOGGYNESS F32(0xc09748)
#define COVERAGE F32(0xc09744)
#define EXTRA_SUNNY F32(0xc09750)
#define SHADER_FLAGS U32(0x7d9938)                      /* bit 0: the shader drops texels under alpha 0.2 */
#define SPRITES U32(0x7c9eac)                           /* sprites in the buffer */
#define CORONA_TEX(t) U32(0x7c8f10 + (t) * 4)           /* gpCoronaTexture */
enum { STAR = 0, RINGA = 6, CLOUDHILIT = 7, N = 37 };

extern void corona(u32 id, s32 type, s32 r, s32 g, s32 b, s32 reflection, const f32 *pos, f32 size, f32 range, f32 angle,
                   f32 pull, f32 fade);
extern s32 on_screen(const f32 *pos, f32 *screen, f32 *w, f32 *h, s32 far_clip, s32 near_clip);
extern void sprite(f32 x, f32 y, f32 z, f32 w, f32 h, f32 recip, f32 angle, s32 r, s32 g, s32 b, s32 intensity, s32 alpha);
extern void render_state(s32 state, u32 value);
extern void flush(void);
extern f32 sine(f32, s32 quarter), atan2_(f32 y, f32 x);

static const f32 X[N] = {0.f, 60.f, 72.f, 48.f, 21.f, 12.f, 9.f, -3.f, -8.4f, -18.f, -15.f, -36.f, -40.f, -48.f, -60.f, -24.f, 100.f, 100.f, 100.f,
    100.f, 100.f, 100.f, 100.f, 100.f, 100.f, 100.f, -30.f, -20.f, 10.f, 30.f, 0.f, -100.f, -100.f, -100.f, -100.f, -100.f,
    -100.f};
static const f32 Y[N] = {100.f, 100.f, 100.f, 100.f, 100.f, 100.f, 100.f, 100.f, 100.f, 100.f, 100.f, 100.f, 100.f, 100.f, 100.f, 100.f, -30.f, 10.f,
    -25.f, -5.f, 28.f, -10.f, 10.f, 0.f, 15.f, 40.f, -100.f, -100.f, -100.f, -100.f, -100.f, -40.f, -20.f, 0.f, 10.f, 30.f, 35.f};
static const f32 Z[N] = {2.f, 1.f, 0.f, 0.3f, 0.7f, 1.4f, 1.7f, 0.24f, 0.7f, 1.3f, 1.6f, 1.f, 1.2f, 0.3f, 0.7f, 1.4f, 0.f, 0.1f, 0.5f, 0.4f, 0.55f,
    0.75f, 1.f, 1.4f, 1.7f, 2.f, 2.f, 2.3f, 1.9f, 2.4f, 2.f, 2.f, 1.5f, 1.2f, 1.7f, 1.5f, 2.1f};
/* Vice City's weather for each of San Andreas's: sunny 0, cloudy 1, rainy 2, foggy 3, extra sunny 4. Sandstorm counts as fog, as in
   San Andreas's own CWeather */
static const u8 WEATHER[21] = {4, 0, 4, 0, 1, 0, 4, 1, 2, 3, 0, 4, 1, 4, 0, 1, 2, 4, 0, 3, 1};
/* TopCloudRGB and BottomCloudRGB of Vice City's timecyc.dat, by weather and hour */
static const u8 COLOUR[5][24][6] = {
    { /* SUNNY */
     {23,32,33,3,3,3}, {0,0,0,31,42,50}, {0,0,0,35,46,50}, {0,0,0,33,42,50},
     {0,0,0,50,30,0}, {50,50,50,50,43,36}, {50,50,50,120,92,88}, {100,90,100,159,142,106},
     {230,249,255,90,126,140}, {230,249,255,90,126,140}, {230,249,255,90,126,140}, {255,255,255,120,120,120},
     {255,255,255,180,255,255}, {255,255,255,255,255,255}, {255,255,255,255,255,255}, {255,255,255,255,255,255},
     {255,255,255,255,255,255}, {255,255,255,120,120,120}, {172,172,140,200,107,100}, {148,168,168,200,123,96},
     {148,168,168,0,0,0}, {100,85,82,0,0,0}, {95,52,53,0,0,0}, {23,32,33,30,33,34},
    },
    { /* CLOUDY */
     {45,47,49,23,28,30}, {45,47,49,23,28,30}, {45,47,49,23,28,30}, {45,47,49,23,28,30},
     {45,47,49,23,28,30}, {45,47,49,23,28,30}, {45,47,49,23,28,30}, {91,95,98,46,58,61},
     {182,191,197,92,116,123}, {182,191,197,92,116,123}, {182,191,197,92,116,123}, {182,191,197,92,116,123},
     {182,191,197,92,116,123}, {182,191,197,92,116,123}, {182,191,197,92,116,123}, {182,191,197,92,116,123},
     {182,191,197,92,116,123}, {182,191,197,92,116,123}, {182,191,197,92,116,123}, {91,95,98,46,58,61},
     {91,95,98,46,58,61}, {91,95,98,46,58,61}, {45,47,49,23,28,30}, {45,47,49,23,28,30},
    },
    { /* RAINY */
     {50,50,50,0,0,0}, {50,50,50,0,0,0}, {50,50,50,0,0,0}, {50,50,50,0,0,0},
     {50,50,50,0,0,0}, {50,50,50,0,0,0}, {50,50,50,0,0,0}, {150,150,150,0,0,0},
     {150,150,150,0,0,0}, {150,150,150,0,0,0}, {150,150,150,0,0,0}, {150,150,150,0,0,0},
     {150,150,150,0,0,0}, {140,150,145,0,0,0}, {140,150,145,0,0,0}, {150,150,150,0,0,0},
     {150,150,150,0,0,0}, {150,150,150,0,0,0}, {150,150,150,0,0,0}, {150,150,150,0,0,0},
     {50,50,50,0,0,0}, {50,50,50,0,0,0}, {50,50,50,0,0,0}, {50,50,50,0,0,0},
    },
    { /* FOGGY */
     {0,0,0,0,0,0}, {0,0,0,0,0,0}, {0,0,0,0,0,0}, {0,0,0,0,0,0},
     {0,0,0,0,0,0}, {0,0,0,0,0,0}, {0,0,0,0,0,0}, {0,0,0,0,0,0},
     {0,0,0,0,0,0}, {0,0,0,0,0,0}, {0,0,0,0,0,0}, {0,0,0,0,0,0},
     {0,0,0,0,0,0}, {0,0,0,0,0,0}, {0,0,0,0,0,0}, {0,0,0,0,0,0},
     {0,0,0,0,0,0}, {0,0,0,0,0,0}, {0,0,0,0,0,0}, {0,0,0,0,0,0},
     {0,0,0,0,0,0}, {0,0,0,0,0,0}, {0,0,0,0,0,0}, {0,0,0,0,0,0},
    },
    { /* EXTRASUNNY */
     {23,32,33,3,3,3}, {0,0,0,31,42,50}, {0,0,0,35,46,50}, {0,0,0,33,42,50},
     {0,0,0,50,30,0}, {0,0,0,50,43,36}, {50,50,50,120,92,88}, {100,90,100,159,142,106},
     {230,249,255,90,126,140}, {230,249,255,90,126,140}, {230,249,255,90,126,140}, {255,255,255,120,120,120},
     {255,255,255,180,255,255}, {255,255,255,255,255,255}, {255,255,255,255,255,255}, {255,255,255,255,255,255},
     {255,255,255,255,255,255}, {255,255,255,120,120,120}, {172,172,140,200,107,100}, {148,168,168,200,123,96},
     {111,91,78,0,0,0}, {100,85,82,0,0,0}, {95,52,53,0,0,0}, {23,32,33,30,33,34},
    },
};

static f32 max(f32 a, f32 b) { return a > b ? a : b; }

/* CTimeCycle::Update 0x29ab90, 0x29c960: between two hours and two weathers, whole numbers */
static void colours(f32 *c) {
    s32 hour = U8(0xa5fc9a) % 24, next = (hour + 1) % 24, i;
    u32 a = U16(0xc09730), b = U16(0xc09732);
    f32 t = (U8(0xa5fc9b) + U16(0xa5fc9c) / 60.f) / 60.f, w = F32(0xc0973c);
    f32 k0 = (1.f - t) * (1.f - w), k1 = (1.f - t) * w, k2 = t * (1.f - w), k3 = t * w;
    a = a < 21 ? WEATHER[a] : 1;
    b = b < 21 ? WEATHER[b] : 1;
    for (i = 0; i < 6; i++)
        c[i] = (f32)(s32)(k0 * COLOUR[a][hour][i] + k2 * COLOUR[a][next][i] + k1 * COLOUR[b][hour][i] + k3 * COLOUR[b][next][i]);
}

static s32 place(s32 i, const f32 *cam, f32 s, f32 c, f32 *screen, f32 *w, f32 *h) {
    f32 at[3], x = X[i] * 2.f, y = Y[i] * 2.f;
    at[0] = c * x + s * y + cam[0];
    at[1] = s * x - c * y + cam[1];
    at[2] = 40.f * Z[i] + 40.f;
    return on_screen(at, screen, w, h, 0, 1);
}

/* CSprite::RenderBufferedOneXLUSprite_Rotate_2Colours 0x139be0 with the first colour above: the PS3 lost it. Same corners as
   Rotate_Aspect, so that one makes the sprite and the four colours follow */
static void two_colours(const f32 *p, f32 w, f32 h, const f32 *c, f32 angle, s32 alpha) {
    u32 n = SPRITES, v = 0xbe6868 + 0x12000 + n * 112;
    f32 s = sine(angle, 0), k = sine(angle, 1), up[4];
    s32 i, j;
    sprite(p[0], p[1], p[2], w, h, 1.f / p[2], angle, 255, 255, 255, 255, alpha);
    if (SPRITES == n) return;                                                                   /* outside the screen */
    up[0] = s - k; up[1] = s + k; up[2] = k - s; up[3] = -k - s;
    for (i = 0; i < 4; i++) {
        f32 a = up[i] * -1.f * .5f + .5f, b;
        a = a < 0.f ? 0.f : a > 1.f ? 1.f : a;
        b = 1.f - a;
        for (j = 0; j < 3; j++) U8(v + i * 28 + 16 + j) = (u8)(s32)(a * c[j] + b * c[3 + j]);
    }
}

void clouds(void) {
    static const f32 GLOW[3] = {255.f, 190.f, 190.f};
    const f32 *cam = (const f32 *)(U32(0xa5ead4) ? U32(0xa5ead4) + 0x30 : 0xa5eac4);
    f32 turn = F32(0xbb054c), roll = F32(0xbb0560), s, c, base[6], col[6], screen[3], w, h, near = 0.f, dx = 0.f, dy = 0.f, dist = 0.f;
    f32 unit = 1.f / (f32)S32(0xb89284);                /* screen heights; the PS2's picture is 640 x 448 for 4:3 */
    u8 seen[N];
    s32 i, j, alpha;
    u32 keep;
    if (!U32(0xbb0544)) return;                         /* cloudmasked */
    alpha = (s32)(160.f - 160.f * max(FOGGYNESS, EXTRA_SUNNY)) & 255;
    if (!alpha) return;
    s = sine(turn, 0);
    c = sine(turn, 1);
    colours(base);
    render_state(10, 5);
    render_state(11, 6);
    render_state(1, U32(U32(0xbb0544)));
    for (i = 0; i < N; i++) {
        seen[i] = 0;
        if (!place(i, cam, s, c, screen, &w, &h)) continue;
        dx = (screen[0] - F32(0xbb2268)) * unit * 480.f;
        dy = (screen[1] - F32(0xbb226c)) * unit * 448.f;
        dist = __builtin_sqrtf(dx * dx + dy * dy);
        near = 0.f;
        for (j = 0; j < 6; j++) col[j] = base[j];
        if (dist < 480.f) {
            near = (1.f - dist * (1.f / 480.f)) * (1.f - max(COVERAGE, FOGGYNESS));
            for (j = 0; j < 6; j++) col[j] = (f32)(s32)(base[j] * (1.f - near) + GLOW[j % 3] * near);
            if (dist < 64.f) U8(0xbb2270) = 1;          /* SunBlockedByClouds */
        }
        two_colours(screen, 55.f * w, 55.f * h, col, (f32)(U32(0xbb0550) & 0xffff) * 9.58252e-05f + roll, alpha);
        seen[i] = 1;
    }
    keep = SHADER_FLAGS & 1;
    SHADER_FLAGS &= ~1u;                                /* the PS2 blends every texel */
    flush();
    SHADER_FLAGS |= keep;

    render_state(10, 2);
    render_state(11, 2);
    if (!CORONA_TEX(CLOUDHILIT)) return;
    render_state(1, U32(CORONA_TEX(CLOUDHILIT)));
    for (i = 0; i < N; i++) {
        /* near, dx, dy and dist stay those of the last cloud of the first round: so in Vice City */
        if (!seen[i] || !place(i, cam, s, c, screen, &w, &h) || !(near > 0.f)) continue;
        if (dist < 213.f)
            sprite(screen[0], screen[1], screen[2], 30.f * w, 30.f * h, 1.f / screen[2], 1.7f - atan2_(dy, dx) + roll,
                   (s32)(200.f * near), 0, 0, 255, 255);
    }
    flush();
}

static void lights(u32 e, s32 r, s32 g, s32 b, f32 size, s32 r2, s32 g2, s32 b2, s32 ring_r, s32 ring_g, s32 ring_b, f32 range) {
    const f32 *pos = (const f32 *)(e + 4);
    s32 type = S32(e);
    f32 ring = F32(e + 0x10);
    if (type == 6 || type == 7) {
        /* San Andreas starts boats and helicopters at radius 25 for 3 seconds (radius 0 when they do no damage); Vice City boats at 9,
           helicopters at 6 for 0.75 seconds. Both grow by 0.5 per 20 ms */
        f32 left = F32(e + 0x20) - (f32)U32(0xa77df0);
        if (type == 7 && left < 2250.f) return;
        if (ring - (3000.f - left) * 0.025f > 12.f) ring -= type == 6 ? 16.f : 19.f;
    }
    /* flare 0: no lens flares, the workspace owner's choice (Vice City draws seven small ones) */
    /* cars and boats: only the ring, the workspace owner's choice (Vice City: star 200 100 0 size 6 / 128 0 0 size 8 for 4.25 seconds) */
    if (type >= 4 && type <= 6) ;
    else if (U32(0xa77e28) & 1) corona(e, STAR, r, g, b, 1, pos, size, range, 0.f, 1.5f, 15.f);
    else corona(e, STAR, r2, g2, b2, 1, pos, 8.f, range, 0.f, 1.5f, 15.f);
    if (CORONA_TEX(RINGA)) corona(e + 1, RINGA, ring_r, ring_g, ring_b, 0, pos, ring, range, 0.f, 1.5f, 15.f);
}
/* cars and boats; grenades, rockets, helicopters, mines and barrels */
void explosion_car(u32 e) { lights(e, 0, 0, 0, 0.f, 0, 0, 0, 30, 15, 0, 80.f); }
void explosion_shell(u32 e) { lights(e, 255, 255, 200, 8.f, 128, 128, 100, 30, 30, 25, 120.f); }

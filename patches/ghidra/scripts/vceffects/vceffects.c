/* vceffects: the fluffy clouds and the light of explosions of GTA Vice City (PS2, SLUS-20552) for the PS3's San Andreas.
   CClouds::Render 0x32ae00 (0x32b684..0x32c1f4) and CExplosion::Update 0x146610. PPC32 code without globals; the game's functions are
   reached through the stubs of patch_vceffects.py. Order, constants and tables are Vice City's; the clouds' colours come from
   San Andreas's sky. */
typedef unsigned char u8; typedef unsigned short u16; typedef short s16; typedef unsigned int u32; typedef int s32; typedef float f32;
#define U8(a) (*(u8 *)(a))
#define U16(a) (*(u16 *)(a))
#define U32(a) (*(u32 *)(a))
#define S32(a) (*(s32 *)(a))
#define F32(a) (*(f32 *)(a))
#define FOGGYNESS F32(0xc09748)
#define COVERAGE F32(0xc09744)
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
static f32 max(f32 a, f32 b) { return a > b ? a : b; }

/* The clouds' colours (1.1.0): made from the sky San Andreas shows now (CTimeCycle::m_CurrentColours 0xa7756c: sky top +0x24, bottom +0x2a),
   so that they follow every weather, hour, region and mission colour. Vice City's timecyc.dat ties the clouds to its sky: in cloudy weather
   the lit side is 1.3 times the sky's strongest colour (197 / 151, 98 / 75) and never under 33, the shaded side 0.8 times it (123 / 151,
   61 / 75); the lit side keeps 0.44 of the sky's tint (1 - 182 / 197 against 1 - 125 / 151), the shaded side all of it; under a blue sky
   the tint is at most 0.1 above (230 249 255) and 0.36 below (90 126 140): clouds stay white there and take the colour of a sunset or haze.
   Returns the light, 0..1 */
static f32 colours(f32 *c) {
    f32 sky[3], v, up, down, blue;
    s32 i;
    for (i = 0; i < 3; i++) sky[i] = (f32)(U16(0xa77590 + i * 2) + U16(0xa77596 + i * 2)) * .5f;
    v = max(max(sky[0], sky[1]), max(sky[2], 1.f));
    blue = 1.f - max(1.f - max((sky[2] - sky[0]) / v, 0.f) * 2.f, 0.f);
    up = 255.f - max(255.f - max(1.3f * v, 33.f), 0.f);
    down = 255.f - max(255.f - .8f * v, 0.f);
    for (i = 0; i < 3; i++) {
        f32 tint = 1.f - sky[i] / v, a = .44f * tint, b = tint;
        a -= blue * max(a - .1f, 0.f);
        b -= blue * max(b - .36f, 0.f);
        c[i] = (f32)(s32)(up * (1.f - a));
        c[3 + i] = (f32)(s32)(down * (1.f - b));
    }
    return up * (1.f / 255.f);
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
    f32 turn = F32(0xbb054c), roll = F32(0xbb0560), s, c, base[6], col[6], screen[3], w, h, light, near = 0.f, dx = 0.f, dy = 0.f, dist = 0.f;
    f32 unit = 1.f / (f32)S32(0xb89284);                /* screen heights; the PS2's picture is 640 x 448 for 4:3 */
    u8 seen[N];
    s32 i, j, alpha;
    u32 keep;
    if (!U32(0xbb0544)) return;                         /* cloudmasked */
    alpha = (s32)(160.f - 160.f * FOGGYNESS) & 255;      /* Vice City has none in extra sunny weather either: ours do */
    if (!alpha) return;
    s = sine(turn, 0);
    c = sine(turn, 1);
    light = colours(base);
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
            for (j = 0; j < 6; j++) col[j] = (f32)(s32)(base[j] * (1.f - near) + GLOW[j % 3] * light * near);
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
                   (s32)(200.f * near * light), 0, 0, 255, 255);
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

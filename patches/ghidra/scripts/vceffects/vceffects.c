/* vceffects: the fluffy clouds and the light of explosions of GTA Vice City (PS2, SLUS-20552) for the PS3's San Andreas.
   CClouds::Render 0x32ae00 (0x32b684..0x32c1f4) and CExplosion::Update 0x146610. PPC32 code without globals; the game's functions are
   reached through the stubs of patch_vceffects.py. Order and constants are Vice City's; the clouds' colours come from
   San Andreas's sky and their places are our own. */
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
enum { STAR = 0, RINGA = 6, CLOUDHILIT = 7, N = 90, LOW = 24 };

extern void corona(u32 id, s32 type, s32 r, s32 g, s32 b, s32 reflection, const f32 *pos, f32 size, f32 range, f32 angle,
                   f32 pull, f32 fade);
extern s32 on_screen(const f32 *pos, f32 *screen, f32 *w, f32 *h, s32 far_clip, s32 near_clip);
extern void render_state(s32 state, u32 value);
extern void flush(void);
extern f32 sine(f32, s32 quarter), atan2_(f32 y, f32 x);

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

/* The clouds' places (1.2.0): Vice City keeps its 37 clouds in a ring 200 m round the camera and turns the ring by where the camera
   looks, so they go along with the player. Ours lie fixed over the map, in a square of 20 km that repeats, 2000 to 2700 m high: aircraft lose
   their lift from 800 m on (CVehicle::HeightAboveCeiling). They move by the game's clock alone (1.5.0): the
   wind carries each at its own 18 to 24 m/s to one side and 8 to 12 to the other, each turns once in 140 seconds as Vice City's do without
   wind (0.3 * 60 * 9.6e-5 a frame, 25 frames a second), and the picture sways (piece). Every period ends where it began. Size and height for
   somebody on the ground are Vice City's angles. They fade out far away, before the square repeats, and when somebody gets near their height */
#define FIELD 20000.f
#define WIND ((f32)(U32(0xa77df0) % 10000000) * 1e-7f)  /* 0 to 1 in 10000 seconds; whole multiples of it close the square again */
typedef struct { f32 x, y, z, size, turn, fade; } Cloud;

static f32 part(f32 a) { s32 n = (s32)a; f32 b = a - (f32)n; return b < 0.f ? b + 1.f : b; }
static f32 clamp(f32 a) { return a < 0.f ? 0.f : a > 1.f ? 1.f : a; }

/* the place seen from the camera, in metres */
static void cloud(s32 i, const f32 *cam, Cloud *p) {
    f32 k = (f32)i, x, y, d;
    x = part(k * .7548777f + WIND * (f32)(9 + i % 4) - cam[0] * (1.f / FIELD));
    y = part(k * .5698403f + WIND * (f32)(4 + i % 3) - cam[1] * (1.f / FIELD));
    p->x = x = (x - .5f) * FIELD;
    p->y = y = (y - .5f) * FIELD;
    p->z = 2000.f + 700.f * part(k * .618034f) - cam[2];
    d = __builtin_sqrtf(x * x + y * y);
    p->fade = clamp((9700.f - d) * (1.f / 2200.f)) * clamp((p->z - 500.f) * (1.f / 500.f));
    p->size = 1200.f * (.7f + .3f * part(k * .4142136f));
    p->turn = k * 2.4f + (f32)(U32(0xa77df0) % 140000) * (6.2831853f / 140000.f);
}

/* San Andreas's own low clouds (texture cloud1, added to the sky). The game keeps 12 of them in a ring 800 m round the camera, 40 to 142 m
   high, drawn at their real depth: the PS3 drops them whenever the far clip (400 to 800 m by the hour) is nearer than they stand before the
   camera, so they blink as it turns, and somebody in a plane sees them under the horizon through gaps of the far land. Ours lie fixed over the
   map too, 9 to 19 km away and 1500 to 2000 m high: the same 2 to 12 degrees over the horizon and the same shape, 8 to 1 */
static void low_cloud(s32 i, const f32 *cam, Cloud *p) {
    f32 k = (f32)i, d;
    p->x = (part(k * .7548777f + WIND * (f32)(5 + i % 2) - cam[0] * (.5f / FIELD)) - .5f) * (2.f * FIELD);
    p->y = (part(k * .5698403f + WIND * (f32)(2 + i % 2) - cam[1] * (.5f / FIELD)) - .5f) * (2.f * FIELD);
    p->z = 1500.f + 500.f * part(k * .618034f) - cam[2];
    d = __builtin_sqrtf(p->x * p->x + p->y * p->y);
    p->fade = clamp((19500.f - d) * (1.f / 2500.f)) * clamp((d - 8000.f) * (1.f / 3000.f)) * clamp((p->z - 300.f) * (1.f / 400.f));
    p->size = 4800.f * (.7f + .3f * part(k * .4142136f));
}

/* A cloud as a flat piece of the world that faces the place of the camera, not its picture: 5 x 5 cells whose corners all go through the
   game's own view matrix. A sprite of the game (centre through the matrix, size by 50 / view angle, square on the screen) slides at its
   edges when the camera turns and changes its size against the world when the view opens with the speed; clouds are up to 60 degrees wide.
   size: half the width; flat: height / width; turn: against the clock; c: the colour above and below in the world;
   sway: how far the rows and columns of corners swing to and fro, in half widths, in 31 and 37 seconds, each a little after the one before.
   A swaying cloud is laid out from the point overhead, not along the horizon: along the horizon its picture would spin half round in a moment
   when the wind takes it over somebody's head. Up to 60 degrees high its light side is as before, from there to the zenith the two sides mix */
#define CELLS 5
#define DEPTH 189.f                                     /* 200 m as the sprites count it (z * 0.95 - 1): inside every far clip */
static void piece(const Cloud *p, const f32 *cam, f32 size, f32 flat, f32 turn, const f32 *c, s32 alpha, f32 sway, f32 phase) {
    f32 s = sine(turn, 0), k = sine(turn, 1), d = __builtin_sqrtf(p->x * p->x + p->y * p->y), e = __builtin_sqrtf(d * d + p->z * p->z);
    f32 right[3], up[3], at[3], w, h, far = F32(0xbb3194), near = F32(0xbb3190), depth, shade;
    f32 see[(CELLS + 1) * (CELLS + 1)][4];              /* x, y, z on the screen, how far above in the cloud */
    f32 along[CELLS + 1], across[CELLS + 1];
    s32 i, j, n;
    for (i = 0; i <= CELLS; i++) {
        along[i] = sway * sine(phase + (f32)i * 1.1f + (f32)(U32(0xa77df0) % 31000) * (6.2831853f / 31000.f), 0);
        across[i] = sway * sine(phase * 1.7f + (f32)i * 1.3f + (f32)(U32(0xa77df0) % 37000) * (6.2831853f / 37000.f), 0);
    }
    if (d < 1.f) d = 1.f;
    right[0] = p->y / d; right[1] = -p->x / d; right[2] = 0.f;
    up[0] = -p->x * p->z / (d * e); up[1] = -p->y * p->z / (d * e); up[2] = d / e;
    shade = 1.f;
    if (sway > 0.f) {
        f32 x = p->x / e, y = p->y / e, q = 1.f / (1.f + p->z / e);
        right[0] = 1.f - x * x * q; right[1] = -x * y * q; right[2] = -x;
        up[0] = -x * y * q; up[1] = 1.f - y * y * q; up[2] = -y;
        shade = 1.f / max(d / e, .5f);
    }
    depth = (far + near - 2.f * far * near / DEPTH) / (far - near);
    for (n = 0; n < (CELLS + 1) * (CELLS + 1); n++) {
        f32 u = (f32)(n % (CELLS + 1)) * (2.f / CELLS) - 1.f + along[n / (CELLS + 1)];
        f32 v = 1.f - (f32)(n / (CELLS + 1)) * (2.f / CELLS) + across[n % (CELLS + 1)], a = u * k - v * s, b = u * s + v * k;
        see[n][3] = sway > 0.f ? (right[2] * a + up[2] * b) * shade : b;
        a *= size;
        b *= size * flat;
        at[0] = cam[0] + p->x + right[0] * a + up[0] * b;
        at[1] = cam[1] + p->y + right[1] * a + up[1] * b;
        at[2] = cam[2] + p->z + right[2] * a + up[2] * b;
        if (!on_screen(at, see[n], &w, &h, 0, 1)) see[n][2] = 0.f;
    }
    w = (f32)S32(0xb89280);                          /* the same numbers CalcScreenCoors multiplies by */
    h = (f32)S32(0xb89284);
    for (n = 0; n < CELLS * CELLS; n++) {
        static const u8 U[4] = {0, 0, 1, 1}, V[4] = {0, 1, 1, 0}, INDEX[6] = {0, 1, 2, 3, 0, 2};
        const f32 *q[4];
        u32 to = 0xbe6868 + 0x12000 + SPRITES * 112, index = 0xc06868 + SPRITES * 12;
        s32 left = 1, over = 1, beyond = 1, under = 1, column = n % CELLS, row = n / CELLS;
        for (i = 0; i < 4; i++) {
            q[i] = see[(row + V[i]) * (CELLS + 1) + column + U[i]];
            if (!(q[i][2] > 0.f)) break;                /* behind the camera: far outside the picture */
            left &= q[i][0] < 0.f; beyond &= q[i][0] > w; over &= q[i][1] < 0.f; under &= q[i][1] > h;
        }
        if (i < 4 || left | beyond | over | under) continue;
        for (i = 0; i < 4; i++, to += 28) {
            f32 a = clamp(q[i][3] * .5f + .5f);
            F32(to) = q[i][0];
            F32(to + 4) = q[i][1];
            F32(to + 8) = depth;
            F32(to + 12) = 1.f / 200.f;
            for (j = 0; j < 3; j++) U8(to + 16 + j) = (u8)(s32)(a * c[j] + (1.f - a) * c[3 + j]);
            U8(to + 19) = (u8)alpha;
            F32(to + 20) = (f32)(column + U[i]) * (1.f / CELLS);
            F32(to + 24) = (f32)(row + V[i]) * (1.f / CELLS);
        }
        for (i = 0; i < 6; i++) U16(index + i * 2) = (u16)(SPRITES * 4 + INDEX[i]);
        if (++SPRITES >= 500) flush();                  /* the buffer holds 512 */
    }
}

/* r, g, b: the colour the game made of the weather (none in extra sunny, cloudy and foggy weather) */
static void low_clouds(s32 r, s32 g, s32 b, const f32 *cam) {
    f32 c[6];
    s32 i;
    Cloud p;
    if (!(r | g | b)) return;
    for (i = 0; i < LOW; i++) {
        low_cloud(i, cam, &p);
        if (!(p.fade > 0.f)) continue;
        c[0] = c[3] = (f32)r * p.fade;
        c[1] = c[4] = (f32)g * p.fade;
        c[2] = c[5] = (f32)b * p.fade;
        piece(&p, cam, p.size, .125f, 0.f, c, 255, 0.f, 0.f);
    }
    flush();
}

void clouds(s32 low_r, s32 low_g, s32 low_b) {
    static const f32 GLOW[3] = {255.f, 190.f, 190.f};
    const f32 *cam = (const f32 *)(U32(0xa5ead4) ? U32(0xa5ead4) + 0x30 : 0xa5eac4);
    const f32 *sun = (const f32 *)(0xa77b50 + S32(0xa77b4c) * 12);                  /* CTimeCycle::m_VectorToSun */
    f32 base[6], col[6], light, clear, far;
    f32 red[N];                                         /* the reddish light of each cloud: Vice City takes the last visible cloud's for all */
    s32 i, j, alpha;
    u32 keep;
    Cloud p;
    keep = SHADER_FLAGS & 1;
    SHADER_FLAGS &= ~1u;                                /* the PS2 blends every texel */
    low_clouds(low_r, low_g, low_b, cam);
    clear = 1.f - FOGGYNESS;
    if (!U32(0xbb0544) || !(clear > 0.f)) {             /* cloudmasked */
        SHADER_FLAGS |= keep;
        return;
    }
    light = colours(base);
    render_state(10, 5);
    render_state(11, 6);
    render_state(1, U32(U32(0xbb0544)));
    for (i = 0; i < N; i++) {
        red[i] = 0.f;
        cloud(i, cam, &p);
        alpha = (s32)(160.f * clear * p.fade);
        if (alpha <= 0) continue;
        for (j = 0; j < 6; j++) col[j] = base[j];
        /* how far from the sun, in Vice City's pixels (457 to a tangent of 1), but by the angle between them: the same wherever one looks */
        far = p.x * sun[0] + p.y * sun[1] + p.z * sun[2];
        if (far > 0.f) {
            f32 across = p.x * p.x + p.y * p.y + p.z * p.z - far * far, near;
            far = 457.f * __builtin_sqrtf(max(across, 0.f)) / far;
            if (far < 480.f) {
                near = (1.f - far * (1.f / 480.f)) * (1.f - max(COVERAGE, FOGGYNESS));
                for (j = 0; j < 6; j++) col[j] = (f32)(s32)(base[j] * (1.f - near) + GLOW[j % 3] * light * near);
                if (far < 64.f && p.fade > .5f) U8(0xbb2270) = 1;               /* SunBlockedByClouds */
                if (far < 213.f) red[i] = 200.f * near * light * p.fade;
            }
        }
        piece(&p, cam, p.size, 1.f, p.turn, col, alpha, .07f, (f32)i);
    }
    flush();
    SHADER_FLAGS |= keep;

    render_state(10, 2);
    render_state(11, 2);
    if (!CORONA_TEX(CLOUDHILIT)) return;
    render_state(1, U32(CORONA_TEX(CLOUDHILIT)));
    for (i = 0; i < N; i++) {
        if (!(red[i] >= 1.f)) continue;
        cloud(i, cam, &p);
        /* turned towards the sun, as Vice City does on the screen */
        far = __builtin_sqrtf(p.x * p.x + p.y * p.y) + 1e-3f;
        light = __builtin_sqrtf(far * far + p.z * p.z);
        for (j = 0; j < 6; j++) col[j] = 0.f;
        col[0] = col[3] = red[i];
        piece(&p, cam, p.size * (30.f / 55.f), 1.f, 1.7f - atan2_((sun[2] * far * far - (sun[0] * p.x + sun[1] * p.y) * p.z) / (far * light),
              (sun[1] * p.x - sun[0] * p.y) / far), col, 255, 0.f, 0.f);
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

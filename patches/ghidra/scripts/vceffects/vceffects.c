/* vceffects: the fluffy clouds of GTA Vice City (PS2, SLUS-20552) for the PS3's San Andreas.
   CClouds::Render 0x32ae00 (0x32b684..0x32c1f4). PPC32 code without globals; the game's functions are
   reached through the stubs of patch_vceffects.py. Order and constants are Vice City's; the clouds' colours come from
   San Andreas's sky and their places are our own.
   With -DLOW_CLOUDS (patch_lowclouds.py): San Andreas's own low clouds instead, a patch of its own since 1.7.0. */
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
enum { CLOUDHILIT = 7, N = 90, LOW = 24 };

extern void render_state(s32 state, u32 value);
extern void flush(void);
extern f32 sine(f32, s32 quarter), atan2_(f32 y, f32 x);

static f32 max(f32 a, f32 b) { return a > b ? a : b; }
/* the whole part, as (f32)(s32)a. The PS3's processor stops for some 50 cycles when it reads back what it has just written, as every
   conversion through memory does: these stay in the float registers (2026-12-31, the clouds took 2.5 ms of each frame on a real PS3) */
static inline f32 whole(f32 a) { double d; __asm__("fctidz %0,%1\n\tfcfid %0,%0" : "=f"(d) : "f"((double)a)); return (f32)d; }
static f32 part(f32 a) { f32 b = a - whole(a); return b < 0.f ? b + 1.f : b; }
static f32 clamp(f32 a) { return a < 0.f ? 0.f : a > 1.f ? 1.f : a; }
#define CAMERA ((const f32 *)(U32(0xa5ead4) ? U32(0xa5ead4) + 0x30 : 0xa5eac4))
#define FIELD 20000.f
#define WIND_NOW ((f32)(U32(0xa77df0) % 10000000) * 1e-7f)  /* 0 to 1 in 10000 seconds; whole multiples of it close the square again */
typedef struct { f32 x, y, z, size, turn, fade; } Cloud;

#ifndef LOW_CLOUDS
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
/* the place seen from the camera, in metres */
static void cloud(s32 i, f32 k, const f32 *cam, f32 WIND, f32 turned, Cloud *p) {
    f32 x, y, d;
    x = part(k * .7548777f + WIND * (f32)(9 + i % 4) - cam[0] * (1.f / FIELD));
    y = part(k * .5698403f + WIND * (f32)(4 + i % 3) - cam[1] * (1.f / FIELD));
    p->x = x = (x - .5f) * FIELD;
    p->y = y = (y - .5f) * FIELD;
    p->z = 2000.f + 700.f * part(k * .618034f) - cam[2];
    d = __builtin_sqrtf(x * x + y * y);
    p->fade = clamp((9700.f - d) * (1.f / 2200.f)) * clamp((p->z - 500.f) * (1.f / 500.f));
    p->size = 1200.f * (.7f + .3f * part(k * .4142136f));
    p->turn = k * 2.4f + turned;
}
#else
/* San Andreas's own low clouds (texture cloud1, added to the sky). The game keeps 12 of them in a ring 800 m round the camera, 40 to 142 m
   high, drawn at their real depth: the PS3 drops them whenever the far clip (400 to 800 m by the hour) is nearer than they stand before the
   camera, so they blink as it turns, and somebody in a plane sees them under the horizon through gaps of the far land. Ours lie fixed over the
   map too, 9 to 19 km away and 1500 to 2000 m high: the same 2 to 12 degrees over the horizon and the same shape, 8 to 1 */
static void low_cloud(s32 i, f32 k, const f32 *cam, f32 WIND, Cloud *p) {
    f32 d;
    p->x = (part(k * .7548777f + WIND * (f32)(5 + i % 2) - cam[0] * (.5f / FIELD)) - .5f) * (2.f * FIELD);
    p->y = (part(k * .5698403f + WIND * (f32)(2 + i % 2) - cam[1] * (.5f / FIELD)) - .5f) * (2.f * FIELD);
    p->z = 1500.f + 500.f * part(k * .618034f) - cam[2];
    d = __builtin_sqrtf(p->x * p->x + p->y * p->y);
    p->fade = clamp((19500.f - d) * (1.f / 2500.f)) * clamp((d - 8000.f) * (1.f / 3000.f)) * clamp((p->z - 300.f) * (1.f / 400.f));
    p->size = 4800.f * (.7f + .3f * part(k * .4142136f));
}
#endif

/* A cloud as a flat piece of the world that faces the place of the camera, not its picture: 5 x 5 cells whose corners all go through the
   game's own view matrix. A sprite of the game (centre through the matrix, size by 50 / view angle, square on the screen) slides at its
   edges when the camera turns and changes its size against the world when the view opens with the speed; clouds are up to 60 degrees wide.
   size: half the width; flat: height / width; turn: against the clock; c: the colour above and below in the world;
   sway: how far the rows and columns of corners swing to and fro, in half widths, in 31 and 37 seconds, each a little after the one before.
   A swaying cloud is laid out from the point overhead, not along the horizon: along the horizon its picture would spin half round in a moment
   when the wind takes it over somebody's head. Up to 60 degrees high its light side is as before, from there to the zenith the two sides mix */
#define CELLS 5
#define DEPTH 189.f                                     /* 200 m as the sprites count it (z * 0.95 - 1): inside every far clip */
#define VIEW ((const f32 *)0xa5f44c)                    /* the matrix of CalcScreenCoors 0x5fd3f8: x / z and y / z are 0 to 1 over the screen */

/* 0 when no part of the cloud can be on the screen: a ball round it against the near plane and the four sides (2026-12-31) */
static s32 seen(const Cloud *p, const f32 *cam, f32 size, f32 flat, f32 sway) {
    const f32 *m = VIEW;
    f32 at[3], v[3], r = size * (1.f + sway) * __builtin_sqrtf(1.f + flat * flat) * 1.01f, n;
    s32 i, j;
    for (i = 0; i < 3; i++) at[i] = cam[i] + (i == 0 ? p->x : i == 1 ? p->y : p->z);
    for (i = 0; i < 3; i++) v[i] = m[i] * at[0] + m[4 + i] * at[1] + m[8 + i] * at[2] + m[12 + i];
    n = __builtin_sqrtf(m[2] * m[2] + m[6] * m[6] + m[10] * m[10]);
    if (v[2] + r * n <= F32(0xbb3190) + 1.f) return 0;
    for (i = 0; i < 2; i++) {
        f32 a = 0.f, b = 0.f;
        for (j = 0; j < 12; j += 4) {
            a += m[i + j] * m[i + j];
            b += (m[2 + j] - m[i + j]) * (m[2 + j] - m[i + j]);
        }
        if (v[i] + r * __builtin_sqrtf(a) < 0.f || v[2] - v[i] + r * __builtin_sqrtf(b) < 0.f) return 0;
    }
    return 1;
}

static const f32 PLACE[CELLS + 1] = {0.f, 1.f * (1.f / CELLS), 2.f * (1.f / CELLS), 3.f * (1.f / CELLS), 4.f * (1.f / CELLS), 5.f * (1.f / CELLS)};

static void piece(const Cloud *p, const f32 *cam, f32 size, f32 flat, f32 turn, const f32 *c, s32 alpha, f32 sway, f32 phase) {
    const f32 *m = VIEW;
    f32 s, k, d = __builtin_sqrtf(p->x * p->x + p->y * p->y), e = __builtin_sqrtf(d * d + p->z * p->z);
    f32 right[3], up[3], w, h, far = F32(0xbb3194), near = F32(0xbb3190), depth, shade, x, y, u, v, a, b;
    f32 mid[3], over_x[3], over_y[3];                   /* the middle, right and up as the view matrix gives them: a corner is a sum of these */
    f32 see[(CELLS + 1) * (CELLS + 1)][3];              /* x, y on the screen, z */
    s32 rgb[(CELLS + 1) * (CELLS + 1)][3];
    f32 along[CELLS + 1], across[CELLS + 1], wave, wave2;
    s32 i, j, n, row, column, sprites;
    u32 to;
    if (!seen(p, cam, size, flat, sway)) return;
    s = sine(turn, 0);
    k = sine(turn, 1);
    wave = (f32)(U32(0xa77df0) % 31000) * (6.2831853f / 31000.f);
    wave2 = (f32)(U32(0xa77df0) % 37000) * (6.2831853f / 37000.f);
    for (i = 0, x = 0.f; i <= CELLS; i++, x += 1.f) {
        along[i] = across[i] = 0.f;
        if (!(sway > 0.f)) continue;
        along[i] = sway * sine(phase + x * 1.1f + wave, 0);
        across[i] = sway * sine(phase * 1.7f + x * 1.3f + wave2, 0);
    }
    if (d < 1.f) d = 1.f;
    right[0] = p->y / d; right[1] = -p->x / d; right[2] = 0.f;
    up[0] = -p->x * p->z / (d * e); up[1] = -p->y * p->z / (d * e); up[2] = d / e;
    shade = 1.f;
    if (sway > 0.f) {
        f32 q = 1.f / (1.f + p->z / e);
        x = p->x / e; y = p->y / e;
        right[0] = 1.f - x * x * q; right[1] = -x * y * q; right[2] = -x;
        up[0] = -x * y * q; up[1] = 1.f - y * y * q; up[2] = -y;
        shade = 1.f / max(d / e, .5f);
    }
    depth = (far + near - 2.f * far * near / DEPTH) / (far - near);
    w = (f32)S32(0xb89280);                          /* the same numbers CalcScreenCoors multiplies by */
    h = (f32)S32(0xb89284);
    for (i = 0; i < 3; i++) {
        mid[i] = m[i] * (cam[0] + p->x) + m[4 + i] * (cam[1] + p->y) + m[8 + i] * (cam[2] + p->z) + m[12 + i];
        over_x[i] = (m[i] * right[0] + m[4 + i] * right[1] + m[8 + i] * right[2]) * size;
        over_y[i] = (m[i] * up[0] + m[4 + i] * up[1] + m[8 + i] * up[2]) * size * flat;
    }
    for (n = 0, row = 0, y = 1.f; row <= CELLS; row++, y -= 2.f / CELLS)
        for (column = 0, x = -1.f; column <= CELLS; column++, n++, x += 2.f / CELLS) {
            f32 z, q;
            u = x + along[row];
            v = y + across[column];
            a = u * k - v * s;
            b = u * s + v * k;
            q = clamp((sway > 0.f ? (right[2] * a + up[2] * b) * shade : b) * .5f + .5f);
            for (j = 0; j < 3; j++) __asm__("fctiwz %0,%1\n\tstfiwx %0,0,%2" : "=&f"(z) : "f"(q * c[j] + (1.f - q) * c[3 + j]), "r"(&rgb[n][j]) : "memory");
            z = mid[2] + over_x[2] * a + over_y[2] * b;
            see[n][2] = 0.f;
            if (!(z > near + 1.f)) continue;
            q = 1.f / z;
            see[n][0] = q * w * (mid[0] + over_x[0] * a + over_y[0] * b);
            see[n][1] = q * h * (mid[1] + over_x[1] * a + over_y[1] * b);
            see[n][2] = z;
        }
    sprites = SPRITES;
    for (n = 0, row = 0; row < CELLS; row++, n++)
        for (column = 0; column < CELLS; column++, n++) {
            static const u8 NEXT[4] = {0, CELLS + 1, CELLS + 2, 1}, INDEX[6] = {0, 1, 2, 3, 0, 2};
            s32 left = 1, over = 1, beyond = 1, under = 1;
            u32 index;
            for (i = 0; i < 4; i++) {
                const f32 *q = see[n + NEXT[i]];
                if (!(q[2] > 0.f)) break;               /* behind the camera: far outside the picture */
                left &= q[0] < 0.f; beyond &= q[0] > w; over &= q[1] < 0.f; under &= q[1] > h;
            }
            if (i < 4 || left | beyond | over | under) continue;
            to = 0xbe6868 + 0x12000 + sprites * 112;
            index = 0xc06868 + sprites * 12;
            for (i = 0; i < 4; i++, to += 28) {
                const f32 *q = see[n + NEXT[i]];
                const s32 *l = rgb[n + NEXT[i]];
                F32(to) = q[0];
                F32(to + 4) = q[1];
                F32(to + 8) = depth;
                F32(to + 12) = 1.f / 200.f;
                U32(to + 16) = (u32)(l[0] & 255) << 24 | (l[1] & 255) << 16 | (l[2] & 255) << 8 | (alpha & 255);
                F32(to + 20) = PLACE[column + (i >> 1)];
                F32(to + 24) = PLACE[row + (i == 1 || i == 2)];
            }
            for (i = 0; i < 6; i++) U16(index + i * 2) = (u16)(sprites * 4 + INDEX[i]);
            if (++sprites >= 500) {                     /* the buffer holds 512 */
                SPRITES = sprites;
                flush();
                sprites = SPRITES;
            }
        }
    SPRITES = sprites;
}

#ifdef LOW_CLOUDS
/* r, g, b: the colour the game made of the weather (none in extra sunny, cloudy and foggy weather) */
void clouds(s32 r, s32 g, s32 b) {
    const f32 *cam = CAMERA;
    f32 c[6];
    s32 i;
    u32 keep = SHADER_FLAGS & 1;
    Cloud p;
    f32 k, wind = WIND_NOW, rgb[3] = {(f32)r, (f32)g, (f32)b};
    if (!(r | g | b)) return;
    SHADER_FLAGS &= ~1u;                                /* the PS2 blends every texel */
    for (i = 0, k = 0.f; i < LOW; i++, k += 1.f) {
        low_cloud(i, k, cam, wind, &p);
        if (!(p.fade > 0.f)) continue;
        c[0] = c[3] = rgb[0] * p.fade;
        c[1] = c[4] = rgb[1] * p.fade;
        c[2] = c[5] = rgb[2] * p.fade;
        piece(&p, cam, p.size, .125f, 0.f, c, 255, 0.f, 0.f);
    }
    flush();
    SHADER_FLAGS |= keep;
}
#else
void clouds(void) {
    static const f32 GLOW[3] = {255.f, 190.f, 190.f};
    const f32 *cam = CAMERA;
    const f32 *sun = (const f32 *)(0xa77b50 + S32(0xa77b4c) * 12);                  /* CTimeCycle::m_VectorToSun */
    f32 base[6], col[6], light, clear, far, k, wind = WIND_NOW, turned = (f32)(U32(0xa77df0) % 140000) * (6.2831853f / 140000.f);
    f32 red[N];                                         /* the reddish light of each cloud: Vice City takes the last visible cloud's for all */
    s32 i, j, alpha;
    u32 keep;
    Cloud p;
    flush();                                            /* the low clouds: the call this one took the place of */
    clear = 1.f - FOGGYNESS;
    if (!U32(0xbb0544) || !(clear > 0.f)) {             /* cloudmasked */
        return;
    }
    keep = SHADER_FLAGS & 1;
    SHADER_FLAGS &= ~1u;                                /* the PS2 blends every texel */
    light = colours(base);
    render_state(10, 5);
    render_state(11, 6);
    render_state(1, U32(U32(0xbb0544)));
    for (i = 0, k = 0.f; i < N; i++, k += 1.f) {
        red[i] = 0.f;
        cloud(i, k, cam, wind, turned, &p);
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
                for (j = 0; j < 6; j++) col[j] = whole(base[j] * (1.f - near) + GLOW[j % 3] * light * near);
                if (far < 64.f && p.fade > .5f) U8(0xbb2270) = 1;               /* SunBlockedByClouds */
                if (far < 213.f) red[i] = 200.f * near * light * p.fade;
            }
        }
        piece(&p, cam, p.size, 1.f, p.turn, col, alpha, .07f, k);
    }
    flush();
    SHADER_FLAGS |= keep;

    render_state(10, 2);
    render_state(11, 2);
    if (!CORONA_TEX(CLOUDHILIT)) return;
    render_state(1, U32(CORONA_TEX(CLOUDHILIT)));
    for (i = 0, k = 0.f; i < N; i++, k += 1.f) {
        if (!(red[i] >= 1.f)) continue;
        cloud(i, k, cam, wind, turned, &p);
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
#endif

/* farlights: the map's night lights (2dfx, type light) seen from far away, where the game no longer shows them. Our own code and our own
   table, made from the map files. PPC32 code without globals; the game's functions are reached through the stubs of patch_farlights.py.
   A lamp of the game is a corona that fades out between half its range and its range (CCoronas::Render); ours fades in over the same
   metres, so the sum stays the same, and goes on from there: up to 2000 m from high up, hardly past the far clip from the street.
   0.2: depth test of our own (the sun's corona leaves it off), gone when the sun is up, brightness and colour as of lamps far away.
   1.0.1: no longer through walls and people while a lens flare is in the picture.
   1.1.1: lamps that are drawn in front of the wall or floor they are behind: bare() below.
   1.1.0: no longer lost when the camera looks down (CAMERA below), no gap between the game's lamp and ours, the game's own hours. */
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef int s32; typedef float f32;
#define U8(a) (*(u8 *)(a))
#define U16(a) (*(u16 *)(a))
#define U32(a) (*(u32 *)(a))
#define S32(a) (*(s32 *)(a))
#define F32(a) (*(f32 *)(a))
#define SPRITES U32(0x7c9eac)                           /* sprites in the game's buffer, 512 places */
#define THROUGH U32(0xc088ec)                           /* CSprite::m_bFlushSpriteBufferSwitchZTest: flush draws without the depth test */
#define NIGHT F32(0x78f8a4)                             /* GetDayNightBalance: 0 by day, 1 by night */
#define FOGGYNESS F32(0xc09748)
#define CAMERA U32(0xb892bc)                            /* the RwCamera: near clip + 0x80, far clip + 0x84 */
#define DRAWNEAR F32(0xbb3190)                          /* CDraw's near and far clip, which the sprites' depth is made with */
#define DRAWFAR F32(0xbb3194)
#define DAY 0x80000000u                                 /* in Type.blink: lit by day too */
#define CYCLE 0x40000000u                               /* 10 seconds' cycle, its start in the low bits */
#define TOWER 0x20000000u                               /* high on a building: not without the building */
#define AREA U32(0xa66068)
#define CELLS 48                                        /* 48 x 48 cells of 128 m from -3072 */
#define CELL 128.f
#define FAR 2000.f
#define SMALLEST (2.4f / 720.f)                         /* the glare around a light however small, half the width in pictures' heights */
#define STRONG 1.3f                                     /* a far lamp's own light; the game's sprites have 0.2 to 0.4 of it at night */
#define HAZE 1200.f                                     /* here half of the light is left */
#define FILTER ((const f32 *)0xa775e4)                  /* the picture's colour filter: r g b a, r g b a (patch_ps2colour.py) */

typedef struct { f32 colour[3], size, range; u32 blink; } Type;
extern const u16 FIRST[];                               /* the first light of each cell, and the end */
extern const u32 LIGHTS[];                              /* x 8, y 8 (half metres in the cell), z 9 (0.75 m from -32), type 7 */
extern const Type TYPES[];
extern void render_state(s32 state, u32 value);
extern void flush(void);
extern void render_coronas(void);
extern s32 clear(const f32 *from, const f32 *to, u32 buildings, u32 vehicles, u32 people, u32 objects, u32 dummies, u32 see_through);

static inline f32 clamp(f32 a) { return a < 0.f ? 0.f : a > 1.f ? 1.f : a; }
static inline f32 root(f32 a) { return __builtin_sqrtf(a); }
/* 1 by night, 0 when the sun is up; less in fog: only for the map's end */
static inline f32 dark(void) { return AREA ? 0.f : clamp(NIGHT * 2.f - 1.f) * clamp(1.f - FOGGYNESS); }
static inline const f32 *camera(void) { return (const f32 *)(U32(0xa5ead4) ? U32(0xa5ead4) + 0x30 : 0xa5eac4); }

/* after CTimeCycle::Update: from high up at night the map is drawn a little further, up to 200 m or half as much again, never past the
   1000 m the game itself allows up there. By day and in the streets the far clip stays that of timecyc.dat. */
void far_clip(void) {
    f32 far = F32(0xa775bc), more = far * .5f, up = clamp((camera()[2] - 40.f) * (1.f / 160.f));
    if (more > 200.f) more = 200.f;
    if (more > 1000.f - far) more = 1000.f - far;
    more *= up * dark();
    if (more > 0.f) F32(0xa775bc) = far + more;
}

/* The game draws a lamp's corona nearer to the camera than the lamp is (+0x20, 0.8 m for the map's lamps, as the PS2), so that the lamp itself does not
   cut it. In a house that is more than a floor or a wall is thick: upstairs at CJ's the kitchen's lamp shone on the carpet. Where a wall of the map
   lies in that piece, the corona is drawn where the lamp is, and the depth test hides it. 5 cm at the lamp are left out: its own wall. */
typedef struct { f32 at[3]; u32 id; void *texture; f32 size, turn, range, pull; u8 more[16], sight, rest[3]; u32 owner; } Corona;      /* 0x3c bytes */
#define CORONAS ((Corona *)0xbb227c)
static void bare(f32 *pulls) {
    const f32 *cam = camera();
    f32 v[3], from[3], to[3], d, near, edge;
    s32 i, k;
    for (i = 0; i < 64; i++) {
        Corona *c = CORONAS + i;
        pulls[i] = c->pull;
        if (c->id < 3 || c->owner || c->sight & 0x80 || !(c->pull > .1f)) continue;     /* the sun and its like; lamps of cars; those that ask for a clear view anyway */
        for (d = 0.f, k = 0; k < 3; k++) { v[k] = c->at[k] - cam[k]; d += v[k] * v[k]; }
        if (d > 60.f * 60.f) continue;
        d = root(d);
        if (d <= c->pull + .1f) continue;
        near = (d - c->pull) / d; edge = (d - .05f) / d;
        for (k = 0; k < 3; k++) { from[k] = cam[k] + v[k] * near; to[k] = cam[k] + v[k] * edge; }
        if (!clear(from, to, 1, 0, 0, 0, 0, 0)) c->pull = 0.f;
    }
}

/* In place of the call of CCoronas::Render in RenderEffects. RenderScene (0x344be0) moves the camera's near clip out by 2^-14 of the far
   clip, for the whole picture (0.30 becomes 0.33 to 0.38), but the sprites' depth 0x5fd388 still goes by CDraw's 0.30: every lamp, the
   game's own too, counted as up to a quarter further away than it is. Seen from above the ground hid it; towards the horizon it showed. */
void coronas(void) {
    f32 near = DRAWNEAR, far = DRAWFAR, pulls[64];
    s32 i;
    bare(pulls);
    DRAWNEAR = F32(CAMERA + 0x80); DRAWFAR = F32(CAMERA + 0x84);
    render_coronas();
    DRAWNEAR = near; DRAWFAR = far;
    for (i = 0; i < 64; i++) CORONAS[i].pull = pulls[i];
}

void far_lights(void) {
    const f32 *cam = camera();
    const f32 *m = (const f32 *)0xa5f44c;               /* the view matrix: x and y from 0 to z inside the picture */
    f32 width, height, scale, small, bright, strong, reach, end, least, even[3], near = F32(CAMERA + 0x80), far = F32(CAMERA + 0x84), a, b, gx, gy, night = NIGHT, haze;
    s32 cx, cy, x0, x1, y0, y1;
    u32 clock = U32(0xa77df0);
    flush();                                            /* what stood here */
    THROUGH = 0;                                        /* the lens flares of the sun and of headlights leave it on; the game's sprites of the world clear it */
    if (AREA || !U32(0x7c8f10)) return;
    strong = STRONG; bright = F32(0xa775b0) * .1f;      /* times the hour: the game's lamps go on from 20 to 21 and off from 6 to 7 */
    haze = (1.f + 3.f * clamp(FOGGYNESS)) * (1.f / HAZE); haze *= haze;     /* fog takes the far ones, not all of them */
    end = far * 5.f < FAR ? far * 5.f : FAR;            /* in fog and sandstorm the map ends early, and so do the lights */
    a = far * 2.f; if (a > end) a = end;                /* in the street: nothing hides the lights behind the end of the map */
    end = a + (end - a) * clamp((cam[2] - 30.f) * (1.f / 60.f));
    if (U32(0x5e7470) == 0x38e00080) { a = 128.f; b = FILTER[7] < 250.f ? FILTER[7] : 127.f; } else { a = 256.f; b = FILTER[7]; }      /* patch_ps2colour.py 1.1.0: the alpha is not doubled */
    for (cx = 0; cx < 3; cx++) even[cx] = FILTER[cx] * a + FILTER[4 + cx] * b;
    least = even[0] < even[1] ? even[0] : even[1];
    if (even[2] < least) least = even[2];
    for (cx = 0; cx < 3; cx++) even[cx] = least > 1.f ? least / even[cx] - 1.f : 0.f;   /* the night's filter takes the red out of the lamps */
    width = (f32)S32(0xb89280); height = (f32)S32(0xb89284);
    scale = height * 70.f / F32(0x7c964c);              /* CSprite::CalcScreenCoors */
    small = height * SMALLEST;
    a = 2.f * far * near / (far - near); b = (far + near) / (far - near);
    gx = 200.f * root(m[0] * m[0] + m[4] * m[4] + m[8] * m[8]);
    gy = 200.f * root((m[0] - m[2]) * (m[0] - m[2]) + (m[4] - m[6]) * (m[4] - m[6]) + (m[8] - m[10]) * (m[8] - m[10]));
    x0 = (s32)((cam[0] + 3072.f - end) * (1.f / CELL)); x1 = (s32)((cam[0] + 3072.f + end) * (1.f / CELL));
    y0 = (s32)((cam[1] + 3072.f - end) * (1.f / CELL)); y1 = (s32)((cam[1] + 3072.f + end) * (1.f / CELL));
    if (x0 < 0) x0 = 0;
    if (y0 < 0) y0 = 0;
    if (x1 > CELLS - 1) x1 = CELLS - 1;
    if (y1 > CELLS - 1) y1 = CELLS - 1;
    render_state(6, 1);                                 /* the depth test: off when the sun was the last corona */
    render_state(1, U32(U32(0x7c8f10)));                /* coronastar */
    reach = end * end;
    for (cy = y0; cy <= y1; cy++) for (cx = x0; cx <= x1; cx++) {
        const u32 *l = LIGHTS + FIRST[cy * CELLS + cx], *stop = LIGHTS + FIRST[cy * CELLS + cx + 1];
        f32 ox, oy, px, py, pz;
        if (l == stop) continue;
        ox = (f32)cx * CELL - 3072.f; oy = (f32)cy * CELL - 3072.f;
        /* the picture's edges against a ball of 200 m that holds the cell from -30 to 330 m */
        px = m[0] * (ox + 64.f) + m[4] * (oy + 64.f) + m[8] * 150.f + m[12];
        pz = m[2] * (ox + 64.f) + m[6] * (oy + 64.f) + m[10] * 150.f + m[14];
        if (pz < -200.f || px < -gx || px - pz > gy) continue;
        for (; l < stop; l++) {
            u32 v = *l;
            const Type *t = TYPES + (v & 127);
            f32 x = ox + (f32)(s32)(v >> 24) * .5f + .25f, y = oy + (f32)(s32)(v >> 16 & 255) * .5f + .25f, z = (f32)(s32)(v >> 7 & 511) * .75f - 32.f;
            f32 dx, dy, dz, d, light, own, tint, half, tall, deep, r, top, hour, shade[3];
            u32 to, index;
            s32 i, c;
            hour = t->blink & DAY ? 1.f : night;
            if (!(hour > .02f)) continue;
            pz = m[2] * x + m[6] * y + m[10] * z + m[14];
            if (pz <= t->range * .5f) continue;
            px = m[0] * x + m[4] * y + m[8] * z + m[12];
            if (px < 0.f || px > pz) continue;
            py = m[1] * x + m[5] * y + m[9] * z + m[13];
            if (py < 0.f || py > pz) continue;
            /* far from the game's own one each blinks in its own time */
            if (t->blink & CYCLE) {                             /* FL_CYCLE of CEntity::ProcessLightsForEntity: up, on, on, down, five dark */
                u32 c9 = (clock + (t->blink & 0xffff)) % 10000 * 9;
                f32 w = (f32)(s32)(c9 % 10000) * 1e-4f;
                if (c9 >= 40000) continue;
                hour *= c9 < 10000 ? w : c9 < 30000 ? 1.f : 1.f - w;
            } else if (t->blink & 0xffff && !(clock + (pz > t->range * 2.f ? (v >> 7) * 37 : 0) & t->blink & 0xffff)) continue;
            dx = x - cam[0]; dy = y - cam[1]; dz = z - cam[2];
            d = dx * dx + dy * dy + dz * dz;
            if (d >= reach) continue;
            own = clamp((pz - t->range) / (t->range * 2.f));     /* 0 where the game's lamp ends, 1 at three times its range */
            tint = clamp((pz - t->range) * .01f);               /* the filter is made up for within 100 m */
            light = hour * (bright + (strong - bright) * own) / (1.f + d * haze);
            if (pz < t->range) light *= (pz - t->range * .5f) / (t->range * .5f);
            d = root(d);
            if (d > end * .5f) light *= (end - d) / (end * .5f);
            if (t->blink & TOWER) light *= clamp((far + 100.f - d) * .005f);     /* the map's end: behind it they stood alone in the sky */
            r = 1.f / pz;
            half = t->size * scale * r;
            tall = root(half * half + small * small);
            light *= half / tall; half = tall;                  /* the same light on a larger spot */
            px *= r * width; py *= r * height;
            /* the depth of the game's sprites, which stand a twentieth and 1 m nearer, but no more than 6 m: a far lamp must not come
               through the house in front of it; behind the far clip the last depth in front of it */
            tall = pz * .05f + 1.f; tall = pz - (tall < 6.f ? tall : 6.f);
            if (tall > far * .99f) tall = far * .99f;
            deep = b - a / tall;
            c = 0; top = 255.f;
            for (i = 0; i < 3; i++) {
                shade[i] = t->colour[i] * light * (1.f + even[i] * tint);
                if (shade[i] > top) top = shade[i];
            }
            top = 255.f / top;                                  /* too bright: all three less, so the colour stays */
            for (i = 0; i < 3; i++) c = c << 8 | (s32)(shade[i] * top);
            if (!c) continue;
            c = c << 8 | 255;
            to = 0xbe6868 + 0x12000 + SPRITES * 112; index = 0xc06868 + SPRITES * 12;
            for (i = 0; i < 4; i++, to += 28) {
                F32(to) = i < 2 ? px - half : px + half;
                F32(to + 4) = i == 0 || i == 3 ? py - half : py + half;
                F32(to + 8) = deep;
                F32(to + 12) = 1.f / 200.f;
                U32(to + 16) = (u32)c;
                F32(to + 20) = i < 2 ? 0.f : 1.f;
                F32(to + 24) = i == 0 || i == 3 ? 0.f : 1.f;
            }
            i = (s32)SPRITES * 4;
            U16(index) = (u16)i; U16(index + 2) = (u16)(i + 1); U16(index + 4) = (u16)(i + 2);
            U16(index + 6) = (u16)(i + 3); U16(index + 8) = (u16)i; U16(index + 10) = (u16)(i + 2);
            if (++SPRITES >= 500) flush();
        }
    }
    flush();
}

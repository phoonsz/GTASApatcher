/* vcglow: the light of the pickups of GTA Vice City (SLUS-20552: weapons and others 0x314340, money 0x313d80) for the PS3's San Andreas.
   PPC32 code without globals; the game's functions are reached through the stubs of patch_vcglow.py. Order, constants and corona numbers
   are Vice City's. Colours: San Andreas has the same table for the same kinds of weapon (0x795d90, unused for light).
   Vice City draws a corona "pull" metres nearer without a change of size (0x2be0b0); San Andreas moves the point itself (0x5ca148), so that
   it also grows by d / (d - pull): glow() takes that out of the size. */
typedef unsigned char u8; typedef unsigned short u16; typedef short s16; typedef unsigned int u32; typedef int s32; typedef float f32;
#define U8(a) (*(u8 *)(a))
#define U16(a) (*(u16 *)(a))
#define S16(a) (*(s16 *)(a))
#define U32(a) (*(u32 *)(a))
#define F32(a) (*(f32 *)(a))
#define NOW U32(0xa77df0)
#define FLAGS(item) U32((item) + 0x140)                 /* CObject: 31 pickup, 30 no effects, 29 costs, 28 sold out, 6 not drawn */
#define MODEL(i) U16(0x7bcc50 + (i))                    /* MI_PICKUP_...: +4 adrenaline, +6 armour, ... */
#define SHAD_EXP U32(0x7c9d60)                          /* gpShadowExplosionTex */
#define CORONA_TEX(t) U32(0x7c8f10 + (t) * 4)           /* gpCoronaTexture */
enum { STAR = 0, RING = 5 };                             /* 5: empty in San Andreas, "coronaringa" now */

extern void corona(u32 id, s32 type, s32 r, s32 g, s32 b, s32 reflection, const f32 *pos, f32 size, f32 range, f32 angle, f32 pull, f32 fade);
extern void shadow(u32 id, u32 tex, const f32 *pos, s32 r, s32 g, s32 b, f32 fx, f32 fy, f32 sx, f32 sy, f32 z, f32 scale, f32 range, f32 up);
extern void light(const f32 *pos, f32 range, f32 r, f32 g, f32 b);
extern s32 rand_(void), weapon_for_model(u32);
extern f32 sine(f32, s32 quarter);

static const f32 *position(u32 e) { return (const f32 *)(U32(e + 0x14) ? U32(e + 0x14) + 0x30 : e + 4); }

static f32 distance(const f32 *pos) {
    const f32 *cam = (const f32 *)(U32(0xa5ead4) ? U32(0xa5ead4) + 0x30 : 0xa5eac4);
    f32 x = cam[0] - pos[0], y = cam[1] - pos[1], z = cam[2] - pos[2];
    return __builtin_sqrtf(x * x + y * y + z * z);
}
static void glow(u32 id, s32 type, s32 r, s32 g, s32 b, const f32 *pos, f32 size, f32 range, f32 pull, s32 reflection) {
    f32 d = distance(pos);
    if (d > pull) size *= (d - pull) / d;
    if (CORONA_TEX(type)) corona(id, type, r, g, b, reflection, pos, size, range, 0.f, pull, 15.f);
}
static void ring(u32 id, const u8 *c, f32 k, const f32 *pos, f32 size, f32 pull) {
    glow(id, RING, (s32)(c[0] * k), (s32)(c[1] * k), (s32)(c[2] * k), pos, size, 65.f, pull, 0);
}
static void floor_light(u32 id, s32 r, s32 g, s32 b, const f32 *pos) {
    shadow(id, SHAD_EXP, pos, r, g, b, 2.f, 0.f, 0.f, -2.f, 4.f, 1.f, 40.f, 0.f);
}
/* which eighth of four seconds: off for three, flickering for one, on for four */
static s32 lit(s32 k) { return k == 3 ? (rand_() & 3) != 0 : k > 3; }

void item_glow(u32 item) {
    u32 m, info, box, mat;
    s32 index, inner, outer, i, k;
    const u8 *c;
    const f32 *pos;
    f32 at[3], size[3], big;
    if (FLAGS(item) >> 6 & 1) return;
    m = U16(item + 0x22);
    if (m == MODEL(0x4) || m == MODEL(0x12)) return;                                            /* adrenaline, camera: nothing */
    pos = position(item);
    if (m == MODEL(0x8) || m == MODEL(0xa) || m == MODEL(0xc) || m == MODEL(0xe) || m == MODEL(0x10) || m == MODEL(0x16)
        || m == MODEL(0x18) || m == MODEL(0x1a) || m == MODEL(0x1c) || m == MODEL(0x1e) || m == MODEL(0x20) || m == MODEL(0x22)) {
        glow(item + 9, STAR, 126, 69, 121, pos, 1.2f, 50.f, 1.5f, 1);
        return;
    }
    index = m == MODEL(0x6) ? 0x30 : weapon_for_model(m);
    if ((u32)index > 53) index = 0;
    c = (const u8 *)(0x795d90 + index * 8);
    k = NOW >> 9 & 7;
    inner = lit(k);
    outer = lit((k - 1) & 7);
    if (FLAGS(item) >> 30 & 1) inner = outer = 0;
    if (inner) {
        ring(item, c, .45f, pos, .76f, -.4f);
        floor_light(item, (s32)(c[0] * .3f), (s32)(c[1] * .3f), (s32)(c[2] * .3f), pos);
        light(pos, (rand_() & 15) * .1f + 3.f, c[0] * (1.f / 256.f), c[1] * (1.f / 256.f), c[2] * (1.f / 256.f));
    } else
        ring(item, c, 0.f, pos, .57f, 1.5f);
    if (outer) {
        ring(item + 1, c, .55f, pos, .6f, -.4f);
        if (!inner) floor_light(item, (s32)(c[0] * .25f), (s32)(c[1] * .25f), (s32)(c[2] * .25f), pos);
    } else
        ring(item + 1, c, 0.f, pos, .45f, 1.5f);

    /* four points along the longest side of the model */
    info = U32(0xa2a344 + m * 4);
    box = info ? U32(info + 0x2c) : 0;
    mat = U32(item + 0x14);
    if (!box || !mat) return;
    for (i = 0; i < 3; i++) size[i] = F32(box + 12 + i * 4) - F32(box + i * 4);
    big = size[2] > size[1] ? size[2] : size[1];
    if (size[0] > big) big = size[0];
    if (!(big > 0.f)) return;
    k = size[0] == big ? 0 : size[1] == big ? 1 : 2;
    for (i = 0; i < 4; i++) {
        f32 d = i * .333333f * big;
        s32 j;
        for (j = 0; j < 3; j++) at[j] = F32(mat + k * 16 + j * 4) * d + F32(mat + 0x30 + j * 4);
        glow(item + 8 + i, STAR, (s32)(c[0] * .15f), (s32)(c[1] * .15f), (s32)(c[2] * .15f), at, 1.f, 65.f, -.5f, 0);
    }
}

void money_glow(u32 item) {
    const f32 *pos = position(item);
    f32 d = distance(pos);
    if (d < 20.f) {
        s32 g = (s32)((.3f + .2f * sine((f32)(s32)((NOW + item) & 1023) * .00613281f, 0)) * (20.f - d) * .05f * 64.f);
        floor_light(item, 0, g, 0, pos);
        glow(item, RING, 0, g, 0, pos, .4f, 40.f, 1.5f, 0);
    }
}

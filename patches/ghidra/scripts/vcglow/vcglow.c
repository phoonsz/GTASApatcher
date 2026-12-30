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
/* Where a weapon begins and ends: the middle of the model at both ends of its longest side, in hundredths of a metre (models 321 to 373, then
   the armour and parachute icons). Not Vice City's: it goes by the size of the model, but in both games every weapon has the same box, a cube
   of half a metre, so that its points run up to 0.9 m out to one side whatever the weapon. */
static const signed char ENDS[55][6] = {
    {8, 4, -10, -6, 4, 44},        /* 321 gun_dildo1 */
    {9, 3, -9, 7, 3, 16},          /* 322 gun_dildo2 */
    {8, 4, -9, 5, 4, 38},          /* 323 gun_vibe1 */
    {8, 3, -9, 5, 4, 20},          /* 324 gun_vibe2 */
    {9, 3, -11, 4, 3, 63},         /* 325 flowera */
    {14, 2, -21, 4, -3, 97},       /* 326 gun_cane */
    {5, 4, -1, 5, 4, 8},           /* 327 gun_boxwee */
    {7, 3, -16, 4, 4, 20},         /* 328 gun_boxbig */
    {0, 0, 0, 0, 0, 0},            /* 329 */
    {7, 5, -13, 2, 5, 24},         /* 330 cellphone */
    {12, 1, -7, 10, 1, 9},         /* 331 brassknuckle */
    {0, 0, 0, 0, 0, 0},            /* 332 */
    {6, 4, -12, 4, 0, 88},         /* 333 golfclub */
    {16, 3, -21, 5, 3, 45},        /* 334 nitestick */
    {9, 4, -11, 7, 4, 30},         /* 335 knifecur */
    {7, 5, -21, 7, -2, 68},        /* 336 bat */
    {7, 6, -37, 5, -1, 81},        /* 337 shovel */
    {7, 6, -30, 7, -6, 123},       /* 338 poolcue */
    {7, 3, -28, 7, -2, 98},        /* 339 katana */
    {0, 0, 0, 0, 0, 0},            /* 340 */
    {5, 4, 2, 87, 4, 30},          /* 341 chnsaw */
    {4, 5, -7, 7, 4, 8},           /* 342 grenade */
    {6, 4, -7, 6, 4, 13},          /* 343 teargas */
    {6, 5, -21, 5, 4, 18},         /* 344 molotov */
    {-1, -49, -1, 0, 21, 0},       /* 345 missile */
    {-1, 2, 2, 24, 4, 10},         /* 346 colt45 */
    {-1, 2, 2, 36, 5, 13},         /* 347 silenced */
    {0, 2, 3, 35, 1, 9},           /* 348 desert_eagle */
    {-27, 6, -2, 77, -2, 16},      /* 349 chromegun */
    {-1, 2, 2, 56, 2, 13},         /* 350 sawnoff */
    {1, 3, 6, 73, -3, 19},         /* 351 shotgspa */
    {8, 3, -26, 9, 2, 13},         /* 352 micro_uzi */
    {-8, 3, 8, 46, -2, 21},        /* 353 mp5lng */
    {-21, 0, 0, 22, 0, 0},         /* 354 flare */
    {-31, 5, 2, 78, -3, 14},       /* 355 ak47 */
    {-26, 4, 2, 74, -3, 12},       /* 356 m4 */
    {-28, 6, -2, 75, -4, 18},      /* 357 cuntgun */
    {-32, 6, 0, 76, -4, 16},       /* 358 sniper */
    {-76, 4, 11, 66, 4, 11},       /* 359 rocketla */
    {-63, 4, 14, 45, 4, 11},       /* 360 heatseek */
    {3, 2, 1, 110, -2, 42},        /* 361 flame */
    {5, 2, 0, 119, -2, 33},        /* 362 minigun */
    {19, 0, -33, 9, 5, 23},        /* 363 satchel */
    {-7, 7, 4, 81, 4, 3},          /* 364 bomb */
    {4, 3, -17, 6, 3, 7},          /* 365 spraycan */
    {51, 6, -40, 27, 7, 19},       /* 366 fire_ex */
    {2, 10, 3, 29, 12, 3},         /* 367 camera */
    {9, 5, -8, 9, 6, 7},           /* 368 nvgoggles */
    {9, 5, -8, 9, 6, 7},           /* 369 irgoggles */
    {0, -38, 2, -13, 52, -11},     /* 370 jetpack */
    {0, -4, -22, 0, -1, 28},       /* 371 gun_para */
    {0, 4, 2, 41, 2, 11},          /* 372 tec9 */
    {-37, 31, -18, 20, 19, 0},     /* 373 armour */
    {0, 1, -17, 0, -1, 17},        /* 374 bodyarmour */
    {-1, 10, -46, 0, 1, 48},       /* 375 pikupparachute */
};

/* which eighth of four seconds: off for three, flickering for one, on for four */
static s32 lit(s32 k) { return k == 3 ? (rand_() & 3) != 0 : k > 3; }

void item_glow(u32 item) {
    u32 m, mat;
    s32 index, inner, outer, i, k;
    const u8 *c;
    const f32 *pos;
    f32 at[3];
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

    /* four points along the weapon */
    mat = U32(item + 0x14);
    if (!mat) return;
    k = m - 321;
    if (m == MODEL(0x6)) k = 53;
    if (m == MODEL(0x14)) k = 54;
    for (i = 0; i < 4; i++) {
        s32 j, n;
        for (j = 0; j < 3; j++) at[j] = F32(mat + 0x30 + j * 4);
        for (n = 0; n < 3 && (u32)k < 55; n++) {
            f32 d = (ENDS[k][n] * (7 - 2 * i) + ENDS[k][n + 3] * (2 * i + 1)) * .00125f;
            for (j = 0; j < 3; j++) at[j] += F32(mat + n * 16 + j * 4) * d;
        }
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

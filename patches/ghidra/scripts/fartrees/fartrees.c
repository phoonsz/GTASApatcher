/* fartrees: the map's trees seen from far away, where the game no longer draws them, as flat pictures turned to the camera. Our own code and
   our own table of places, made from the player's map files; the pictures are made on the player's PC from the game's own models
   (steps/treemods.py). PPC32 code without globals; the game's functions are reached through the stubs of patch_fartrees.py.
   A tree of the game fades out behind its draw distance; its picture is there from a little before that. While the model is still on its way
   from the disk the picture stays, however near the camera is (to 45 m): the tree is never missing. */
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef int s32; typedef float f32;
#define U8(a) (*(u8 *)(a))
#define U16(a) (*(u16 *)(a))
#define U32(a) (*(u32 *)(a))
#define S32(a) (*(s32 *)(a))
#define F32(a) (*(f32 *)(a))
#define SPRITES U32(0x7c9eac)                           /* sprites in the game's buffer, 512 places */
#define THROUGH U32(0xc088ec)
#define NIGHT F32(0x78f8a4)                             /* GetDayNightBalance: 0 by day, 1 by night */
#define FOGGYNESS F32(0xc09748)
#define CAMERA U32(0xb892bc)
/* The PS3 draws the scene twice for each picture: first, small, what cars and water mirror (0x5fc4e8, which also looks for what is in view again, 0x36ab50, with a
   far clip of its own), or a mirror in a room (0x5fc334); then the real one. Nothing that is kept from picture to picture may move on in the first. */
#define ASIDE U8(0xbe6800)                              /* 1 during both of them */
#define REFLECTION (ASIDE && U32(0xbe67f8) == 3)
#define FARCLIP F32(0xa775bc)
#define FOGSTART F32(0xa775c0)
#define AMBIENT ((const f32 *)0xa7756c)                 /* CTimeCycle::m_fAmbientRed, green, blue */
#define RIOTS F32(0x7bc7a8)
#define MULT F32(0xa5ebac)                              /* TheCamera.LODDistMultiplier */
#define LOADED(id) (U8(0x81e6fc + 20 * (id) + 0x10) == 1)
#define SHADER_FLAGS U32(0x7d9938)                      /* bit 0: the shader drops texels under alpha 0.2 */
#define TEXTURE U32(0x7c8f10 + 8 * 4)                   /* gpCoronaTexture[8], "fartrees" */
#define AREA U32(0xa66068)
#define DRAW(id) F32(U32(0xa2a344 + 4 * (id)) + 0x30)  /* CModelInfo::ms_modelInfoPtrs, CBaseModelInfo's draw distance */
#define IN_THE_SKY U8(0xa6f899)                         /* CRenderer::ms_bInTheSky: in a vehicle, more than 50 m up */
#define SKY 170.f
#define CELLS 48
#define CELL 128.f
#define CLOSE 45.f
#define FAR F32(0xa6d5a8)                              /* CRenderer::ms_fFarClipPlane */

typedef struct { f32 wide, low, top, draw; u16 id, cell; u8 gain[2], mean[2]; } Type;   /* half the width, lowest and highest point; how bright its two pictures are (by day, by night), the vertex colours' mean */
extern const u16 FIRST[];                               /* the first tree of each cell, and the end */
extern const u16 CELL_OF[];                             /* the cell of every 16th tree */
extern const u32 TREES[];                               /* x 8, y 8 (half metres in the cell), z 9 (0.75 m from -32), type 7 */
extern const Type TYPES[];
extern const u8 KINDS[];                               /* how many types: the address is the number */
#define FOG ((const f32 *)0x77ec40)                     /* the shaders' fog: start, end, 1 / (end - start); then its colour (patch_fogcache.py: up to 1) */
#define BYDEPTH (U32(0xc98d00) == 0x44455054)           /* patch_depthfog.py: that fog goes by the depth, as on the PS2, not by the straight distance */
extern void render_state(s32 state, u32 value);
extern void flush(void);
extern void under(void);                                /* CRenderer::RenderFadingInUnderwaterEntities */
extern void fading_in(void);                            /* CRenderer::RenderFadingInEntities */
extern const u32 GROUP_DRAW[];                          /* descriptor of draw_group() */
extern const u32 LEAF_DRAW[];                           /* the same of draw_leaf() */
extern void draw_entity(u32 e, f32 d);                  /* CVisibilityPlugins::RenderEntity */
extern const u16 SHRUBS[];                              /* model, draw distance; ends with 0 */
extern const u8 KIND[];                                 /* two bits a model: see kind() */
extern u32 visible(u32 e, u32 m, u32 x, u32 stream, f32 d);     /* CRenderer::SetupMapEntityVisibility */
extern u32 plain(u32 m, u32 e, f32 d);                  /* CVisibilityPlugins::CalculateFadingAtomicAlpha */
/* Kept from picture to picture, behind the 600 links of the see-through list (patch_fartrees.py asks for 64 KB there): the number of the picture, for each
   tree when its model was in view last, how much of its flat picture is there and when that was drawn, then the blocks of far towers (Hold). */
#define KEPT (U32(0xc10558) + 12000)
#define NOW U8(KEPT)
#define TREES_ALL ((u32)FIRST[CELLS * CELLS])
#define SEEN(n) U8(KEPT + 4 + (n))
#define THERE(n) U8(KEPT + 4 + TREES_ALL + (n))
#define DRAWN(n) U8(KEPT + 4 + 2 * TREES_ALL + (n))
#define KIDS 12
typedef struct { u32 block, kid[KIDS]; u8 in[KIDS], when, wanted, ready, gone; } Hold;
#define HOLDS ((Hold *)(KEPT + 16384 * 2))
#define HOLD 24
/* While a tree is large enough on the screen it is the game's own model, drawn through an entity of our own; only below LIMIT points of height it is a picture. */
extern const u32 TURNS[];                               /* how each tree stands: x, y, z of a quaternion x 127; x 2, y 2, z 3 bits more of its place */
extern u32 building(u32 atomic);                        /* CCustomBuildingRenderer::IsCBPCPipelineAttached */
extern void request(s32 model, u32 flags);              /* CStreaming::RequestModel: what is loaded already becomes the last to be thrown out */
#define OWN (KEPT + 36000)                              /* the entity, 0x38 bytes */
#define LIMIT F32(KEPT + 36064)
#define REALS U32(KEPT + 36068)                         /* how many models in this picture, without those whose picture is already on its way: LIMIT would swing */
#define DIRTY U32(KEPT + 36072)                         /* the states for our sprites have to be set again */
#define OLD_FLAG U32(KEPT + 36076)
#define OLD_THROUGH U32(KEPT + 36080)
/* The same for the rest of the map: a far copy that is large on the screen gives way to the game's own model with its own textures, through an entity of ours
   (better()). FULL: how many more things than now the chip may be given for that; slow pictures make it less. */
typedef struct { u32 far; u8 have, when, cost, pad; u32 e[14]; } Slot;
#define SLOTS ((Slot *)(KEPT + 42272))                  /* patch_fartrees.py knows where: our entities make no effects */
#define SLOT 128
#define MAGIC U32(KEPT + 36084)
#define METRE F32(KEPT + 36088)                         /* points across for 1 m at 1 m, of the last picture */
#define SPENT U32(KEPT + 40192)
#define LARGE F32(KEPT + 40196)                         /* points: smaller ones stay far copies */
#define PACE F32(KEPT + 40200)                          /* the mean length of a picture, in 1/50 s */
#define HELD U32(KEPT + 40204)                          /* places taken */
#define WAS(k) U16(KEPT + 40208 + 2 * (k))              /* which far copies stood in the last picture: 1024 places, number and picture */
#define FULL 140
#define MARKED(e) U8(KEPT + 50464 + ((e) >> 6 & 31))    /* which far copies may have a place in SLOTS: a bit each, set anew in every picture. Most have none */
#define REST U32(KEPT + 50496)                          /* pictures until more may be drawn again after the game ran slowly */
#define CUT F32(KEPT + 50500)                           /* how much of the longer view is taken back while the game is slow: 0 none, 1 all */
#define WHERE ((f32 *)(KEPT + 50504))                   /* where it was slow: three floats */
#define WROTE F32(KEPT + 50516)                         /* the draw distance as shorter() left it */
#define SLOW 1.74f                                      /* of PACE: some pictures took a third longer than 1/30 s */
#define QUICK 1.70f
extern const u32 PAIRS[];                               /* far copy << 17 | model << 2 | cost: 1, 4, 8, 16 more draws */
extern const u8 PAIRS_ALL[];                            /* how many: the address is the number */
/* far copies that share their number with others, or whose model is turned another way: by where they stand. at: x and y in 1/4 m; turn: 1/65536 of a round */
typedef struct { u32 at; u16 far, model, turn, cost; } Place;
extern const Place PLACES[];
extern const u8 PLACES_ALL[];
extern void create(u32 e);                              /* CEntity::CreateRwObject */
extern void destroy(u32 e);                             /* CEntity::DeleteRwObject */
extern void add(u32 e, f32 d);                          /* CRenderer::AddEntityToRenderList */
#define SMALLEST 56.f
#define BUDGET 45
static u32 kind(u32 e);
static u8 *state(u32 e);
static f32 far_limit(u32 e, u32 m);
static Hold *hold(u32 block, u32 make);
static u8 *kid_state(Hold *h, u32 e, u32 make);
static Slot *slot_of(u32 e);

typedef struct { u32 what, how; f32 far; u32 prev, next; } Link;       /* the game's list of what fades or is see-through, drawn from the tail: far to near */
#define LIST 0xc10508u
#define TAIL (LIST + 0x14)
#define ENTITY_DRAW 0x77ad88u                           /* descriptor of CVisibilityPlugins::RenderEntity */
#define GROUPS 64
#define MOST 2000
typedef struct Frame Frame;
typedef struct { const Frame *frame; u32 from, to; } Group;
struct Frame { const f32 *cam, *m; f32 k[9], light[4]; u32 count; Group group[GROUPS]; Link link[GROUPS]; u32 key[MOST]; };       /* key: metres x 32, number of the tree */

static inline f32 clamp(f32 a) { return a < 0.f ? 0.f : a > 1.f ? 1.f : a; }
static inline f32 root(f32 a) { return __builtin_sqrtf(a); }
static inline const f32 *camera(void) { return (const f32 *)(U32(0xa5ead4) ? U32(0xa5ead4) + 0x30 : 0xa5eac4); }

/* after CTimeCycle::Update, by day what patch_farlights.py does at night: from 40 m up the map is drawn up to 200 m further */
void far_day(void) {
    f32 far = FARCLIP, more = far * .5f, up = clamp((camera()[2] - 40.f) * (1.f / 160.f)) * clamp(1.f - FOGGYNESS), dark = clamp(NIGHT * 2.f - 1.f);
    if (AREA) return;
    if (more > 200.f) more = 200.f;
    if (more > 1000.f - far) more = 1000.f - far;
    more *= up * (1.f - dark);
    if (more > 0.f) FARCLIP = far + more;
    /* By night timecyc.dat ends the map at 400 m, by day at 800: from the air the city's towers were not there, only their lamps (patch_farlights.py).
       From 30 to 80 m up the night's goes out to 900 m, no further than 2.25 times. */
    far = FARCLIP; more = far * 1.25f;
    if (more > 900.f - far) more = 900.f - far;
    more *= clamp((camera()[2] - 30.f) * .02f) * clamp(1.f - FOGGYNESS) * dark;
    if (more > 0.f) FARCLIP = far + more;
    /* Slow: back to 800 m by day, the game's own, and 650 by night. Measured from 450 m over Los Santos at 25 pictures a second: 378 of 1215 draws lay past 800 m. */
    far = 800.f - 150.f * dark;
    if (U32(0xc10558) && MAGIC == 0x6d617033 && FARCLIP > far) FARCLIP -= (FARCLIP - far) * clamp(CUT);
}

/* In ConstructRenderList, before it looks at the map: while the game is slow the draw distance goes from the setting of the menu (0.875 to 1.75) to the PS2's 1.2.
   CCamera::Process makes the number new for every picture; WROTE is for pictures where it does not. */
void shorter(void) {
    f32 now = F32(0xa5ebac), set = F32(0x7bcf7c);
    if (!U32(0xc10558) || MAGIC != 0x6d617033 || AREA || CUT <= 0.f || set <= 1.2f || now == WROTE) return;
    WROTE = F32(0xa5ebac) = now * (1.f - clamp(CUT) * (1.f - 1.2f / set));
}

static void states(u32 depth) {
    render_state(30, 0);
    SHADER_FLAGS &= ~1u; THROUGH = 0;
    render_state(6, 1); render_state(8, 0); render_state(12, 1); render_state(14, 0); render_state(20, 1);
    render_state(10, 2); render_state(11, 6);           /* ONE, 1 - alpha */
    render_state(1, U32(TEXTURE));
    if (depth) { render_state(8, 1); render_state(10, 1); render_state(11, 2); SHADER_FLAGS |= 1; }
    DIRTY = 0;
}
static void states_back(void) {
    render_state(11, 6);
    SHADER_FLAGS = (SHADER_FLAGS & ~1u) | OLD_FLAG; THROUGH = OLD_THROUGH;
    render_state(1, 0); render_state(8, 1); render_state(10, 5); render_state(14, 1); render_state(20, 2);
}

/* the game's own model of a tree, where and as it stands on the map (CFileLoader::LoadObjectInstance: the quaternion turns the other way round) */
static void model(u32 number, const Type *t, f32 x, f32 y, f32 z, f32 d) {
    u32 e = OWN, m = U32(0xa2a344 + 4 * t->id), atomic = U32(m + 0x34), frame = U32(atomic + 4), v = TURNS[number], i;
    f32 a = (f32)((s32)v >> 24) * (1.f / 127.f), b = (f32)((s32)(v << 8) >> 24) * (1.f / 127.f), c = (f32)((s32)(v << 16) >> 24) * (1.f / 127.f), w, r[12];
    if (!DIRTY) { flush(); states_back(); DIRTY = 1; }
    w = 1.f - a * a - b * b - c * c; w = w > 0.f ? -root(w) : 0.f;
    x += (f32)(s32)(v >> 5 & 3) * .125f - .1875f; y += (f32)(s32)(v >> 3 & 3) * .125f - .1875f; z += (f32)(s32)(v & 7) * .09375f - .328125f;
    r[0] = 1.f - 2.f * (b * b + c * c); r[1] = 2.f * (a * b + c * w); r[2] = 2.f * (a * c - b * w);
    r[3] = 2.f * (a * b - c * w); r[4] = 1.f - 2.f * (a * a + c * c); r[5] = 2.f * (b * c + a * w);
    r[6] = 2.f * (a * c + b * w); r[7] = 2.f * (b * c - a * w); r[8] = 1.f - 2.f * (a * a + b * b);
    r[9] = x; r[10] = y; r[11] = z;
    for (i = 0; i < 12; i++) { u32 o = i / 3 * 16 + i % 3 * 4; F32(frame + 0x10 + o) = F32(frame + 0x50 + o) = r[i]; }
    U32(frame + 0x1c) = U32(frame + 0x5c) = 3;          /* orthonormal, not the identity */
    for (i = 0; i < 0x38; i += 4) U32(e + i) = 0;
    U32(e) = 0x740ec0;                                  /* CEntity's functions */
    F32(e + 4) = x; F32(e + 8) = y; F32(e + 0xc) = z;
    U32(e + 0x18) = atomic;
    U32(e + 0x1c) = (U16(m + 0x28) & 0x40 ? 0x10 : 0) | (building(atomic) ? 0 : 8);
    U16(e + 0x22) = t->id; U8(e + 0x36) = 1 << 5;
    draw_entity(e, d);
    U8(m + 0x22) = 255;                                 /* and whole at once when the game's tree takes over */
}

static void tree(u32 number, u32 v, f32 ox, f32 oy, const f32 *cam, const f32 *m, const f32 *k, const f32 *light, u32 depth) {
    /* k: width, height, pixels for a metre at 1 m, far, -, -, depth a, depth b, 1 / width */
    const Type *t = TYPES + (v & 127);
    f32 x = ox + (f32)(s32)(v >> 24) * .5f + .25f, y = oy + (f32)(s32)(v >> 16 & 255) * .5f + .25f, z = (f32)(s32)(v >> 7 & 511) * .75f - 32.f;
    f32 dx, dy, dz, d, a, draw, x0, y0, z0, x1, y1, z1, lo = z + t->low, hi = z + t->top, half, half1, deep, deep1, u, w, pull, part[2];
    u32 to, index, c, pass, first, shape[2], leaves[2][2];
    s32 i;
    f32 fog;
    u32 real = 0;
    dx = x - cam[0]; dy = y - cam[1]; dz = z - cam[2];
    d = dx * dx + dy * dy + dz * dz;
    if (d <= CLOSE * CLOSE || d >= k[3] * k[3]) return;
    z0 = m[2] * x + m[6] * y + m[10] * lo + m[14];
    z1 = m[2] * x + m[6] * y + m[10] * hi + m[14];
    if (z0 < 20.f || z1 < 20.f) return;
    x0 = m[0] * x + m[4] * y + m[8] * lo + m[12]; x1 = m[0] * x + m[4] * y + m[8] * hi + m[12];
    half = t->wide * k[2];                              /* before the division by the distance */
    w = half * k[8];
    if ((x0 < -w && x1 < -w) || (x0 > z0 + w && x1 > z1 + w)) return;
    d = root(d);
    draw = (t->draw < 300.f ? DRAW(t->id) : t->draw) * MULT;
    if (draw > 300.f && t->draw < 300.f) draw = 300.f;
    {   u32 old = (u8)(NOW - DRAWN(number));
        /* The model comes whole behind the picture, and then the picture goes, in about a second. Only what has really been put into the scene counts
           (comes_near): with the model loaded but that part of the map still on its way from the disk, the tree was missing and then jumped up. */
        u32 want = 255, have = THERE(number), same = old <= 1;
        if (d < draw - 12.f && (SEEN(number) == NOW || d > DRAW(t->id) * MULT || (LOADED(t->id) && d < draw * .55f))) want = 0;
        else {
            f32 high = (t->top - t->low) * k[2], least = LIMIT * d;
            if (high > least * .8f && d < k[3] * (same && have < 128 ? .6f : .57f)) {      /* further out, in the fog, the picture: only that can come up slowly */
                if (!ASIDE && !depth && (!LOADED(t->id) || !(NOW & 15))) request(t->id, 0);
                u32 atomic = LOADED(t->id) ? U32(U32(0xa2a344 + 4 * t->id) + 0x34) : 0;
                if (atomic && U32(atomic + 4)) {
                    if (high > (same && have < 128 ? least * .9f : least)) want = 0;
                    real = !want ? 2 : same && have < 255;      /* until the picture is whole */
                }
            }
        }
        if (old > 1) have = want;                       /* just come into the picture: as it should be */
        else if (old && !ASIDE) { if (have < want) have = have > 245 ? 255 : have + 10; else if (have > want) have = have < 10 ? 0 : have - 10; }
        if (!ASIDE) { THERE(number) = (u8)have; DRAWN(number) = NOW; }
        a = (f32)(s32)have * (1.f / 255.f) * clamp((d - CLOSE) * .1f);
    }
    if (a <= 0.f && !real) return;
    if (depth && a < .5f) return;
    pull = (d < draw + 15.f || real) && !depth ? t->wide * 1.3f : 0.f;      /* in front of the leaves of its own model */
    if (d > k[3] * .9f) a *= (k[3] - d) / (k[3] * .1f);
    if (a < .02f && (!real || depth)) return;
    y0 = m[1] * x + m[5] * y + m[9] * lo + m[13]; y1 = m[1] * x + m[5] * y + m[9] * hi + m[13];
    u = 1.f / z0; w = 1.f / z1;
    x0 *= u * k[0]; y0 *= u * k[1]; x1 *= w * k[0]; y1 *= w * k[1];
    half1 = half * w; half *= u;
    if (y0 - y1 < 1.5f && y1 - y0 < 1.5f && half < .75f) return;
    if ((y0 < 0.f && y1 < 0.f) || (y0 > k[1] && y1 > k[1])) return;
    if (real && !depth) { REALS += real >> 1; model(number, t, x, y, z, d); if (a < .02f) return; }
    if (y0 - y1 < half && y0 > y1) { dy = (half - (y0 - y1)) * .5f; y0 += dy; y1 -= dy; }       /* from straight above: the crown, not a line */
    deep = k[7] - k[6] / (z0 - pull); deep1 = k[7] - k[6] / (z1 - pull);
    fog = clamp(((BYDEPTH ? (z0 + z1) * .5f : d) - FOG[0]) * FOG[2]);       /* the fog of the game's shaders: colour = lerp(colour, fog colour, fog) */
    part[1] = light[3]; part[0] = 1.f - part[1];
    first = part[0] > .01f ? 1 : 2;
    for (i = 0; i < 2; i++) {                           /* the upper and the lower end */
        /* Behind the land below the eye there is land in the same fog; above the eye there is sky, with clouds the fog's colour knows nothing of:
           there the fog's part goes over to what really stands behind, as the fog thickens. Shares: tree 1 - fog, fog fog - behind, rest behind. */
        f32 behind = fog * fog * clamp(((i ? lo : hi) - cam[2]) / d * 20.f), plain = a * (1.f - fog) , mist = a * (fog - behind);
        u32 n, f = 0, o;
        for (n = 0; n < 3; n++) f = f << 8 | (u32)(s32)(clamp(FOG[3 + n]) * 255.f * mist + .5f);
        /* two pictures, painted in the light of day and of night with an ambient light of 10 and 21; what the hour's own is off goes by the mean */
        for (o = 0; o < 2; o++) {
            f32 own = (f32)(s32)t->mean[o] * .50235f, usual = o ? 21.f : 10.f;
            u32 l = 0;
            for (n = 0; n < 3; n++) {
                f32 s = (f32)(s32)t->gain[o] * (own + light[n]) / (own + usual);
                l = l << 8 | (u32)(s32)((s < 255.f ? s : 255.f) * plain * part[o] + .5f);
            }
            leaves[i][o] = l << 8;
        }
        c = (u32)(s32)(a * (1.f - behind) * 255.f + .5f);
        shape[i] = f << 8 | c; leaves[i][first - 1] |= fog < .02f ? c : 0;
    }
    if ((shape[0] & 255) < 5 && (shape[1] & 255) < 5) return;
    u = (f32)(s32)(t->cell & 31) * (1.f / 32.f) + .5f / 512.f; w = (f32)(s32)(t->cell >> 5 & 7) * .03125f + .5f / 1024.f;
    dx = t->cell >> 10 ? 63.f / 512.f : t->cell >> 9 ? 15.f / 512.f : 31.f / 512.f;  /* rare and small ones have a quarter of a cell, the widest two */
    /* The pictures hold colour x alpha and are blended with ONE, 1 - alpha. First the white shape from below: it covers what is behind and
       puts the fog there; then the tree on top with alpha 0, which only adds. Together exactly the three shares, at the soft edges too. */
    if (depth) { shape[0] = shape[1] = 153; fog = 1.f; }    /* x 0.6: the shader drops what is under 0.2, a third of the leaf */
    if (DIRTY) states(depth);
    for (pass = fog < .02f; pass < 3; pass++) {
    if (pass && (fog > .97f || part[pass - 1] <= .01f)) continue;
    to = 0xbe6868 + 0x12000 + SPRITES * 112; index = 0xc06868 + SPRITES * 12;
    for (i = 0; i < 4; i++, to += 28) {                 /* above left, below left, below right, above right */
        u32 below = i == 1 || i == 2;
        f32 h = below ? half : half1;
        F32(to) = (below ? x0 : x1) + (i < 2 ? -h : h);
        F32(to + 4) = below ? y0 : y1;
        F32(to + 8) = below ? deep : deep1;
        F32(to + 12) = 1.f / 200.f;
        U32(to + 16) = pass ? leaves[below][pass - 1] : shape[below];
        h = (f32)(s32)(pass ? pass - 1 : 2);            /* by day, by night, white: below each other, those of the widest side by side */
        F32(to + 20) = (i < 2 ? u : u + dx) + (t->cell >> 10 ? h * .125f : 0.f);
        F32(to + 24) = (below ? w + (t->cell >> 10 ? 63.f / 1024.f : dx + .5f / 512.f) : w) + (t->cell >> 10 ? .75f : h * .25f);
    }
    i = (s32)SPRITES * 4;
    U16(index) = (u16)i; U16(index + 2) = (u16)(i + 1); U16(index + 4) = (u16)(i + 2);
    U16(index + 6) = (u16)(i + 3); U16(index + 8) = (u16)i; U16(index + 10) = (u16)(i + 2);
    if (++SPRITES >= 500) flush();
    }
}

/* From the air the game's own trees end at 170 m and the pictures begin there: a tree costs the processor fifty times what its picture costs, and
   a seat at the disk. Half a metre a picture, so that nothing jumps. */
static void nearer(void) {
    const Type *t = TYPES, *stop = TYPES + (u32)KINDS;
    f32 sky = SKY / MULT;
    for (; t < stop; t++) {
        f32 want = t->draw, now;
        if (t->cell >> 8 & 1 || want >= 300.f || !U32(0xa2a344 + 4 * t->id)) continue;
        if (IN_THE_SKY && want > sky) want = sky;
        now = DRAW(t->id);
        if (now > want + .5f) now -= .5f; else if (now < want - .5f) now += .5f; else now = want;
        DRAW(t->id) = now;
    }
}

/* the trees in view, as keys */
static u32 gather(Frame *s) {
    const f32 *m = s->m, *cam = s->cam, *k = s->k;
    f32 gx, gy;
    s32 cx, cy, x0, y0, r, rings;
    u32 n = 0;
    gx = 200.f * root(m[0] * m[0] + m[4] * m[4] + m[8] * m[8]);
    gy = 200.f * root((m[0] - m[2]) * (m[0] - m[2]) + (m[4] - m[6]) * (m[4] - m[6]) + (m[8] - m[10]) * (m[8] - m[10]));
    x0 = (s32)((cam[0] + 3072.f) * (1.f / CELL)); y0 = (s32)((cam[1] + 3072.f) * (1.f / CELL));
    rings = (s32)(k[3] * (1.f / CELL)) + 1;
    for (r = 0; r <= rings; r++) {
        for (cy = y0 - r; cy <= y0 + r; cy++) {
            s32 step = cy == y0 - r || cy == y0 + r || !r ? 1 : 2 * r;
            if (cy < 0 || cy >= CELLS) continue;
            for (cx = x0 - r; cx <= x0 + r; cx += step) {
                u32 l, stop;
                f32 ox, oy, px, pz;
                if (cx < 0 || cx >= CELLS) continue;
                l = FIRST[cy * CELLS + cx]; stop = FIRST[cy * CELLS + cx + 1];
                if (l == stop) continue;
                ox = (f32)cx * CELL - 3072.f; oy = (f32)cy * CELL - 3072.f;
                px = m[0] * (ox + 64.f) + m[4] * (oy + 64.f) + m[8] * 150.f + m[12];
                pz = m[2] * (ox + 64.f) + m[6] * (oy + 64.f) + m[10] * 150.f + m[14];
                if (pz < -200.f || px < -gx || px - pz > gy) continue;
                for (; l < stop; l++) {
                    u32 v = TREES[l];
                    const Type *t = TYPES + (v & 127);
                    f32 x = ox + (f32)(s32)(v >> 24) * .5f + .25f, y = oy + (f32)(s32)(v >> 16 & 255) * .5f + .25f, z = (f32)(s32)(v >> 7 & 511) * .75f - 32.f;
                    f32 dx = x - cam[0], dy = y - cam[1], dz = z - cam[2], d = dx * dx + dy * dy + dz * dz, w = (t->wide + t->top) * k[2] * k[8] * 1.5f;
                    if (d <= CLOSE * CLOSE || d >= k[3] * k[3]) continue;
                    px = m[0] * x + m[4] * y + m[8] * z + m[12]; pz = m[2] * x + m[6] * y + m[10] * z + m[14];
                    if (px < -w || px > pz + w) continue;
                    if (n == MOST) return n;
                    d = root(d);
                    if (d < 400.f) { d -= t->wide * 1.5f; if (d < 1.f) d = 1.f; }      /* after its own model */
                    s->key[n++] = (u32)(s32)(d * 32.f) << 16 | l;
                }
            }
        }
    }
    return n;
}

/* far to near */
static void sort(u32 *key, u32 n) {
    u32 gap, i, j;
    for (gap = 701; gap; gap = gap == 701 ? 301 : gap == 301 ? 132 : gap == 132 ? 57 : gap == 57 ? 23 : gap == 23 ? 10 : gap == 10 ? 4 : gap == 4 ? 1 : 0)
        for (i = gap; i < n; i++) {
            u32 v = key[i];
            for (j = i; j >= gap && key[j - gap] < v; j -= gap) key[j] = key[j - gap];
            key[j] = v;
        }
}

static void draw(const Group *g, u32 depth) {
    const Frame *s = g->frame;
    u32 i;
    flush();
    OLD_FLAG = SHADER_FLAGS & 1; OLD_THROUGH = THROUGH;
    states(depth);
    for (i = g->from; i < g->to; i++) {
        u32 n = s->key[i] & 0xffff, lo = CELL_OF[n >> 4];
        while (FIRST[lo + 1] <= n) lo++;                /* its cell */
        tree(n, TREES[n], (f32)(s32)(lo % CELLS) * CELL - 3072.f, (f32)(s32)(lo / CELLS) * CELL - 3072.f, s->cam, s->m, s->k, s->light, depth);
    }
    if (DIRTY) return;                                  /* models last: nothing of ours is left */
    flush();
    states_back();
}

/* called by the game's own walk through its list, at the right distance */
void draw_group(u32 what) { draw((const Group *)what, 0); }

/* Leaves and fences that are only partly there: without depth. The game writes it for the clear parts of their pictures too, and cut squares out of the
   lamps and the water that are drawn after them. */
void draw_leaf(u32 e, f32 d) { render_state(8, 0); draw_entity(e, d); render_state(8, 1); }

/* A wall, a hill, a house that fades in: no leaves, much larger than its place tells. They go to the far end of the list: they write depth, so
   that they cover what is behind them and nothing in front. Drawn after the pictures, which leave no depth, a cliff painted over the trees before it. */
static u32 solid(const Link *l) {
    u32 e = l->what, f, model, shape;
    if (l->how != ENTITY_DRAW || !e) return 0;
    f = U32(e + 0x1c);
    if ((f & 0x30000) != 0x10000 || kind(e)) return 0;  /* bDistanceFade, not bDrawLast */
    if (U32(e + 0x30) || U8(e + 0x34)) return 1;        /* has a far copy, or is one */
    model = U32(0xa2a344 + 4 * U16(e + 0x22)); shape = model ? U32(model + 0x2c) : 0;
    return shape && F32(shape + 0x24) > 20.f;
}

static void put(Link *l, u32 before) {                  /* before: towards the tail, drawn before it */
    u32 after = ((Link *)before)->prev;
    l->prev = after; l->next = before; ((Link *)after)->next = (u32)l; ((Link *)before)->prev = (u32)l;
}
static void take(Link *l) { ((Link *)l->prev)->next = l->next; ((Link *)l->next)->prev = l->prev; }

/* The far copy before the model that takes its place: both stand at the same distance, and a model that is hardly there yet writes depth too. Drawn first
   it shut its own far copy out: a tree blinked, and in haze a whole tower was gone for half a second, only its lit windows stood in the sky. */
static u32 copies_first(u32 end, u32 list) {
    u32 l, c, next;
    for (l = ((Link *)(list + 0x14))->prev; l != list; l = next) {
        u32 e = ((Link *)l)->what, copy;
        next = ((Link *)l)->prev;
        if (((Link *)l)->how != ENTITY_DRAW || !e || !(copy = U32(e + 0x30))) continue;
        for (c = next; c != list; c = ((Link *)c)->prev) {      /* only what is drawn later */
            if (((Link *)c)->what != copy || ((Link *)c)->how != ENTITY_DRAW) continue;
            if (c == next) next = ((Link *)c)->prev;
            if (c == end) end = ((Link *)c)->next;
            take((Link *)c); put((Link *)c, ((Link *)l)->next);
            break;
        }
    }
    return end;
}

/* Of a model and its far copy (and ours between them) one is always whole. The other, on its way in or out, leaves no depth: wherever it stands in the list, it can no
   longer shut the whole one out. That made holes down to the sky, in one picture or in ten: a hill that came (1 % of it there, drawn first) hid its own far copy, and the last of a far
   copy hid a model that is drawn among the see-through things (bDrawLast). */
static u32 thin(u32 e) {
    u32 lod = U32(e + 0x30), n = U8(e + 0x34);
    Slot *s;
    if (e - (u32)SLOTS < SLOT * sizeof(Slot)) return ((Slot *)((u32)SLOTS + (e - (u32)SLOTS) / sizeof(Slot) * sizeof(Slot)))->have < 128;
    if (lod && U8(lod + 0x34) == 1 && !n) { u8 *in = state(e); return in && *in < 128; }
    if (lod && U8(lod + 0x34) > 1) {
        Hold *h = hold(lod, 0);
        u8 *in = h ? kid_state(h, e, 0) : 0;
        if (in && *in < 255 && !h->gone) return 1;
    }
    if (n && U8(e + 0x37)) return 1;                    /* its model is whole: comes(), one_of() */
    return n < 2 && (s = slot_of(e)) && s->when == NOW && s->have > 127;
}
/* One of the game's two lists of what fades or is see-through: LIST, and the one of what has the mark "under water" (0xc1055c, drawn before the water): also every hill and quay that
   reaches below the sea. Returns behind what the solid ones end. */
static u32 in_order(u32 list) {
    u32 l, next, tail = list + 0x14, end = tail;        /* solid ones to the far end, in their own order: walked from there, put before the last one put */
    for (l = ((Link *)tail)->prev; l != list; l = next) {
        next = ((Link *)l)->prev;
        if (solid((Link *)l)) { take((Link *)l); put((Link *)l, end); end = l; }
    }
    end = copies_first(end, list);
    for (l = ((Link *)tail)->prev; l != list; l = ((Link *)l)->prev) {
        u32 e = ((Link *)l)->what;
        if (((Link *)l)->how == ENTITY_DRAW && e && U32(e + 0x1c) & 0x10000 && (U32(e + 0x1c) & 0x20000 || kind(e) == 2 || thin(e))) ((Link *)l)->how = (u32)LEAF_DRAW;
    }
    return end;
}

/* The water leaves no depth (neither on the PS2), and what fades in is drawn after it: the bottom of the sea lay on top of the water, in pale patches, for as
   long as a coast came or went. Before the list is drawn the water's own depth is put down, a little below its surface, only where something that fades
   reaches under it. Nothing is painted; foam, wakes and boats stay above it. */
#define WATER_LOW .3f
#define WATERS 320
#define TRIANGLES U32(0xba3fd0)
#define QUADS U32(0xba3fd4)
typedef struct { short x, y; f32 z, big, small; u8 flow[4]; } Shore;    /* CWaterVertex */
#define SHORES ((const Shore *)0xba4bd0)
typedef struct { const f32 *cam, *m; f32 wide, high, a, b, far; u32 open; } Sea;
static void sea_piece(Sea *s, const f32 *at, u32 n) {       /* corners x, y, z in the world: cut to what is in the picture, then drawn */
    f32 p[2][14][3];
    u32 i, j, k, now = 0;
    for (i = 0; i < n; i++) for (j = 0; j < 3; j++) p[0][i][j] = s->m[j] * at[3 * i] + s->m[4 + j] * at[3 * i + 1] + s->m[8 + j] * at[3 * i + 2] + s->m[12 + j];
    for (k = 0; k < 6; k++) {
        u32 out = 0;
        for (i = 0; i < n; i++) {
            const f32 *q = p[now][i], *r = p[now][i + 1 < n ? i + 1 : 0];
            f32 u = k == 0 ? q[2] - 1.f : k == 1 ? s->far - q[2] : k == 2 ? q[0] : k == 3 ? q[2] - q[0] : k == 4 ? q[1] : q[2] - q[1];
            f32 v = k == 0 ? r[2] - 1.f : k == 1 ? s->far - r[2] : k == 2 ? r[0] : k == 3 ? r[2] - r[0] : k == 4 ? r[1] : r[2] - r[1];
            if (u >= 0.f) { for (j = 0; j < 3; j++) p[now ^ 1][out][j] = q[j]; out++; }
            if ((u >= 0.f) != (v >= 0.f)) { f32 t = u / (u - v); for (j = 0; j < 3; j++) p[now ^ 1][out][j] = q[j] + (r[j] - q[j]) * t; out++; }
        }
        n = out; now ^= 1;
        if (n < 3) return;
    }
    if (!s->open) {
        flush(); OLD_FLAG = SHADER_FLAGS & 1; OLD_THROUGH = THROUGH;
        SHADER_FLAGS &= ~1u; THROUGH = 0;
        render_state(30, 0); render_state(6, 1); render_state(8, 1); render_state(12, 1); render_state(14, 0); render_state(20, 1);
        render_state(10, 1); render_state(11, 2); render_state(1, 0); s->open = 1;     /* ZERO, ONE: depth alone */
    }
    for (k = 1; k + 1 < n; k += 2) {                        /* a fan, two triangles at a time */
        u32 to = 0xbe6868 + 0x12000 + SPRITES * 112, index = 0xc06868 + SPRITES * 12;
        for (i = 0; i < 4; i++, to += 28) {
            const f32 *q = p[now][!i ? 0 : k + i - 1 < n ? k + i - 1 : n - 1];
            f32 w = 1.f / q[2];
            F32(to) = q[0] * w * s->wide; F32(to + 4) = q[1] * w * s->high; F32(to + 8) = s->b - s->a * w; F32(to + 12) = 1.f / 200.f;
            U32(to + 16) = ~0u; F32(to + 20) = F32(to + 24) = 0.f;
        }
        i = SPRITES * 4;
        U16(index) = (u16)i; U16(index + 2) = (u16)(i + 1); U16(index + 4) = (u16)(i + 2);
        U16(index + 6) = (u16)(i + 3); U16(index + 8) = (u16)i; U16(index + 10) = (u16)(i + 2);
        if (++SPRITES >= 500) flush();
    }
}
static void sea_flat(Sea *s, f32 x0, f32 y0, f32 x1, f32 y1, const f32 *z) {  /* z: at x0 y0, x1 y0, x0 y1, x1 y1 */
    f32 at[12];
    at[0] = at[9] = x0; at[3] = at[6] = x1; at[1] = at[4] = y0; at[7] = at[10] = y1; at[2] = z[0]; at[5] = z[1]; at[8] = z[3]; at[11] = z[2];
    sea_piece(s, at, 4);
}
/* What lies deep is seen through the water nearer to the eye: the box x0, y0, x1, y1 and what of the surface (top) stands before it. 0: the eye is under it */
static u32 before(const f32 *cam, const f32 *box, f32 low, f32 top, f32 *to) {
    f32 up = cam[2] - top, part;
    u32 i;
    if (up <= 0.f || top <= low) return 0;
    part = up / (cam[2] - low);
    for (i = 0; i < 4; i++) {
        f32 v = cam[i & 1] + (box[i] - cam[i & 1]) * part;
        to[i] = (i < 2 ? v < box[i] : v > box[i]) ? v : box[i];
    }
    return 1;
}
static void sea(void) {
    Sea s;
    struct { f32 x0, y0, x1, y1, top; } all[WATERS];        /* the water pieces as boxes, made when the first thing asks for them */
    f32 near = F32(CAMERA + 0x80), zero[4], highest = 0.f;
    u32 l, i, j, count = QUADS < WATERS ? QUADS : WATERS, ready = 0;
    if (AREA || F32(0xc09754) > 0.f) return;                /* the camera is under water: the game draws the water last */
    s.cam = camera(); s.m = (const f32 *)0xa5f44c; s.far = F32(CAMERA + 0x84) * .999f; s.open = 0;
    s.wide = (f32)S32(0xb89280); s.high = (f32)S32(0xb89284);
    s.a = 2.f * F32(CAMERA + 0x84) * near / (F32(CAMERA + 0x84) - near); s.b = (F32(CAMERA + 0x84) + near) / (F32(CAMERA + 0x84) - near);
    zero[0] = zero[1] = zero[2] = zero[3] = -WATER_LOW;
    for (l = ((Link *)TAIL)->prev; l != LIST; l = ((Link *)l)->prev) {
        u32 e = ((Link *)l)->what, m, c, o;
        f32 x, y, z, r, low, x0, y0, x1, y1, box[4], k[4], last = -1e9f;
        u32 open = 0;
        if (((Link *)l)->how != ENTITY_DRAW || !e || !(U32(e + 0x1c) & 0x10000) || kind(e) == 2) continue;
        m = U32(0xa2a344 + 4 * U16(e + 0x22)); c = m ? U32(m + 0x2c) : 0;
        if (!c) continue;
        r = F32(c + 0x24); o = U32(e + 0x14);
        if (o) {                                            /* turned: its ball */
            x = F32(c + 0x18); y = F32(c + 0x1c); z = F32(c + 0x20);
            low = F32(o + 8) * x + F32(o + 0x18) * y + F32(o + 0x28) * z + F32(o + 0x38) - r;
            if (F32(o + 0x28) > .999f) low = F32(o + 0x38) + F32(c + 8);
            x0 = F32(o) * x + F32(o + 0x10) * y + F32(o + 0x20) * z + F32(o + 0x30); y0 = F32(o + 4) * x + F32(o + 0x14) * y + F32(o + 0x24) * z + F32(o + 0x34);
        } else {                                            /* only a heading: its ball, as wide as its middle can lie off */
            x = F32(c + 0x18); y = F32(c + 0x1c); r += root(x * x + y * y);
            x0 = F32(e + 4); y0 = F32(e + 8); low = F32(e + 0xc) + F32(c + 8);
        }
        box[0] = x0 - r; box[1] = y0 - r; box[2] = x0 + r; box[3] = y0 + r;
        if (!ready) {
            for (ready = 1, i = 0; i < count; i++) {
                const u16 *q = (const u16 *)(0xba400c + 10 * i);
                const Shore *a = SHORES + q[0], *b = SHORES + q[1], *v = SHORES + q[2], *w = SHORES + q[3];
                f32 top = a->z > b->z ? a->z : b->z;
                if (v->z > top) top = v->z;
                if (w->z > top) top = w->z;
                all[i].x0 = (f32)(s32)a->x; all[i].y0 = (f32)(s32)a->y; all[i].x1 = (f32)(s32)b->x; all[i].y1 = (f32)(s32)v->y;
                all[i].top = q[4] & 0x4000 ? -1e6f : top - WATER_LOW;
                if (all[i].top > highest) highest = all[i].top;
            }
        }
        if (low >= highest) continue;
        for (i = 0; i < count; i++) {
            if (all[i].top <= low) continue;
            if (all[i].top != last) { last = all[i].top; open = before(s.cam, box, low, last, k); }
            if (!open || all[i].x0 >= k[2] || all[i].x1 <= k[0] || all[i].y0 >= k[3] || all[i].y1 <= k[1]) continue;
            {
            const u16 *q = (const u16 *)(0xba400c + 10 * i);
            const Shore *a = SHORES + q[0], *b = SHORES + q[1], *v = SHORES + q[2], *w = SHORES + q[3];
            f32 ax = all[i].x0, bx = all[i].x1, ay = all[i].y0, by = all[i].y1, g[4], h[4];
            x0 = k[0]; y0 = k[1]; x1 = k[2]; y1 = k[3];
            g[0] = ax > x0 ? ax : x0; g[1] = ay > y0 ? ay : y0; g[2] = bx < x1 ? bx : x1; g[3] = by < y1 ? by : y1;
            for (j = 0; j < 4; j++) {
                f32 tx = (g[j & 1 ? 2 : 0] - ax) / (bx - ax), ty = (g[j & 2 ? 3 : 1] - ay) / (by - ay);
                h[j] = (a->z + (b->z - a->z) * tx) * (1.f - ty) + (v->z + (w->z - v->z) * tx) * ty - WATER_LOW;
            }
            sea_flat(&s, g[0], g[1], g[2], g[3], h);
            }
        }
        for (i = 0; i < TRIANGLES; i++) {
            const u16 *q = (const u16 *)(0xba3fdc + 8 * i);
            f32 at[9];
            u32 on[4] = {0, 0, 0, 0};
            f32 top = SHORES[q[0]].z;
            for (j = 1; j < 3; j++) if (SHORES[q[j]].z > top) top = SHORES[q[j]].z;
            if (q[3] & 0x4000 || !before(s.cam, box, low, top - WATER_LOW, k)) continue;
            x0 = k[0]; y0 = k[1]; x1 = k[2]; y1 = k[3];
            for (j = 0; j < 3; j++) {
                const Shore *v = SHORES + q[j];
                at[3 * j] = (f32)(s32)v->x; at[3 * j + 1] = (f32)(s32)v->y; at[3 * j + 2] = v->z - WATER_LOW;
                on[0] += at[3 * j] < x1; on[1] += at[3 * j] > x0; on[2] += at[3 * j + 1] < y1; on[3] += at[3 * j + 1] > y0;
            }
            if (on[0] && on[1] && on[2] && on[3]) sea_piece(&s, at, 3);
        }
        if (before(s.cam, box, low, -WATER_LOW, k)) {                                    /* the open sea around the map has no pieces of its own */
            x0 = k[0]; y0 = k[1]; x1 = k[2]; y1 = k[3];
            if (x0 < -3000.f) sea_flat(&s, x0, y0, x1 < -3000.f ? x1 : -3000.f, y1, zero);
            if (x1 > 3000.f) sea_flat(&s, x0 > 3000.f ? x0 : 3000.f, y0, x1, y1, zero);
            if (y0 < -3000.f) sea_flat(&s, x0, y0, x1, y1 < -3000.f ? y1 : -3000.f, zero);
            if (y1 > 3000.f) sea_flat(&s, x0, y0 > 3000.f ? y0 : 3000.f, x1, y1, zero);
        }
    }
    if (s.open) { flush(); states_back(); }
}

/* in place of RenderFadingInEntities in RenderScene: the pictures go into the game's list, each group between the things behind and before it */
static void pictures(void) {
    Frame s;
    f32 near = F32(CAMERA + 0x80), far = F32(CAMERA + 0x84), a, last = 1e9f;
    const f32 *m = (const f32 *)0xa5f44c;               /* the view matrix: x and y from 0 to z inside the picture */
    u32 i, j, l, groups = 0, end = in_order(LIST);
    const u16 *w;
    for (w = SHRUBS; *w; w += 2) if (U32(0xa2a344 + 4 * w[0]) && DRAW(w[0]) < (f32)(s32)w[1]) DRAW(w[0]) = (f32)(s32)w[1];
    if (AREA || !TEXTURE || !U32(TEXTURE)) { fading_in(); return; }
    nearer();
    s.cam = camera(); s.m = m;
    s.k[0] = (f32)S32(0xb89280); s.k[1] = (f32)S32(0xb89284);
    s.k[3] = far * .98f; s.k[4] = s.k[5] = 0.f;
    s.k[6] = 2.f * far * near / (far - near); s.k[7] = (far + near) / (far - near);
    a = (m[0] - .5f * m[2]) * (m[0] - .5f * m[2]) + (m[4] - .5f * m[6]) * (m[4] - .5f * m[6]) + (m[8] - .5f * m[10]) * (m[8] - .5f * m[10]);
    s.k[8] = 1.f / s.k[0]; s.k[2] = root(a) * s.k[0];   /* pixels across for 1 m at 1 m */
    for (i = 0; i < 3; i++) {
        a = AMBIENT[i] * RIOTS * 255.f;
        s.light[i] = a < 255.f ? a : 255.f;             /* PS2 building light: (vertex colour + ambient) x 2 */
    }
    s.light[3] = clamp(NIGHT);
    METRE = s.k[2];
    s.count = gather(&s);
    if (!s.count) { fading_in(); return; }
    sort(s.key, s.count);
    for (i = 0, l = ((Link *)end)->prev; groups < GROUPS; l = ((Link *)l)->prev) {
        f32 d = l == LIST ? 0.f : ((Link *)l)->far;
        if (l != LIST && (groups == GROUPS - 1 || last - d < (d > 133.f ? d * .03f : 4.f))) continue;      /* few draws: no new group for a few metres */
        for (j = i; j < s.count && (f32)(s32)(s.key[j] >> 16) * (1.f / 32.f) > d; j++) ;
        if (j > i) {
            Link *g = s.link + groups; Group *o = s.group + groups++;
            o->frame = &s; o->from = i; o->to = j; i = j;
            g->what = (u32)o; g->how = (u32)GROUP_DRAW; g->far = d;
            put(g, ((Link *)l)->next);
            last = d;
        }
        if (l == LIST) break;
    }
    fading_in();
    for (i = 0; i < groups; i++) take(s.link + i);
    /* Now their depth, all at once: the lamps, the water and the smoke are drawn later, and those behind a tree shone through its leaves. */
    s.group[0].frame = &s; s.group[0].from = 0; s.group[0].to = s.count;
    draw(s.group, 1);
}
/* once a picture: what is no longer in view gives its model back after two seconds, and the limits follow what was spent */
static void settle(void) {
    u32 i;
    Slot *s = SLOTS;
    f32 step = F32(0xa77e1c);                           /* CTimer::ms_fTimeStep: 1.67 at 30 pictures a second */
    for (i = 0; i < 32; i += 4) U32(KEPT + 50464 + i) = 0;
    for (i = 0; HELD && i < SLOT; i++, s++) {
        s->e[12] = 0;                                   /* the far copy is ours to name only within a picture */
        if (s->far && (u8)(NOW - s->when) > 60) { destroy((u32)s->e); s->far = 0; HELD--; }
        if (s->far) MARKED(s->far) |= 1 << (s->far >> 3 & 7);
    }
    if (step > 0.f && step < 10.f) PACE += (step - PACE) * .02f;
    /* Slow: fewer things at once, and for 20 seconds no more again. On a tower over Los Santos it stayed at 25 pictures a second: it took back nothing before that. */
    if (PACE > SLOW) {
        REST = 600; CUT = clamp(CUT + .012f);           /* 3 seconds; the haze hides it */
        for (i = 0; i < 3; i++) WHERE[i] = camera()[i];
    } else if (REST) REST--;
    else if (CUT > 0.f) {                               /* back over 48 seconds, but only 200 m away from there: else it would come and go for ever */
        f32 x = camera()[0] - WHERE[0], y = camera()[1] - WHERE[1], z = camera()[2] - WHERE[2];
        if (x * x + y * y + z * z > 40000.f) CUT = clamp(CUT - .0007f);
    }
    if ((SPENT > FULL || PACE > SLOW) && LARGE < 600.f) LARGE *= SPENT > FULL * 3 / 2 ? 1.06f : 1.02f;
    else if (SPENT < FULL - 30 && PACE < QUICK && !REST && LARGE > 64.f) LARGE *= .99f;
    SPENT = 0;
}

/* in place of RenderFadingInUnderwaterEntities in RenderScene (0x344cd4) */
void far_under(void) {
    if (!REFLECTION && !AREA && MAGIC == 0x6d617033) in_order(0xc1055c);
    under();
}

void far_trees(void) {
    if (!ASIDE && MAGIC != 0x6d617033) {
        u32 a;
        for (a = KEPT + 36084; a < (u32)(SLOTS + SLOT) + 56; a += 4) U32(a) = 0;
        LARGE = 120.f; PACE = 1.67f; MAGIC = 0x6d617033;
    }
    if (REFLECTION) { fading_in(); return; }
    if (!(LIMIT >= SMALLEST)) LIMIT = SMALLEST;         /* also what is no number */
    REALS = 0;
    sea();
    pictures();
    if (ASIDE) return;
    /* never many more than BUDGET models: with more in view only the larger ones */
    if ((REALS > BUDGET && LIMIT < 400.f) || (PACE > SLOW && LIMIT < 160.f)) LIMIT *= 1.03f; else if (REALS < BUDGET - 8 && PACE < QUICK && !REST && LIMIT > SMALLEST) LIMIT *= .985f;
    settle();
    NOW++;
}

/* How things come into view. The game blends them in over 22 m at the edge of their draw distance (a quarter of a second in a fast plane), only up to
   0.8, and then shows them whole at once; patch_fartrees.py makes that 1.0 (0x611160). */
static f32 limit(u32 m) { f32 a = F32(m + 0x30) * MULT, b = FAR + F32(U32(m + 0x2c) + 0x24); return a < b ? a : b; }
static f32 later(void) { return 22.f * F32(0x7bcf74); }
static u32 kind(u32 e) {                                /* 1 a tree with a picture, 2 a small plant, 0 all else, also what has a far copy or is one */
    u32 id = U16(e + 0x22);
    if (U32(e + 0x30) || U8(e + 0x34)) return 0;
    if (U32(e + 0x1c) & 0x20) return 2;                 /* bIsProcObject */
    return id < 20000 ? KIND[id >> 2] >> 2 * (id & 3) & 3 : 0;
}

/* Small plants: over up to 40 m more, and what the game makes around the player (CPlantMgr, ProcObjects: at less than 80 m) in a little more than a second.
   made: patch_fartrees.py, 0x3ce810, leaves the time in the entity's random number. */
static f32 plant(u32 e, u32 m, f32 d) {
    f32 lim = limit(m), in = lim * .35f, out = later(), a;
    if (in > 40.f) in = 40.f;
    a = clamp((lim + out - d) / (out + in));
    if (U32(e + 0x1c) & 0x20 && U16(e + 0x20) & 0x8000) {
        u32 age = (U32(0xa77df0) >> 5) - U16(e + 0x20) & 0x7fff;       /* in 32 ms */
        if (age >= 36) U16(e + 0x20) = (u16)(e >> 4 & 0x7fff);         /* a random number again */
        else a *= (f32)(s32)(age + 1) * (1.f / 37.f);
    }
    return a;
}

/* A tower far away has the plain fog colour, and behind its upper floors stands the sky, which is not that colour: it came up as a dark shape within 30 m
   of the far clip. Its share goes over to what is behind it as the fog thickens, as with the trees. */
static f32 tower(u32 e, u32 m, f32 d) {
    u32 box = U32(m + 0x2c), at = U32(e + 0x14);
    const f32 *view = (const f32 *)0xa5f44c, *p = (const f32 *)(at ? at + 0x30 : e + 4);
    f32 fog = clamp(((BYDEPTH ? view[2] * p[0] + view[6] * p[1] + view[10] * p[2] + view[14] : d) - FOG[0]) * FOG[2]), high, x, y, up, lim, a, b;
    if (fog < .3f || !box) return 1.f;
    high = F32(box + 0x14) - F32(box + 8); x = F32(box + 0xc) - F32(box); y = F32(box + 0x10) - F32(box + 4);
    if (high < 40.f || high < (x > y ? x : y) * .6f) return 1.f;
    up = clamp((((at ? F32(at + 0x38) : F32(e + 0xc)) + F32(box + 0x14) - camera()[2]) / d - .03f) * 12.f);
    at = U32(e + 0x30);                                /* a tower of a block: with the block, or it would be missing when that goes */
    lim = at && U8(at + 0x34) > 1 ? far_limit(at, U32(0xa2a344 + 4 * U16(at + 0x22))) : far_limit(e, m);
    a = 1.f - fog * fog * fog * fog; b = clamp((lim - d) / (lim * .3f));
    return 1.f - up * (1.f - (a < b ? a : b));
}

/* Everything else of the map comes into view in time, not in metres: in about a second, however fast the camera is. How far it has come stands in the
   last byte of the entity (0x37: padding, the game never touches it; the objects that the game makes from a dummy near the player use the dummy's).
   Something with a far copy of its own goes in two halves: first the model comes over its far copy, then the far copy goes; the game dropped it at once,
   with every balcony and window that only the near model has. What is well inside its distance is whole: turning the camera must not make anything fade. */
static u8 *state(u32 e) {
    u32 type = U8(e + 0x36) >> 5;                       /* 1 building, 4 object, 5 dummy */
    if (type == 4) { e = U32(e + 0x174); return e ? (u8 *)(e + 0x37) : 0; }
    return type == 1 || type == 5 ? (u8 *)(e + 0x37) : 0;
}
static f32 far_limit(u32 e, u32 m) {                    /* large things without a far copy: further from high up (ms_lowLodDistScale) */
    f32 a = limit(m), b = FAR + F32(U32(m + 0x2c) + 0x24);
    if (!U32(e + 0x30)) a *= F32(0x7bcf80);
    return a < b ? a : b;
}
static s32 number_of(u32 e) {                           /* the tree of our table that this entity is, or -1 */
    const f32 *p = (const f32 *)(U32(e + 0x14) ? U32(e + 0x14) + 0x30 : e + 4);
    s32 x = (s32)((p[0] + 3072.f) * 2.f), y = (s32)((p[1] + 3072.f) * 2.f), z = (s32)((p[2] + 32.f) * (1.f / .75f) + .5f), a, b;
    u32 l, stop, id = U16(e + 0x22);
    if (x < 2 || y < 2 || x >= CELLS * 256 - 2 || y >= CELLS * 256 - 2) return -1;
    a = y >> 8; b = x >> 8;
    for (l = FIRST[a * CELLS + b], stop = FIRST[a * CELLS + b + 1]; l < stop; l++) {
        u32 v = TREES[l];
        s32 p0 = (s32)(v >> 24) - (x & 255), p1 = (s32)(v >> 16 & 255) - (y & 255), p2 = (s32)(v >> 7 & 511) - z;
        if (p0 < 3 && p0 > -3 && p1 < 3 && p1 > -3 && p2 < 3 && p2 > -3 && TYPES[v & 127].id == id) return (s32)l;
    }
    return -1;
}

/* Several models for one far copy: a dozen places of the PS3's map, and the centre of Los Santos on the PS2's (ps2map), one block from far away
   (superlodlan2a and b) for up to nine towers, each of which has its own far copy. The game takes the
   block away when the FIRST of them is there, and the others came out of nothing: for half a second only their lit windows, other models, stood in the
   sky. Here the block stays until every one of its towers is whole, and then goes slowly behind them. */
static Hold *hold(u32 block, u32 make) {
    Hold *h = HOLDS, *use = 0;
    u32 i;
    for (i = 0; i < HOLD; i++, h++) {
        u32 old = (u8)(NOW - h->when);
        if (h->block == block) {
            if (old > 1) { if (!make) return 0; use = h; break; }
            if (old && make) {
                if (h->wanted) { if (h->wanted == h->ready) h->gone = h->gone > 239 ? 255 : h->gone + 16; else h->gone = h->gone < 16 ? 0 : h->gone - 16; }
                h->wanted = h->ready = 0; h->when = NOW;
            }
            return h;
        }
        if (old > 1) use = h;
    }
    if (!make || !use) return 0;
    for (i = 0; i < KIDS; i++) { use->kid[i] = 0; use->in[i] = 0; }
    use->block = block; use->when = NOW; use->wanted = use->ready = use->gone = 0;
    return use;
}
static u8 *kid_state(Hold *h, u32 e, u32 make) {
    u32 i;
    for (i = 0; i < KIDS; i++) {
        if (h->kid[i] == e) return h->in + i;
        if (!h->kid[i]) { if (!make) return 0; h->kid[i] = e; return h->in + i; }
    }
    return 0;
}
static u32 one_of(u32 e, u32 m, u32 x, u32 stream, f32 d, u32 near) {       /* a model whose far copy it shares with others */
    Hold *h = near ? 0 : hold(U32(e + 0x30), 1);
    u8 *s = near ? state(e) : h ? kid_state(h, e, 1) : 0;
    f32 lim, in;
    u32 v, r, full, least, hide;
    if (!s) { if ((s = state(e)) && !U8(e + 0x34)) *s = 255; return visible(e, m, x, stream, d); }
    lim = near ? limit(m) : far_limit(e, m);
    if (!near && d < lim + 150.f) h->wanted++;
    if (d >= lim + later() || !U32(m + 0x34)) { *s = 0; return visible(e, m, x, stream, d); }
    in = lim * .5f; if (in > 100.f) in = 100.f;
    least = (u32)(s32)(clamp((lim - d) / in) * 255.f);
    v = *s + 12; if (v < least) v = least;
    if (v > 255) v = 255;
    *s = (u8)v;
    full = U8(m + 0x22);
    if (!near && v == 255 && full == 255 && d < lim) h->ready++;
    hide = (near ? v < 255 : h->gone < 255) && full == 255;
    if (hide && !near) U8(U32(e + 0x30) + 0x35) = 0;    /* see comes() */
    if (hide) U8(m + 0x22) = 254;                       /* so the game does not count it as shown, and keeps the block */
    r = visible(e, m, x, stream, d);
    if (hide && U8(m + 0x22) == 254) U8(m + 0x22) = 255;
    if (r == 2) { *s = 255; return r; }
    if (v < 255) U32(e + 0x1c) |= 0x10000u; else if (full == 255 && d < lim) U32(e + 0x1c) &= ~0x10000u;
    return r;
}

static u32 comes(u32 e, u32 m, u32 x, u32 stream, f32 d, u32 near) {
    u32 lod = U32(e + 0x30), r, v, has, full;
    u8 *s = state(e), *copy = lod ? (u8 *)(lod + 0x37) : 0;
    f32 lim, in, least;
    if (lod && U8(lod + 0x34) > 1) return one_of(e, m, x, stream, d, near);
    if (!s || (lod && !U8(lod + 0x34))) return visible(e, m, x, stream, d);
    lim = near ? limit(m) : far_limit(e, m);
    if (near && lim > 300.f && d <= 300.f) lim = 300.f; /* SetupEntityVisibility ends them there */
    if (copy) *copy = 0;                                /* of the far copy: how much of it has gone */
    if (d >= lim + later() || !U32(m + 0x34)) { *s = 0; return visible(e, m, x, stream, d); }
    in = lim * .5f; if (in > 100.f) in = 100.f;
    least = clamp((lim - d) / in) * 255.f;
    if (copy && *s < 128 && d > CLOSE) {                /* its far copy stands there whole: always slowly over that, also when this part of the map came late. Ours is the same model: at once */
        Slot *o = slot_of(lod);
        least = o && (u8)(NOW - o->when) <= 1 && o->have == 255 ? 255.f : 0.f;
    }
    v = *s + (copy ? 8 : 9); if (v < (u32)(s32)least) v = (u32)(s32)least;
    if (v > 255) v = 255;
    full = U8(m + 0x22);                                /* m_nAlpha: under 255 while the model is fresh from the disk */
    if (copy && v > 127 && (d >= lim || full < 255)) v = *s > 127 && full == 255 ? *s : 127;
    *s = (u8)v;
    if (v == 255 || d >= lim) return visible(e, m, x, stream, d);
    if (copy && full == 255) U8(m + 0x22) = 254;        /* so the game does not count it as shown, and keeps the far copy */
    if (copy) U8(lod + 0x35) = 0;                       /* the scene for the mirrors on cars counted it: the far copy, not in that scene, would stay away */
    r = visible(e, m, x, stream, d);
    has = U8(m + 0x22);
    if (copy && full == 255 && has == 254) U8(m + 0x22) = 255;
    if (r == 2) { *s = 255; return r; }                 /* beside the picture: whole when the camera turns there */
    if (r != 1) return r;
    if (copy && v > 127) { U32(e + 0x1c) &= ~0x10000u; *copy = (u8)((v - 128) * 2); }
    else U32(e + 0x1c) |= 0x10000u;
    return r;
}
static f32 share(u32 e) {
    u32 lod = U32(e + 0x30), n = U8(e + 0x34), many = lod && U8(lod + 0x34) > 1;
    u8 *s = state(e);
    f32 a = 1.f;
    if (many) {
        Hold *h = hold(lod, 0);
        u8 *in = h ? kid_state(h, e, 0) : 0;
        if (in) { a = (f32)(s32)*in * (1.f / 255.f); if (!n) return a; }
    }
    if (n) return a * (1.f - (f32)(s32)U8(e + 0x37) * (1.f / 255.f));
    if (!s) return 1.f;
    return lod && !many ? clamp((f32)(s32)*s * (1.f / 127.f)) : (f32)(s32)*s * (1.f / 255.f);
}

/* in place of SetupMapEntityVisibility for what is no far copy (0x36cee4): 1 = draw it */
u32 comes_near(u32 e, u32 m, u32 x, u32 stream, f32 d) {
    u32 k = AREA ? 0 : kind(e), r;
    s32 tree;
    u8 *s;
    f32 lim;
    if (AREA || ASIDE || !U32(m + 0x2c)) return visible(e, m, x, stream, d);
    lim = limit(m);
    if (k == 1 && TEXTURE && U32(TEXTURE) && (tree = number_of(e)) >= 0) {
        /* The tree comes whole behind its picture, and then the picture goes: no tree that is half there. Those wrote depth between their leaves too
           and cut holes into what was drawn after them, another one each picture. */
        s = state(e); if (s) *s = 255;
        if (F32(m + 0x30) * MULT > FAR) return visible(e, m, x, stream, d);
        if (d >= lim) { f32 out = lim + later() + .1f; return visible(e, m, x, stream, d > out ? d : out); }
        r = visible(e, m, x, stream, d > lim - 12.f ? lim - 12.f : d);
        if (r == 1) U32(e + 0x1c) &= ~0x10000u;
        if ((r == 1 && U8(m + 0x22) == 255) || r == 2) SEEN(tree) = NOW;
        return r;
    }
    if (!(U32(e + 0x1c) & 0x20)) return U8(e + 0x34) ? visible(e, m, x, stream, d) : comes(e, m, x, stream, d, 1);
    if (d >= lim + later() || plant(e, m, d) >= 1.f) return visible(e, m, x, stream, d);
    r = visible(e, m, x, stream, d > lim - 12.f ? lim - 12.f : d);
    if (r == 1) U32(e + 0x1c) |= 0x10000u;
    return r;
}

/* far copies come out of the fog over up to 70 m more */
static f32 copy_in(u32 e, u32 m, f32 d) {
    f32 lim = far_limit(e, m), in = lim * .12f, out = later();
    if (in > 70.f) in = 70.f;
    return clamp((lim + out - d) / (out + in));
}

/* A far copy is one only while the part of the map with its near models is in memory (CIplStore::LoadIpl 0xd5ae0 counts +0x34 up, the destructor down). Without
   them its last byte says how much of it is THERE, as with every building; with them how much has GONE. Read the wrong way at that moment, a whole tower, hill or
   street was away at once and came back in half a second, and one saw through the ground. Odd: how much is there; even: how much has gone; 1: new, or too far. */
static void turned(u32 e, u32 n, u32 lod, u32 many) {
    u32 v = U8(e + 0x37);
    if (n && v & 1) {
        if (lod && !many) v = v > 127 ? 255 : v * 2 + 1;       /* the half of comes() in which it comes */
        v = v == 1 ? 0 : 255 - v;
    } else if (!n && many) v = 255;                     /* its share is kept in the Hold */
    else if (!n && !(v & 1)) v = 255 - v;
    U8(e + 0x37) = (u8)v;
}

/* The map's far copies near the eye: as with the trees, what is large on the screen is the game's own model, so that nothing changes when that part of the map
   comes into memory, and nothing much when the camera nears. The far copy goes as it goes behind its real model (comes()): first the model over it, then it. The entity is ours, made by the
   game's functions, so its model counts as used. gone: how much of the far copy its real model has taken. Returns 0 when the far copy need not be drawn. */
static u32 near_model(u32 id) {
    u32 lo = 0, hi = (u32)PAIRS_ALL;
    while (hi - lo > 1) { u32 mid = (lo + hi) >> 1; if (PAIRS[mid] >> 17 <= id) lo = mid; else hi = mid; }
    return PAIRS[lo] >> 17 == id ? PAIRS[lo] : 0;
}
static const Place *place_of(u32 e, u32 id) {
    const f32 *at = (const f32 *)(U32(e + 0x14) ? U32(e + 0x14) + 0x30 : e + 4);
    s32 x = (s32)((at[0] + 3072.f) * 4.f), y = (s32)((at[1] + 3072.f) * 4.f);
    u32 lo = 0, hi = (u32)PLACES_ALL;
    while (lo < hi) { u32 mid = (lo + hi) >> 1; if ((s32)(PLACES[mid].at >> 16) < x - 1) lo = mid + 1; else hi = mid; }
    for (; lo < (u32)PLACES_ALL && (s32)(PLACES[lo].at >> 16) <= x + 1; lo++) {
        s32 dy = (s32)(PLACES[lo].at & 0xffff) - y;
        if (PLACES[lo].far == id && dy >= -1 && dy <= 1) return PLACES + lo;
    }
    return 0;
}
static u32 alike(u32 a, u32 b, u32 turned_) {                        /* another map, where these numbers mean other things: the boxes tell */
    f32 r = F32(a + 0x24) * .3f + 2.f;
    u32 i;
    if (turned_) { f32 v = F32(a + 0x24) - F32(b + 0x24); return v < r && v > -r; }
    for (i = 0; i < 24; i += 4) { f32 v = F32(a + i) - F32(b + i); if (v > r || v < -r) return 0; }
    return 1;
}
/* Effects that an entity makes and takes away with itself, smoke, doors, road signs, escalators: ours neither makes nor takes any (patch_fartrees.py, QUIET). It took
   the real one's signs with it, and drawing them crashed (1.10.0). */
static Slot *slot_of(u32 e) {
    Slot *s = SLOTS;
    u32 i;
    if (HELD && MARKED(e) >> (e >> 3 & 7) & 1) for (i = 0; i < SLOT; i++, s++) if (s->far == e) return s;
    return 0;
}
static u32 better(u32 e, u32 m, f32 d, u32 gone) {
    u32 pair, id, n, old, want, i, have, k = e / 0x38, was;
    f32 high;
    Slot *s;
    const Place *at = 0;
    if (MAGIC != 0x6d617033 || gone > 249) return 1;    /* its real model is there */
    i = WAS(k & 1023); was = i >> 8 == (k >> 10 & 255) && (u8)(NOW - i) <= 1; WAS(k & 1023) = (u16)((k >> 10 & 255) << 8 | NOW);
    high = F32(U32(m + 0x2c) + 0x24) * 2.f * METRE;
    if (high < LARGE * .5f * d) return 1;
    if (!(pair = near_model(U16(e + 0x22)))) {
        if (!(at = place_of(e, U16(e + 0x22)))) return 1;
        pair = (u32)at->model << 2 | at->cost;
    }
    id = pair >> 2 & 0x7fff; n = U32(0xa2a344 + 4 * id);
    if (!n || !U32(n + 0x2c) || !alike(U32(m + 0x2c), U32(n + 0x2c), at != 0)) return 1;
    s = slot_of(e);
    if (s && (U16((u32)s->e + 0x22) != id || (U32((u32)s->e + 0x18) && (s->e[1] != U32(e + 4) || s->e[2] != U32(e + 8) || s->e[5] != (at ? 0 : U32(e + 0x14)))))) {    /* another game was loaded: another thing at that address */
        destroy((u32)s->e); s->far = 0; HELD--; s = 0;
    }
    old = s ? (u8)(NOW - s->when) : 255; have = s && old <= 1 ? s->have : 0;
    want = high > (have ? LARGE * .8f : LARGE) * d && d < FAR * (have ? .92f : .88f);     /* not before the fog has all but covered it */
    if (want && (!LOADED(id) || !(NOW & 15))) request((s32)id, 0);
    if (!LOADED(id) || !U32(n + 0x34)) { if (s) s->have = 0; return 1; }
    if (!have && (!want || SPENT > FULL + 30)) { if (s) s->have = 0; return 1; }       /* the camera turned: 700 more things at once */
    if (!s) {                                           /* a free place, or one not seen in the last pictures */
        Slot *f = SLOTS;
        for (i = 0; i < SLOT && !s; i++, f++) if (!f->far) s = f;
        for (i = 0, f = SLOTS; i < SLOT && !s; i++, f++) if ((u8)(NOW - f->when) > 1) s = f;
        if (!s) return 1;
        if (s->far) destroy((u32)s->e); else HELD++;
        for (i = 0; i < 14; i++) s->e[i] = 0;
        s->far = e; s->cost = (u8)(pair & 3); MARKED(e) |= 1 << (e >> 3 & 7);
        s->e[0] = 0x740ec0;
        U16((u32)s->e + 0x22) = (u16)id; U8((u32)s->e + 0x36) = 1 << 5;
    }
    i = (u32)s->e;
    if (!U32(i + 0x18)) {                               /* new, or the game took it apart for the memory */
        U32(i + 4) = U32(e + 4); U32(i + 8) = U32(e + 8); U32(i + 0xc) = U32(e + 0xc); U32(i + 0x10) = U32(e + 0x10); U32(i + 0x14) = U32(e + 0x14);
        if (at) { U32(i + 0x14) = 0; F32(i + 0x10) = (f32)at->turn * (6.2831853f / 65536.f); }
        U32(i + 0x1c) = 0x01000000 | (U16(n + 0x28) & 0x40 ? 0x10 : 0) | (U16(n + 0x28) & 2 ? 0x20000 : 0) | (U32(e + 0x1c) & 0x800);      /* as CEntity::SetModelIndexNoCreate */
        create(i);
        U32(i + 0x1c) &= ~0x400u;                       /* its lamps are no affair of ours */
        if (!U32(i + 0x18)) { s->have = 0; return 1; }
    }
    /* just come into the picture, or its real model, which was there alone, is going: as it should be, at once */
    if (old > 1 && !was) have = want ? 255 : 0; else if (old) { if (want) have = have > 246 ? 255 : have + 8; else have = have < 9 ? 0 : have - 8; }
    s->have = (u8)have; s->when = NOW;
    if (!have) return 1;
    SPENT += s->cost ? 2u << s->cost : 1;
    U8(n + 0x22) = 255;
    U32(i + 0x30) = e;                                  /* copies_first() and solid() */
    if (have < 128) U32(i + 0x1c) |= 0x10000u; else U32(i + 0x1c) &= ~0x10000u;
    add(i, d);
    if (have == 255) return 0;
    if (have > 127) U32(e + 0x1c) |= 0x10000u;
    return 1;
}

/* the same for what is large or a far copy (0x36d200) */
u32 comes_far(u32 e, u32 m, u32 x, u32 stream, f32 d) {
    u32 r, whole, n = U8(e + 0x34), going = 0, lod = U32(e + 0x30), many = lod && U8(lod + 0x34) > 1;
    if (AREA || ASIDE || !U32(m + 0x2c)) return visible(e, m, x, stream, d);
    whole = U8(e + 0x36) >> 5 == 1;
    if (whole) turned(e, n, lod, many);
    if (!n) { r = comes(e, m, x, stream, d, 0); if (whole) U8(e + 0x37) |= 1; }
    else {
        r = many ? one_of(e, m, x, stream, d, 0) : visible(e, m, x, stream, d);
        if (n > 1) { Hold *h = hold(e, 0); U8(e + 0x37) = h ? h->gone & 254 : 0; going = U8(e + 0x37); }
        else {
            s32 v = U8(e + 0x37);
            going = (u32)v; v -= 8; U8(e + 0x37) = (u8)(v < 0 ? 0 : v);    /* its near model sets it again in each picture; should that stop, it comes back */
        }
        if (d < far_limit(e, m) && copy_in(e, m, d) < .99f) going = 1;
    }
    if ((r == 1 || ((many || n > 1) && !r)) && (going || tower(e, m, d) < .97f)) U32(e + 0x1c) |= 0x10000u;
    if (r == 1 && n < 2 && whole && !many && copy_in(e, m, d) >= .99f && tower(e, m, d) >= .97f && (n || U8(e + 0x37) == 255)) return better(e, m, d, n ? going : 0);
    return r;
}

/* in place of CalculateFadingAtomicAlpha in RenderEntity (0x6112ec) */
u32 how_much(u32 m, u32 e, f32 d) {
    f32 a;
    if (AREA || REFLECTION || !U32(m + 0x2c)) return plain(m, e, d);
    if (e - (u32)SLOTS < SLOT * sizeof(Slot)) {         /* a model of better() */
        u32 v = ((Slot *)((u32)SLOTS + (e - (u32)SLOTS) / sizeof(Slot) * sizeof(Slot)))->have;
        return v > 127 ? 255 : v * 2;
    }
    if (U32(e + 0x1c) & 0x20 && kind(e) == 2) a = plant(e, m, d) * (f32)(s32)U8(m + 0x22);
    else if (U8(e + 0x34)) a = copy_in(e, m, d) * (f32)(s32)U8(m + 0x22) * tower(e, m, d) * share(e);
    else a = (f32)(s32)plain(m, e, d) * tower(e, m, d) * share(e);
    if (HELD && U8(e + 0x34) < 2) {
        Slot *s = slot_of(e);
        if (s && s->when == NOW && s->have > 127) a *= (f32)(s32)(255 - s->have) * (1.f / 128.f);
    }
    return (u32)(s32)a & 255;
}

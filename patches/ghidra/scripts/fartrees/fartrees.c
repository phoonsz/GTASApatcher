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

typedef struct { f32 wide, low, top, day[3], night[3], draw; u16 id, cell; } Type;      /* half the width, lowest and highest point, the vertex colours' mean */
extern const u16 FIRST[];                               /* the first tree of each cell, and the end */
extern const u32 TREES[];                               /* x 8, y 8 (half metres in the cell), z 9 (0.75 m from -32), type 7 */
extern const Type TYPES[];
extern const u8 KINDS[];                               /* how many types: the address is the number */
#define FOG ((const f32 *)0x77ec40)                     /* the shaders' fog: start, end, 1 / (end - start); then its colour (patch_fogcache.py: up to 1) */
extern void render_state(s32 state, u32 value);
extern void flush(void);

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
}

static void tree(u32 v, f32 ox, f32 oy, const f32 *cam, const f32 *m, const f32 *k, const f32 *light) {
    /* k: width, height, pixels for a metre at 1 m, far, -, -, depth a, depth b, 1 / width */
    const Type *t = TYPES + (v & 127);
    f32 x = ox + (f32)(s32)(v >> 24) * .5f + .25f, y = oy + (f32)(s32)(v >> 16 & 255) * .5f + .25f, z = (f32)(s32)(v >> 7 & 511) * .75f - 32.f;
    f32 dx, dy, dz, d, a, draw, x0, y0, z0, x1, y1, z1, lo = z + t->low, hi = z + t->top, half, half1, deep, deep1, u, w;
    u32 to, index, c, pass;
    s32 i;
    f32 fog;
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
    a = 1.f;
    draw = (t->draw < 300.f ? DRAW(t->id) : t->draw) * MULT;
    if (draw > 300.f && t->draw < 300.f) draw = 300.f;
    if (d < draw) {
        if (LOADED(t->id)) a = (d - draw + 18.f) * (1.f / 16.f);
        else a = (d - CLOSE) * .1f;                     /* still on its way from the disk */
    }
    if (a <= 0.f) return;
    if (a > 1.f) a = 1.f;
    if (d > k[3] * .9f) a *= (k[3] - d) / (k[3] * .1f);
    if (a < .02f) return;
    y0 = m[1] * x + m[5] * y + m[9] * lo + m[13]; y1 = m[1] * x + m[5] * y + m[9] * hi + m[13];
    u = 1.f / z0; w = 1.f / z1;
    x0 *= u * k[0]; y0 *= u * k[1]; x1 *= w * k[0]; y1 *= w * k[1];
    half1 = half * w; half *= u;
    if (y0 - y1 < 1.5f && y1 - y0 < 1.5f && half < .75f) return;
    if ((y0 < 0.f && y1 < 0.f) || (y0 > k[1] && y1 > k[1])) return;
    if (y0 - y1 < half && y0 > y1) { dy = (half - (y0 - y1)) * .5f; y0 += dy; y1 -= dy; }       /* from straight above: the crown, not a line */
    deep = k[7] - k[6] * u; deep1 = k[7] - k[6] * w;
    c = 0;
    for (i = 0; i < 3; i++) {
        dz = t->day[i] + (t->night[i] - t->day[i]) * light[3] + light[i];
        c = c << 8 | (u32)(s32)(dz < 0.f ? 0.f : dz < 255.f ? dz : 255.f);
    }
    c = c << 8 | (u32)(s32)(a * 255.f);
    u = (f32)(s32)(t->cell & 15) * (1.f / 16.f) + .5f / 1024.f; w = (f32)(s32)(t->cell >> 4 & 3) * .125f + .5f / 1024.f;
    /* the fog of the game's shaders, colour = lerp(colour, fog colour, fog): the tree, then its white shape from the lower half in the fog's colour */
    fog = clamp((d - FOG[0]) * FOG[2]);
    for (pass = fog > .97f; pass < 2; pass++) {
    if (pass) {
        if (fog < .02f) break;
        for (c = 0, i = 3; i < 6; i++) c = c << 8 | (u32)(s32)(clamp(FOG[i]) * 255.f);
        c = c << 8 | (u32)(s32)(fog * a * 255.f); w += .5f;
    }
    to = 0xbe6868 + 0x12000 + SPRITES * 112; index = 0xc06868 + SPRITES * 12;
    for (i = 0; i < 4; i++, to += 28) {                 /* above left, below left, below right, above right */
        u32 below = i == 1 || i == 2;
        f32 h = below ? half : half1;
        F32(to) = (below ? x0 : x1) + (i < 2 ? -h : h);
        F32(to + 4) = below ? y0 : y1;
        F32(to + 8) = below ? deep : deep1;
        F32(to + 12) = 1.f / 200.f;
        U32(to + 16) = c;
        F32(to + 20) = i < 2 ? u : u + 63.f / 1024.f;
        F32(to + 24) = below ? w + 127.f / 1024.f : w;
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
        if (t->cell >> 8 || want >= 300.f || !U32(0xa2a344 + 4 * t->id)) continue;
        if (IN_THE_SKY && want > sky) want = sky;
        now = DRAW(t->id);
        if (now > want + .5f) now -= .5f; else if (now < want - .5f) now += .5f; else now = want;
        DRAW(t->id) = now;
    }
}

void far_trees(void) {
    const f32 *cam = camera();
    const f32 *m = (const f32 *)0xa5f44c;               /* the view matrix: x and y from 0 to z inside the picture */
    f32 k[9], light[4], near = F32(CAMERA + 0x80), far = F32(CAMERA + 0x84), gx, gy, s;
    s32 cx, cy, x0, y0, r, i, rings;
    u32 keep, through;
    if (AREA || !TEXTURE || !U32(TEXTURE)) return;
    nearer();
    k[0] = (f32)S32(0xb89280); k[1] = (f32)S32(0xb89284);
    k[3] = far * .98f;
    k[6] = 2.f * far * near / (far - near); k[7] = (far + near) / (far - near);
    s = (m[0] - .5f * m[2]) * (m[0] - .5f * m[2]) + (m[4] - .5f * m[6]) * (m[4] - .5f * m[6]) + (m[8] - .5f * m[10]) * (m[8] - .5f * m[10]);
    k[8] = 1.f / k[0]; k[2] = root(s) * k[0];           /* pixels across for 1 m at 1 m */
    for (i = 0; i < 3; i++) {
        s = AMBIENT[i] * RIOTS * 255.f;
        light[i] = (s < 255.f ? s : 255.f) * 2.f;       /* PS2 building light: (vertex colour + ambient) x 2; the vertex colours come doubled */
    }
    light[3] = clamp(NIGHT);
    gx = 200.f * root(m[0] * m[0] + m[4] * m[4] + m[8] * m[8]);
    gy = 200.f * root((m[0] - m[2]) * (m[0] - m[2]) + (m[4] - m[6]) * (m[4] - m[6]) + (m[8] - m[10]) * (m[8] - m[10]));
    flush();
    keep = SHADER_FLAGS & 1; through = THROUGH;
    SHADER_FLAGS &= ~1u; THROUGH = 0;
    render_state(6, 1); render_state(8, 0); render_state(12, 1); render_state(14, 0); render_state(20, 1);
    render_state(10, 5); render_state(11, 6);
    render_state(1, U32(TEXTURE));
    x0 = (s32)((cam[0] + 3072.f) * (1.f / CELL)); y0 = (s32)((cam[1] + 3072.f) * (1.f / CELL));
    rings = (s32)(far * (1.f / CELL)) + 1;
    for (r = rings; r >= 0; r--) {                      /* the far ones first: they are blended and leave no depth */
        for (cy = y0 - r; cy <= y0 + r; cy++) {
            s32 step = cy == y0 - r || cy == y0 + r || !r ? 1 : 2 * r;
            if (cy < 0 || cy >= CELLS) continue;
            for (cx = x0 - r; cx <= x0 + r; cx += step) {
                const u32 *l, *stop;
                f32 ox, oy, px, pz;
                if (cx < 0 || cx >= CELLS) continue;
                l = TREES + FIRST[cy * CELLS + cx]; stop = TREES + FIRST[cy * CELLS + cx + 1];
                if (l == stop) continue;
                ox = (f32)cx * CELL - 3072.f; oy = (f32)cy * CELL - 3072.f;
                px = m[0] * (ox + 64.f) + m[4] * (oy + 64.f) + m[8] * 150.f + m[12];
                pz = m[2] * (ox + 64.f) + m[6] * (oy + 64.f) + m[10] * 150.f + m[14];
                if (pz < -200.f || px < -gx || px - pz > gy) continue;
                for (; l < stop; l++) tree(*l, ox, oy, cam, m, k, light);
            }
        }
    }
    flush();
    SHADER_FLAGS |= keep; THROUGH = through;
    render_state(8, 1);
}

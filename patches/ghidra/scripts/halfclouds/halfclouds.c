/* The clouds high up (CClouds::VolumetricCloudsRender, 0x5c8490) and thick grass in half the width and height; see patch_halfclouds.py */
typedef unsigned int u32; typedef unsigned short u16; typedef unsigned char u8; typedef int s32;
typedef struct { volatile u32 scene; u32 v[4][7]; volatile u32 own, thick, ferns, wait; u32 then[8], now[8], trees, edge, code; } State;
/* own: render thread, the small picture is drawn on; ferns: they go into it; wait: some are not drawn yet; trees: big trees near by go with them; states of the list's time and of the grass */
#define P ((State *)STATE)
#define W 640
#define H 360
#ifndef F                                               /* one point of the small picture is F x F of the scene. 2: 1280x720; 3: 1920x1080 (patch_hd1080.py), */
#define F 2                                             /* so that grass, leaves and clouds cost as much as in 1280x720 */
#endif
#if F == 2
#define FROM 0                                          /* the scene's point the depth is taken from, in sixteenths: 0, 0 of the four */
#define ENOUGH(n) (n)                                   /* how much must be painted before the small picture is used */
#define RIGHT 0x3effcccdu                               /* 639.5 / 1280, 359.5 / 720: our corner of the big picture */
#define DOWN 0x3effa4fau
#else
#define FROM 0x100010                                   /* 1, 1 of the nine: the middle one */
#define ENOUGH(n) ((n) * 4 / 9)                         /* 9 / 4 as many points as in 1280x720 */
#define RIGHT 0x3eaa8889u                               /* 639.5 / 1920, 359.5 / 1080 */
#define DOWN 0x3eaa6dfcu
#endif
#define ONE 0x3f800000u
extern void mutex_lock(s32), mutex_unlock(s32), queue_run(u32), queue_wrap(u32), gcm_room(u32, u32);
extern void select_target(u32, s32), rs_set(s32, u32), im2d(s32, u32, s32), draw(u32), ambient(void), no_sun(void), walk_all(void);
extern s32 rs_get(s32, u32 *);
/* the game's: video memory, its offset for the chip, copying, a fragment program, a texture with its edges, levels and filter */
extern u32 video(u32, u32, u32, u32), copy(u32, u32, u32); extern s32 offset(u32, u32 *);
extern void program(u32, u32, u32), texture(u32, u32, u32), tex_edges(u32, u32, u32, u32, u32, u32, u32, u32), tex_on(u32, u32, u32, u32, u32, u32), tex_filter(u32, u32, u32, u32, u32, u32);
extern u8 EDGES[];                                      /* the program of edges.py, as the game's own are kept */
extern u32 EDGES_SIZE[];

static void push(u32 v) {
    u32 q = *(volatile u32 *)0x77ef5c;
    **(u32 *volatile *)(q + 0x298) = v;
    *(volatile u32 *)(q + 0x298) += 4;
}
static void command(u32 n) { *(volatile u32 *)(*(volatile u32 *)0x77ef5c + 0x29c) = n; push(n); }
static void commit(void) {                              /* as every rq... function of the game ends */
    u32 q = *(volatile u32 *)0x77ef5c, n, t;
    if (*(volatile u8 *)(q + 0x27d)) mutex_lock(*(volatile s32 *)(q + 0x280));
    n = *(volatile u32 *)(q + 0x298) - *(volatile u32 *)(q + 0x294);
    __asm__ volatile("sync\n1: lwarx %0,0,%1\n add %0,%0,%2\n stwcx. %0,0,%1\n bne- 1b\n isync" : "=&r"(t) : "b"(q + 0x294), "r"(n) : "cr0", "memory");
    if (*(volatile u8 *)(q + 0x27d)) mutex_unlock(*(volatile s32 *)(q + 0x280));
    if (!*(volatile u8 *)(q + 0x27c)) queue_run(q);
    if (*(volatile u32 *)(q + 0x288) < *(volatile u32 *)(q + 0x294) + 0x400) queue_wrap(q);
}
/* the picture of the screen effects (0x7c9d1c, patch_postfx_render.py): it lies idle now and is filled anew after us. 0 = not there */
#define SPARE (*(volatile u32 *)0x7c9d1c)
static u32 target(void) {
    u32 t;
    if (!SPARE) return 0;
    t = *(volatile u32 *)(SPARE + *(volatile u32 *)0x7cdae0 + 0x18);
    return t && *(volatile u32 *)(t + 0x4c) && *(volatile u32 *)(t + 0x50) && *(volatile u32 *)(t + 0x54) == F * W && *(volatile u32 *)(t + 0x58) == F * H ? t : 0;
}
/* the picture, if the scene is drawn into its own 1280x720 target now (not a mirror) */
static u32 ready(void) {
    u32 t = target(), scene = *(volatile u32 *)0x7e4670;
    if (!t || !scene || t == scene || scene != *(volatile u32 *)0x77ec04 || *(volatile u8 *)0x7d6954) return 0;
    return *(volatile u32 *)0x7d694c == F * W && *(volatile u32 *)0x7d6950 == F * H ? t : 0;
}
/* all states of the clouds are set, nothing is drawn yet */
void begin(void) {
    u32 t = ready(), scene = *(volatile u32 *)0x7e4670;
    P->scene = 0;
    if (!t) return;
    P->scene = scene;
    command(0x28); push(0x110); push(t); commit();       /* ours: the scene's depth, every second point, into the small depth */
    select_target(t, 1);
    command(0x28); push(0x112); push(0); commit();       /* ours: a corner of it. Not the game's viewport command 0x1e: it changes the depth range too */
    command(0x1f); push(1); push(0); push(0); push(0); push(ONE); push(0); push(0); commit();   /* black, alpha 1 = all of the scene shows */
    command(0x24); push(4 | 1 << 8 | 6 << 16); push(5); commit();       /* colour as before; alpha: old * (1 - a) */
}
static u32 bits(u32 n) { u32 e = 31 - __builtin_clz(n); return (127 + e) << 23 | (n << (23 - e) & 0x7fffff); }
/* the last one is drawn: the small picture goes over the scene */
static void lay(u32 after, u32 edges) {                /* edges: points beside something near take the grass of their own side only */
    u32 i, w, h, flags;
    if (!P->scene) return;
    command(0x28); push(0x111); push(0); commit();       /* ours: the picture is read as a texture now */
    select_target(P->scene, 1);                          /* sets the whole viewport and the scene's depth range itself */
    P->scene = 0;
    w = bits(*(volatile u32 *)0xb89280); h = bits(*(volatile u32 *)0xb89284);
    for (i = 0; i < 4; i++) {
        u32 *v = P->v[i];
        v[0] = i & 1 ? w : 0; v[1] = i & 2 ? h : 0; v[2] = *(volatile u32 *)(*(volatile u32 *)0x786fb0 + 0x18); v[3] = ONE; v[4] = 0xffffffff;
        v[5] = i & 1 ? RIGHT : 0; v[6] = i & 2 ? DOWN : 0;
    }
    rs_set(6, 0); rs_set(1, SPARE); rs_set(12, 1); rs_set(9, 2);
    rs_set(10, 2); rs_set(11, 5);                        /* clouds + scene * what the clouds let through */
    flags = *(volatile u32 *)0x7d9938;                   /* bit 0 = alpha test: it would cut the dense middle of a cloud (alpha 0) */
    *(volatile u32 *)0x7d9938 = flags & ~1u;
    if (edges) { command(0x28); push(0x113); push(0); commit(); }
    im2d(4, (u32)P->v, 4);
    if (edges) { command(0x28); push(0x114); push(0); commit(); }
    *(volatile u32 *)0x7d9938 = (*(volatile u32 *)0x7d9938 & ~1u) | (flags & 1);
    rs_set(1, after);
}
/* the clouds' states are not given back yet; their picture stays set, as before */
void end(void) { if (P->scene) lay(**(u32 *volatile *)0xbb1a98, 0); }
/* grass: its states are set, no plant is queued. Only where it is thick (plants of the last frame; two limits, so that it does not go to and fro) */
#define PLANTS (*(volatile u32 *)0xc2ff48)
void grass_begin(void) {
    P->thick = PLANTS >= (P->thick ? ENOUGH(400u) : ENOUGH(600u));
    if (P->thick && !P->scene) begin();                  /* open already: the ferns are in it, and hide the grass behind them */
}
void grass_end(void) {
    u32 filter = 0, fog = 0;
    if (!P->scene) return;
    rs_get(9, &filter); rs_get(14, &fog);
    rs_set(14, 0);
    lay(0, 1);
    rs_set(6, 1); rs_set(9, filter); rs_set(10, 5); rs_set(11, 6); rs_set(14, fog);
}
/* Ferns and bushes of procobj.dat. Leaves (both sides) in 8 square metres, models 800 to 895 (881 on: small trees that grow among them); 0 = something else (rubble, dead trees) */
static const u8 LEAVES[96] = {64, 13, 2, 29, 3, 19, 18, 0, 13, 7, 2, 6, 14, 14, 7, 14, 0, 2, 73, 87, 86, 75, 87, 94, 75, 70, 75, 73, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 73, 161, 2, 7, 0, 0, 0, 0, 0, 10, 10, 9, 0, 0, 6, 3, 3, 73, 115, 110, 115, 32, 29,
    29, 0, 0, 1, 9, 5, 7, 15, 36, 36, 10, 25, 28, 23, 17, 20, 29, 7};
/* The big trees of the map, models 615 to 792: leaves in 32 square metres */
static const u8 TREES[178] = {42, 56, 19, 12, 11, 18, 10, 32, 13, 10, 1, 1, 0, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 1, 0, 0, 1, 15, 0, 4, 31, 0, 0, 0, 0, 0,
    27, 12, 49, 7, 21, 6, 6, 20, 0, 0, 226, 0, 0, 0, 0, 23, 3, 8, 21, 10, 2, 0, 1, 0, 0, 0, 2, 1, 0, 40, 0, 3, 1, 16, 21, 171, 98, 51, 0,
    132, 255, 42, 17, 78, 169, 0, 9, 0, 0, 52, 7, 177, 214, 156, 124, 255, 11, 3, 8, 172, 255, 39, 0, 10, 3, 58, 9, 139, 210, 41, 13, 159, 126, 43, 2, 34, 37, 181,
    16, 109, 102, 211, 12, 15, 11, 0, 30, 0, 0, 0, 6, 5, 3, 3, 2, 4, 2, 2, 5, 0, 0, 0, 0, 0, 3, 2, 1, 1, 40, 12, 17, 2, 15, 86, 93, 26, 19,
    66, 58, 48, 98, 14, 34, 130, 13, 4, 22, 3, 19, 231, 0, 255, 157, 227, 105, 255, 200, 255, 6};
typedef struct { u32 what, how, far, prev, next; } Link;                 /* far: a float, metres */
#define LIST 0xc10508u                                  /* what fades or is see-through; NOT 0xc1055c, that is what stands under water */
#define BOATS 0xc105b0u                                 /* see-through parts of boats */
#define HEAD(list) ((Link *)(list))
#define TAIL(list) ((Link *)*(volatile u32 *)((list) + 0x20))
static u32 leaves(Link *l) {
    u32 m;
    if (l->how != 0x77ad88 || !l->what) return 0;        /* RenderEntity */
    m = *(volatile u16 *)(l->what + 0x22) - 800u;
    return m < sizeof LEAVES ? LEAVES[m] : 0;
}
static u32 quarters(u32 f) {                             /* metres -> quarters of a metre, 4 m to 256 m */
    s32 e = (s32)(f >> 23) - 127;
    return (s32)f < 0 || e < 2 ? 16 : e > 7 ? 1024 : ((f & 0x7fffff) | 0x800000) >> (21 - e);
}
/* a big tree so near that its leaves would cover the whole screen once or more: 32 n >= 4 * d * d */
static u32 tree(Link *l) {
    u32 m, d;
    if (!P->trees || l->how != 0x77ad88 || !l->what) return 0;
    m = *(volatile u16 *)(l->what + 0x22) - 615u;
    if (m >= sizeof TREES) return 0;
    d = quarters(l->far);
    return TREES[m] * 128u >= ENOUGH(d * d);
}
static void walk(u32 list, u32 ferns) {                  /* only what goes into the small picture, or all but that; far to near, as 0x6116b4 */
    Link *l;
    for (l = TAIL(list); l != HEAD(list); l = (Link *)l->prev)
        if ((leaves(l) || tree(l)) == ferns) draw((u32)l);
}
static const u8 KEPT[8] = {6, 8, 9, 10, 11, 12, 14, 20};
static void keep(u32 *to) { u32 i; for (i = 0; i < 8; i++) if (!rs_get(KEPT[i], to + i)) to[i] = ~0u; }
static void give(u32 *from) { u32 i; for (i = 0; i < 8; i++) if (from[i] != ~0u) rs_set(KEPT[i], from[i]); }
/* in place of 0x6116b4, the walk through what fades or is see-through, and then through the boats' parts */
void fading(void) {
    u32 cover = 0, n, d; Link *l;
    P->wait = 0;
    if (*(volatile u32 *)0xbe67f8 == 3 || !ready()) { walk_all(); return; }
    for (l = TAIL(LIST); l != HEAD(LIST); l = (Link *)l->prev)
        if ((n = leaves(l))) { d = quarters(l->far); cover += n * 8192 / (d * d); P->wait = 1; }
    /* 256 = as many leaves as the whole screen (at distance d it shows 2 d * d square metres, and half of the leaves are seen edgewise) */
    P->ferns = cover >= (P->ferns ? ENOUGH(128u) : ENOUGH(256u));
    if (!P->ferns && !P->thick) P->wait = 0;
    P->trees = cover >= (P->trees ? ENOUGH(2560u) : ENOUGH(4096u));      /* ten, sixteen screens of leaves: the camera stands in them */
#ifdef LOG                                              /* measuring build: frames with ferns in the small picture, and their cover now */
    *(volatile u32 *)LOG = ((*(volatile u32 *)LOG >> 16) + P->wait) << 16 | (cover > 0xffff ? 0xffff : cover);
#endif
    if (!P->wait) { walk_all(); return; }
    keep(P->then);
    walk(LIST, 0);
    rs_set(20, 1);
    walk(BOATS, 0);
    rs_set(20, 2);
}
/* right before the grass, and right after it */
void ferns_begin(void) {
    if (!P->wait) return;
    keep(P->now); give(P->then); no_sun(); ambient();
    begin();
    walk(LIST, 1);
    give(P->now);
}
void ferns_end(void) {
    if (!P->wait) return;
    P->wait = 0;
    if (P->scene) { grass_end(); give(P->now); }         /* the grass had nothing to draw */
}
/* the render thread: blending on or off, as the next draw needs it (0x54138). What is drawn without blending (trunks) would leave its own alpha 1 in the
   small picture, and that means "all of the scene shows here": bright, see-through trunks (floresta_13). There it is blended with colour * 1 + old * 0, alpha 0 */
void blending(u32 gcm, u32 on) {
    u32 *c;
    if (*(volatile u32 *)(gcm + 8) + 32 > *(volatile u32 *)(gcm + 4)) gcm_room(gcm, 8);
    c = *(u32 *volatile *)(gcm + 8);
    *c++ = 0x40310; *c++ = on || P->own;
    if (!on && P->own) {
        *c++ = 0x80314; *c++ = 1; *c++ = 0;              /* factors: colour ONE, ZERO; alpha ZERO, ZERO */
        *(volatile u32 *)0x7e44e8 = ~0u;                 /* the factors sent last: others now, the next blending sends its own */
    }
    *(u32 *volatile *)(gcm + 8) = c;
}
#define UNIT 7u                                         /* no program of the game reads it */
#define GCM (*(volatile u32 *)0xc255a8)
/* the render thread, in place of the call at 0x4f170: the quad's own program is chosen after our command, so ours goes in there */
void chosen(u32 gcm, u32 head, u32 at) { if (P->edge) { head = (u32)EDGES; at = P->code; } program(gcm, head, at); }
static void edges(u32 on) {
    u32 s = *(volatile u32 *)0x77ec04, m, t[6];
    if (on) {
        if (!P->code) {                                  /* once: the program's code goes into video memory, as 0x53230 does it */
            m = video(0x7ca844, *EDGES_SIZE, 0x40, 3);
            if (!m) return;                              /* none left: laid over smoothly, as before */
            copy(m, (u32)EDGES + 0x40, *EDGES_SIZE);
            offset(m, &P->code);
            if (!P->code) return;
        }
        t[0] = 0xa5010200; t[1] = 0xaae4; t[2] = F * W << 16 | F * H; t[3] = 1 << 16;      /* the scene's depth, read as the four bytes of a colour */
        t[4] = *(volatile u32 *)(s + 0x40); t[5] = *(volatile u32 *)(s + 0x3c);
        texture(GCM, UNIT, (u32)t); tex_edges(GCM, UNIT, 3, 3, 3, 0, 7, 0); tex_on(GCM, UNIT, 1, 0, 0, 0); tex_filter(GCM, UNIT, 0, 1, 1, 1);
        P->edge = 1;
    } else if (!P->edge) return;
    else { P->edge = 0; tex_on(GCM, UNIT, 0, 0, 0, 0); }
    s = *(volatile u32 *)0x77ee08;                       /* what is chosen now: ours in its place at once, its own again afterwards */
    if (s && (s = *(volatile u32 *)(s + 0x28))) chosen(GCM, *(volatile u32 *)(s + 4), *(volatile u32 *)(s + 0xc));
}
/* the render thread, in place of the alpha test command: 1 = it was ours */
s32 marker(u32 *pos) {
    u32 *a = *(u32 **)pos, f = a[0], t = a[1], s, gcm, *c;
    if (f - 0x110 > 4) return 0;
    *pos += 8;
    if (f > 0x112) { edges(f == 0x113); return 1; }
    P->own = f != 0x111;
    *(volatile u8 *)0x7e44f8 = 0xff;                     /* blending: sent last = unknown, so the next draw sends it for the picture that is drawn on now */
    *(volatile u8 *)0x77ee1c = 1;
    gcm = *(volatile u32 *)0xc255a8;
    if (*(volatile u32 *)(gcm + 8) + 160 > *(volatile u32 *)(gcm + 4)) gcm_room(gcm, 40);
    c = *(u32 *volatile *)(gcm + 8);
    if (f == 0x112) {                                    /* as the target's own viewport (0x55938), half as wide and high: depth = z / 2 + 1 / 2 like the scene's */
        *c++ = 0x80a00; *c++ = W << 16; *c++ = H << 16;
        *c++ = 0x80394; *c++ = 0; *c++ = ONE;
        *c++ = 0x200a20; *c++ = 0x43a00000; *c++ = 0x43340000; *c++ = 0x3f000000; *c++ = 0;      /* middle 320, 180, 0.5 */
        *c++ = 0x43a00000; *c++ = 0xc3340000; *c++ = 0x3f000000; *c++ = 0;                      /* half size 320, -180, 0.5 */
        *(u32 *volatile *)(gcm + 8) = c;
        return 1;
    }
    *c++ = 0x40110; *c++ = 0;                            /* wait for idle */
    if (f == 0x111) { *c++ = 0x41fd8; *c++ = 1; }        /* forget old textures */
    else if ((s = *(volatile u32 *)0x77ef2c)) {
        *c++ = 0x4c184; *c++ = 0xfeed0000;               /* from and to video memory */
        *c++ = 0x4c198; *c++ = 0x313371c3;
        *c++ = 0x46188; *c++ = 0xfeed0000;
        *c++ = 0x4630c; *c++ = *(volatile u32 *)(t + 0x3c);
        *c++ = 0x86300; *c++ = 10; *c++ = *(volatile u32 *)(t + 0x40) << 16 | *(volatile u32 *)(t + 0x40);
        *c++ = 0x24c2fc; *c++ = 1; *c++ = 3; *c++ = 3;
        *c++ = 0; *c++ = H << 16 | W; *c++ = 0; *c++ = H << 16 | W; *c++ = F << 20; *c++ = F << 20;
        *c++ = 0x10c400; *c++ = F * H << 16 | F * W; *c++ = *(volatile u32 *)(s + 0x40) | 0x20000; *c++ = *(volatile u32 *)(s + 0x3c); *c++ = FROM;
        *c++ = 0x40110; *c++ = 0;
    }
    *(u32 *volatile *)(gcm + 8) = c;
    return 1;
}

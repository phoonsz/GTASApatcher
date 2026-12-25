/* ps2loadsc: the PS2's CLoadingScreen (SLUS_209.46 0x592430..0x5931f0) for the PS3 game. PPC32 code without globals;
   the game's functions are reached through the stubs that patch_ps2loadsc.py links in. The PS2 runs this in a thread of
   its own at every vsync; here the loading code calls it (the places where the stock screen was drawn) and, once the
   loading is over, a loop. Everything in the PS2's order, but in 15 s (asked for by diechrist, 2026-12-25) where the PS2
   has 38: title 4 s (6), three pictures (six), full bar at 14 s (36), fades of 1 s (2). No button ends it, as on the PS2. */
#define PICS 3
#define LEGAL 4.f
#define FULL 14.f
#define FADE 1.f
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef int s32; typedef float f32;

typedef struct {
    double t0, drawn, tuned;            /* Init; last frame; last step of the volume */
    f32 fade_start, bar_seen, bar_timer, percent;
    s32 curr;
    u8 active, legal, fading, fade_in, fade_out, alpha, unused, ready;
    u32 sprite[7];
    u8 once, starting, signal, still;   /* signal: the loading is over; still: update() and tune() rest. starting: the message is that of a new game */
} State;
#define S ((State *)STATE)

/* the game */
extern double seconds(void);
extern void sleep_us(s32);
extern s32 rand_(void);
extern void set_dir(const char *);
extern s32 txd_add(const char *, const char *, s32), txd_find(const char *);
extern void txd_load(s32, const char *), txd_ref(s32), txd_push(void), txd_current(s32, s32), txd_pop(void);
extern u32 db_get(const char *);
extern void db_register(u32), db_unregister(u32);
extern void set_texture(u32 *, const char *), delete_sprite(u32 *);
extern s32 begin(u32);
extern void default_state(void), render_state(s32, s32), drop_target(void), init_frame(void), gamma(s32), end(u32), show(u32);
extern void draw_sprite(u32 *, const f32 *, const u8 *), draw_rect(const f32 *, const u8 *);
extern void font_init(void), font_flush(void), font_back(s32, s32), font_wrap(f32), font_centre(f32), font_orient(s32);
extern void font_justify(s32), font_prop(s32), font_style(s32), font_edge(s32), font_drop(s32), font_dropcolour(const u8 *);
extern void font_colour(const u8 *), font_alpha(f32), font_print(f32, f32, const u16 *);
extern s32 font_lines(f32, f32, const u16 *);
extern const u16 *text_get(u32, const char *);
extern void audio_hardware(u32), start_tune(u32), service_tune(f32, u32);
extern void stock_shutdown(s32);
extern void pads(void);
#define CAMERA (*(u32 *)0xb892bc)
#define SCREEN_W (*(s32 *)0xb89280)
#define SCREEN_H (*(s32 *)0xb89284)
#define STOCK_ACTIVE (*(u8 *)0xa9e9a8)

static f32 now(void) { return (f32)(seconds() - S->t0); }

static void start_fading(void) { S->fading = 1; S->alpha = 0; S->fade_start = now(); }     /* 0x5931c0 */

static void next_splash(void) {         /* 0x592d10 */
    if (S->curr == PICS || S->fading) return;
    start_fading();
    if (S->legal) S->fade_out = 1; else S->curr++;
}

static void load_splashes(void) {        /* 0x592b20. The textures are in the database "menu": the PS2's
    loadsc0..14, made 1280x720 (step "loadscreens") */
    u8 left[16];
    char name[12];
    s32 i, k, n = 13, slot;
    u32 db;
    set_dir((const char *)0x72524c);                                    /* MODELS\TXD\ */
    slot = txd_add((const char *)0x72525c, (const char *)0x725264, 0);  /* loadscs */
    txd_load(slot, (const char *)0x72526c);
    txd_ref(slot);
    txd_push();
    txd_current(slot, 0);
    db = db_get((const char *)0x72527c);                                /* menu */
    db_register(db);
    for (i = 0; i < 12; i++) left[i] = i + 1;
    left[12] = 14;                      /* without 13: its car is cut on both sides, so it cannot be made wide */
    for (i = 0; i <= PICS; i++) {       /* the first is always the title, the others come once each */
        char *p = name;
        const char *q = "loadsc";
        u32 number = 0;
        if (i) {
            k = (s32)((f32)(rand_() & 0xffff) / 65536.f * (f32)n);
            number = left[k];
            for (n--; k < n; k++) left[k] = left[k + 1];
        }
        while (*q) *p++ = *q++;
        if (number > 9) { *p++ = '1'; number -= 10; }
        *p++ = '0' + number;
        *p = 0;
        S->sprite[i] = 0;
        set_texture(&S->sprite[i], name);
    }
    txd_pop();
    db_unregister(db);
    set_dir((const char *)0x7252a4);
}

static void update(void) {              /* 0x592de0 */
    f32 t = now();
    if (S->bar_seen > 0.f) {
        S->percent = 100.f * (t - S->bar_seen) / (FULL - S->bar_seen);  /* the PS2 also takes off the start: 0 here */
        if (S->percent > 100.f) S->percent = 100.f;
    }
    if (!S->ready) {
        if (S->legal) { if (t > LEGAL) next_splash(); }
        else if (S->percent > 100.f / PICS * (f32)S->curr) next_splash();
        if (S->signal && !S->fading && S->percent >= 100.f) { S->ready = 1; S->fade_out = 1; start_fading(); }
    }
    if (S->fading) {
        f32 passed = t - S->fade_start, time = FADE;
        if (S->curr >= 0 && (S->legal || S->fade_in)) time = .6f;       /* as the PS2 */
        if (passed > time) {
            S->alpha = 255; S->fading = 0;
            if (S->legal && S->fade_out) {
                S->fade_out = 0; S->fade_in = 1; S->legal = 0;
                next_splash();
            } else S->fade_in = S->fade_out = 0;
        } else {
            if (passed < 0.f) passed = 0.f;
            S->alpha = (u8)(s32)(passed / time * 255.f);
        }
    } else S->alpha = 255;
}

/* The PS2 draws the pictures over its frame of before, 60 times a second: new picture with alpha a, then the old one
   (or black) with 1 - a. That settles at a*a / (1 - a + a*a) of the new one and the rest of the other. The PS3 calls
   come at any pace, so the settled mix is drawn at once. */
static u8 mix(u32 alpha) {
    f32 a = (f32)alpha / 255.f, q = a * a;
    return (u8)(s32)(255.f * q / (1.f - a + q) + .5f);
}

/* The pictures are 16:9: the PS2's 4:3 one is whole at the left, its background goes on to the right. In 4, 9, 10 and 11,
   whose figure is cut at the right, it goes on to the left and the logo was moved there. As high as the screen */
static void picture(s32 i, const u8 *c) {
    f32 w = (f32)SCREEN_W, h = (f32)SCREEN_H, r[4];
    r[0] = w * .5f - h * (8.f / 9.f); r[2] = w * .5f + h * (8.f / 9.f); r[1] = h; r[3] = 0;
    draw_sprite(&S->sprite[i], r, c);
}

/* DrawBarChart 0x2b0b00 with 180, 9, 0, 0, 1 at 51, 408.8: the full part, the rest in half the colour, a border of four black
   boxes of 2. The game's own (0x602070) has no border. In units of the PS2's 640x448, on the 4:3 picture at the left */
static void part(f32 l, f32 t, f32 r, f32 b, u32 grey) {
    f32 h = (f32)SCREEN_H / 448.f, w = (f32)SCREEN_H / 480.f, x = (f32)SCREEN_W * .5f - (f32)SCREEN_H * (8.f / 9.f), p[4];
    u8 c[4];
    p[0] = x + l * w; p[1] = b * h; p[2] = x + r * w; p[3] = t * h;
    c[0] = c[1] = c[2] = grey; c[3] = 255;
    render_state(0xc, 1);
    draw_rect(p, c);
}
static void bar(f32 percent) {
    f32 l = 51.f, t = 408.8f, r = l + 180.f, b = t + 9.f, end = l + 180.f * (percent / 100.f);
    if (end < l) end = l;
    if (end > r) end = r;
    render_state(1, 0);
    render_state(7, 1);
    part(l, t, end, b, 225);                                            /* HudColour 4 */
    part(end, t, r, b, 112);
    part(l, t, r, t + 2.f, 0);
    part(l, b - 2.f, r, b, 0);
    part(l, t, l + 2.f, b, 0);
    part(r - 2.f, t, r, b, 0);
}

static void render(void) {              /* 0x5927a0, 0x592940 */
    f32 rect[4];
    u8 c[4];
    rect[0] = 0; rect[1] = (f32)SCREEN_H; rect[2] = (f32)SCREEN_W; rect[3] = 0;
    init_frame();
    render_state(2, 3);
    gamma(0);
    c[0] = c[1] = c[2] = 0; c[3] = 255;
    draw_rect(rect, c);
    c[0] = c[1] = c[2] = 255;
    if (!S->fading && !S->ready) picture(S->curr, c);
    else {
        if (S->fading && !S->fade_in && !S->fade_out && S->curr > 0) picture(S->curr - 1, c);
        if (S->fading) {
            render_state(0xc, 1);
            c[3] = mix(S->fade_out ? 255 - S->alpha : S->alpha);
            picture(S->curr, c);
        }
    }
    if (S->legal || S->ready) return;
    if (S->fade_in) { S->bar_timer = -1.f; return; }
    if (S->bar_timer == -1.f) S->bar_timer = now();
    if (S->bar_timer < 0.f || S->bar_timer > 0.f) {
        if (now() - S->bar_timer > .3f) S->bar_timer = 0.f;
        return;
    }
    bar(S->percent);
    if (S->bar_seen == 0.f) S->bar_seen = now();
}

static void tune(void) {                /* end of 0x592de0: ServiceLoadingTune, once per vsync */
    double t = seconds();
    s32 n = (s32)((t - S->tuned) * 59.94);
    f32 v = S->fade_in ? (f32)S->alpha / 255.f : S->fade_out ? (f32)(255 - S->alpha) / 255.f : 1.f;
    audio_hardware(0xa4f570);
    start_tune(0xa5b7b8);
    if (n <= 0) return;
    S->tuned = n > 200 ? t : S->tuned + (double)n / 59.94;
    if (n > 200) n = 200;
    while (n--) service_tune(S->legal ? 0.f : v, 0xa5b7b8);
}

#define GAP (2 / 59.94)                 /* a picture every 2 refreshes, the pace of the game (ps2pace) */
static s32 frame(double gap) {
    double t = seconds();
    if (t - S->drawn < gap) return 0;
    S->drawn = t;
    if (!S->still) { update(); tune(); }
    if (begin(CAMERA)) {
        default_state();
        render_state(0xc, 1);
        drop_target();
        render();
        end(CAMERA);
        show(CAMERA);
    }
    return 1;
}

void tick(void) { frame(GAP); }

void init(void) {                       /* 0x592430 with legal = 1 */
    u32 i;
    for (i = 0; i < sizeof(State); i += 4) *(u32 *)(STATE + i) = 0;
    S->t0 = S->tuned = seconds();
    load_splashes();
    S->t0 = seconds();                  /* the PS2 reads the clock behind the loading */
    S->bar_timer = -1.f;
    S->curr = -1;
    next_splash();
    S->fade_in = 1;
    S->legal = 1;
    S->once = 1;
    STOCK_ACTIVE = 1;
    S->active = 1;
    while (S->fading) { frame(GAP); sleep_us(1000); }               /* its fade in, before the loading begins */
}

static void unload(void) {
    u32 i;
    for (i = 0; i < 7; i++) if (S->sprite[i]) delete_sprite(&S->sprite[i]);
    S->active = 0;
    stock_shutdown(0);                  /* the texture dictionary */
}

void finish(void) {                     /* 0x5925d0 with 0: until the bar is full and the last picture gone */
    S->signal = 1;
    while (!S->ready || S->fading) {
        if (frame(GAP)) pads();
        sleep_us(1000);
    }
    S->ready = 1;
    S->fading = 0;
    S->still = 1;                       /* black, and nothing changes any more */
    frame(0);
    S->still = 0;
    unload();
}

/* A game that starts again from the menu: the PS2 shows no pictures but a line of text on black (0x2430f0: 0x23e960 with
   FELD_WR or RESTART, and the text window 0x23ead0). starting: -1 as before */
void restart(s32 starting) {
    f32 rect[4], w = (f32)SCREEN_W, h = (f32)SCREEN_H;
    const u16 *s;
    u8 c[4];
    s32 n;
    double t = seconds();
    if (starting >= 0) { S->starting = starting; STOCK_ACTIVE = !starting; }    /* 0x3a5794: a new game's is over at once */
    else if (!STOCK_ACTIVE || t - S->drawn < GAP) return;
    S->drawn = t;
    if (!begin(CAMERA)) return;
    default_state();
    render_state(0xc, 1);
    drop_target();
    init_frame();
    rect[0] = 0; rect[1] = h; rect[2] = w; rect[3] = 0;
    c[0] = c[1] = c[2] = 0; c[3] = 255;
    draw_rect(rect, c);
    font_init();
    font_alpha(255.f);
    font_back(0, 0);
    font_prop(1);
    font_justify(0);
    font_wrap(w);
    font_centre(430.f * w / 640.f);
    font_style(1);
    *(f32 *)0xbcb654 = .56f * h / 480.f;                                /* w / 640 with the shape of the PS2's 4:3 screen */
    *(f32 *)0xbcb658 = h / 448.f;
    font_orient(0);
    font_edge(0);
    font_drop(0);
    font_dropcolour(c);
    c[0] = c[1] = c[2] = 225;
    font_colour(c);
    s = text_get(0xb8d108, S->starting ? "RESTART" : "FELD_WR");
    n = font_lines(w * .5f, 135.f * h / 448.f, s);
    font_print(w * .5f, (n < 2 ? 190.f : (f32)(s32)(200.f - (f32)n * 9.f)) * h / 448.f, s);
    font_flush();
    end(CAMERA);
    show(CAMERA);
}

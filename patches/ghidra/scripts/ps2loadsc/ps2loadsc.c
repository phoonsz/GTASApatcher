/* ps2loadsc: the PS2's CLoadingScreen (SLUS_209.46 0x592430..0x5931f0) for the PS3 game. PPC32 code without globals;
   the game's functions are reached through the stubs that patch_ps2loadsc.py links in. The PS2 runs this in a thread of
   its own at every vsync; here the loading code calls it (the places where the stock screen was drawn) and, once the
   loading is over, a loop. */
typedef unsigned char u8; typedef unsigned int u32; typedef int s32; typedef float f32;

typedef struct {
    double t0, drawn, tuned;            /* Init; last frame; last step of the volume */
    f32 fade_start, bar_seen, bar_timer, percent;
    s32 curr;
    u8 active, legal, fading, fade_in, fade_out, alpha, signal, ready;
    u32 sprite[7];
    u8 once;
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
extern void bar_chart(const u8 *, const u8 *, u32 w, u32 h, f32 x, f32 y, f32 percent);
extern void audio_hardware(u32), start_tune(u32), service_tune(f32, u32);
extern void stock_shutdown(s32);
#define CAMERA (*(u32 *)0xb892bc)
#define SCREEN_W (*(s32 *)0xb89280)
#define SCREEN_H (*(s32 *)0xb89284)
#define STOCK_ACTIVE (*(u8 *)0xa9e9a8)

static f32 now(void) { return (f32)(seconds() - S->t0); }

static void start_fading(void) { S->fading = 1; S->alpha = 0; S->fade_start = now(); }     /* 0x5931c0 */

static void next_splash(void) {         /* 0x592d10 */
    if (S->curr == 6 || S->fading) return;
    start_fading();
    if (S->legal) S->fade_out = 1; else S->curr++;
}

static void load_splashes(void) {       /* 0x592b20; the textures are in the database "menu" (PS2: loadscs.txd) */
    u8 left[16], order[16];
    char name[12];
    s32 i, k, n = 15, slot;
    u32 db;
    set_dir((const char *)0x72524c);                                    /* MODELS\TXD\ */
    slot = txd_add((const char *)0x72525c, (const char *)0x725264, 0);  /* loadscs */
    txd_load(slot, (const char *)0x72526c);
    txd_ref(slot);
    txd_push();
    txd_current(slot, 0);
    db = db_get((const char *)0x72527c);                                /* menu */
    db_register(db);
    for (i = 0; i < 15; i++) left[i] = i;
    for (i = 0; i < 15; i++) {          /* the first is always 0, the others come once each */
        k = i ? (s32)((f32)(rand_() & 0xffff) / 65536.f * (f32)n) : 0;
        order[i] = left[k];
        for (n--; k < n; k++) left[k] = left[k + 1];
    }
    for (i = 0; i < 7; i++) {
        char *p = name;
        const char *q = "loadsc";
        while (*q) *p++ = *q++;
        if (order[i] >= 10) *p++ = '1';
        *p++ = '0' + order[i] % 10;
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
        S->percent = 100.f * (t - S->bar_seen) / (36.f - S->bar_seen);  /* the PS2 also takes off the start: 0 here */
        if (S->percent > 100.f) S->percent = 100.f;
    }
    if (!S->ready) {
        if (S->legal) { if (t > 6.f) next_splash(); }
        else if (S->percent > 16.6667f * (f32)S->curr) next_splash();
        if (S->signal && !S->fading && S->percent >= 100.f) { S->ready = 1; S->fade_out = 1; start_fading(); }
    }
    if (S->fading) {
        f32 passed = t - S->fade_start, time = 2.f;
        if (S->curr >= 0 && (S->legal || S->fade_in)) time *= .3f;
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

static void render(void) {              /* 0x5927a0, 0x592940 */
    f32 rect[4];
    u8 c[4];
    rect[0] = 0; rect[1] = (f32)SCREEN_H; rect[2] = (f32)SCREEN_W; rect[3] = 0;
    init_frame();
    render_state(2, 3);
    gamma(0);
    c[0] = c[1] = c[2] = c[3] = 255;
    if (!S->fading && !S->ready) draw_sprite(&S->sprite[S->curr], rect, c);
    else {
        if (S->fading && !S->fade_in && !S->fade_out && S->curr > 0) draw_sprite(&S->sprite[S->curr - 1], rect, c);
        else {
            c[0] = c[1] = c[2] = 0;
            draw_rect(rect, c);
            c[0] = c[1] = c[2] = 255;
        }
        if (S->fading) {
            render_state(0xc, 1);
            c[3] = mix(S->fade_out ? 255 - S->alpha : S->alpha);
            draw_sprite(&S->sprite[S->curr], rect, c);
        }
    }
    if (S->legal || S->ready) return;
    if (S->fade_in) { S->bar_timer = -1.f; return; }
    if (S->bar_timer == -1.f) S->bar_timer = now();
    if (S->bar_timer < 0.f || S->bar_timer > 0.f) {
        if (now() - S->bar_timer > .3f) S->bar_timer = 0.f;
        return;
    }
    {
        u8 add[4];
        f32 w = (f32)SCREEN_W / 640.f, h = (f32)SCREEN_H / 448.f;
        c[0] = c[1] = c[2] = 225; c[3] = 255;                           /* HudColour 4 */
        add[0] = add[1] = add[2] = add[3] = 0;
        bar_chart(c, add, (u32)(s32)(180.f * w), (u32)(s32)(9.f * h), 50.f * w, 408.8f * h, S->percent);
        if (S->bar_seen == 0.f) S->bar_seen = now();
    }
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
static void frame(double gap) {
    double t = seconds();
    if (t - S->drawn < gap) return;
    S->drawn = t;
    update();
    tune();
    if (begin(CAMERA)) {
        default_state();
        render_state(0xc, 1);
        drop_target();
        render();
        end(CAMERA);
        show(CAMERA);
    }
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

void finish(void) {                     /* 0x5925d0 with 0: until the bar is full and the last picture gone */
    u32 i;
    S->signal = 1;
    while (!S->ready || S->fading) { frame(GAP); sleep_us(1000); }
    S->drawn = 0;
    frame(0);                           /* black */
    for (i = 0; i < 7; i++) if (S->sprite[i]) delete_sprite(&S->sprite[i]);
    S->active = 0;
    stock_shutdown(0);                  /* the texture dictionary */
}

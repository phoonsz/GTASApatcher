/* ps2loadsc: the PS2's CLoadingScreen (SLUS_209.46 0x592430..0x5931f0) for the PS3 game. PPC32 code without globals;
   the game's functions are reached through the stubs that patch_ps2loadsc.py links in. The PS2 runs this in a thread of
   its own at every vsync and always takes 38 s. Here the loading code itself calls it, at uneven moments (on a console up to
   seconds apart): the screen takes as long as the PS3's loading (diechrist, 2026-12-29), the bar is the stock game's own
   count of steps and the pictures change by it. They fade as on the PS2, in its times, but one drawing never moves a fade by
   more than a twelfth: when the loading holds us up a fade waits, it does not jump. The stock game hands a
   picture over at every one of these moments, and each waits for the display: that is part of its time, so it is done too
   (1.5.0 left most of them out and was over in 1.5 s on a fast PC). */
#define PICS 3
#define TITLE (100.f / 6.f)             /* the title's part of the whole in percent: 6 of 36 s */
#define FADE 2.f                        /* one picture into the next, at most; the title out and the first picture in: * 0.3 */
#define PART (.4f * 5.f / 6.f / PICS)   /* .. and on a short loading 2 s of a picture's 5, as on the PS2: this part of the whole */
#define LEFT .6f                        /* the next picture only comes when at least this many seconds are left for it */
#define MOST (1.f / 12.f)
#define OPEN .6f                        /* the title comes out of black: seconds. On the PS2 it is there at once; its fade out takes as long */
#define CLOSE 92.f                      /* from here on the last picture goes to black, a twelfth per drawing, and is gone when the loading is */
#define BLACK 12
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef int s32; typedef float f32;

typedef struct {
    double drawn, begun, tuned;         /* last look at the clock for the fade; Init; last step of the volume */
    f32 length, alpha, bar_from, percent;   /* length, alpha: the fade in seconds, and 0 to 1. bar_from: where the count stood when the bar came */
    s32 curr;
    u8 active, fading, fade_in, fade_out, steps, total, shade, unused;    /* steps of the loading: done, expected. shade: 0 to BLACK, over everything */
    u32 sprite[7];
    u8 once, starting, unused4[2];      /* starting: the message is that of a new game */
} State;
#define S ((State *)STATE)
_Static_assert(__builtin_offsetof(State, active) == 0x2C && __builtin_offsetof(State, once) == 0x50, "read by patch_ps2loadsc.py");

/* the game */
extern double seconds(void);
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
#define CAMERA (*(u32 *)0xb892bc)
#define SCREEN_W (*(s32 *)0xb89280)
#define SCREEN_H (*(s32 *)0xb89284)
#define STOCK_ACTIVE (*(u8 *)0xa9e9a8)
#define TO_LOAD (*(u8 *)0x7e52c5)

static void load_splashes(void) {        /* 0x592b20. The textures are in the database "menu": the PS2's
    loadsc0..14, made 1280x960 as the PS3's own (step "loadscreens") */
    u8 left[16];
    char name[12];
    s32 i, k, n = 14, slot;
    u32 db;
    set_dir((const char *)0x72524c);                                    /* MODELS\TXD\ */
    slot = txd_add((const char *)0x72525c, (const char *)0x725264, 0);  /* loadscs */
    txd_load(slot, (const char *)0x72526c);
    txd_ref(slot);
    txd_push();
    txd_current(slot, 0);
    db = db_get((const char *)0x72527c);                                /* menu */
    db_register(db);
    for (i = 0; i < 14; i++) left[i] = i + 1;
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

/* The stock count (0x3a5298): percent = steps * 100 / 140, or / 170 with a save to load (0x3a5794, 0x3a53b8). The title, then
   the bar from 0 to 100 with a new picture at each third (0x592de0). S->curr: 0 the title, 1.. */
static void start_fading(f32 whole) {   /* 0x5931c0. whole: the seconds the loading will take, as it looks now */
    S->length = whole * PART < FADE ? whole * PART : FADE;
    if (!S->curr || S->fade_in) S->length *= .3f;
    S->fading = 1;
    S->alpha = 0;
}
static void update(void) {
    f32 all = 100.f * (f32)S->steps / (f32)S->total, d, whole;
    double t = seconds();
    whole = all > 0.f ? (f32)(t - S->begun) * 100.f / all : 0.f;
    if (S->fading) {
        d = (f32)(t - S->drawn);
        S->alpha += d > MOST * S->length ? MOST : d / S->length;
        if (S->alpha >= 1.f) {
            S->alpha = 1.f;
            S->fading = 0;
            if (S->fade_out) { S->fade_out = 0; S->fade_in = 1; S->curr = 1; start_fading(whole); } /* the title is gone */
            else if (S->fade_in) { S->fade_in = 0; S->bar_from = all; }
        }
    }
    S->drawn = t;
    if (S->curr && !S->fade_in && S->bar_from < CLOSE) {
        S->percent = 100.f * (all - S->bar_from) / (CLOSE - S->bar_from);
        if (S->percent > 100.f) S->percent = 100.f;
    }
    if (all >= CLOSE && S->shade < BLACK) S->shade++;                   /* 0x592f40: the bar is full, the picture goes */
    if (S->fading) return;
    if (!S->curr) { if (all >= TITLE) { S->fade_out = 1; start_fading(whole); } }
    else if (S->curr < PICS && S->percent > 100.f / PICS * (f32)S->curr && whole * (CLOSE - all) >= LEFT * 100.f) {
        S->curr++;
        start_fading(whole);
    }
}

/* The PS2 draws the pictures over its frame of before, 60 times a second: new picture with alpha a, then the old one (or
   black) with 1 - a. That settles at a*a / (1 - a + a*a) of the new one: this mix is drawn at once */
static u8 mix(f32 a) {
    f32 q = a * a;
    return (u8)(s32)(255.f * q / (1.f - a + q) + .5f);
}

/* The PS2's picture fills its 4:3 screen: the same here, as high as the screen, black at both sides (diechrist, 2026-12-25) */
static void picture(s32 i, const u8 *c) {
    f32 w = (f32)SCREEN_W, h = (f32)SCREEN_H, r[4];
    r[0] = w * .5f - h * (2.f / 3.f); r[2] = w * .5f + h * (2.f / 3.f); r[1] = h; r[3] = 0;
    draw_sprite(&S->sprite[i], r, c);
}

/* DrawBarChart 0x2b0b00 with 180, 9, 0, 0, 1 at 51, 408.8: the full part, the rest in half the colour, a border of four black
   boxes of 2. The game's own (0x602070) has no border. In units of the PS2's 640x448, on the 4:3 picture */
static void part(f32 l, f32 t, f32 r, f32 b, u32 grey) {
    f32 h = (f32)SCREEN_H / 448.f, w = (f32)SCREEN_H / 480.f, x = (f32)SCREEN_W * .5f - (f32)SCREEN_H * (2.f / 3.f), p[4];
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

static __attribute__((noinline)) void black(u32 alpha) {        /* over the whole screen */
    f32 rect[4];
    u8 c[4];
    rect[0] = 0; rect[1] = (f32)SCREEN_H; rect[2] = (f32)SCREEN_W; rect[3] = 0;
    c[0] = c[1] = c[2] = 0; c[3] = alpha;
    render_state(1, 0);
    render_state(0xc, 1);
    draw_rect(rect, c);
}
static __attribute__((noinline)) s32 begin_black(void) {
    if (!begin(CAMERA)) return 0;
    default_state();
    drop_target();
    init_frame();
    black(255);
    return 1;
}
static __attribute__((noinline)) void hand_over(void) { end(CAMERA); show(CAMERA); }

static void render(void) {              /* 0x5927a0, 0x592940 */
    u8 c[4];
    render_state(2, 3);
    gamma(0);
    c[3] = 255;
    c[0] = c[1] = c[2] = 255;
    if (!S->fading) picture(S->curr, c);
    else {
        if (!S->fade_in && !S->fade_out) picture(S->curr - 1, c);
        render_state(0xc, 1);
        c[3] = mix(S->fade_out ? 1.f - S->alpha : S->alpha);
        picture(S->curr, c);
    }
    if (S->shade) {                     /* 0x592940: no bar in the last fade */
        black(255 - mix(1.f - (f32)S->shade * (1.f / BLACK)));
    } else if (S->curr && !S->fade_in) bar(S->percent);
}

/* ServiceLoadingTune, on the PS2 once per vsync: the volume goes up by 0.005. Steps that were missed while the loading held
   us up are not made up for: 200 at once were a jump in the volume, and work for the sound just when it is short of time */
static void tune(f32 volume) {
    double t = seconds();
    s32 n = (s32)((t - S->tuned) * 59.94);
    if (n <= 0) return;
    S->tuned = t;
    if (n > 3) n = 3;
    audio_hardware(0xa4f570);
    start_tune(0xa5b7b8);
    while (n--) service_tune(volume, 0xa5b7b8);
}

static __attribute__((noinline)) void frame(void) {
    if (begin_black()) {
        render();
        hand_over();
    }
}

/* The loading code comes by, step: at one of the places the stock bar counts. Always drawn, as the stock game does */
void tick(s32 step) {
    if (step && S->steps < S->total) S->steps++;
    update();
    tune((!S->curr ? 0.f : S->fade_in ? S->alpha : 1.f) * (1.f - (f32)S->shade * (1.f / BLACK)));   /* no music with the title, as on the PS2 */
    frame();
}

void init(void) {                       /* 0x592430 with legal = 1 */
    u32 i;
    for (i = 0; i < sizeof(State); i += 4) *(u32 *)(STATE + i) = 0;
    load_splashes();
    S->total = TO_LOAD ? 170 : 140;
    S->once = 1;
    STOCK_ACTIVE = 1;
    S->active = 1;
    S->tuned = seconds();
    do {                                /* right here: the loading code comes by too seldom at first */
        f32 t = (f32)(seconds() - S->tuned) * (1.f / OPEN);
        S->shade = t < 1.f ? (u8)(s32)((1.f - t) * BLACK + .5f) : 0;
        frame();
    } while (S->shade);
    S->tuned = S->drawn = S->begun = seconds();
}

static void unload(void) {
    u32 i;
    for (i = 0; i < 7; i++) if (S->sprite[i]) delete_sprite(&S->sprite[i]);
    S->active = 0;
    stock_shutdown(0);                  /* the texture dictionary */
}

void finish(void) {                     /* 0x5925d0: the loading is over. The fade to black is over by now, or nearly.
       Black twice: the display has two buffers, and every frame of the game (0x345778) shows the other one before it draws. With
       one black frame the last picture came back for a moment */
    audio_hardware(0xa4f570);
    service_tune(0.f, 0xa5b7b8);        /* silent before it stops, for no click; the sound hears of it during the black frame */
    while (S->shade < BLACK) { S->shade++; frame(); }
    frame();
    unload();
}

/* A game that starts again from the menu: the PS2 shows no pictures but a line of text on black (0x2430f0: 0x23e960 with
   FELD_WR or RESTART, and the text window 0x23ead0). starting: -1 as before */
void restart(s32 starting) {
    f32 w = (f32)SCREEN_W, h = (f32)SCREEN_H;
    const u16 *s;
    u8 c[4];
    s32 n, twice = 2;
    if (starting >= 0) { S->starting = starting; STOCK_ACTIVE = !starting; }    /* 0x3a5794: a new game's is over at once */
    else {
        if (!STOCK_ACTIVE) return;
        /* The loading code comes by after every line of a file and every texture, when 33 ms are over since the last time
           (0x7e0cc, 0x7fa14; counted from before the drawing). Two frames take longer: 1.6.1 drew at every one of them, about 2000
           times, and a save took two minutes (endless on a real PS3). The text stands still: four times a second is enough */
        if (seconds() - S->drawn < .25) return;
        twice = 1;                      /* both buffers have it since 0x3a5794 */
    }
    while (twice--) {                   /* both buffers: a new game's text is drawn only here, and the old menu came back at the end */
    if (!begin_black()) return;
    c[0] = c[1] = c[2] = 0; c[3] = 255;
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
    hand_over();
    }
    S->drawn = seconds();
}

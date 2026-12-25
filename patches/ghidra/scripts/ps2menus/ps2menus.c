/* ps2menus: the PS2's script menus (SLUS_209.46, CMenuSystem 0x52c5f4 input, 0x52ce00 drawing, window 0x23e510, script texts
   0x2aeb60) in place of the PS3's list and wager widgets. The PS3's scripts still make and read the widgets; what they no longer
   draw (the box of the thing that is tried on, "Purchased", the colour of what CJ has) is read from their variables.
   PPC32 code without globals; places are the PS2's, on 640x448, from the left edge. */
typedef unsigned char u8; typedef signed char s8; typedef unsigned short u16; typedef unsigned int u32; typedef int s32; typedef float f32;

extern void font_flush(void), font_back(s32, s32), font_centre(f32), font_rjwrap(f32), font_orient(s32), font_prop(s32);
extern void font_style(s32), font_edge(s32), font_dropcolour(const u8 *), font_colour(const u8 *), font_wrap(f32), font_shadow(s32);
extern void font_justify(s32), font_print(f32, f32, const u16 *), gamma_set(s32), render_state(s32, s32);
extern void draw_rect(const f32 *, const u8 *), draw_sprite(u32, const f32 *, const u8 *), sound(u32, s32, f32, f32);
extern f32 font_width(const u16 *, s32, s32);
extern const u16 *text_(u32, const char *);
extern u32 db_texture(const char *);
extern void widget_enable(u32, s32), widget_update(u32), widget_alpha(u32);
extern s32 pressed(s32), stick_down(s32), stick_up(s32), held(s32, f32 *), pad_state(u32, u32, u32);
extern f32 pad_axis(u32 pad, u32 axis);
extern void script_lines(s32), script_boxes(s32), draw_part(u32, const f32 *, const u8 *, f32, f32, f32, f32, f32, f32, f32, f32);

#define U8(a) (*(u8 *)(a))
#define S32(a) (*(s32 *)(a))
#define U32(a) (*(u32 *)(a))
#define F32(a) (*(f32 *)(a))
#define SCREEN_W ((f32)S32(0xb89280))
#define SCREEN_H ((f32)S32(0xb89284))
#define GXT 0xb8d108
#define VAR(n) S32(0x8c9e98 + (n))                      /* the scripts' global variables */
#define LABEL(n) ((const char *)0x8c9e98 + (n))
#define SCRIPTS U32(0x8c9e90)                           /* running scripts: +0 next, +8 name */
#define LOCAL(n) S32(0x91cad0 + (n) * 4)                /* the running mission's own variables */
#define WIDGET(n) U32(0x789428 + (n) * 4)
enum { INFO = 15224, BOUGHT = 15240, NAMES = 15352, STATES = 15544 };

static f32 L(f32 x) { return x * SCREEN_H * (4.f / 3.f) / 640.f; }
static f32 Y(f32 y) { return y * SCREEN_H / 448.f; }
static void scale(f32 x, f32 y) { F32(0xbcb654) = L(x); F32(0xbcb658) = Y(y); }
static void colour(s32 r, s32 g, s32 b) { u8 c[4]; c[0] = r; c[1] = g; c[2] = b; c[3] = 255; font_colour(c); }
static void black(void) { u8 c[4]; c[0] = c[1] = c[2] = 0; c[3] = 255; font_dropcolour(c); }

/* two keys, at most n letters, small and capital letters are the same */
static s32 same(const char *a, const char *b, s32 n) {
    for (; n--; a++, b++) {
        if ((*a | 32) != (*b | 32)) return !*a && !*b;
        if (!*a) return 1;
    }
    return 1;
}
static s32 none(const char *s) { return !s || !*s || same(s, "DUMMY", 8); }

/* the PS3 multiplies what is drawn by 1.5 (shader flag 0x4000000), which turns the PS2's blue white: off for these colours */
static s32 plain(void) {
    s32 was = (U32(0x7d9938) >> 26) & 1;
    font_flush();
    gamma_set(0);
    return was;
}
static void restore(s32 was) {
    font_flush();
    font_edge(0);
    gamma_set(was);
}

/* a text with its numbers put in the place of ~1~ */
static const u16 *with(u16 *out, const char *key, s32 a, s32 b) {
    const u16 *s = text_(GXT, key);
    s32 n = 0, i, v;
    u16 t[12];
    while (*s && n < 80) {
        if (s[0] == '~' && s[1] == '1' && s[2] == '~') {
            v = a < 0 ? -a : a;
            if (a < 0) out[n++] = '-';
            i = 0;
            do { t[i++] = '0' + v % 10; v /= 10; } while (v);
            while (i) out[n++] = t[--i];
            a = b;
            s += 3;
        } else out[n++] = *s++;
    }
    out[n] = 0;
    return out;
}

/* 0x23e510; places in the screen's own pixels */
static void box(f32 l, f32 t, f32 r, f32 b, const char *title) {
    f32 p[4]; u8 c[4];
    font_flush();
    p[0] = l; p[1] = b; p[2] = r; p[3] = t;
    c[0] = c[1] = c[2] = 0; c[3] = 190;
    render_state(0xc, 1);
    draw_rect(p, c);
    render_state(0xc, 1);
    font_back(0, 0);
    font_prop(1);
    font_justify(0);
    font_rjwrap(0.f);
    font_centre(SCREEN_W);
    font_wrap(r);
    colour(225, 225, 225);
    black();
    font_shadow(0);
    font_edge(2);
    font_orient(1);
    font_style(0);
    scale(1.f, 1.4f);
    if (title) font_print(L(10.f) + l, t - Y(16.f), text_(GXT, title));
    font_flush();
    font_edge(0);
    font_shadow(2);
    black();
    font_style(1);
}

static void window(f32 l, f32 t, f32 r, f32 b, const char *title) { box(L(l), Y(t), L(r), Y(b), title); }

/* one text of a menu: x is the column's left side; smaller by steps until it fits into the column */
static void cell(f32 x, f32 y, f32 width, s32 side, const u16 *s) {
    f32 k = .52f;
    scale(k, 1.f);
    while (k > .1f && font_width(s, 1, 0) > L(width)) { k -= .05f; scale(k, 1.f); }
    font_orient(side);
    if (side == 2) x += width;
    if (!side) x += width / 2.f;
    font_print(L(x), Y(y), s);
}

typedef struct {
    const char *title, *head, *cost;                    /* head and cost: the columns' names or 0 */
    f32 x, y, wide, wide2;                              /* wide2 0: one column */
    s32 rows, now, side2;                               /* now: the line of the cursor, -1 = a menu without input */
    const char *name[12];
    s32 price[12];                                      /* -1 none */
    u8 state[12];                                       /* 0 cannot be taken, 1 can, 2 has been bought before */
    const char *form;                                   /* the numbers' text in the lines of the mask "other", not DOLLAR */
    u32 other;
} Menu;

/* 0x52ce00 */
static void menu(Menu *m) {
    s32 i, top = m->head ? 40 : 20;
    f32 x = m->x + 10.f, y = m->y + 20.f;
    u16 s[96];
    window(m->x, m->y, 20.f + m->x + m->wide + m->wide2, m->y + 16.f * m->rows + (f32)(top + 30), m->title);
    colour(225, 225, 225);
    if (m->head) {
        cell(x, y, m->wide, 1, text_(GXT, m->head));
        if (m->cost) cell(x + m->wide, y, m->wide2, m->side2, text_(GXT, m->cost));
    }
    for (i = 0; i < m->rows; i++) {
        y = m->y + (f32)(top + 16 * i);
        if (m->now == i && m->state[i]) colour(172, 203, 241);
        else if (m->state[i] == 2) colour(54, 104, 44);
        else if (!m->state[i]) { if (m->now < 0) colour(74, 90, 107); else colour(150, 150, 150); }
        else if (m->now < 0) colour(172, 203, 241);
        else colour(74, 90, 107);
        cell(x, y, m->wide, 1, text_(GXT, m->name[i]));
        if (m->wide2 > 0.f && m->price[i] >= 0) cell(x + m->wide, y, m->wide2, m->side2, with(s, m->other >> i & 1 ? m->form : "DOLLAR", m->price[i], 0));
    }
}

/* ---- the PS3's list (CWidgetListShop) ---- */
#define ROWS(w) S32((w) + 0x11cb0)
#define NOW(w) S32((w) + 0x11cc0)
#define HELD(w) U8((w) + 0x11cd4)                       /* only a touch screen used it */
#define NAME(w, i) ((const char *)(w) + 0x90 + (i) * 0x11c)
#define TITLE(w) ((const char *)(w) + 0x11cf0)

static s32 price(u32 w, s32 i) {
    const char *s = NAME(w, i) + 0x80;
    s32 v = 0;
    while (*s && (*s < '0' || *s > '9')) s++;
    if (!*s) return -1;
    for (; *s >= '0' && *s <= '9'; s++) v = v * 10 + *s - '0';
    return v ? v : -1;                                  /* the scripts give "$0" where the list has no prices */
}
static s32 priced(u32 w) {
    s32 i;
    for (i = 0; i < ROWS(w); i++) if (price(w, i) > 0) return 1;
    return 0;
}

/* what the script knows of its things: 0 CJ has it on, 1 it can be taken, 2 (clothes) bought before. The lists of kinds of things
   (torso, legs...) and the tattoos to be taken off (all 400) have no such numbers. */
static s32 known(u32 w) {
    s32 i, all = 1;
    const char *t = TITLE(w), *s = NAME(w, 0);
    if (same(t, "CLOTCHO", 8)) {
        if (!priced(w) && !same(LABEL(45012), s, 8)) return 0;
        if (same(s, "TORSO", 8) || same(s, "LEGS", 8) || same(s, "FEET", 8) || same(s, "CHAINS", 8) || same(s, "WATCHES", 8) ||
            same(s, "SHADES", 8) || same(s, "HATS", 8) || same(s, "SHOP", 4) || same(s, "REMCLT", 8)) return 0;
        return 1;
    }
    if (!priced(w)) return 0;
    if (same(t, "HAIRCHO", 8)) return 1;
    if (same(t, "UPGRADE", 8)) return !same(s, "CARCOL", 6);
    if (!same(t, "TATTO", 8)) return 0;
    for (i = 0; i < ROWS(w); i++) all &= price(w, i) == 400;
    return !all;
}
static s32 state(u32 w, s32 i, s32 k) {
    s32 v;
    if (none(NAME(w, i))) return 0;
    if (!k || i > 11) return 1;
    v = VAR(STATES + 4 * i);
    return v == 2 && same(TITLE(w), "CLOTCHO", 8) ? 1 : v == 1 && price(w, i) >= 0 && same(TITLE(w), "CLOTCHO", 8) ? 2 : v != 0;
}

void shop_draw(u32 w) {
    Menu m;
    const char *t = TITLE(w);
    s32 i, was, k = known(w), rows = ROWS(w), first = 0, n = NOW(w);
    if (!U8(w + 0x4c) || rows < 1) return;
    if (rows > 12) {                                    /* the PS2 has twelve lines; its lists never have more */
        first = n > 11 ? n - 11 : 0;
        rows = 12;
    }
    m.title = t;
    m.head = m.cost = 0;
    m.other = 0;
    m.x = 29.f; m.y = 145.f; m.wide = 186.f; m.wide2 = 0.f; m.side2 = 2;
    m.rows = rows;
    m.now = n - first;
    if (same(t, "GYM1_", 5)) {
        s32 bar = (t[5] | 32) == 'e' || (t[5] | 32) == 'g';
        m.x = 31.f; m.y = 150.f; m.wide = (t[5] | 32) == 'd' ? 178.f : 184.f;
        m.head = bar ? "GYM1_72" : "GYM1_89";
    } else if (priced(w) && !same(t, "CLOTCHO", 8) && !same(t, "AMMUN", 8)) {
        m.wide = 140.f; m.wide2 = 46.f;
        m.head = same(t, "HAIRCHO", 8) ? "HAIRSTY" : same(t, "FOODCHO", 8) ? "MEAL" : t;
        m.cost = "COST";
    }
    if (same(t, "IE09", 5)) { m.y = 170.f; if (m.wide2 == 0.f) m.wide = 180.f; }
    for (i = 0; i < rows; i++) {
        m.name[i] = NAME(w, first + i);
        m.price[i] = price(w, first + i);
        m.state[i] = state(w, first + i, k);
    }
    was = plain();
    menu(&m);
    restore(was);
}

/* 0x52c5f4: up and down with the d-pad or one push of the stick, past what cannot be taken, round at both ends */
void shop_update(u32 w) {
    s32 step = 0, k, i, n, rows, up, down;
    volatile s32 next;
    widget_enable(w, 1);
    widget_update(w);
    widget_alpha(w);
    rows = ROWS(w);
    if (rows < 1) return;
    if (NOW(w) < 0 || NOW(w) >= rows) NOW(w) = 0;
    up = stick_up(0x1f) & 255;
    down = stick_down(0x1f) & 255;
    if ((pressed(0x3d) & 255) || (up && !HELD(w))) step = -1;
    else if ((pressed(0x3c) & 255) || (down && !HELD(w))) step = 1;
    HELD(w) = up || down;
    if (pressed(0x39) & 255) sound(0xa5b7b8, 2, 0.f, 1.f);
    if (pressed(0x38) & 255) sound(0xa5b7b8, 1, 0.f, 1.f);
    if (!step || rows < 2) return;
    sound(0xa5b7b8, 3, 0.f, 1.f);
    k = known(w);
    n = NOW(w);
    for (i = 0; i < rows; i++) {
        next = n + step;                                /* volatile: no 64-bit compare of a 32-bit sum */
        n = next;
        if (n < 0) n = rows - 1;
        if (n >= rows) n = 0;
        if (state(w, n, k)) break;
    }
    NOW(w) = n;
}

/* ---- the two boxes without input: what CJ looks at, and that it was bought ---- */
static void one(const char *title, const char *head, const char *name, s32 cost, f32 y, s32 side) {
    Menu m;
    char s[9];
    s32 i;
    for (i = 0; i < 8; i++) s[i] = name[i];             /* the scripts' texts have 8 letters and no end */
    s[8] = 0;
    if (none(s)) return;
    m.title = title; m.head = head; m.cost = head ? "COST" : 0;
    m.x = 29.f; m.y = y; m.wide = 140.f; m.wide2 = 46.f; m.side2 = side;
    m.rows = 1; m.now = -1; m.other = 0;
    m.name[0] = s; m.price[0] = cost; m.state[0] = 1;
    menu(&m);
}

void boxes(void) {
    static const struct { char script[8], title[8], head[8]; s32 name, cost; } t[6] = {
        {"AMUNAT", "AMMUN", "WEAPON", 43620, 43604}, {"CLOTH", "CLOTCHO", "CLOTCHO", 45340, 45352},
        {"WARROBE", "CLOTCHO", "", 44648, 0}, {"BARB", "HAIRCHO", "HAIRSTY", 44404, 44364},
        {"TATTO", "TATTO", "TATTO", 0, 44024}, {"JFUD", "FOODCHO", "MEAL", 0, 45560}};
    u32 s, list = WIDGET(156);
    s32 i, n = 0, cost, was, info = VAR(INFO) == 1;
    if (list && U8(list + 0x4c) && ROWS(list) > 0) info = 0;    /* the PS2 has the list or the box, never both */
    if (!info && VAR(BOUGHT) != 1) return;
    for (s = SCRIPTS; s && n++ < 200; s = U32(s))
        for (i = 0; i < 6; i++) {
            if (!same((const char *)s + 8, t[i].script, 8)) continue;
            cost = t[i].cost ? VAR(t[i].cost) : -1;
            was = plain();
            if (info && t[i].name) one(t[i].title, t[i].head[0] ? t[i].head : 0, LABEL(t[i].name), cost, 95.f, 2);
            if (VAR(BOUGHT) == 1 && i != 3)
                one(t[i].title, t[i].head[0] ? t[i].head : 0, i == 2 ? "CHANGED\0" : "BOUGHT\0\0", cost, i ? 25.f : 20.f, i ? 2 : 0);
            restore(was);
            return;
        }
}

/* ---- the PS3's wager widget: the casino's window ---- */
void wager_draw(u32 w) {
    static const u8 order[3][3] = {{2, 1, 0}, {0, 2, 1}, {2, 0, 1}};
    const char *first = (const char *)w + 0x110;
    s32 i, was, k, n = 0;
    f32 x = 36.f, y = 240.f, a = 20.f, b = 30.f;
    u16 s[96];
    if (!U8(w + 0x4c)) return;
    for (i = 0; i < 3; i++) n += !none(first + i * 0x10c);
    if (!n) return;
    k = same(first, "ROU_MAX", 8) ? 1 : same(first, "BJ_04", 8) ? 2 : 0;
    was = plain();
    if (k == 1) {
        window(28.51f, 220.08f, 157.22f, 409.36f, "ROUWAGE");
        x = 36.365f; y = 240.157f; a = 20.0589f; b = 29.3763f;
    } else window(29.f, 220.f, 157.f, 409.f, "BJ_TITL");
    font_orient(1);
    font_wrap(SCREEN_W);
    for (i = 0; i < 3; i++) {
        const char *c = first + order[k][i] * 0x10c, *v = c + 0x80;
        const s32 *num = (const s32 *)(c + 0x100);
        if (!none(c)) {
            scale(.4714f, 2.5077f / 2.f);
            colour(134, 155, 184);
            font_print(L(x), Y(y), text_(GXT, c));
            scale(.6253f, 2.7876f / 2.f);
            colour(180, 180, 180);
            if (!none(v)) with(s, v, num[1], num[0]);   /* BJ_OR2: the PS3's script gives the two sums the other way round */
            else with(s, num[2] == 1 ? "DOLLAR" : "BJ_0", num[0], 0);
            font_print(L(k == 2 && i ? 40.f : x), Y(y + a), s);
        }
        y += a + b;
    }
    restore(was);
}

/* ---- the PS3's other widgets with a screen of their own: the PS2's scripts draw these with rectangles and texts (0x2aeb60),
   whose heights are halves. Places on the right keep their distance from the right edge, those of the middle from the middle. */
#define WIDE (SCREEN_W / L(1.f) - 640.f)

static void style(s32 font, s32 edge) {                 /* shadow 2 as the scripts' texts, or an edge as the counters */
    font_back(0, 0);
    font_prop(1);
    font_justify(0);
    font_rjwrap(0.f);
    font_centre(SCREEN_W);
    font_wrap(SCREEN_W);
    black();
    font_style(font);
    font_edge(edge);
    if (!edge) { font_shadow(2); black(); }
}
static void say(f32 x, f32 y, f32 sx, f32 sy, s32 side, const u16 *s) {
    scale(sx, sy * .5f);
    font_orient(side);
    font_print(L(x), Y(y), s);
}
static void block(f32 x, f32 y, f32 w, f32 h, s32 r, s32 g, s32 b, s32 a) {        /* DRAW_RECT: x and y are the middle */
    f32 p[4]; u8 c[4];
    w *= .5f; h *= .5f;
    p[0] = L(x - w); p[1] = Y(y + h); p[2] = L(x + w); p[3] = Y(y - h);
    c[0] = r; c[1] = g; c[2] = b; c[3] = a;
    render_state(0xc, 1);
    draw_rect(p, c);
    render_state(0xc, 1);
}
static s32 running(const char *name) {
    u32 s; s32 n = 0;
    for (s = SCRIPTS; s && n++ < 200; s = U32(s)) if (same((const char *)s + 8, name, 8)) return 1;
    return 0;
}
static const u16 *clock(u16 *s, s32 t, const char *two, const char *one) {
    s32 m = t / 60, c = t - m * 60;
    return with(s, c < 10 ? one : two, m, c);
}

/* CWidgetRacing: place, laps, time. m035 (races), m130 and m132 (triathlon, mountain bikes), m075 (the desert race) */
void race_draw(u32 w) {
    static const char end[4][4] = {"TH", "ST", "ND", "RD"};
    s32 place = S32(w + 0x90), all = S32(w + 0x94), laps = S32(w + 0x9c), t = S32(w + 0xa0), was, i, race, desert;
    f32 x = 582.724f + WIDE, y = 356.281f;
    u16 s[96];
    if (!U8(w + 0x4c)) return;
    race = running("CPRACE");
    desert = running("TORENO1");
    was = plain();
    if (desert) {
        block(x, y, 66.2072f, 58.2072f, 0, 0, 0, 255);
        block(x, y, 64.2072f, 56.2072f, 180, 180, 180, 255);
        block(x, y, 60.2072f, 52.2072f, 0, 0, 0, 255);
    } else {
        block(x, y, 58.2072f, 58.2072f, 0, 0, 0, 255);
        block(x, y, 56.2072f, 56.2072f, 134, 155, 184, 255);
        block(x, y, 52.2072f, 52.2072f, 0, 0, 0, 255);
        if (race && laps > 1) {
            block(x, 400.752f, 58.2072f, 32.7789f, 0, 0, 0, 255);
            block(x, 400.252f, 56.2072f, 31.7789f, 134, 155, 184, 255);
            block(x, 399.252f, 52.2072f, 29.7789f, 0, 0, 0, 255);
        }
    }
    style(1, 0);
    if (race) colour(134, 155, 184); else colour(180, 180, 180);
    if (desert) {
        x = 583.753f + WIDE;
        say(x, 335.634f, .4929f, 1.8511f, 0, with(s, "DES1_67", place, all));
        say(x - .415f, 355.032f, .4993f, 2.637f, 0, clock(s, t, "DES1_65", "DES1_66"));
    } else {
        i = place > 0 && place < 4 ? place : 0;
        say(584.083f + WIDE, 329.365f, race ? .4943f : .5427f, race ? 2.097f : 2.0841f, 1, text_(GXT, end[i]));
        say((race ? 570.641f : 572.922f) + WIDE, 323.594f, race ? .9127f : 1.0585f, 4.8106f, 0, with(s, "NUMBER", place, 0));
        say((race ? 585.941f : 585.724f) + WIDE, 345.634f, race ? .4197f : .4929f, 1.8511f, 1, with(s, "OUT_OF", all, 0));
        if (t > 5999) t = 5999;
        say(582.724f + WIDE, 359.032f, .4993f, 2.637f, 0, clock(s, t, "TIME", "TIME_0"));
        if (race && laps > 1) say(560.486f + WIDE, 384.503f, .5f, 1.5393f, 1, with(s, "RACES32", S32(w + 0x98), laps));
    }
    restore(was);
}

/* the cells of the widgets with a table: +0 name, +0x80 text, +0x100 and +0x104 numbers, +0x108 colour */
#define CELL(w, i) ((const char *)(w) + 0x90 + (i) * 0x10c)
#define NUM(w, i) S32((w) + 0x190 + (i) * 0x10c)

/* CWidgetRaceResults: m075, m127 (pimping), m128 (blood bowl), m131 (courier) */
void results_draw(u32 w) {
    Menu m;
    s32 i, n = 0, was;
    f32 x, y;
    u16 s[96];
    const char *a = CELL(w, 0);
    if (!U8(w + 0x4c)) return;
    while (n < 5 && !none(CELL(w, n))) n++;
    if (!n) return;
    was = plain();
    if (NUM(w, 0) && S32(w + 0x194) == 1) {             /* the desert race: rank, name, time */
        x = 354.f + WIDE;
        window(x, 200.f, x + 260.f, 200.f + 16.f * n + 70.f, "DES1_34");
        x += 10.f;
        colour(225, 225, 225);
        cell(x, 220.f, 80.f, 0, text_(GXT, "DES1_52"));
        cell(x + 80.f, 220.f, 80.f, 0, text_(GXT, "DES1_53"));
        cell(x + 160.f, 220.f, 80.f, 0, text_(GXT, "DES1_54"));
        for (i = 0; i < n; i++) {
            y = 240.f + 16.f * i;
            if (same(CELL(w, i), "DES1_50", 8)) colour(172, 203, 241); else colour(74, 90, 107);
            cell(x, y, 80.f, 0, with(s, "DES1_51", i + 1, 0));
            cell(x + 80.f, y, 80.f, 0, text_(GXT, CELL(w, i)));
            cell(x + 160.f, y, 80.f, 0, clock(s, NUM(w, i), "DES1_65", "DES1_66"));
        }
    } else {
        m.rows = n; m.now = -1; m.cost = 0; m.other = 0; m.side2 = 2;
        m.x = 31.f; m.y = 80.f; m.wide = m.wide2 = 99.f;
        for (i = 0; i < n; i++) { m.name[i] = CELL(w, i); m.price[i] = NUM(w, i); m.state[i] = 1; }
        if (same(a, "PIMP", 4)) {
            m.title = "PIMP_70"; m.head = "PIMP_71"; m.form = "PIMP_75"; m.other = 2;
            m.wide = m.wide2 = 89.f;
        } else if (same(a, "BLOD", 4)) {
            m.title = "BLOD_06"; m.head = 0; m.form = "BLOD_09"; m.other = 3; m.side2 = 1;
            m.x = 190.f + WIDE * .5f; m.y = 141.f; m.wide = 200.f; m.wide2 = 40.f;
        } else {
            i = LOCAL(879);                             /* the town */
            m.title = i == 1 ? "BCOU_81" : i == 3 ? "BCOU_82" : "BCOU_80"; m.head = "BCOU_21";
        }
        menu(&m);
    }
    restore(was);
}

/* CWidgetHorseResults: m007. The first and last cells are the stake and what was won */
void horses_draw(u32 w) {
    static const u8 shirt[5][3] = {{42, 96, 228}, {209, 116, 116}, {222, 185, 103}, {133, 65, 190}, {65, 190, 151}};
    static const char place[3][8] = {"FIRST", "SECOND", "THIRD"};
    s32 i, was, h;
    f32 x = 391.8811f + WIDE * .5f, y;
    u16 s[96];
    if (!U8(w + 0x4c)) return;
    for (i = 0; i < 7; i++) if (none(CELL(w, i))) return;
    was = plain();
    block(x + 37.4607f, 174.5686f, 355.081f, 119.594f, 47, 62, 90, 200);
    style(1, 0);
    for (i = 1; i < 6; i++) {
        y = 102.874f + 23.5038f * i;
        h = NUM(w, i);
        block(x - 10.8756f, y, 12.f, 12.f, 0, 0, 0, 255);
        if (h >= 0 && h < 5) block(x - 10.8756f, y, 10.f, 10.f, shirt[h][0], shirt[h][1], shirt[h][2], 255);
        if (i == 1) colour(180, 25, 29); else colour(180, 180, 180);
        y -= 13.4833f;
        say(x, y, .54f, 2.4961f, 1, text_(GXT, CELL(w, i)));
        say(x + 209.6704f, y, .54f, 2.4961f, 2, i < 4 ? text_(GXT, place[i - 1]) : with(s, "NTH", i, 0));
    }
    block(x + 106.9428f, 371.291f, 155.396f, 52.7081f, 47, 62, 90, 200);
    colour(180, 180, 180);
    for (i = 0; i < 2; i++) {                           /* the PS3's words have no number */
        y = 343.841f + 25.f * i;
        say(x + 23.2586f, y, .5f, 2.4961f, 1, text_(GXT, CELL(w, 6 * i)));
        say(x + 178.f, y, .5f, 2.4961f, 2, with(s, "DOLLAR", NUM(w, 6 * i), 0));
    }
    restore(was);
}

/* CWidgetPool: m008 */
static void pool_row(f32 y, const char *head, const char *s) {
    colour(134, 155, 184);
    say(36.f, y, .4914f, 2.3977f, 1, text_(GXT, head));
    colour(180, 180, 180);
    say(36.f, y + 20.f, .4753f, 2.3176f, 1, text_(GXT, s));
}
static const char *balls(s32 n) { return !n ? "PL_12" : n == 1 ? "PL_13" : n == 2 ? "PL_14" : "PL_15"; }
void pool_draw(u32 w) {
    const char *a = CELL(w, 0), *b = CELL(w, 1);
    s32 was, n;
    if (!U8(w + 0x4c) || none(a)) return;
    was = plain();
    if (none(a + 0x80)) {                               /* a foul: the PS2 keeps the two names above it */
        window(29.f, 220.f, 174.484f, 409.f, "SCORE");
        n = LOCAL(225);
        pool_row(240.f, "PL_01", balls(n));
        n = LOCAL(226);
        pool_row(290.f, "PL_03", balls(n));
        pool_row(340.f, same(a, "FOUL", 4) ? "PL_04" : "PL_16", a);
    } else {
        window(29.f, 270.f, 157.f, 396.858f, "SCORE");
        pool_row(290.f, a, a + 0x80);
        if (!none(b)) pool_row(340.f, b, b + 0x80);
    }
    restore(was);
}

/* CWidgetRouletteSpin: +0x90 the picture, +0x94 the number */
void spin_draw(u32 w) {
    f32 p[4], x = 345.359f + WIDE * .5f;
    u8 c[4];
    u16 s[96];
    s32 was;
    if (!U8(w + 0x4c)) return;
    was = plain();
    p[0] = L(x - 32.f); p[1] = Y(55.3183f + 32.f); p[2] = L(x + 32.f); p[3] = Y(55.3183f - 32.f);
    c[0] = c[1] = c[2] = c[3] = 255;
    draw_sprite(w + 0x90, p, c);
    style(1, 0);
    colour(180, 180, 180);
    say(x - 1.6679f, 25.2928f, .9423f, 4.2306f, 0, with(s, "NUMBER", S32(w + 0x94), 0));
    restore(was);
}

/* CWidgetInfoFrame: the scores of the dances, the payout of the poker machine, the results of the schools.
   +0x98 name, +0xa4 number (times: thousandths of a second), +0xa9 percent, +0xaa time, +0xac colour (3 red) */
void info_draw(u32 w) {
    const char *t = (const char *)w + 0x98;
    s32 v = S32(w + 0xa4), was, i, id = 0, bike = running("DESERT5"), boat = running("BOAT"), sky = running("BSKOOL");
    f32 y, x = WIDE;
    u16 s[96];
    if (!U8(w + 0x4c) || none(t)) return;
    for (i = 80; i < 87; i++) if (WIDGET(i) == w) id = i;
    if (id == 80) return;                               /* a dark band behind the school's own title */
    was = plain();
    if (id == 81 || id == 82) {
        x *= .5f;
        if (bike) window(184.f + x, 200.f, 460.f + x, 346.f, 0);
        else {
            y = boat ? 240.f : 220.f;
            if (id == 81) y -= 20.f;
            window((boat ? 152.f : 160.f) + x, y, 490.f + x, 400.f, id == 82 ? t : 0);
        }
    } else if (id) {
        x *= .5f;
        i = id - 83;
        s32 sec = v / 1000, part = (v - sec * 1000) / 10;
        const u16 *n = bike && U8(w + 0xaa) ? with(s, "DES5_SC", sec, 0)
            : U8(w + 0xaa) ? with(s, part < 10 ? "DS1_22" : "DS1_21", sec, part)
            : U8(w + 0xa9) ? with(s, S32(w + 0xac) == 3 && v > 0 ? "DS1_70" : "DS1_69", v, 0) : with(s, "NUMBER", v, 0);
        if (bike) {
            font_wrap(SCREEN_W);
            font_centre(SCREEN_W);
            colour(172, 203, 241);
            y = 236.f + 16.f * i;
            cell(194.f + x, y, 192.f, 1, text_(GXT, t));
            cell(386.f + x, y, 64.f, 0, n);
        } else {
            style(2, 0);
            y = (boat ? 275.f : 255.f) + 20.f * i;
            colour(172, 203, 241);
            say((sky ? 170.f : 180.f) + x, y, .52f, 1.45f, 1, text_(GXT, t));
            if (S32(w + 0xac) == 3 || (sky && i == 2)) colour(180, 25, 29); else colour(255, 255, 255);
            if (boat) say(390.f + x, y, .52f, 1.45f, 1, n);
            else say((sky ? 475.f : 450.f) + x, y, .52f, 1.45f, 2, n);
        }
    } else if (same(t, "VP04", 8)) {
        style(1, 0);
        colour(180, 180, 180);
        x = 323.f + x * .5f;
        say(x - 4.f, 291.f, .5f, 2.f, 2, text_(GXT, t));
        say(x + 4.f, 291.f, .5f, 2.f, 1, with(s, "DOLLAR", v, 0));
    } else {                                            /* DISPLAY_NTH_ONSCREEN_COUNTER_WITH_STRING, 0x2ad960 */
        style(2, 2);
        colour(172, 203, 241);
        y = 138.13333f + (same(t, "LOWR2", 8) ? 18.666667f : 0.f);
        say(608.f + x, y, .5f, 2.f, 2, with(s, "NUMBER", v, 0));
        say(518.f + x, y, .5f, 2.f, 2, text_(GXT, t));
    }
    restore(was);
}

/* 0x52e220: the car's colours. The PS3's menu has the same fields */
void grid_draw(u32 n) {
    u32 m = U32(0xa9eb24 + (n & 255) * 4), i, j, k = 0, c, col;
    f32 x, y;
    if (!m) return;
    c = U8(m + 0x3f7);
    window(29.f, 145.f, 29.f + 25.7f * (s32)c, 145.f + 25.7f * (s32)c, 0);
    for (i = 0; i < c; i++)
        for (j = 0; j < c; j++, k++) {
            x = 29.f + 25.7f * (s32)j + 12.85f; y = 145.f + 25.7f * (s32)i + 12.85f;
            if (k == U8(m + 0x415)) block(x, y, 25.7f, 25.7f, 225, 225, 225, 255);
            col = 0xa3e3f0 + U8(m + k) * 4;
            block(x, y, 19.7f, 19.7f, U8(col), U8(col + 1), U8(col + 2), 255);
        }
}

/* ---- what the scripts draw by themselves (PS2 0x2aeb60): pictures, boxes, texts ---- */
/* the PS2's colours are the numbers in the scripts; the PS3 makes everything here 1.5 times as bright */
/* The scripts' screen is 640 wide, 4:3. The PS3 puts their texts and pictures in the middle of the wide screen (0x21e3f0), but it
   stretched the windows and the places where lines break over all of it: a text left its window and broke too early. All three keep
   the PS2's places here. A window in one half of the screen stands at that side, as the help box does, and its texts go with it.
   Returns what is added, in script units, to a place x that has become x * narrow() */
static f32 narrow(void) { return SCREEN_H * (4.f / 3.f) / SCREEN_W; }
static f32 stands(f32 l, f32 r) {
    f32 side = 640.f * (1.f - narrow());
    return r <= 320.f ? 0.f : l >= 320.f ? side : side * .5f;
}

void script_draw(s32 before) {
    f32 old[96][3], u = 640.f / SCREEN_W, h = 448.f / SCREEN_H, k = narrow(), mid = 320.f * (1.f - k);
    s32 was = plain(), i;
    for (i = 0; i < 96; i++) {
        u32 a = 0x922454 + i * 0x44, e;
        f32 x = F32(a + 0x2c), y = F32(a + 0x30), add = mid;
        old[i][0] = x; old[i][1] = F32(a + 0x10); old[i][2] = F32(a + 0x14);
        if (!U8(a + 0x34)) continue;
        for (e = 0x923ddc; e < 0x923ddc + 128 * 0x3c; e += 0x3c) {
            f32 l = F32(e + 8) * u, r = F32(e + 0x10) * u, at = (x - mid) / k;
            if (U32(e) != 2 || at < l || at > r || y < F32(e + 0xc) * h || y > F32(e + 0x14) * h) continue;
            add = stands(l, r);
            break;
        }
        F32(a + 0x2c) = x - mid + add;
        F32(a + 0x10) = old[i][1] * k + add;
        F32(a + 0x14) = old[i][2] * k;
    }
    script_lines(before);
    for (i = 0; i < 96; i++) {                              /* a paused game draws the same lines again */
        u32 a = 0x922454 + i * 0x44;
        F32(a + 0x2c) = old[i][0]; F32(a + 0x10) = old[i][1]; F32(a + 0x14) = old[i][2];
    }
    restore(was);
}

/* the PS3 knows only the letters' height. Its own scripts give the same number twice; the PS2's have a width of their own */
void script_scale(f32 h, const f32 *e) {
    if (e[0] == e[1]) { F32(0xbcb658) = h; F32(0xbcb654) = h * F32(0x5d6a5c); }
    else scale(e[0], .5f * e[1]);
}

/* DRAW_WINDOW: box = left, bottom, right, top in pixels */
void script_window(const f32 *p, const char *title) {
    f32 k = narrow(), add = stands(p[0] * 640.f / SCREEN_W, p[2] * 640.f / SCREEN_W) * SCREEN_W / 640.f;
    box(p[0] * k + add, p[3], p[2] * k + add, p[1], none(title) ? 0 : title);
}

/* GET_STRING_WIDTH (0x59b124, 0x2a78a0 with its third argument): the PS2 measures with the letters of the script's present line of
   text, 640 to a screen. A button counts with the line's whole height, though it is drawn with half of it: that is the gap after it */
f32 script_width(const u16 *s) {
    f32 was = F32(0xbcb658), w;
    F32(0xbcb658) = F32(0x922458 + *(u16 *)0x923dd4 * 0x44);
    w = font_width(s, 1, 1);
    F32(0xbcb658) = was;
    return w;
}

/* The scripts' pictures and rectangles stand in the middle, 4:3. When they fill that, the PS2 shows nothing else: black sides */
void script_pictures(s32 before) {
    f32 side = (SCREEN_W - SCREEN_H * (4.f / 3.f)) * .5f, l = SCREEN_W, t = SCREEN_H, r = 0.f, b = 0.f, p[4];
    u8 c[4];
    u32 e;
    script_boxes(before);
    for (e = 0x923ddc; e < 0x923ddc + 128 * 0x3c; e += 0x3c) {
        if ((U32(e) != 3 && U32(e) != 4) || U8(e + 4) != before || U8(e + 0x1f) < 250) continue;
        if (F32(e + 8) < l) l = F32(e + 8);
        if (F32(e + 0xc) < t) t = F32(e + 0xc);
        if (F32(e + 0x10) > r) r = F32(e + 0x10);
        if (F32(e + 0x14) > b) b = F32(e + 0x14);
    }
    if (side < 1.f || l > side + 1.f || r < SCREEN_W - side - 1.f || t > 1.f || b < SCREEN_H - 1.f) return;
    c[0] = c[1] = c[2] = 0; c[3] = 255;
    p[0] = 0.f; p[1] = SCREEN_H; p[2] = side; p[3] = 0.f;
    draw_rect(p, c);
    p[0] = SCREEN_W - side; p[2] = SCREEN_W;
    draw_rect(p, c);
}

/* A button in a text (~x~ ~o~ ~q~ ~t~ ~u~ ~d~ ~<~ ~>~ and the shoulder buttons): the PS2 draws its picture there (0x2a5920,
   0x2a5f80), the PS3 nothing. 17 letter units high, from 2 below the line's top, and 17 wide; L1 L2 R1 R2 are 34 wide, L3 R3 22
   each way from 2 of the screen's units further up. The numbers (0x2a8428): 1 to 4 up down left right, 5 to 8 Cross Circle
   Square Triangle, 9 to 14 L1 L2 L3 R1 R2 R3. Returns where the text goes on. The PS3's sheet of buttons is 512 x 512 in cells
   of 64: its shoulder buttons keep their shape in the middle of the PS2's place; the arrows are the PS2's own pictures. */
f32 font_button(s32 n, f32 x, f32 y) {
    static const u8 cell[15] = {0, 0, 0, 0, 0, 0x10, 0x11, 0x12, 0x13, 0x22, 0x20, 0x50, 0x23, 0x21, 0x60};
    static const char arrow[4][6] = {"2btnu", "2btnd", "2btnl", "2btnr"};
    u32 pad = U32(0x788d30 + U32(0x7e5228) * 4), t;
    f32 s = F32(0xbcb6a4), high = 17.f * s, wide = high, p[4], u, v, u2, v2, w;
    u8 c[4];
    if (n == 10) return x;                              /* the PS3's own mark: another "~m~" follows */
    if (n == 9 || n == 12 || n == 13) wide = 34.f * s;
    else if (n == 11 || n == 14) wide = high = 22.f * s;
    if (n > 0 && n < 15 && !U8(0xbcb6bc)) {
        p[0] = x; p[2] = x + wide;
        p[3] = y + 2.f * s;
        if (high > 20.f * s) { p[3] -= Y(2.f); high = 20.f * s; }
        p[1] = p[3] + high;
        c[0] = c[1] = c[2] = 255; c[3] = U8(0xbcb6ab);
        if (n < 5) {
            t = db_texture(arrow[n - 1]);
            if (t) draw_sprite((u32)&t, p, c);
        } else if (pad && U32(pad + 0x10)) {
            u = (cell[n] & 15) * .125f; v = (cell[n] >> 4) * .125f;
            u2 = u + .125f; v2 = v + .125f;
            if (n == 9 || n == 12) { v += 15.f / 512.f; v2 -= 9.f / 512.f; }      /* L1 R1: the flat ones, 64 x 40 */
            if (wide > 30.f * s) {
                w = high * (u2 - u) / (v2 - v);
                p[0] += (wide - w) * .5f; p[2] = p[0] + w;
            }
            draw_part(pad + 0x10, p, c, u, v, u2, v, u, v2, u2, v2);
        }
    }
    return x + (f32)*(signed char *)0xbcb6c2 + wide;
}

/* CRunningScript::GetPadState: from 64 on a script asks for one of the game's actions (accelerate, brake...), not for a button;
   46 and 47 are L2 and R2, which are axes here (pressed: above 0.1, as the game has it at 0xdfd38) */
s32 script_pad(u32 script, u32 pad, u32 button) {
    if (button == 46 || button == 47) return pad_axis(0, button + 0x16) > 0.1f ? 255 : 0;
    return button < 64 ? pad_state(script, pad, button) : (u8)held(button - 64, 0) ? 255 : 0;
}

/* the right stick for a script (command 0x494): as it is, also while the player may not move, as the PS2 (0x3322f8). The PS3 asked the
   camera's functions (0x34a854, 0x34aa08), which give 0 then: no stroke at the pool table. The pad keeps up as + here, a script has it as - */
void script_stick(short *pad, f32 *out) { out[0] = pad[2]; out[1] = -pad[3]; }

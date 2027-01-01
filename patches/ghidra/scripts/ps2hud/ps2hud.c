/* ps2hud: the PS2's screen display (SLUS_209.46, CHud 0x2a90b0..0x2b0230 and CSprite2d::DrawBarChart 0x2b0b00) for the PS3
   game. PPC32 code without globals; the game's functions are reached through the stubs that patch_ps2hud.py links in.
   Places are the PS2's, on 640x448. A wide screen keeps their shape: the right half hangs on the right edge (R), the radar
   on the left one (L), and nothing is pulled wide. */
typedef unsigned char u8; typedef signed char s8; typedef unsigned short u16; typedef short s16; typedef unsigned int u32;
typedef int s32; typedef float f32;

extern u32 player_ped(s32), player_vehicle(s32, s32), player_wanted(s32), weapon_info(s32, s32), weapon_skill(u32);
extern s32 in_water(u32), menu_mode(void), sprintf_(char *, const char *, ...);
extern f32 stat_modifier(s32), sine(f32, s32 quarter), atan2_(f32, f32);
extern void gamma_set(s32), render_state(s32, s32), draw_rect(const f32 *, const u8 *), draw_sprite(u32, const f32 *, const u8 *);
extern void set_vertices(const f32 *, const u8 *, const u8 *, const u8 *, const u8 *), draw_vertices(s32, const void *, s32);
extern void draw_quad(u32, const u8 *, f32, f32, f32, f32, f32, f32, f32, f32), weapon_icon(u32, u32, const f32 *, f32);
extern void font_flush(void), font_back(s32, s32), font_centre(f32), font_rjwrap(f32), font_orient(s32), font_prop(s32);
extern void font_style(s32), font_edge(s32), font_dropcolour(const u8 *), font_colour(const u8 *);
extern void font_print(f32, f32, const u16 *), font_bottom(f32, f32, const u16 *), ascii_to_gxt(const char *, u16 *);
extern void font_wrap(f32), font_shadow(s32), font_justify(s32), sound(u32, s32, f32, f32);
extern s32 font_lines(f32, f32, const u16 *), number(const char *, u32, s32), weapon_stat(s32), members(u32), coop(void);
extern f32 font_width(const u16 *, s32, s32), stat_value(s32), floor_(f32);
extern const u16 *text_(u32, const char *);
extern s32 stats_button(u32, u32), task_type(u32);
extern u32 active_task(u32);

#define U8(a) (*(u8 *)(a))
#define U16(a) (*(u16 *)(a))
#define S16(a) (*(s16 *)(a))
#define S32(a) (*(s32 *)(a))
#define U32(a) (*(u32 *)(a))
#define F32(a) (*(f32 *)(a))
#define SCREEN_W ((f32)S32(0xb89280))
#define SCREEN_H ((f32)S32(0xb89284))
#define FOCUS U8(0xa78a00)                              /* CWorld::PlayerInFocus */
#define PLAYER(i) (0xa786d8 + (i) * 0x194)              /* CWorld::Players: +0 ped */
#define SCORE(i) S32(PLAYER(i) + 0xbc)                  /* the money that is shown */
/* CStats::GetFatAndMuscleModifier(9), highest health: 176 * stat / 1000 on the PS2, 220 * stat / 1000 here (0x378770), so a
   new game has 100 there and 125 here. The PS2's HUD counts in the PS2's health: both values are brought to its scale. The top
   is read from the game: with the patch ps2health it is 176 and nothing is scaled. */
#define HEALTH_SCALE (176.f / F32(0x378770))
#define MAXHEALTH(i) ((s32)(F32(U32(PLAYER(i)) + 0x544) * HEALTH_SCALE))
#define MAXARMOUR(i) U8(PLAYER(i) + 0x150)
#define NOW U32(0xa77df0)
#define TICK (NOW * 3 / 100)                            /* the PS2 counts pictures, 30 in a second */
#define FLASH S32(0xa9e8c8)                             /* CHud::m_ItemToFlash */
#define SLOT(ped) ((ped) + *(s8 *)((ped) + 0x718) * 0x1c + 0x5a0)      /* weapon in hand: type, state, clip, total */
enum { FL_ARMOUR = 3, FL_HEALTH = 4, FL_BREATH = 10 };
enum { RED, GREEN, BLUE, LIGHTBLUE, GREY, BLACK, GOLD };

static f32 K(void) { return SCREEN_H * (4.f / 3.f) / 640.f; }
static f32 L(f32 x) { return x * K(); }
static f32 C(f32 x) { return SCREEN_W * .5f + (x - 320.f) * K(); }
static f32 R(f32 x) { return SCREEN_W - (640.f - x) * K(); }
static f32 W(f32 x) { return x * SCREEN_W / 640.f; }        /* the whole width, as the PS2 on a wide screen */
static f32 Y(f32 y) { return y * SCREEN_H / 448.f; }

static void rgba(u8 *c, s32 r, s32 g, s32 b, s32 a) { c[0] = r; c[1] = g; c[2] = b; c[3] = a; }
/* the PS2's CHudColours (0x581770): the PS3 has more entries, so its numbers are others */
static void hud_colour(u8 *c, s32 i, s32 a) {
    static const u8 t[9][3] = {{180, 25, 29}, {54, 104, 44}, {50, 60, 127}, {172, 203, 241}, {225, 225, 225}, {0, 0, 0}, {144, 98, 16},
                               {168, 110, 252}, {150, 150, 150}};
    rgba(c, t[i][0], t[i][1], t[i][2], a);
}
static void colour(s32 i, s32 a) { u8 c[4]; hud_colour(c, i, a); font_colour(c); }
static void black(s32 a) { u8 c[4]; rgba(c, 0, 0, 0, a); font_dropcolour(c); }
static void scale(f32 x, f32 y) { F32(0xbcb654) = x * K(); F32(0xbcb658) = Y(y); }

/* 0x2a90b0: while the player's health was never raised, what lies below the bar moves up */
static f32 up(s32 player, f32 n, f32 y) { return !U32(PLAYER(player)) || MAXHEALTH(player) < 101 ? y - n : y; }

typedef f32 side(f32);                                  /* the edge that a thing hangs on: L or R */
static void box(side *X, f32 l, f32 t, f32 r, f32 b, s32 cr, s32 cg, s32 cb, s32 a) {
    f32 p[4]; u8 c[4];
    p[0] = X(l); p[1] = Y(b); p[2] = X(r); p[3] = Y(t);
    rgba(c, cr, cg, cb, a);
    render_state(0xc, 1);
    draw_rect(p, c);
    render_state(0xc, 1);
}

/* 0x2b0b00: the full part, the empty part in half the colour, the last "more" points of the full part in colour 2, and the
   border: four black boxes of 2 */
static void bar_(side *X, f32 x, f32 y, s32 w, s32 h, f32 percent, const u8 *c, s32 more, const u8 *c2) {
    f32 end; s32 a = c[3];
    if (percent < 0.f) percent = 0.f;
    end = x + w * (percent / 100.f);
    if (end > x + w) end = x + w;
    font_flush();
    render_state(1, 0);
    render_state(7, 1);
    box(X, x, y, end, y + h, c[0], c[1], c[2], a);
    box(X, end, y, x + w, y + h, c[0] >> 1, c[1] >> 1, c[2] >> 1, a);
    if (more & 255) {
        f32 from = end - more;
        box(X, from < x - 1.f ? x - 1.f : from, y, end, y + h, c2[0], c2[1], c2[2], a);
        return;                                         /* the one bar with such a part is drawn without a border */
    }
    box(X, x, y, x + w, y + 2.f, 0, 0, 0, a);
    box(X, x, y + h - 2.f, x + w, y + h, 0, 0, 0, a);
    box(X, x, y, x + 2.f, y + h, 0, 0, 0, a);
    box(X, x + w - 2.f, y, x + w, y + h, 0, 0, 0, a);
}
static void bar(f32 x, f32 y, s32 w, s32 h, f32 percent, s32 col, s32 a) {
    u8 c[4];
    hud_colour(c, col, a);
    bar_(R, x, y, w, h, percent, c, 0, c);
}

static void armour_bar(s32 player, s32 x, s32 y, s32 a) {              /* 0x2a97e0 */
    f32 v;
    if (FLASH == FL_ARMOUR && !(TICK & 8)) return;
    v = F32(U32(PLAYER(player)) + 0x548);
    if (v > 1.f) bar(x, y, 62, 9, 100.f * v / MAXARMOUR(player), GREY, a);
}

static void breath_bar(s32 player, s32 x, s32 y, s32 a) {              /* 0x2a9940 */
    if (FLASH == FL_BREATH && !(TICK & 8)) return;
    bar(x, y, 62, 9, 100.f * (F32(U32(U32(PLAYER(player)) + 0x440) + 0x44) / stat_modifier(8)), LIGHTBLUE, a);
}

static void health_bar(s32 player, s32 x, s32 y, s32 a) {              /* 0x2a9a60 */
    s32 on = TICK & 8, w;
    f32 v = F32(U32(PLAYER(player)) + 0x540) * HEALTH_SCALE;
    if (FLASH == FL_HEALTH && !on) return;
    if ((s16)(s32)v < 10 && !on) return;
    w = (s32)(109.f * MAXHEALTH(player) / 176.f);
    bar(x + (109 - w), y, w, 9, 100.f * v / MAXHEALTH(player), RED, a);
}

static void icon(u32 widget, u32 ped, s32 x, s32 y, s32 a) {           /* 0x2a9d20: 47 wide, 54.13 high */
    f32 p[4];
    font_flush();
    p[0] = R(x); p[1] = Y(y + 54.133333f); p[2] = R(x + 47.f); p[3] = Y(y);
    weapon_icon(widget, ped, p, a);
}

static void ammo(u32 ped, s32 x, s32 y, s32 a) {                       /* 0x2a9f50 */
    char s[32]; u16 g[32]; u8 c[4];
    u32 w = SLOT(ped);
    s32 type = S32(w), clip = S32(w + 8), total = S32(w + 12), size, left;
    if (total - clip >= 9999 || menu_mode()) return;
    if (!type || type == 40 || (type >= 10 && type < 16) || type == 46) return;
    if (S32(weapon_info(type, 1)) == 5 || S32(weapon_info(type, 1) + 0x14) < 2) return;
    size = *(s16 *)(weapon_info(type, weapon_skill(ped)) + 0x20);
    if (size < 2 || size >= 1000) {
        sprintf_(s, "%d", total);
    } else if (type == 37) {
        left = (total - clip) / 10;
        sprintf_(s, "%d-%d", left < 10000 ? left : 9999, clip / 10);
    } else {
        left = total - clip;
        sprintf_(s, "%d-%d", left < 10000 ? left : 9999, clip);
    }
    ascii_to_gxt(s, g);
    font_back(0, 0);
    font_style(6);                                      /* the PS2's 1 */
    scale(.3f, .65333333f);
    font_orient(0);
    font_centre(SCREEN_W);
    font_prop(1);
    font_edge(1);
    black(a);
    hud_colour(c, LIGHTBLUE, a);
    font_colour(c);
    font_print(R(x), Y(y), g);
    font_edge(0);
}

static void big(s32 a) {                                /* the clock's and the money's letters */
    font_prop(0);
    font_back(0, 0);
    font_style(5);                                      /* the PS2's 3 */
    scale(.55f, 1.0266667f);
    font_orient(2);
    font_rjwrap(0.f);
    font_edge(2);
    black(a);
}

static void clock_money(s32 a) {
    char s[32]; u16 g[32];
    s32 money = SCORE(FOCUS);
    big(a);
    sprintf_(s, "%02d:%02d", U8(0xa5fc9a), U8(0xa5fc9b));
    ascii_to_gxt(s, g);
    colour(GREY, a);
    font_print(R(608.f), Y(20.533333f), g);
    big(a);
    colour(money < 0 ? RED : GREEN, a);
    if (money < 0) sprintf_(s, "-$%07d", -money);
    else sprintf_(s, "$%08d", money);
    ascii_to_gxt(s, g);
    font_print(R(608.f), Y(up(FOCUS, 12.f, 83.066667f)), g);
    font_edge(0);
}

static void stars(u32 widget, s32 a) {                                 /* 0x2aa2d0 */
    static const u16 star[2] = {']', 0};
    u32 w = player_wanted(-1);
    s32 level = S32(w + 0x2c), before = S32(w + 0x30), same = S32(widget + 0x90) == level, i;
    f32 x = 611.f, y = up(FOCUS, 12.f, 106.4f);
    u8 c[4];
    S32(widget + 0x90) = level;
    if (!((level > 0 && same) || before > 0)) return;
    font_back(0, 0);
    font_orient(2);
    font_rjwrap(0.f);
    font_prop(1);
    font_style(4);                                      /* the star is in the other font's page here */
    for (i = 0; i < 6; i++, x -= 18.f) {
        font_edge(1);
        black(a);
        scale(.56466667f, 1.0540444f);
        if (i < level && (S32(w + 0xc) + 2000u < NOW || TICK & 4)) {
            colour(GOLD, a);
        } else if (i < before && TICK & 4) {
            rgba(c, 115, 78, 12, a);                    /* 0.8 of the gold */
            font_colour(c);
        } else if (i >= level) {
            font_edge(0);
            rgba(c, 0, 0, 0, (s32)(.7f * a));
            font_colour(c);
            scale(.6776f, 1.2648533f);
            font_print(R(x - 2.f * .6776f), Y(y - 2.f), star);
            font_flush();
            continue;
        } else continue;
        font_print(R(x - 2.f * .56466667f), Y(y), star);              /* this star is 33 wide, the PS2's 35 */
        font_flush();
    }
    font_edge(0);
}

static s32 under_water(u32 ped) {
    u32 v = U32(ped + 0x58c);
    return in_water(U32(ped + 0x43c)) || (U32(ped + 0x480) >> 23 & 1 && v && U32(v + 0x40) >> 23 & 1 && U8(v + 0x42b) >> 1 & 1);
}
static s32 short_breath(u32 ped) { return F32(U32(ped + 0x440) + 0x44) < stat_modifier(8); }

void player_info(u32 widget) {                          /* CWidgetPlayerInfo::Draw; 0x2ab300 */
    s32 a = U8(widget + 0x4c), one = 0, two = 0, f = FOCUS;
    u32 ped = U32(PLAYER(f)), ped2 = U32(PLAYER(1));
    if (!U8(0xa9ba19) || !U8(0x92614f) || !ped) return;
    font_flush();                                       /* the stock Draw turns the shader flag for colours x 1.5 on here. The PS2 */
    gamma_set(0);                                       /* has none, and it made the ammunition's light blue white */
    clock_money(a);
    if (U8(widget + 0xb4)) { font_flush(); return; }    /* at the betting shop: only these two */
    health_bar(f, 499, (s32)up(f, 10.f, 71.866667f), a);
    if (ped2) health_bar(1, 499, (s32)up(1, 12.f, up(f, 12.f, 181.06667f)), a);
    armour_bar(f, 546, (s32)up(f, 3.f, 44.8f), a);
    if (ped2) armour_bar(1, 546, (s32)up(1, 12.f, up(f, 12.f, 153.06667f)), a);
    if (under_water(ped) || (short_breath(ped) && NOW < U32(widget + 0x94) + 500)) { one = 1; U32(widget + 0x94) = NOW; }
    if (ped2 && (under_water(ped2) || short_breath(ped2))) { two = 1; U32(widget + 0x94) = NOW; }
    if (one) breath_bar(f, 546, (s32)up(f, 6.f, 57.866667f), a);
    if (two) breath_bar(1, 546, (s32)up(1, 12.f, up(f, 12.f, 167.06667f)), a);
    icon(widget, ped, 497, 18, a);
    if (ped2) icon(widget, ped2, 497, (s32)up(f, 12.f, 128.8f), a);
    ammo(ped, 520, 58, a);
    if (ped2) ammo(ped2, 520, (s32)up(f, 12.f, 168.93333f), a);
    stars(widget, a);
    font_flush();
}

/* ---- radar: the map is 94 x 76 round (87, 382), as in the PS2's 0x26ae00 ---- */
#define RADAR U32(0x7896a8)

void radar_place(void) {
    u32 w = RADAR;
    if (!w) return;
    F32(w + 0x20) = L(40.f); F32(w + 0x28) = L(134.f);
    F32(w + 0x24) = Y(420.f); F32(w + 0x2c) = Y(344.f);
}

static void lbox(f32 l, f32 t, f32 r, f32 b, s32 g, s32 a) {
    f32 p[4]; u8 c[4];
    p[0] = L(l); p[1] = Y(b); p[2] = L(r); p[3] = Y(t);
    rgba(c, g, g, g, a);
    render_state(0xc, 1);
    draw_rect(p, c);
    render_state(0xc, 1);
}

static void disc(f32 l, f32 t, s32 a) {                 /* a quarter of the ring; the middle is (87, 382) */
    f32 p[4]; u8 c[4];
    p[0] = L(l); p[1] = Y(382.f); p[2] = L(87.f); p[3] = Y(t);
    rgba(c, 0, 0, 0, a);
    render_state(0xc, 1);
    draw_sprite(0xa9e934, p, c);
}

void radar_over(void) {                                 /* 0x2ac820..0x2acd64 */
    s32 a = U8(0xa9bb21) == 5 ? 255 : U8(RADAR + 0x4c), kind = 0, i;
    u32 v = player_vehicle(-1, 0), ped = player_ped(-1), m;
    f32 q[4][2], t, z, h;
    u8 c[4];
    if (v && *(s16 *)(v + 0x22) != 539) kind = S32(v + 0x5a0);
    if (kind == 4) {                                    /* plane: the ground's line, turned with it */
        m = U32(v + 0x14);
        t = -atan2_(-F32(m + 8), F32(m + 0x28)) - .78539816f;
        for (i = 0; i < 4; i++) {
            q[i][0] = L(87.f + 76.f * sine(t + 1.5707963f * i, 0));
            q[i][1] = Y(382.f + 58.f * sine(t + 1.5707963f * i, 1));
        }
        rgba(c, 255, 255, 255, a);
        draw_quad(0xa9e938, c, q[1][0], q[1][1], q[0][0], q[0][1], q[2][0], q[2][1], q[3][0], q[3][1]);
    }
    if (kind == 4 || kind == 3 || (ped && S32(SLOT(ped)) == 46)) {     /* height: up to 200, above it up to 950 */
        u32 e = v ? v : ped;
        render_state(1, 0);
        lbox(20.f, 344.f, 30.f, 420.f, 10, 100 * a / 255);
        m = U32(e + 0x14);
        z = F32((m ? m + 0x30 : e + 4) + 8);
        h = 76.f * (z / (z <= 200.f ? 200.f : 950.f));
        if (h > 76.f) h = 76.f;
        lbox(15.f, 420.f - h, 35.f, 422.f - h, 200, 200 * a / 255);
    }
    disc(36.f, 340.f, a);
    disc(138.f, 340.f, a);
    disc(36.f, 424.f, a);
    disc(138.f, 424.f, a);
}

/* ---- names: the game has set colour, letters and fading; the PS2's size and place ---- */
void vehicle_name(const u16 *s) {                       /* 0x2ad460 */
    scale(1.f, 1.4f);
    font_edge(2);
    font_rjwrap(0.f);
    font_print(R(608.f), Y(344.f), s);
}
void area_name(const u16 *s) {                          /* 0x2acda0 */
    font_flush();                                       /* letters are drawn later; the game's shader flag (x 1.5) */
    gamma_set(0);                                       /* would turn the light blue white */
    scale(1.2f, 1.7733333f);
    font_rjwrap(R(180.f));
    font_bottom(R(608.f), Y(420.f), s);
    font_flush();
    gamma_set(1);
}

/* ---- mission clock and counters (0x2ad960) ---- */
#define CLOCK 0xa77e38                                  /* +4 name, +0xe text, +0x38 on */
#define COUNTER(i) (0xa77e78 + (i) * 0x44)              /* +8 name, +0x12 kind (1 = bar), +0x14 text, +0x3e on, +0x3f flash, +0x40 colour */
#define GXT 0xb8d108
#define HELP U32(0x7896ac)
/* our own values lie in the second message of the help widget's queue, behind its empty text: the queue has one message now */
typedef struct { u32 last[5], start[5]; s32 forever, quick; u32 width; } Own;
#define OWN ((Own *)(HELP + 0x42c))

/* the PS2 counts to 50 from the first picture, and meanwhile shows the line only while bit 2 of the picture's number is set */
static s32 seen(s32 i, s32 flash) {
    Own *o = OWN; u32 now = TICK;
    if (!HELP) return 1;
    if (now - o->last[i] > 5) o->start[i] = flash ? now : now - 50;
    o->last[i] = now;
    return now & 4 || now - o->start[i] >= 49;
}

static void line(f32 x, f32 y, const char *s, s32 key) {
    u16 g[64];
    if (key) { font_print(R(x), Y(y), text_(GXT, s)); return; }
    ascii_to_gxt(s, g);
    font_print(R(x), Y(y), g);
}

void mission_timers(u32 widget) {                       /* CWidgetMissionTimers::Draw */
    s32 a = U8(widget + 0x4c), f = FOCUS, i;
    f32 low = U32(PLAYER(1)) ? 72.f : 0.f, y = up(1, 12.f, up(f, 12.f, 138.13333f)) + low, first = y;
    u8 c[4];
    if (!a) return;
    font_prop(1);
    font_back(0, 0);
    scale(.5f, 1.f);
    font_orient(2);
    font_rjwrap(0.f);
    font_style(2);
    font_wrap(SCREEN_W);
    font_edge(2);
    black(a);
    if (U8(CLOCK + 0x38)) {
        first = up(1, 12.f, up(f, 12.f, 156.8f)) + low;
        if (seen(4, 1)) {
            colour(GREY, a);
            line(608.f, y, (char *)CLOCK + 0xe, 0);
            if (U8(CLOCK + 4)) line(518.f, y, (char *)CLOCK + 4, 1);
        }
    }
    for (i = 0; i < 4; i++) {
        u32 n = COUNTER(i);
        if (U8(n + 0x3e) != 1 || !seen(i, U8(n + 0x3f) == 1)) continue;
        y = first + 18.666667f * i;
        hud_colour(c, U8(n + 0x40) < 9 ? U8(n + 0x40) : LIGHTBLUE, a);
        font_colour(c);
        if (U16(n + 0x12) != 1) line(608.f, y, (char *)n + 0x14, 0);
        else bar_(R, 547.f, 6.f + y, 61, 9, 100.f * ((s16)number((char *)n + 0x14, 0, 10) / 100.f), c, 0, c);
        if (U8(n + 8)) line(518.f, y, (char *)n + 8, 1);
    }
    font_edge(0);
}

/* ---- a rampage's clock and kills (CDarkel::DrawMessages, 0x2d14d0..0x2d16f8): the letters of the mission clock, no names ---- */
#define RAMPAGE_KILLS S32(0x8ad800)
#define RAMPAGE_TIME S32(0x8ad804)
#define RAMPAGE_START U32(0x8ad80c)
void rampage(void) {
    s32 f = FOCUS, n = RAMPAGE_KILLS;
    f32 low = U32(PLAYER(1)) ? 72.f : 0.f, y = up(1, 12.f, up(f, 12.f, 138.13333f)) + low, y2 = up(1, 12.f, up(f, 12.f, 156.8f)) + low;
    u32 left; char s[16];
    font_flush();                                       /* the game's shader flag (x 1.5) is on here */
    gamma_set(0);
    font_prop(1);
    font_back(0, 0);
    scale(.5f, 1.f);
    font_orient(2);
    font_rjwrap(0.f);
    font_style(2);
    font_wrap(SCREEN_W);
    font_edge(2);
    black(255);
    colour(GREY, 255);
    if (RAMPAGE_TIME >= 0) {
        left = RAMPAGE_TIME - (NOW - RAMPAGE_START);
        sprintf_(s, "%d:%02d", left / 60000, left % 60000 / 1000);
        if (left > 4000 || U32(0xa77e28) & 1) line(608.f, y, s, 0);      /* the last four seconds: every second picture */
    }
    sprintf_(s, "%d", n < 0 ? 0 : n);
    line(608.f, y2, s, 0);
    font_edge(0);
    font_flush();
    gamma_set(1);
}

/* ---- the box with CJ's stats (0x2abb00): it stands in the radar's place ---- */
/* CPad::GetDisplayVitalStats 0x24a8c0: at once, but not while CJ aims (task 1017, the first of the second kind) or 1022 */
s32 stats_on(u32 pad, u32 ped) {
    u32 tasks, t;
    if (!(stats_button(pad, ped) & 255) || player_vehicle(-1, 0)) return 0;
    if (!ped) return 1;
    tasks = U32(ped + 0x43c) + 4;
    if ((t = U32(tasks + 5 * 4)) && task_type(t) == 1017) return 0;
    return !((t = active_task(tasks)) && task_type(t) == 1022);
}

static void stat_row(s32 y, const char *key, f32 percent, s32 a) {
    u8 c[4];
    font_print(L(50.f), Y(y), text_(GXT, key));
    rgba(c, 200, 200, 200, a);
    bar_(L, 130.f, y + 5, 70, 10, percent, c, 0, c);
}

void vital_stats(void) {                          /* CWidgetVitalStats::Draw */
    s32 a = 255, type, swim, y;                         /* at once, as the PS2: no fading over the radar */
    u32 ped = player_ped(-1);
    f32 top;
    char s[16];
    u8 c[4];
    if (!U8(0xa9e8c4) || !ped) return;
    type = S32(SLOT(ped));
    if (type == 32) type = 28;
    swim = in_water(U32(U32(PLAYER(FOCUS)) + 0x43c));
    if (swim || (type >= 22 && type < 33)) { y = 313; top = 298.66666f; } else { y = 328; top = 313.66666f; }
    font_flush();
    box(L, 40.f, top, 210.f, 425.66666f, 0, 0, 0, 190 * a / 255);
    font_back(0, 0);
    font_prop(1);
    font_rjwrap(0.f);
    font_wrap(L(210.f));
    font_orient(1);
    font_style(0);
    font_edge(2);
    rgba(c, 225, 225, 225, a);
    font_colour(c);
    black(a);
    scale(1.f, 1.4f);
    font_print(L(50.f), Y(top - 16.f), text_(GXT, "FEH_STA"));
    font_flush();
    font_style(1);
    font_edge(0);
    font_wrap(SCREEN_W);
    scale(.35f, .9f);
    font_colour(c);
    stat_row(y, "STAT068", 100.f * (stat_value(64) / 1000.f), a);
    y += 15;
    if (swim) {
        stat_row(y, "STAT225", 100.f * (stat_value(225) / 1000.f), a);
        y += 15;
    } else if (type >= 22 && type < 33) {               /* the weapon's skill goes in steps of a tenth */
        s32 id = weapon_stat(type);
        f32 step = F32(0xa71f44 + (id - 69) * 4), full = F32(0xa71fcc + (id - 69) * 4) * step, v = stat_value(id), part = 1.f;
        if (v <= 999.f) part = floor_((v + .1f * step) / full) * (full / 1000.f);
        stat_row(y, "CURWSKL", 100.f * part, a);
        y += 15;
    }
    stat_row(y, "STAT022", 100.f * (stat_value(22) / 1000.f), a);
    stat_row(y + 15, "STAT023", 100.f * (stat_value(23) / 1000.f), a);
    stat_row(y + 30, "STAT021", 100.f * (stat_value(21) / 1000.f), a);
    stat_row(y + 45, "STAT025", 100.f * (stat_value(25) / 1000.f), a);
    font_style(3);
    font_orient(2);
    scale(.7f, .7f);
    font_edge(1);
    rgba(c, 200, 200, 200, a);
    font_colour(c);
    black(a);
    sprintf_(s, "DAY_%d", U8(0xa5fc9e));
    font_print(L(200.f), Y(y + 63), text_(GXT, s));
    font_flush();
    font_edge(0);
}

/* ---- help texts (0x2a9170, 0x2a9330, 0x2ade60). The PS3 queues ten messages, the PS2 has one: a new one takes its place.
   The game's own questions ("is a help text shown", "is this text shown") and the "player did it" flags read the queue's first
   entry, so the message stays there. ---- */
#define STATE(w) S32((w) + 0x9c)                        /* 0 off, 1 shown, 2 coming, 3 going; the PS3's own field */
#define TIME(w) S32((w) + 0x98)
#define FADE(w) S32((w) + 0x90)
#define SHOWN(w) F32((w) + 0x3d8)                       /* seconds */
#define STAT(w) U16((w) + 0x3dc)
#define RATE(w) F32((w) + 0x3e0)
#define MOST(w) F32((w) + 0x3e4)
#define FLAG(w) U32((w) + 0x3e8)
#define BIG(i) U16(0xa9e0b8 + (i) * 0x100)
#define GARAGE U8(0x8b1438)
#define WIDE U8(0xa5eafb)

static void put(u32 w, const u16 *s) {
    u16 *d = (u16 *)(w + 0xb8);
    s32 i = 0;
    while (i < 399 && s[i]) { d[i] = s[i]; i++; }
    d[i] = 0;
    TIME(w) = FADE(w) = 0;
}

void help_clear(u32 w) {                                /* the PS2's SetHelpMessage(NULL) */
    s32 i;
    for (i = 0; i < 10; i++) U16(w + 0xb8 + i * 0x334) = 0;
    STATE(w) = TIME(w) = FADE(w) = 0;
    STAT(w) = 0;
    SHOWN(w) = RATE(w) = MOST(w) = 0.f;
    FLAG(w) = 0;
}

void help_set(u32 w, const u16 *s, s32 quick, s32 forever, u32 flag, const char *key) {
    const u16 *d = (const u16 *)(w + 0xb8);
    s32 i = 0;
    if (BIG(4) || GARAGE || U8(0xa4e89b)) return;
    while (i < 399 && s[i] && s[i] == d[i]) i++;
    if (s[0] && s[i] == d[i] && !STAT(w)) return;       /* already there: the PS3 asks again and again */
    /* the phone rings again and again; the box of a machine or a table is asked for once and must not go for it. By the text's
       name (ANSHID...): help_scripts.py gives it the PS2's timed command, without the PS3's flag 128 */
    if (key && key[0] == 'A' && key[1] == 'N' && key[2] == 'S' && key[3] == 'H' && d[0] && STATE(w) == 1 && OWN->forever) return;
    put(w, s);
    STAT(w) = 0;
    FLAG(w) = flag;
    SHOWN(w) = 9.f;                                     /* only the PS3's messages with a flag use it */
    OWN->quick = quick & 255;
    OWN->forever = (forever & 255) && !flag;
    STATE(w) = OWN->forever;
}

void help_stat(u32 w, const u16 *s, s32 stat, f32 rate, f32 most) {
    if (BIG(4) || GARAGE || U8(0xa4e89c)) return;
    if (STATE(w)) { help_clear(w); return; }            /* the PS2 empties the text on the screen and shows nothing */
    put(w, s);
    STAT(w) = stat;
    RATE(w) = rate;
    MOST(w) = (u16)(s32)most;
    FLAG(w) = 0;
    OWN->quick = OWN->forever = STATE(w) = 0;
}

/* SET_HELP_MESSAGE_BOX_SIZE, which the PS3 has switched off: 200 unless a script has set it (0x57 marks a value of ours) */
void help_size(s32 wide) { if (HELP) OWN->width = 0x57000000 | (u16)wide; }
static f32 help_wrap(void) {
    u32 v = OWN->width;
    return v >> 24 != 0x57 || (u16)v == 200 ? 230.f : 34.f + (u16)v - 4.f;
}

static void help_letters(f32 wrap) {
    font_orient(1);
    font_justify(0);
    font_wrap(L(wrap));
    font_style(1);
    font_back(0, 0);
    font_shadow(0);
    font_prop(1);
    scale(.52f, 1.0266667f);                            /* .35 in PCSX2 is its widescreen patch */
}
/* the text's box: 4 round it (0x2a7720) and 1 more (0x2a6e20); a line is 18 high */
static void help_box(const u16 *s, f32 x, f32 y, f32 wrap, s32 a) {
    s32 n = font_lines(L(x), Y(y), s);
    font_flush();
    box(L, x - 5.f, y - 5.f, wrap + 5.f, y + n * 18.f * 1.0266667f + 5.f, 0, 0, 0, a);
}

void help_draw(u32 w) {
    const u16 *s = (const u16 *)(w + 0xb8), *name;
    s32 dt = (s32)(1000.f * (F32(0xa77e1c) / 50.f)), a = 200, plus, extra;
    f32 y = 26.133333f, x, v, wide;
    char key[16];
    u8 c[4], c2[4];
    if (!s[0]) { STATE(w) = 0; return; }
    if (!STATE(w)) {
        STATE(w) = 2;
        TIME(w) = FADE(w) = 0;
        help_letters(230.f);
        if (!FLAG(w)) SHOWN(w) = font_lines(L(34.f), Y(y), s) + 3;
        sound(0xa5b7b8, 0x20, 0.f, 1.f);
    }
    switch (STATE(w)) {
    case 2:
        if (!WIDE) {
            *(volatile s32 *)(w + 0x90) = FADE(w) + dt * 2;    /* read again: no "add." (64-bit flags) */
            if (*(volatile s32 *)(w + 0x90) > 0) { FADE(w) = 0; STATE(w) = 1; }
            a = 200.f * (FADE(w) / 1000.f);
        }
        break;
    case 1:
        FADE(w) = 600;
        if (!OWN->forever && (TIME(w) > 1000.f * SHOWN(w) || (OWN->quick && TIME(w) > 3000))) STATE(w) = 3;
        break;
    case 3:
        *(volatile s32 *)(w + 0x90) = FADE(w) - dt * 2;
        if (*(volatile s32 *)(w + 0x90) < 0 || WIDE) { help_clear(w); return; }
        a = 200.f * (FADE(w) / 1000.f);
        break;
    }
    TIME(w) += dt;
    F32(0xbcb670) = a;                                  /* CFont::SetAlphaFade */
    if (!STAT(w)) {
        if (!BIG(0) && !BIG(4) && !GARAGE) {
            f32 wrap = help_wrap();
            help_letters(wrap);
            if (WIDE && SCREEN_H > SCREEN_W * .5625f) y += .6f * 56.f;     /* below the black bar, if there is one */
            help_box(s, 34.f, y, wrap, a);
            colour(GREY, 255);
            font_print(L(34.f), Y(y), s);
            font_flush();
        }
    } else if (!WIDE) {
        sprintf_(key, "STAT%03d", STAT(w));
        name = text_(GXT, key);
        help_letters(230.f);
        wide = font_width(name, 1, 0) / K();
        x = 10.f + (34.f + wide);
        help_letters(75.f + x);
        help_box(name, 34.f, y, 75.f + x, a);
        colour(GREY, 255);
        font_print(L(34.f), Y(y), name);
        v = STAT(w) == 336 ? members(0xb7acc0 + S32(U32(player_ped(-1) + 0x440) + 0x38) * 0x2d4) : stat_value(STAT(w));
        plus = s[0] == '+';
        hud_colour(c, GREY, a);
        hud_colour(c2, plus ? GREEN : RED, a);
        v = 100.f * (v / MOST(w));
        if (!(v > 2.f)) v = 2.f;
        wide = 100.f * (RATE(w) / MOST(w));
        extra = wide > 3.f ? wide : 3.f;
        bar_(L, x, 26.133333f + 3.f, 62, 12, v, c, extra, c2);
        help_letters(75.f + x);
        help_box(s, 65.f + x, y, 75.f + x, a);
        colour(GREY, 255);
        font_print(L(65.f + x), Y(y), s);
        font_flush();
    }
    F32(0xbcb670) = 255.f;
}

/* ---- subtitles (0x2aed80) ---- */
void subtitles(void) {
    u16 *s = (u16 *)0xa9dd98;
    u8 c[4];
    if (!s[0] || (BIG(2) && !coop())) return;
    if (S32(0xa9e8dc)) S32(0xa9e8dc) = 3;
    if (S32(0xa9e8c0)) S32(0xa9e8c0) = 3;
    font_back(0, 0);
    font_orient(0);
    font_prop(1);
    font_style(1);
    font_edge(0);
    rgba(c, 225, 225, 225, 255);
    font_colour(c);
    font_shadow(2);
    black(255);
    if (WIDE) {
        U8(0x7bd948) = 1;
        if (S32(0x7e56d0) || !U8(0xa4e89b)) {
            font_centre(W(580.f));
            scale(.58f, 1.2f);
            font_print(W(320.f), Y(368.f), s);
        }
    } else {
        if (U8(0x7bd948)) s[0] = 0;
        U8(0x7bd948) = 0;
        scale(.58f, 1.22f);
        if (U8(0x923dd7)) {
            font_centre(W(U16(0x923dda)));
            font_print(W(U16(0x923dd8)), Y(341.f), s);
        } else if (U8(0xa9e8c4)) {                      /* CJ's stats are open */
            scale(.464f, 1.22f);
            font_centre(W(371.2f));
            font_print(W(420.f), Y(341.f), s);
        } else {
            font_centre(W(464.f));
            font_print(W(380.f), Y(341.f), s);
        }
    }
    font_shadow(0);
}

/* ---- big messages: PRINT_BIG and its kin (0x2af020, 0x2af430, 0x2af690, 0x2afc10), here 0x39f3b8, 0x39f028, 0x39f9c0, 0x3a2ce0.
   The same three arrays as on the PS2: time shown, a place that only counts the time, fading. The PS3 counts that place up to its
   own screen's width, so its messages stay longer; its letters and places are others too. */
#define SHOWN(i) F32(0xa9dd20 + (i) * 4)
#define SLIDE(i) F32(0xa9dd40 + (i) * 4)
#define FADE(i) F32(0xa9dd60 + (i) * 4)
#define STEP F32(0xa77e1c)                              /* CTimer::ms_fTimeStep, 1 = 1/50 s */
#define MSECS ((f32)(u32)(1000.f * (STEP / 50.f)))
#define TEXT(i) ((const u16 *)0xa9e0b8 + (i) * 0x80)

static s32 plain(void) {
    s32 was = (U32(0x7d9938) >> 26) & 1;
    font_flush();
    gamma_set(0);
    return was;
}
static void normal(s32 was) { font_flush(); gamma_set(was); }

static void letters(f32 w, f32 h, f32 wrap, s32 style, s32 edge, s32 col, s32 a) {
    font_back(0, 0);
    scale(w, h);
    font_prop(1);
    font_justify(0);
    font_orient(0);
    if (wrap > 0.f) font_centre(L(wrap));
    font_style(style);
    font_edge(edge);
    black(a);
    colour(col, a);
}

void big_passed(void) {                                 /* 0x2af020 */
    s32 was;
    if (!BIG(0)) { SHOWN(0) = 0.f; return; }
    if (SHOWN(0) == 0.f) {
        FADE(0) = 0.f; SLIDE(0) = -60.f; SHOWN(0) = 1.f;
        F32(0xa9e960) = 214.66667f;
        if (BIG(3) || BIG(5)) F32(0xa9e960) = 229.66667f;
        else if (!BIG(2)) {
            letters(1.3f, 1.68f, 590.f, 3, 2, GOLD, 0);
            if ((s16)font_lines(C(320.f), Y(214.66667f), TEXT(0)) > 1) F32(0xa9e960) = 199.66667f;
        }
        return;
    }
    was = plain();
    letters(1.3f, 1.68f, 590.f, 3, 2, GOLD, (s32)FADE(0));
    if (SLIDE(0) < 620.f) {
        SLIDE(0) += .3f * MSECS;
        FADE(0) += .3f * MSECS;
        if (FADE(0) > 255.f) FADE(0) = 255.f;
    } else {
        SHOWN(0) += STEP;
        if (SHOWN(0) >= 120.f) { SHOWN(0) = 120.f; FADE(0) -= .3f * MSECS; }
        if (FADE(0) <= 0.f) { FADE(0) = 0.f; BIG(0) = 0; }
    }
    font_print(C(320.f), Y(F32(0xa9e960)), TEXT(0));
    normal(was);
}

void big_wasted(void) {                                 /* 0x2af430 */
    s32 was;
    if (!BIG(2)) { SHOWN(2) = 0.f; return; }
    if (SHOWN(2) == 0.f) {
        FADE(2) = 0.f; SHOWN(2) = 1.f;
        if (S32(0xa9e8dc)) S32(0xa9e8dc) = 0;
        if (S32(0xa9e8c0)) S32(0xa9e8c0) = 0;
        return;
    }
    FADE(2) += .4f * MSECS;
    if (FADE(2) > 255.f) FADE(2) = 255.f;
    was = plain();
    letters(2.1f, 1.96f, 0.f, 0, 3, GREY, (s32)FADE(2));
    font_bottom(C(320.f), Y(196.f), TEXT(2));
    normal(was);
}

void big_words(u32 when) {                              /* 0x2af690: before or after the screen's fading */
    s32 was, i;
    when &= 255;
    was = plain();
    if (when == U8(0x926166) && !BIG(1) && BIG(4)) {
        letters(.6f, 1.26f, 350.f, 2, 2, GOLD, 255);
        font_bottom(C(320.f), Y(130.66667f), TEXT(4));
    }
    if (when) {
        for (i = 6; i < 8; i++) if (BIG(i)) {           /* the eighth is only the PS3's: like the seventh */
            letters(1.f, 1.68f, 500.f, 3, 2, LIGHTBLUE, 255);
            font_print(C(320.f), Y(56.f), TEXT(i));
        }
        if (BIG(3)) {
            letters(.6f, 1.26f, 500.f, 2, 2, GOLD, 255);
            font_print(C(320.f), Y(144.66667f), TEXT(3));
        }
        if (F32(0xa9dd88) > 0.f) F32(0xa9dd88) -= MSECS;
        if (BIG(5) && F32(0xa9dd88) <= 0.f) {
            f32 d = F32(0xa9dd84);
            switch (S16(0xa9dd80)) {
            case 0: S16(0xa9dd80) = 1; F32(0xa9dd84) = 380.f; break;
            case 1:
                if (d <= 2.f) { S16(0xa9dd80) = 2; S16(0xa9dd82) = 0; }
                else F32(0xa9dd84) = d - (d / 6.f > 40.f ? 40.f : d / 6.f);
                break;
            case 2:
                S16(0xa9dd82) += (s16)(u32)MSECS;
                if (S16(0xa9dd82) > 1500) S16(0xa9dd80) = 3;
                break;
            case 3:
                F32(0xa9dd84) = d -= d / 5.f < 30.f ? 30.f : d / 5.f;
                if (d < -380.f) { S16(0xa9dd80) = 0; F32(0xa9dd88) = 5000.f; }
            }
            if (!BIG(1)) {
                letters(.6f, 1.26f, 500.f, 2, 2, GREY, 255);
                font_print(C(320.f), Y(202.53333f), TEXT(5));
            }
        }
    }
    normal(was);
}

void big_title(void) {                                  /* 0x2afc10 */
    s32 was;
    if (!BIG(1)) { SHOWN(1) = 0.f; return; }
    if (SHOWN(1) == 0.f) {
        SLIDE(1) = -60.f; SHOWN(1) = 1.f;
        S32(0xa9e8c0) = 0; S32(0xa9e8bc) = 0;
        if (HELP) help_clear(HELP);
        return;
    }
    if (SLIDE(1) < 620.f) {
        FADE(1) = 255.f;
        SLIDE(1) += .3f * MSECS;
    } else {
        SHOWN(1) += STEP;
        if (SHOWN(1) >= 120.f) { SHOWN(1) = 120.f; FADE(1) -= MSECS; }
        if (FADE(1) <= 0.f) { FADE(1) = 0.f; SHOWN(1) = 0.f; BIG(1) = 0; return; }
    }
    was = plain();
    letters(1.f, 1.2133334f, 0.f, 3, 2, GOLD, (s32)FADE(1));
    font_rjwrap(0.f);
    font_orient(2);
    font_bottom(R(620.f), Y(340.66667f), TEXT(1));
    font_edge(0);
    normal(was);
}

/* The gun crosshair, drawn as four quarters that meet in the middle (calls at 0x3a20e8, 0x3a212c, 0x3a2170, 0x3a21b0, PS2
   0x2aabd4). Each quarter of the picture siteM16 (64 x 64) has a white square of 3 x 3 in the corner that touches the middle, and
   the PS2 lays a white box of 2 x 2 pixels under the smallest crosshair. On 640 x 448 and a television that is a small soft point; on
   the PS3's finer screen it was a square that grew with every shot, and grey on one side where the small picture is mixed. So
   the quarters are drawn without that corner (it is empty but for the square) and one round soft point takes the place of both,
   as large as the PS2's: half a side of 1 pixel for the box, else 3 / 64 of a quarter. */
#define CUT .75f
static void quarter(u32 sprite, const f32 *p, const u8 *c, f32 u, f32 v0, f32 v1) {
    f32 q[4], e = 1.f / 1024.f;
    u32 tex = U32(sprite);
    s32 i;
    q[0] = p[0]; q[2] = p[0] + (p[2] - p[0]) * u;
    q[3] = p[3] + (p[1] - p[3]) * v0; q[1] = p[3] + (p[1] - p[3]) * v1;
    set_vertices(q, c, c, c, c);                                    /* 4 x 28 bytes at 0xc088f0: u at 20, v at 24 */
    for (i = 0; i < 4; i++) {
        F32(0xc08904 + i * 28) = e + (i & 1 ? u : 0.f);
        F32(0xc08908 + i * 28) = e + (i & 2 ? v1 : v0);
    }
    render_state(1, tex ? U32(tex) : 0);
    draw_vertices(4, (const void *)0xc088f0, 4);
    render_state(1, 0);
}
/* A ring from radius r0 to r1 (screen pixels) whose alpha runs from a0 to a1: one strip, the graphics chip blends it at the
   resolution of the picture. Boxes of one game pixel came out ragged where the emulator enlarges the game by 1.5. */
typedef struct { f32 x, y, z, rhw; u8 c[4]; f32 u, v; } Vertex;
static void ring(f32 cx, f32 cy, f32 r0, f32 r1, s32 a0, s32 a1) {
    static const f32 t[24][2] = {
        {1.000000f, 0.000000f}, {0.965926f, 0.258819f}, {0.866025f, 0.500000f}, {0.707107f, 0.707107f},
        {0.500000f, 0.866025f}, {0.258819f, 0.965926f}, {0.000000f, 1.000000f}, {-0.258819f, 0.965926f},
        {-0.500000f, 0.866025f}, {-0.707107f, 0.707107f}, {-0.866025f, 0.500000f}, {-0.965926f, 0.258819f},
        {-1.000000f, 0.000000f}, {-0.965926f, -0.258819f}, {-0.866025f, -0.500000f}, {-0.707107f, -0.707107f},
        {-0.500000f, -0.866025f}, {-0.258819f, -0.965926f}, {-0.000000f, -1.000000f}, {0.258819f, -0.965926f},
        {0.500000f, -0.866025f}, {0.707107f, -0.707107f}, {0.866025f, -0.500000f}, {0.965926f, -0.258819f}};
    Vertex b[50];
    s32 i;
    for (i = 0; i < 50; i++) {
        const f32 *d = t[i >= 48 ? 0 : i >> 1];
        f32 r = i & 1 ? r1 : r0;
        b[i].x = cx + d[0] * r; b[i].y = cy + d[1] * r; b[i].z = F32(0xc089d4); b[i].rhw = F32(0xc089d0);
        rgba(b[i].c, 255, 255, 255, i & 1 ? a1 : a0);
        b[i].u = b[i].v = 0.f;
    }
    draw_vertices(4, b, 50);
}
static void dot(f32 cx, f32 cy, f32 a) {
    f32 k = SCREEN_H / 480.f, e = 1.f / k, in = a - e, top = 1.f;    /* the circle inside the PS2's square; its edge fades over */
    s32 v;                                                          /* one pixel of the game's picture, and not past the square */
    if (in < 0.f) in = 0.f;
    if (a < .5f) top *= 4.f * a * a;                                /* smaller than a pixel: as much of it as is covered */
    v = (s32)(255.f * top + .5f);
    render_state(1, 0);
    render_state(0xa, 5);
    render_state(0xb, 6);
    render_state(0xc, 1);
    render_state(7, 2);                                             /* blend the colours of the corners */
    if (in > 0.f) ring(cx, cy, 0.f, in * k, v, v);
    ring(cx, cy, in * k, (in > 0.f ? a : e) * k, v, 0);
    render_state(7, 1);
}
void aim_quarter(u32 sprite, const f32 *p, const u8 *c) {
    f32 spread = (p[3] - p[1]) / (32.f * Y(1.f));
    quarter(sprite, p, c, 1.f, 0.f, CUT);
    quarter(sprite, p, c, CUT, CUT, 1.f);
    if (p[3] > p[1] && p[0] > p[2])                                 /* the fourth */
        dot(p[2], p[1], spread < .2001f ? 1.f : 1.5f * spread);
}

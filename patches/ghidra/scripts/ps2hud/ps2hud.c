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
extern void draw_quad(u32, const u8 *, f32, f32, f32, f32, f32, f32, f32, f32), weapon_icon(u32, u32, const f32 *, f32);
extern void font_flush(void), font_back(s32, s32), font_centre(f32), font_rjwrap(f32), font_orient(s32), font_prop(s32);
extern void font_style(s32), font_edge(s32), font_dropcolour(const u8 *), font_colour(const u8 *);
extern void font_print(f32, f32, const u16 *), font_bottom(f32, f32, const u16 *), ascii_to_gxt(const char *, u16 *);

#define U8(a) (*(u8 *)(a))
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
static f32 R(f32 x) { return SCREEN_W - (640.f - x) * K(); }
static f32 Y(f32 y) { return y * SCREEN_H / 448.f; }

static void rgba(u8 *c, s32 r, s32 g, s32 b, s32 a) { c[0] = r; c[1] = g; c[2] = b; c[3] = a; }
/* the PS2's CHudColours (0x581770): the PS3 has more entries, so its numbers are others */
static void hud_colour(u8 *c, s32 i, s32 a) {
    static const u8 t[7][3] = {{180, 25, 29}, {54, 104, 44}, {50, 60, 127}, {172, 203, 241}, {225, 225, 225}, {0, 0, 0}, {144, 98, 16}};
    rgba(c, t[i][0], t[i][1], t[i][2], a);
}
static void colour(s32 i, s32 a) { u8 c[4]; hud_colour(c, i, a); font_colour(c); }
static void black(s32 a) { u8 c[4]; rgba(c, 0, 0, 0, a); font_dropcolour(c); }
static void scale(f32 x, f32 y) { F32(0xbcb654) = x * K(); F32(0xbcb658) = Y(y); }

/* 0x2a90b0: while the player's health was never raised, what lies below the bar moves up */
static f32 up(s32 player, f32 n, f32 y) { return MAXHEALTH(player) < 101 ? y - n : y; }

static void box(f32 l, f32 t, f32 r, f32 b, s32 cr, s32 cg, s32 cb, s32 a) {
    f32 p[4]; u8 c[4];
    p[0] = R(l); p[1] = Y(b); p[2] = R(r); p[3] = Y(t);
    rgba(c, cr, cg, cb, a);
    render_state(0xc, 1);
    draw_rect(p, c);
    render_state(0xc, 1);
}

/* 0x2b0b00: the full part, the empty part in half the colour, and the border: four black boxes of 2 */
static void bar(f32 x, f32 y, s32 w, s32 h, f32 percent, s32 col, s32 a) {
    u8 c[4]; f32 end;
    hud_colour(c, col, a);
    if (percent < 0.f) percent = 0.f;
    end = x + w * (percent / 100.f);
    if (end > x + w) end = x + w;
    font_flush();
    render_state(1, 0);
    render_state(7, 1);
    box(x, y, end, y + h, c[0], c[1], c[2], a);
    box(end, y, x + w, y + h, c[0] >> 1, c[1] >> 1, c[2] >> 1, a);
    box(x, y, x + w, y + 2.f, 0, 0, 0, a);
    box(x, y + h - 2.f, x + w, y + h, 0, 0, 0, a);
    box(x, y, x + 2.f, y + h, 0, 0, 0, a);
    box(x + w - 2.f, y, x + w, y + h, 0, 0, 0, a);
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
    gamma_set(1);
    clock_money(a);
    if (U8(widget + 0xb4)) { font_flush(); gamma_set(0); return; }     /* at the betting shop: only these two */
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
    gamma_set(0);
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
    scale(1.2f, 1.7733333f);
    font_rjwrap(R(180.f));
    font_bottom(R(608.f), Y(420.f), s);
}

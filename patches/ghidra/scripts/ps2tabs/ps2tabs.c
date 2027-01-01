/* ps2tabs: the PS2's pause menu (SLUS_209.46, CMenuManager 0x233600..0x2424xx) for the PS3 game. PPC32 code without
   globals; the game's functions are reached through the stubs that patch_ps2tabs.py links in. Places on the screen are the
   PS2's, on 640x448; X() and Y() stretch them (the PS2's StretchX / StretchY do that job). */
typedef unsigned char u8; typedef signed char s8; typedef unsigned short u16; typedef short s16; typedef unsigned int u32;
typedef int s32; typedef float f32; typedef unsigned long long u64;

enum { TXT = 3, STAT = 2, BACK = 5, GO = 6, WORK = 4, ILU = 7, CDP = 8, SUBT = 12, BRI = 14, MUS = 15, SFX = 16,
       BAS = 17, ART = 18, RSS = 19, SLOT = 21, NEWG = 22, CLOSE = 23, SSLOT = 27, RDR = 29, HUDM = 30, ASK = 32,
       VIB = 36, CSC = 60, TAR = 61, CAMH = 62, RETRY = 63, NORETRY = 64 };     /* from 60 on: the PS3 version's own */
enum { EV_START, EV_SELECT, EV_BACK, EV_MOVE, EV_ERROR };
enum { JOB_NONE, JOB_SCAN, JOB_LOAD, JOB_SAVE, JOB_DELETE, P_LIST = 10, P_READ, P_SAVE, P_DELETE, P_DELETE_ALL };  /* P_: ps2photo.c */
enum { PHOTOS = 100, PHOTO_BYTES = 0x14000 };

typedef struct { u8 act; char key[8]; s8 to; s16 x, y; u8 al; } Entry;     /* al: 1 left, 3 centre */
typedef struct { s8 id; char title[8]; Entry e[11]; } Page;

typedef struct { s32 state; u32 time; char name[64]; } Slot;               /* state 0 there, 1 empty, 2 damaged */

typedef struct {                        /* allocated while the menu is open */
    s32 page, cursor, slot, tab, count;
    u8 inside, save, statdir, blink, mapready, blipmenu, opened, showcar;
    s32 blipcur, brief, statcat, work, scanned, music, sfx, station;
    f32 half, cx, cy, wx, wy, speed, scroll, bright;
    u32 t_stat, t_blink, t_map, t_zoom, t_left, t_right, t_shake;
    s16 oldx, oldy;
    char title[8], msg[8];
    u32 sprite[37];
    Slot s[8];
    f32 ex[12], ey[12];
    u8 leave;                           /* Triangle is down and closes the menu when it comes up */
    u8 keep, listed, reading, broken;           /* gallery: a new photo waits for its place; 1 asked 2 known; 1 message 2 job */
    s32 photo, photos, places, shown;   /* the one on the screen, how many, highest place + 1, place of the picture that is loaded */
    u32 picture, file, size[PHOTOS];
} Menu;

typedef struct {                        /* STATE: unused bytes behind the loading screen's */
    Menu *m;
    u8 active, busy, seen, pad;         /* seen: what the scan's callback found: 1 there, 2 new */
    s32 job, arg, result;
    u32 setbuf[10];
    u32 setlist[4];
} State;
#define S ((State *)STATE)
#define M (S->m)

/* the game */
extern u32 ms(void);
extern u32 new_(u32), malloc_(u32), pad_get(s32), db_get(const char *), db_texture(const char *);
extern void db_register(u32), free_(u32), delete_sprite(u32 *);
extern s32 sprintf_(char *, const char *, ...), strcmp_(const char *, const char *);
extern void draw_sprite(u32 *, const f32 *, const u8 *), draw_rect(const f32 *, const u8 *);
extern void bar_chart(const u8 *, const u8 *, u32 w, u32 h, f32 x, f32 y, f32 percent);
extern void default_state(void), render_state(s32, s32), init_frame(void);
extern s32 needs_target(void); extern void set_target(void);
extern void font_init(void), font_flush(void), font_back(s32, s32), font_wrap(f32), font_centre(f32), font_rjwrap(f32);
extern void font_orient(s32), font_justify(s32), font_prop(s32), font_style(s32), font_edge(s32), font_drop(s32);
extern void font_dropcolour(const u8 *), font_colour(const u8 *), font_alpha(f32);
extern f32 font_width(const u16 *, s32, s32);
extern s32 font_lines(f32, f32, const u16 *);
extern void font_print(f32, f32, const u16 *);
extern const u16 *text_get(u32, const char *);
extern void ascii_to_gxt(const char *, u16 *), gxt_copy(u16 *, const u16 *), insert_numbers(const u16 *, s32, s32, s32, s32, s32, s32, u16 *), insert_string(u16 *, const u16 *);
extern void fe_event(u32, s32, f32, f32);
extern void radio_start(u32, s32, s32), radio_stop(u32, s32, s32), radio_tune(u32, s32), radio_bass(u32, s32), radio_auto(u32, s32), set_music(u32, s32), set_sfx(u32, s32);
extern void radio_name(u32, s32, char *);
extern s32 stat_line(s32, s32);
extern f32 stat_value(s32);
extern s32 crime_number(void); extern const u16 *crime_name(void);
extern void map_init(void), map_request(s32, s32), map_tile(s32, s32, const f32 *, f32), map_gangs(s32), map_blips(f32), map_legend(s32, s32, s32), map_stream(f32, s32);
extern const u16 *zone_name(u32, f32, f32);
extern s32 zone_open(f32, f32);
extern void map_place(f32 *, s32);
extern s32 blip_coord(s32, const f32 *, s32, s32, const char *);
extern void blip_clear(s32), blip_sprite(s32, s32);
extern u32 player_ped(s32), player_vehicle(s32, s32);
extern void shake(u32, s32, s32, s32);
extern void save_settings(void), pending(u32), close_all(u32), new_game(void), start_loading(s32, s32);
extern s32 load_slot(s32); extern void retry_mission(void), new_buttons(void);
extern s32 thread_start(u32, s32, s32, const char *, s32, s32), mutex_new(const char *);
extern void mutex_lock(s32), mutex_unlock(s32), sleep_us(s32);
extern s32 auto_load(const char *, u32 *, u32 stat, u32 file, u32 type), auto_save(const char *, u32 *, u32 stat, u32 file, u32 type);
extern s32 fixed_delete(u32 *, u32 *, u32 fixed, u32 done, u32 container, u32 type);
extern s32 system_param(s32, s32 *);
extern s32 photo_pack(void), photo_waits(void), photo_show(u32 *, const u8 *, s32), photo_job(s32, s32, u32, u32 *);
extern void photo_drop(void);
extern const u32 desc_stat[], desc_list[], desc_job[];     /* {code, TOC} */

#define SCREEN_W ((f32)*(s32 *)0xb89280)
#define SCREEN_H ((f32)*(s32 *)0xb89284)
#define AUDIO 0xa5b7b8
#define MOBILE 0x7e5274
#define SETTING(i) (*(s32 *)(0x7e53d0 + 32 * (i)))      /* MobileSettings: value */
#define OPTIONS SETTING(19)                             /* MOB_HUD: saved with the settings, read by nobody */
#define MAGIC 0x5053
enum { O_RADAR = 3, O_BLIPS = 4, O_LEGEND = 0x100, O_NOHUD = 0x200, O_BASS = 0x400 };   /* O_BLIPS << i: group i is off */
#define REPLAY (*(s32 *)0xc14c94)                       /* AllowMissionReplay: 5 while the question is on the screen */
#define TO_LOAD (*(u8 *)0x7e52c5)
#define HUD_ON (*(u8 *)0xa9ba19)
#define RECORD(n) ((char *)0x7c2108 + (n) * 0x4ac)      /* folder names of the saves */
#define BUSY (*(u8 *)0xb79630)
#define MUTEX (*(s32 *)0xb79640)
#define LOADED (*(u8 *)0xb79648)
#define SAVED (*(u8 *)0xb79649)
#define HIDE_BLIPS (*(u8 *)0x92614e || *(u8 *)0x92614b)

static void zero(void *p, s32 v, u32 n) { u8 *q = p; while (n--) { *q++ = v; __asm__("" : : : "memory"); } }
static u32 opts(void) { u32 w = OPTIONS; return w >> 16 == MAGIC ? w & 0xffff : 0; }
static void set_opts(u32 o) { OPTIONS = MAGIC << 16 | o; }
static f32 X(f32 v) { return v * SCREEN_W / 640.f; }
static f32 Y(f32 v) { return v * SCREEN_H / 448.f; }
/* what a width of the PS2's 4:3 screen becomes here for the same shape (pictures and letters are not pulled wide) */
static f32 P(void) { return (4.f / 3.f) * SCREEN_H / SCREEN_W; }

static const Page pages[] = {
 {0, "FEP_STA", {{STAT, "FES_PLA", 0, 57, 120, 1}, {STAT, "FES_MON", 0, 0, 0, 1}, {STAT, "FES_WEA", 0, 0, 0, 1}, {STAT, "FES_CRI", 0, 0, 0, 1},
   {STAT, "FES_GAN", 0, 0, 0, 1}, {STAT, "FES_ACH", 0, 0, 0, 1}, {STAT, "FES_MIS", 0, 0, 0, 1}, {STAT, "FES_MSC", 0, 0, 0, 1}}},
 {1, "FEH_LOA", {{GO, "FES_LOA", 10, 57, 150, 1}, {ASK, "FES_NGA", 7, 0, 0, 1}, {GO, "FES_DEL", 11, 0, 0, 1}}},
 {2, "FEH_BRI"},
 /* left out: the PS2's first row here (FEA_OUT, stereo or mono) and the third of the next page (FED_WIS); both had one choice only.
    The others stay in their places, where the volume bars are */
 {3, "FEH_AUD", {{MUS, "FEA_MUS", 3, 57, 125, 1}, {SFX, "FEA_SFX", 3, 0, 0, 1}, {BAS, "FEA_BAS", 3, 0, 0, 1},
   {ART, "FEA_ART", 3, 0, 0, 1}, {RSS, "FEA_RSS", 3, 0, 0, 1}}},
 /* the PS2's sixth row moves the picture on the TV, which the PS3 cannot do; the height of the car camera has its place */
 {4, "FEH_DIS", {{BRI, "FED_BRI", 4, 57, 130, 1}, {SUBT, "FED_SUB", 4, 0, 0, 1}, {RDR, "FED_RDR", 4, 0, 0, 1},
   {HUDM, "FED_HUD", 4, 0, 0, 1}, {CAMH, "MOB_CAM", 4, 0, 0, 1}}},
 {5, "FEH_MAP"},
 {6, "FEH_GAL"},
 {7, "FES_NGA", {{TXT, "FESZ_QR", 0, 0, 0, 0}, {BACK, "FEM_NO", 1, 320, 215, 3}, {NEWG, "FEM_YES", 7, 320, 240, 3}}},
#define SLOTS(a, t) {a, "FEM_SL1", t, 80, 130, 1}, {a, "FEM_SL2", t, 80, 150, 1}, {a, "FEM_SL3", t, 80, 170, 1}, {a, "FEM_SL4", t, 80, 190, 1}, \
   {a, "FEM_SL5", t, 80, 210, 1}, {a, "FEM_SL6", t, 80, 230, 1}, {a, "FEM_SL7", t, 80, 250, 1}, {a, "FEM_SL8", t, 80, 270, 1}
 {10, "FET_LG", {{TXT, "FES_SEL", 0, 0, 0, 1}, SLOTS(SLOT, 0), {GO, "FESZ_CA", 1, 320, 300, 3}}},
 {11, "FES_DEL", {{TXT, "FES_SED", 0, 0, 0, 1}, SLOTS(SLOT, 0), {GO, "FESZ_CA", 1, 320, 300, 3}}},
 {12, "FET_LG", {{TXT, "FESZ_QL", 0, 0, 0, 0}, {BACK, "FEM_NO", 10, 320, 215, 3}, {WORK, "FEM_YES", 14, 320, 240, 3}}},
 {13, "FES_DEL", {{TXT, "FESZ_QD", 0, 0, 0, 0}, {BACK, "FEM_NO", 11, 320, 215, 3}, {WORK, "FEM_YES", 15, 320, 240, 3}}},
 {14, "FET_LG"},
 {15, "FES_DEL"},
 {16, "FES_DEL", {{TXT, "FES_DSC", 0, 0, 0, 0}, {GO, "FEM_OK", 1, 320, 240, 3}}},
 {17, "FET_SG", {{TXT, "FES_SES", 0, 0, 0, 1}, SLOTS(SSLOT, 18), {GO, "FESZ_CA", 32, 320, 300, 3}}},
 {18, "FET_SG", {{TXT, "FESZ_QZ", 0, 0, 0, 0}, {BACK, "FEM_NO", 17, 320, 215, 3}, {WORK, "FEM_YES", 19, 320, 240, 3}}},
 {19, "FET_SG"},
 {20, "FET_SG", {{TXT, "FES_SSC", 0, 0, 0, 0}, {CLOSE, "FEM_OK", 0, 320, 240, 3}}},
 {21, "FET_LG", {{TXT, "", 0, 0, 0, 0}, {GO, "FEM_OK", 1, 320, 270, 3}}},
 {22, "FET_SG", {{TXT, "", 0, 0, 0, 0}, {GO, "FEM_OK", 17, 320, 270, 3}}},
 {24, "FEH_CON", {{CDP, "FEC_CDP", 24, 57, 93, 1}, {CSC, "FEA_CSC", 24, 57, 112, 1}, {TAR, "MOB_TAR", 24, 57, 131, 1},
   {VIB, "FEC_VIB", 24, 57, 150, 1}, {ILU, "FEC_ILU", 24, 57, 169, 1}}},
 {32, "FET_SG", {{TXT, "FES_SCG", 0, 0, 0, 0}, {GO, "GMSAVE", 17, 320, 215, 3}, {CLOSE, "FESZ_CA", 0, 320, 240, 3}}},
 {34, "FEH_GAL"}, {35, "FEH_GAL"}, {36, "FEH_GAL"},         /* the PS2's 40, 41, 42: they write, delete one, delete all */
 {37, "FEH_GAL", {{TXT, "", 0, 0, 0, 0}, {GO, "FEM_OK", 6, 320, 270, 3}}},
 {45, "FEH_GAL", {{TXT, "FEG_DL3", 0, 0, 0, 0}, {GO, "FEG_DL4", 46, 320, 200, 3}, {GO, "FEG_DL5", 47, 0, 0, 3}, {GO, "FESZ_CA", 6, 0, 0, 3}}},
 {46, "FEH_GAL", {{TXT, "FEG_DL2", 0, 0, 0, 0}, {BACK, "FEM_NO", 6, 320, 215, 3}, {WORK, "FEM_YES", 35, 320, 240, 3}}},
 {47, "FEH_GAL", {{TXT, "FEG_DL1", 0, 0, 0, 0}, {BACK, "FEM_NO", 6, 320, 215, 3}, {WORK, "FEM_YES", 36, 320, 240, 3}}},
 {52, "FEH_GAL", {{TXT, "FES_SSC", 0, 0, 0, 0}, {CLOSE, "FEM_OK", 0, 320, 240, 3}}},
 {53, "FEH_GAL", {{TXT, "FES_CMP", 0, 0, 0, 0}, {GO, "FEM_OK", 6, 320, 240, 3}}},
 {54, "FEH_GAL", {{TXT, "FEG_OVR", 0, 0, 0, 0}, {BACK, "FEM_NO", 6, 320, 215, 3}, {WORK, "FEM_YES", 34, 320, 240, 3}}},
 {40, "FESZ_MF", {{TXT, "FESZ_RM", 0, 0, 0, 0}, {RETRY, "FEM_YES", 0, 320, 215, 3}, {NORETRY, "FEM_NO", 0, 320, 240, 3}}},
};

static const Page *page(void) {
    s32 i;
    for (i = 0; i < (s32)(sizeof pages / sizeof *pages); i++) if (pages[i].id == M->page) return &pages[i];
    return &pages[1];
}
static const Entry *entry(s32 i) { return &page()->e[i]; }
static s32 has_text(void) { return entry(0)->act == TXT; }
static s32 working(void) { return M->page == 14 || M->page == 15 || M->page == 19 || M->page >= 34 && M->page <= 36; }

/* ---- drawing ---- */
static void rgba(u8 *c, s32 r, s32 g, s32 b, s32 a) { c[0] = r; c[1] = g; c[2] = b; c[3] = a; }

static void rect(f32 l, f32 t, f32 r, f32 b, s32 cr, s32 cg, s32 cb, s32 ca) {
    f32 p[4]; u8 c[4];
    font_flush();
    p[0] = X(l); p[1] = Y(b); p[2] = X(r); p[3] = Y(t);
    rgba(c, cr, cg, cb, ca);
    render_state(0xc, 1);
    draw_rect(p, c);
    render_state(0xc, 1);
}

static void sprite_px(s32 n, f32 l, f32 t, f32 r, f32 b, s32 a) {
    f32 p[4]; u8 c[4];
    if (!M->sprite[n]) return;
    font_flush();
    p[0] = l; p[1] = b; p[2] = r; p[3] = t;
    rgba(c, 255, 255, 255, a);
    render_state(0xc, 1);
    draw_sprite(&M->sprite[n], p, c);
}
static void sprite(s32 n, f32 l, f32 t, f32 r, f32 b, s32 a) { sprite_px(n, X(l), Y(t), X(r), Y(b), a); }

static void colour(s32 r, s32 g, s32 b, s32 a) { u8 c[4]; rgba(c, r, g, b, a); font_colour(c); }
static void blue(void) { colour(172, 203, 241, 255); }
static void grey(void) { colour(74, 90, 107, 255); }
static void light(void) { colour(225, 225, 225, 255); }
static void black(s32 a) { u8 c[4]; rgba(c, 0, 0, 0, a); font_dropcolour(c); }

static void font(s32 style, f32 sx, f32 sy, s32 orient) {
    font_style(style);
    *(f32 *)0xbcb654 = X(sx) * P();
    *(f32 *)0xbcb658 = Y(sy);
    font_orient(orient);
}
static void edge(s32 n) { font_drop(0); font_edge(n); black(255); }
static void drop(s32 n) { font_edge(0); font_drop(n); black(255); }
static f32 width(const u16 *s) { return font_width(s, 1, 0) * 640.f / SCREEN_W; }
static void print(f32 x, f32 y, const u16 *s) { if (s && *s) font_print(X(x), Y(y), s); }
static const u16 *T(const char *key) { return text_get(0xb8d108, key); }
static const u16 *A(const char *s, u16 *to) { ascii_to_gxt(s, to); return to; }

/* a text with the pictures of the buttons (PS2 0x2a5920, 0x2a5f80, 0x2a78a0): the PS3's font skips those */
static s32 button(u32 c) {
    static const char set[] = "udlrxoqtkmajvc";         /* up down left right cross circle square triangle L1 L2 L3 R1 R2 R3 */
    s32 i;
    if (c == '<') return 3;
    if (c == '>') return 4;
    if (c >= 'A' && c <= 'Z') c += 32;
    if (c == 'l' || c == 'r') return 0;                 /* colours */
    for (i = 0; i < 14; i++) if ((u32)set[i] == c) return i + 1;
    return 0;
}
static f32 pieces(f32 x, f32 y, const u16 *s, s32 draw) {
    f32 sy = *(f32 *)0xbcb658 * 448.f / SCREEN_H, from = x;
    u16 b[64];
    while (*s) {
        s32 n = 0, k;
        if (*s == '~' && s[1] && s[2] == '~') {
            k = button(s[1]);
            if (k) {
                f32 w = P() * sy * (k == 9 || k == 10 || k == 12 || k == 13 ? 34.f : k == 11 || k == 14 ? 22.f : 17.f);
                if (draw) sprite(22 + k, x, y + 2.f * sy, x + w, y + 19.f * sy, 255);
                x += w;
            }
            s += 3;
            continue;
        }
        while (*s == ' ') { b[0] = ' '; b[1] = 0; x += width(b); s++; }
        while (*s && !(*s == '~' && s[1] && s[2] == '~') && n < 63) b[n++] = *s++;
        b[n] = 0;
        if (!n) continue;
        if (draw) print(x, y, b);
        x += width(b);
    }
    return x - from;
}
static const u16 *own(const char *key, u16 *to);
static void help(f32 x, f32 y, s32 al, const char *key) {
    u16 own_[32];
    const u16 *s = own(key, own_);
    f32 w = al == 1 ? 0.f : pieces(0.f, 0.f, s, 0);
    pieces(al == 2 ? x - w : al == 0 ? x - w / 2.f : x, y, s, 1);
}

static void window_title(f32 x, f32 y, const char *key) {
    font(0, 1.4f, 1.4f, 1);
    edge(2);
    light();
    print(x, y, T(key));
}

static const u16 *own(const char *key, u16 *to) {       /* texts that the PS3 version lost */
    if (!strcmp_(key, "FESZ_WR")) return A("Saving data, please wait...", to);
    if (!strcmp_(key, "FED_HUD")) return A("HUD MODE", to);
    if (!strcmp_(key, "FEC_GER")) return A("Landing gear (plane) ~C~", to);
    if (!strcmp_(key, "FEC_HOV")) return A("Hover (Helicopter) ~A~", to);
    if (!strcmp_(key, "FEG_HOW")) return A(SETTING(34) ? "To take a photo with a camera press ~o~ OR you can take the photo by pressing ~k~ and it will be added to your Gallery."
        : "To take a photo with a camera press ~v~ OR you can hold ~k~ and press ~v~ and it will be added to your Gallery.", to);
    if (!strcmp_(key, "FEG_DL1")) return A("Are you sure you wish to delete all photographs in your Gallery?", to);
    if (!strcmp_(key, "FEG_PRS")) return A("Photo removed successfully. Empty Gallery space will be used for future photos. Select OK to continue.", to);
    if (!strcmp_(key, "FES_CMP") && M->keep) {          /* any failure ends here: the number tells which */
        char line[128];
        sprintf_(line, "Save failed! (%08X) Check the free space of the system storage and please try again.", S->result);
        return A(line, to);
    }
    if (!strcmp_(key, "FE_HLPP")) return A("~K~ Skip back", to);
    if (!strcmp_(key, "FE_HLPQ")) return A("~J~ Skip forward", to);
    return T(key);
}

static void window_frame(void) {                        /* the map's and the photo's: black around it and a grey line */
    rect(0, 0, 640, 60, 0, 0, 0, 255);
    rect(0, 388, 640, 448, 0, 0, 0, 255);
    rect(0, 0, 60, 448, 0, 0, 0, 255);
    rect(580, 0, 640, 448, 0, 0, 0, 255);
    rect(56, 56, 584, 59, 100, 100, 100, 255);
    rect(56, 389, 584, 392, 100, 100, 100, 255);
    rect(56, 56, 59, 392, 100, 100, 100, 255);
    rect(581, 56, 584, 392, 100, 100, 100, 255);
}

static void message(const char *key) {                  /* 0x23ead0 */
    u16 b[64];
    const u16 *s = own(key, b);
    s32 n;
    rect(95, 125, 545, 283, 0, 0, 0, 255);
    font_centre(X(430));
    font(1, .56f, 1.f, 0);
    drop(0);
    light();
    n = font_lines(X(320), Y(135), s);
    print(320, n < 2 ? 190.f : (f32)(s32)(200.f - (f32)n * 9.f), s);
    font_centre(X(640));
}

/* ---- the pages ---- */
static void background(void) {                          /* 0x233ed0; as wide as on the PS2, and as high as their shape asks for */
    s32 p = M->page, n = 18, w = 0, h = 0;
    if (p == 3) n = 16; else if (p == 24) n = 17; else if (p == 0) n = 15; else if (p == 32 || p == 1) n = 14;
    else if (p == 6 || p >= 34 && p != 40) n = 19; else if (p == 2) n = 13;
    rect(0, 0, 640, 448, 0, 0, 0, 255);
    if (p == 5) return;
    switch (n) {
    case 13: w = h = 325; break;
    case 14: w = h = 309; break;
    case 16: sprite(16, 192, 0, 448, 256.f / P(), 255); return;
    case 18: w = 408; h = 128; break;
    case 19: w = 440; h = 128; break;
    default: w = h = 256;
    }
    sprite(n, 640.f - (f32)w, 0, 640, (f32)h / P(), 255);
}

static void place(void) {                               /* the places of the entries (0x234b88) */
    s32 i, first = has_text();
    for (i = first; i < 11 && entry(i)->act; i++) {
        const Entry *e = entry(i);
        if (e->x || e->y) { M->ex[i] = e->x; M->ey[i] = e->y; }
        else if (i == first) { M->ex[i] = 320; M->ey[i] = 130; }
        else { M->ex[i] = M->ex[i - 1]; M->ey[i] = M->ey[i - 1] + 30.f; }
    }
}

static void slider(f32 y, f32 part) {                   /* 0x239b50: 16 bars from 4 to 20 high */
    s32 i;
    for (i = 0; i < 16; i++) {
        f32 h = ((f32)i * 20.f + 4.f * (f32)(16 - i)) / 16.f, x = 500.f + 100.f * (f32)i / 16.f;
        s32 on = .03125f + (f32)i / 16.f < part;
        rect(x + 2.f, y + 22.f - h, x + 5.f, y + 22.f, 0, 0, 0, 200);
        if (on) rect(x, y + 20.f - h, x + 3.f, y + 20.f, 172, 203, 241, 255);
        else rect(x, y + 20.f - h, x + 3.f, y + 20.f, 74, 90, 107, 255);
    }
}

/* ---- the gallery (0x236760) ---- */
static s32 taken(s32 n) {                               /* place of the n-th photo; -1 the first empty place */
    s32 i;
    for (i = 0; i < PHOTOS; i++) if (n < 0 ? !M->size[i] : M->size[i] && !n--) return i;
    return -1;
}
static s32 shots(void) { return M->photos + (M->keep && taken(-1) >= 0); }     /* with the empty place for a new one */

/* text with buttons in lines that fill the width, as the PS2's font does it (justified, but for the last line) */
static void paragraph(f32 x, f32 y, f32 right, const u16 *s) {
    f32 sy = *(f32 *)0xbcb658 * 448.f / SCREEN_H, space, w, used;
    u16 b[64];
    b[0] = ' '; b[1] = 0;
    space = width(b);
    while (*s) {
        const u16 *e = s;
        s32 words = 0, k, n;
        f32 at = x, gap;
        used = 0.f;
        while (*e) {                                    /* how many words fit */
            const u16 *q = e;
            for (n = 0; *q && *q != ' ' && n < 63; ) b[n++] = *q++;
            b[n] = 0;
            w = pieces(0.f, 0.f, b, 0);
            if (words && x + used + (f32)words * space + w > right) break;
            used += w; words++;
            while (*q == ' ') q++;
            e = q;
        }
        gap = *e && words > 1 ? (right - x - used) / (f32)(words - 1) : space;
        for (k = 0; k < words; k++) {
            for (n = 0; *s && *s != ' ' && n < 63; ) b[n++] = *s++;
            b[n] = 0;
            at += pieces(at, y, b, 1) + gap;
            while (*s == ' ') s++;
        }
        y += 18.f * sy;
    }
}

static void gallery(void) {
    s32 n, new_one;
    char line[24];
    u16 b[128];
    f32 v[4];
    u8 c[4];
    if (!M->inside) {
        font(2, .42f, .8f, 1);
        drop(0);
        grey();
        paragraph(100, 230, 540, own("FEG_HOW", b));
        font_orient(0);
        if (M->listed != 2) {
            font(1, .56f, 1.f, 0);
            light();
            print(320, 168, T("FEM_PWT"));
            return;
        }
        sprintf_(line, "%d", M->photos);
        font(3, 2.1f, 3.f, 0);
        colour(144, 98, 16, 255);
        print(320, 150, A(line, b));
        return;
    }
    rect(0, 0, 640, 448, 0, 0, 0, 255);
    if (M->listed != 2 || M->reading) { message("FELD_WR"); return; }
    n = shots();
    new_one = M->photo >= M->photos;
    if (new_one) {
        rect(0, 0, 640, 448, 20, 20, 20, 255);
        message("GAL_SES");
    } else if (M->picture && !M->broken) {
        font_flush();
        v[0] = 0.f; v[1] = SCREEN_H; v[2] = SCREEN_W; v[3] = 0.f;
        rgba(c, 255, 255, 255, 255);
        render_state(0xc, 1);
        draw_sprite(&M->picture, v, c);
    } else message("FES_LCE");
    window_frame();
    sprintf_(line, M->keep ? "%d/%d" : "%d/%d (%d)", M->photo + 1, n, M->places);
    font(3, .8f, .8f, 2);
    edge(2);
    light();
    print(550, 358, A(line, b));
}

/* one frame shows the message, the next one works */
static void start_job(s32 kind, s32 arg);
static void go(s32 p);
static void fail(s32 p, const char *title, const char *msg);
static void gallery_files(void) {
    s32 i, at;
    if (S->busy) return;
    if (M->listed == 0) { M->listed = 1; start_job(P_LIST, 0); return; }
    if (M->listed == 1) {
        M->photos = M->places = 0;
        for (i = 0; i < PHOTOS; i++) if (M->size[i]) { M->photos++; M->places = i + 1; }
        M->listed = 2;
        M->photo = M->keep ? M->photos : M->photos - 1;             /* the empty place, or the last photo */
        if (M->keep && taken(-1) < 0) M->photo = M->photos - 1;
        M->shown = -1;
    }
    if (!M->inside) return;
    if (!shots()) { M->inside = 0; return; }
    if (M->photo >= shots()) M->photo = shots() - 1;
    if (M->photo < 0) M->photo = 0;
    if (M->photo >= M->photos) { M->reading = 0; return; }
    at = taken(M->photo);
    if (at == M->shown) return;
    if (M->reading < 2) { M->reading++; return; }
    if (M->reading == 2) {
        M->reading = 3;
        if (!M->file) M->file = malloc_(PHOTO_BYTES + 32);
        start_job(P_READ, at);
        return;
    }
    M->broken = !(S->result > 0 && photo_show(&M->picture, (const u8 *)M->file, S->result));
    M->shown = at;
    M->reading = 0;
}

static const u16 *on_off(s32 v) { return T(v ? "FEM_ON" : "FEM_OFF"); }

static const u16 *value(s32 act) {
    char key[16];
    switch (act) {
    case BAS: return on_off(opts() & O_BASS);
    case ART: return on_off(SETTING(13));
    case RSS: zero(key, 0, sizeof key); radio_name(AUDIO, M->station, key); return T(key);
    case SUBT: return on_off(SETTING(24));
    case RDR: return (opts() & O_RADAR) == 0 ? T("FED_RDM") : (opts() & O_RADAR) == 1 ? T("FED_RDB") : T("FEM_OFF");
    case HUDM: return on_off(!(opts() & O_NOHUD));
    case CDP: return T(M->showcar ? "FEC_INC" : "FEC_ONF");
    case VIB: return on_off(SETTING(29));
    case ILU: return on_off(SETTING(15));
    case CSC: return T(SETTING(34) ? "MOB_ORG" : (const char *)0x70aa68);    /* "controls" answers this address: Definitive */
    case TAR: return T(SETTING(6) ? "MOB_LOCK" : "MOB_FREE");    /* the game's list 0x788f60 */
    case CAMH: return T(SETTING(10) ? "MOB_HIG" : "MOB_LOW");
    }
    return 0;
}

static void two(char *p, s32 v) { p[0] = '0' + v / 10; p[1] = '0' + v % 10; }
static void date(u32 t, char *b) {                      /* the clock of the system is UTC: its time zone and summer time */
    static const char months[] = "JanFebMarAprMayJunJulAugSepOctNovDec";
    s32 zone = 0, summer = 0, z, era, doe, yoe, doy, mp, d, m, y, i;
    system_param(0x116, &zone);
    system_param(0x117, &summer);
    t += (zone + (summer ? 60 : 0)) * 60;
    z = (s32)(t / 86400) + 719468; t %= 86400;
    era = z / 146097; doe = z - era * 146097;
    yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    mp = (5 * doy + 2) / 153;
    d = doy - (153 * mp + 2) / 5 + 1; m = mp < 10 ? mp + 3 : mp - 9; y = yoe + era * 400 + (m <= 2);
    two(b, d); b[2] = ' ';
    for (i = 0; i < 3; i++) b[3 + i] = months[(m - 1) * 3 + i];
    b[6] = ' '; two(b + 7, y / 100); two(b + 9, y % 100); b[11] = ' ';
    two(b + 12, t / 3600); b[14] = ':'; two(b + 15, t / 60 % 60); b[17] = ':'; two(b + 18, t % 60); b[20] = 0;
}

static void entries(void) {                             /* 0x234944 */
    s32 i, first = has_text(), p = M->page;
    u16 buf[64], val[32];
    char name[32];
    place();
    for (i = first; i < 11 && entry(i)->act; i++) {
        const Entry *e = entry(i);
        s32 slot = e->act == SLOT || e->act == SSLOT, al = e->al;
        f32 x = M->ex[i], y = M->ey[i], ax;
        const u16 *s, *v = 0;
        if (slot) { font(2, .42f, .95f, 1); edge(1); }
        else if (p == 24) { font(2, .6f, .85f, 1); edge(2); }
        else { font(2, .7f, 1.f, al == 1 ? 1 : al == 2 ? 2 : 0); edge(2); }
        if (M->inside && M->cursor == i) blue(); else grey();
        ax = x - 40.f * P();
        if (slot) {
            Slot *q = &M->s[i - 1];
            if (q->state == 0) {
                s32 k;
                for (k = 0; k < 24 && q->name[k]; k++) name[k] = q->name[k];
                if (q->name[k]) { name[k++] = '.'; name[k++] = '.'; name[k++] = '.'; }
                name[k] = 0;
                s = A(name, buf);
                date(q->time, name);
                v = A(name, val);
            } else if (q->state == 2) s = T("FESZ_CS");
            else { font_orient(0); x = 320.f; s = T(e->key); }
        } else {
            s = own(e->key, buf);
            if (al == 3) ax = x - 40.f * P() - width(s) / 2.f;
            v = value(e->act);
        }
        print(x, y, s);
        if (v) {
            if (slot) font(2, .35f, .95f, 2);
            else if (e->act == RSS) font(2, .56f, 1.f, 2);
            else if (p == 24) font(2, .6f, .85f, 2);
            else font(2, .7f, 1.f, 2);
            edge(1);
            print(600, y, v);
        }
        if (M->inside && M->cursor == i) sprite(0, ax, y - 5.f, ax + 32.f * P(), y + 47.f, 255);
        if (e->act == BRI) slider(130, M->bright / 384.f);
        if (e->act == MUS) slider(125, (f32)M->music / 64.f);
        if (e->act == SFX) slider(155, (f32)M->sfx / 64.f);
    }
}

static void radio_icons(void) {                         /* 0x235c80 */
    s32 i;
    for (i = 1; i < 12; i++) if (i != M->station)
        sprite(i, (f32)((i - 1) * 52 + 64) - 20.f * P(), 294, (f32)((i - 1) * 52 + 64) + 20.f * P(), 334, 70);
    if (M->station > 0 && M->station < 12)
        sprite(M->station, (f32)((M->station - 1) * 52) + 64.5f - 32.5f * P(), 284, (f32)((M->station - 1) * 52) + 64.5f + 32.5f * P(), 349, 255);
}

static f32 min_(f32 a, f32 b) { return a < b ? a : b; }
static f32 max_(f32 a, f32 b) { return a > b ? a : b; }

static void stats(void) {                               /* 0x235e60 */
    s32 i, n, cat = M->cursor < 8 ? M->cursor : 0;
    u32 t = ms();
    u16 b[16];
    char a[16];
    if (M->statcat != cat) { M->scroll = -120.f; M->statcat = cat; }
    n = stat_line(99999, cat);
    if (t - M->t_stat > 40) {
        if (M->speed > 0.f) M->scroll += M->statdir ? 100.f / M->speed : -100.f / M->speed;
        M->t_stat = t;
    }
    for (i = 0; i < n; i++) {
        f32 y = 54.f * (f32)i + 50.f - M->scroll, step = 54.f * (f32)(n + 7), al = 0.f;
        const u16 *label = (const u16 *)0xb8db98;
        while (y < 50.f) y += step;
        while (y > 398.f) y -= step;
        if (y <= 50.f || y >= 360.f) continue;
        stat_line(i, cat);
        if (!*label) y -= 37.f;
        if (y < 330.f && y > 300.f) al = 8.f * (330.f - y);
        if (y > 80.f && y < 110.f) al = 8.f * (y - 80.f);
        if (y >= 110.f && y <= 300.f) al = 255.f;
        al = min_(al, 255.f);
        if (al < 1.f) continue;
        font(2, .3f, .75f, 0);
        edge(1);
        black((s32)al);
        colour(225, 225, 225, (s32)al);
        print(450, y, label);
        if (!*(u16 *)0xa72548) {
            colour(172, 203, 241, (s32)al);
            print(450, y + 17.f, (const u16 *)0xb8dfe4);
        } else {
            u8 c[4], d[4];
            rgba(c, 172, 203, 241, (s32)al); rgba(d, 0, 0, 0, 0);
            font_flush();
            bar_chart(c, d, (u32)(s32)X(100), (u32)(s32)Y(10), X(400), Y(y + 17.f), min_(100.f * stat_value(*(u16 *)0xa72548) / 1000.f, 1000.f));
            render_state(0xc, 1);
        }
    }
    font(3, .6f, .8f, 0);
    edge(1);
    light();
    sprintf_(a, "%d", crime_number());
    print(450, 40, crime_name());
    print(450, 57, A(a, b));
}

typedef struct { u32 a, b; const u16 *msg; s32 n[6]; const u16 *str; } Brief;
#define BRIEF(i) ((Brief *)0xb8cde4 + (i))

static void triangle(f32 y, f32 dy) {                   /* 0x2b0a40, as lines of rectangles */
    s32 i;
    for (i = 0; i < 10; i++) {
        f32 t = y + dy * (f32)i, w = .5f * (f32)i + .25f;
        rect(50.f - w, min_(t, t + dy), 50.f + w, max_(t, t + dy), 225, 225, 225, 255);
    }
}

static void brief(void) {                               /* 0x239880 */
    s32 i;
    f32 y = 100.f;
    u16 *b = (u16 *)0xb8db98;
    u32 t = ms();
    for (i = M->brief; i >= M->brief - 3; i--) {
        Brief *q = BRIEF(i);
        if (!q->msg) continue;
        insert_numbers(q->msg, q->n[0], q->n[1], q->n[2], q->n[3], q->n[4], q->n[5], b);
        insert_string(b, q->str);
        font_wrap(X(560));
        font(1, .49f, .7f, 1);
        drop(1);
        light();
        print(70, y, b);
        y += 70.f;
    }
    font_wrap(X(630));
    if (!M->inside) return;
    if (t - M->t_blink > 700) { M->t_blink = t; M->blink ^= 1; }
    if (!M->blink) return;
    if (M->brief < 19 && BRIEF(M->brief + 1)->msg) triangle(100, 1.f);
    if (M->brief >= 4) triangle(348, -1.f);
}

/* ---- the map ---- */
/* The PS3 places the map and the blips on it in units of the screen's height; the menu is stretched to its width. The map
   stays square: K turns a width of the map into the menu's x units. */
static f32 K(void) { return (SCREEN_W / 640.f) / (SCREEN_H / 448.f); }
static f32 at_x(f32 w) { return M->cx + M->half / K() * w / 3000.f; }
static f32 at_y(f32 w) { return M->cy - M->half * w / 3000.f; }

static const f32 *player(void) {
    u32 p = player_vehicle(-1, 0), m;
    if (!p) p = player_ped(-1);
    if (!p) return 0;
    m = *(u32 *)(p + 0x14);
    return (const f32 *)(m ? m + 0x30 : p + 4);
}

static const u8 legend_text[64] = { 0,0,0,1,0,2,3,4,5,6,7,66,9,10,11,12,13,67,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,
    32,33,63,35,36,37,64,39,40,41,42,43,44,45,46,47,48,51,52,53,57,0,65,58,59,60,61,62,34 };
static const u8 legend_arrow[6] = { 0, 49, 50, 54, 55, 56 };

static void legend(void) {
    s32 i, n = *(u16 *)0xa9ef8c, half = (n - 1) / 2, x = 160, y = 127;
    char key[8];
    if (n < 1) half = 0;
    rect(95, 100, 555, 100.f + 19.f * (f32)(half + 3), 0, 0, 0, 190);
    window_title(105, 84, "FE_MLG");
    for (i = 0; i < n; i++) {
        s32 k = ((s16 *)0xa9ed98)[i], t = k < 0 ? (k >= -5 ? legend_arrow[-k] : 0) : k < 64 ? legend_text[k] : 0;
        font_flush();
        render_state(0xc, 1);
        map_legend((s32)X((f32)x), (s32)Y((f32)y), k);
        render_state(0xc, 1);
        if (t) {
            key[0] = 'L'; key[1] = 'G'; key[2] = '_'; two(key + 3, t); key[5] = 0;
            font(2, .3f, .55f, 1);
            edge(1);
            blue();
            print((f32)x + 20.f, (f32)y + 3.f, T(key));
        }
        if (i == half) { x = 350; y = 127; } else y += 19;
    }
}

static void blip_menu(void) {                           /* window FEP_OPT, 0x52bf80 */
    s32 i;
    char key[8];
    rect(77, 250, 277, 375, 0, 0, 0, 190);
    window_title(87, 234, "FEP_OPT");
    for (i = 0; i < 5; i++) {
        f32 y = 268.f + 20.f * (f32)i;
        char *p = key; const char *q = "FED_BL";
        while (*q) *p++ = *q++;
        *p++ = '1' + i; *p = 0;
        font(2, .35f, .95f, 1);
        edge(1);
        if (i == M->blipcur) blue(); else grey();
        print(87, y, T(key));
        font_orient(2);
        print(267, y, on_off(!(opts() & O_BLIPS << i)));
    }
}

static void map_frame(s32 inside) {
    s32 i, j;
    f32 hx = M->half / K(), hy = M->half, p[4];
    if (inside) {
        rect(0, 0, 640, 448, 111, 137, 170, 255);
        font_flush();
        for (i = 0; i < 12; i++) for (j = 0; j < 12; j++) {     /* tiles (PS2 0x238c40) */
            f32 l = M->cx - hx + hx * (f32)i / 6.f, t = M->cy - hy + hy * (f32)j / 6.f;
            if (l > 580.f || l + hx / 6.f < 60.f || t > 388.f || t + hy / 6.f < 60.f) continue;
            map_request(i, j);
            p[0] = X(l); p[1] = Y(t + hy / 6.f); p[2] = X(l + hx / 6.f); p[3] = Y(t);
            map_tile(i, j, p, 1.f);
        }
        render_state(1, 0); render_state(0xa, 5); render_state(0xb, 6); render_state(0xc, 1);
    } else {
        rect(M->cx - 145.f / K(), M->cy - 145.f, M->cx + 145.f / K(), M->cy + 145.f, 100, 100, 100, 255);
        rect(M->cx - 141.f / K(), M->cy - 141.f, M->cx + 141.f / K(), M->cy + 141.f, 0, 0, 0, 255);
        rect(M->cx - 140.f / K(), M->cy - 140.f, M->cx + 140.f / K(), M->cy + 140.f, 111, 137, 170, 255);
        sprite(20, M->cx - hx, M->cy - hy, M->cx + hx, M->cy + hy, 255);
    }
    *(f32 *)(MOBILE + 0x5c) = M->half;                  /* how the game's own map functions see it */
    *(f32 *)(MOBILE + 0x60) = M->cx * K();
    *(f32 *)(MOBILE + 0x64) = M->cy;
    *(u8 *)(MOBILE + 0x70) = 1;
    map_init();
    map_gangs(1);
    render_state(0xc, 1);
    if (*(u32 *)0xa9b9e0 < 80) for (i = 0; i < 10; i++) for (j = 0; j < 10; j++) {
        if (((u8 *)0xa9b97a)[i * 10 + j]) continue;
        rect(M->cx - hx + hx * (f32)i / 5.f, M->cy - hy + hy * (f32)j / 5.f,
             M->cx - hx + hx * (f32)(i + 1) / 5.f, M->cy - hy + hy * (f32)(j + 1) / 5.f, 111, 137, 170, 200);
    }
    if (!HIDE_BLIPS) {
        if (inside) {                                   /* the lines of the cursor, 0x2681f4 */
            f32 x = at_x(M->wx), y = at_y(M->wy);
            rect(x - 1.f, 0, x + 1.f, 448, 144, 98, 16, 255);
            rect(0, y - 1.f, 640, y + 1.f, 144, 98, 16, 255);
        }
        map_blips(-1.f);                                /* as the radar 0x3a1538: no red wave around the targets (mobile map only) */
        font_flush();
    }
    *(u8 *)(MOBILE + 0x70) = 0;
    render_state(0xa, 5); render_state(0xb, 6); render_state(0xc, 1);
}

static void map(void) {                                 /* 0x2388a0 */
    const f32 *w = player();
    if (!M->inside) {
        f32 h = M->half, cx = M->cx, cy = M->cy;
        M->cx = 320; M->cy = 206; M->half = 140;
        if (w) {
            f32 x = at_x(w[0]) - 320.f, y = at_y(w[1]) - 206.f;
            if (x < 0.f) x = -x;
            if (y < 0.f) y = -y;
            x *= K();
            if (x > 140.f) M->half -= x - 140.f; else if (y > 140.f) M->half -= y - 140.f;
            if (M->half < 70.f) M->half = 70.f;
        }
        map_frame(0);
        M->half = h; M->cx = cx; M->cy = cy;
        return;
    }
    if (!M->mapready) {
        rect(0, 0, 640, 448, 0, 0, 0, 255);
        message("FEM_PWT");
        if (ms() - M->t_map > 400) M->mapready = 1;
        return;
    }
    map_frame(1);
    window_frame();
    if (*(u32 *)0xa9b9e0 >= 80 || zone_open(M->wx, M->wy)) {
        font(3, .8f, .8f, 2);
        edge(2);
        light();
        print(550, 358, zone_name(0xa77e30, M->wx, M->wy));
    }
    if (opts() & O_LEGEND) legend();
    if (M->blipmenu) blip_menu();
}

/* ---- controller, tabs, help ---- */
static const char foot[4][18][4] = {
 {"CWL","LOF","MOV","CR3","TKP","GAM","TKN","GPM","CAM","CWR","TAR","MCA","LB4","JUM","ENV","ATT","RUN","PAU"},
 {"ZSO","VST","STR","DK3","TKP","GAM","TKN","GPM","CAM","ZSI","TAR","MSC","LB4","CLB","PKU","FWE","RN2","PAU"},
 {"CWL","FWT","MOV","CR3","TKP","GAM","TKN","GPM","CAM","CWR","TAR","MCA","LB4","JUM","USE","DUW","SWF","PAU"},
 {"ZSO","ANP","STR","DK3","TKP","GAM","TKN","GPM","CAM","ZSI","TAR","MSC","LB4","CLB","PKU","FWE","RN2","PAU"}};
static const char car[3][19][4] = {
 {"LL","CAW","VES","HO3","TSK","RSC","NA","RSP","CAM","LR","HAB","TUC","SM3","BRA","EXV","CAW","ACC","PAU","LBA"},
 {"RL","CAW","VES","HOV","TSK","RSC","NA","RSP","CAM","RR","HAB","MCA","GER","REV","EXV","ALW","HCA","PAU","LBA"},
 {"LL","CAW","VES","HO3","TSK","RSC","NA","RSP","CAM","LR","HAB","TUC","SM3","HCD","EXV","CAW","THR","PAU","LBA"}};
static const s16 label_y[9] = { 193, 204, 288, 300, 228, 244, 259, 274, 319 };

static void controller(void) {                          /* 0x2400b0 */
    s32 i, set = (s32)(ms() / 2001 % (M->showcar ? 3 : 4));
    sprite(12, 320.f - 128.f * P(), 150, 320.f + 128.f * P(), 406, 255);
    for (i = 0; i < (M->showcar ? 19 : 18); i++) {
        const char *q = M->showcar ? car[set][i] : foot[set][i];
        char key[8];
        u16 b[32];
        s32 k;
        key[0] = 'F'; key[1] = 'E'; key[2] = 'C'; key[3] = '_';
        for (k = 0; k < 4; k++) key[4 + k] = q[k];
        key[7] = 0;
        font(1, .4f, .7f, i < 9 ? 2 : i < 18 ? 1 : 0);
        drop(0);
        colour(150, 150, 150, 255);
        if (i < 18) {
            const u16 *s = own(key, b);
            f32 w = 0.f;
            if (i < 9) { font_orient(1); w = pieces(0.f, 0.f, s, 0); }
            pieces(320.f + (i < 9 ? -138.f : 138.f) * P() - w, label_y[i % 9], s, 1);
        } else print(320, 187, own(key, b));
    }
    if (M->showcar) rect(320.f - 52.f * P(), 201, 320.f + 52.f * P(), 202, 225, 225, 225, 255);
}

static void tabs(void) {                                /* 0x2420f0 */
    static const char key[8][8] = {"FEH_LOA", "FEH_BRI", "FEH_MAP", "FEH_STA", "FEH_CON", "FEH_AUD", "FEH_GAL", "FEH_DIS"};
    s32 r, i;
    if (M->save || M->keep || M->inside && (M->page == 5 || M->page == 6)) return;
    for (r = 0; r < 2; r++) {
        f32 x = 60.f;
        font(3, .5f, .9f, 1);
        edge(2);
        for (i = 0; i < 4; i++) x += width(T(key[r * 4 + i]));
        x = (640.f - x) / 2.f;
        for (i = 0; i < 4; i++) {
            const u16 *s = T(key[r * 4 + i]);
            if (M->tab == r * 4 + i + 1) light(); else colour(144, 98, 16, 255);
            print(x, r ? 403.f : 383.f, s);
            x += width(s) + 20.f;
        }
    }
}

static s32 brief_scrolls(void) { return M->brief < 19 && BRIEF(M->brief + 1)->msg || M->brief >= 4; }

static void helps(void) {                               /* 0x241290 */
    s32 p = M->page, in = M->inside, act = entry(M->cursor)->act, i;
    font(2, .35f, .9f, 1);
    edge(1);
    colour(150, 150, 150, 255);
    if (p == 5 && in) {
        if (!M->mapready) return;
        help(40, 393, 1, M->blipmenu ? "FE_HLPH" : "FE_HLPA");
        help(40, 408, 1, "FE_HLPE");
        help(600, 393, 2, M->blipmenu ? "FE_HLPI" : "FE_HLPO");
        help(600, 408, 2, "FE_HLPT");
        if (!M->blipmenu) help(275, 393, 0, "FE_HLPB");
        if (!HIDE_BLIPS) help(275, 408, 0, "FE_HLPC");
        return;
    }
    if (p == 6 && in) {                                 /* 0x2414fc */
        if (M->listed != 2 || M->reading) return;
        help(40, 393, 1, !M->keep ? "FE_HLPM" : M->photo < M->photos ? "FE_HLPU" : "FE_HLPW");
        help(40, 408, 1, M->keep ? "FE_HLPV" : "FE_HLPE");
        if (M->keep) help(600, 393, 2, "FE_HLPF"); else if (M->photos >= 2) help(600, 408, 2, "FE_HLPF");
        if (shots() > 10) { help(275, 393, 0, "FE_HLPP"); help(275, 408, 0, "FE_HLPQ"); }
        return;
    }
    i = 1;
    if (p == 0) i = !in;
    if (p == 2) i = !in && brief_scrolls();
    if (p == 5) i = !HIDE_BLIPS;
    if (p == 6) i = M->photos > 0;
    if (in && (act == MUS || act == SFX || act == BRI)) i = 0;
    if (i) help(40, 378, 1, "FE_HLPH");
    if (M->count >= 2 || in && p == 2) help(40, 393, 1, "FE_HLPE");
    if (in && (p == 24 || p == 3 || p == 4)) help(600, 393, 2, "FE_HLPD");
    if (p == 0 && in) help(600, 393, 2, "FE_HLPF");
    if (p == 16 || p >= 20 && p <= 22 || p >= 34 && p <= 37) return;
    if (!in) help(600, 378, 2, "FE_HLPG");
    else if (M->count >= 2) help(600, 378, 2, "FE_HLPI");
}

static s32 slot_page(void) { return M->page == 10 || M->page == 11 || M->page == 17; }

void draw(void) {                                       /* the draw of the mobile menu, 0xf3be8 */
    s32 p = M->page;
    u16 b[128];
    if (needs_target()) set_target();
    font_alpha(255.f);
    init_frame();
    font_init();
    font_back(0, 0);
    font_prop(1);
    default_state();
    render_state(6, 0); render_state(8, 0); render_state(0xe, 0); render_state(0xa, 5); render_state(0xb, 6);
    render_state(0xc, 1); render_state(9, 2); render_state(2, 3);
    font_justify(0);
    font_wrap(X(630));
    font_rjwrap(X(10));
    font_centre(X(640));
    background();
    if (p == 5) map();
    if (p == 0) stats();
    if (p == 2) brief();
    if (p == 3 && M->inside) radio_icons();
    if (p == 6) gallery();
    if (!(M->inside && (p == 5 || p == 6))) {
        font(0, 1.7f, 3.1f, 1);
        edge(2);
        blue();
        print(40, 28, T(p == 21 ? M->title : page()->title));
    }
    if (slot_page() && M->scanned != 2) message("FEM_PWT");
    else if (working()) message(p == 14 ? "FELD_WR" : p == 15 || p == 35 || p == 36 ? "FEDL_WR" : "FESZ_WR");
    else {
        if (has_text()) {
            const char *k = entry(0)->key;
            if (p == 21 || p == 22 || p == 37) k = M->msg;
            if (p == 18 && M->s[M->slot].state != 1) k = M->s[M->slot].state ? "FESZ_QC" : "FESZ_QO";
            font_wrap(X(600));
            font(1, .49f, 1.2f, 1);
            drop(2);
            grey();
            print(60, 97, own(k, b));
            font_wrap(X(630));
        }
        entries();
        tabs();
        if (p == 24) controller();
        helps();
    }
    font_flush();
}

/* ---- the saves: a thread of its own, as the game's (0x4171e8..0x419310) ---- */
static void setbuf(u32 max, u32 size) {
    s32 i;
    for (i = 0; i < 10; i++) S->setbuf[i] = 0;
    S->setbuf[0] = max == 3 ? 0 : max;
    S->setbuf[1] = max == 3 ? 3 : 0;
    S->setbuf[8] = size;
    S->setbuf[9] = malloc_(size);
}

/* callback of the scan: r3 result, r4 what the system knows of the folder */
void scan_stat(s32 *result, const u8 *get, u32 *set) {
    Slot *q = &M->s[S->arg];
    s32 i;
    result[0] = 1;                                      /* finished, nothing to read */
    S->seen = *(const s32 *)(get + 4) ? 2 : 1;
    set[0] = 0; set[1] = 1;
    if (S->seen == 2) return;
    if (*(const u32 *)(get + 0x650) & 0x50) S->seen = 3;    /* of another console or user, as 0x417ef0 */
    q->time = *(const u32 *)(get + 0x14);
    for (i = 0; i < 63 && get[0x140 + i]; i++) q->name[i] = get[0x140 + i];
    q->name[i] = 0;
}

/* callback of the deletion: the folder that was picked, without the console's question */
void delete_list(s32 *result, const u32 *get, u32 *set) {
    u32 i;
    result[0] = -4;                                     /* as 0x419154: nothing there */
    set[0] = 0; set[1] = 0; set[2] = 1;                 /* folder, no icon, CELL_SAVEDATA_OPTION_NOCONFIRM */
    for (i = 0; i < get[1]; i++) {
        const char *name = (const char *)get[2] + 0x30 * i;
        if (strcmp_(name, RECORD(S->arg))) continue;
        set[0] = (u32)name;
        result[0] = 0;
    }
}

static void scan_one(s32 i) {
    s32 r;
    S->arg = i;
    S->seen = 0;
    setbuf(3, 0xa8);
    if (!S->setbuf[9]) { M->s[i].state = 1; return; }
    r = auto_load(RECORD(i), S->setbuf, (u32)desc_stat, 0x76ad50, 3);
    free_(S->setbuf[9]);
    M->s[i].state = r == (s32)0x8002b406 || S->seen == 3 ? 2 : S->seen == 1 ? 0 : 1;
}

void job(void) {
    s32 i, n = S->arg, r = 0;
    if (!MUTEX) MUTEX = mutex_new((const char *)0x72cbd0);
    mutex_lock(MUTEX);
    BUSY = 1;
    if (S->job >= P_LIST) r = photo_job(S->job, n, M->file, M->size);
    else if (S->job == JOB_SCAN) for (i = 0; i < 8; i++) scan_one(i);
    else if (S->job == JOB_DELETE) {
        for (i = 0; i < 4; i++) S->setlist[i] = 0;
        S->setlist[2] = 0x7c2020;
        setbuf(0xa, 0x1e0);
        r = S->setbuf[9] ? fixed_delete(S->setlist, S->setbuf, (u32)desc_list, 0x76ad78, 0xffffffff, 8) : -1;
        if (S->setbuf[9]) free_(S->setbuf[9]);
        scan_one(n);
    } else {
        setbuf(3, 0xa8);
        LOADED = SAVED = 0;
        if (!S->setbuf[9]) r = -1;
        else if (S->job == JOB_LOAD) { *(s32 *)0x7c2018 = 3; r = auto_load(RECORD(n), S->setbuf, 0x76ad48, 0x76ad50, 3); }
        else { *(s32 *)0x7c201c = 2; r = auto_save(RECORD(n), S->setbuf, 0x76ad60, 0x76ad68, 2); }
        if (S->setbuf[9]) free_(S->setbuf[9]);
        if (r >= 0 && !(S->job == JOB_LOAD ? LOADED : SAVED)) r = -1;
        LOADED = SAVED = 0;                             /* the stock menu must not act on them */
    }
    *(s32 *)0x7c2014 = r;
    BUSY = 0;
    mutex_unlock(MUTEX);
    S->result = r;
    *(volatile u8 *)&S->busy = 0;
}

static void start_job(s32 kind, s32 arg) {
    S->job = kind; S->arg = arg; S->result = -1; S->busy = 1;
    if (!thread_start((u32)desc_job, 0, 2, "ps2tabs", 0, 2)) S->busy = 0;
}

/* ---- control ---- */
/* the PS3 compares 64 bits: an addition must not set the flags by itself (patch_ps2tabs.py checks the code for it) */
static s32 sum(s32 a, s32 b) { a += b; __asm__("" : "+r"(a)); return a; }

static void event(s32 e) { fe_event(AUDIO, e, 0.f, 1.f); }

static void count(void) {                               /* 0x23e440: not counted again on pages 5, 6, 2 */
    s32 i, n = 0;
    if (M->page == 5 || M->page == 6 || M->page == 2) return;
    for (i = 0; i < 11 && entry(i)->act; i++) if (entry(i)->act != TXT) n++;
    M->count = n;
}

static void go(s32 p) {                                 /* 0x23b7b0 */
    M->page = p;
    M->cursor = p == 17 ? 9 : has_text() ? 1 : 0;       /* the PS2's 0 is moved to 1 by its next frame */
    M->work = 0;
    count();
    if (slot_page() && !M->scanned) { M->scanned = 1; start_job(JOB_SCAN, 0); }
}

static void copy8(char *to, const char *from) { s32 i; for (i = 0; i < 8; i++) if (!(to[i] = from[i])) break; }
static void fail(s32 p, const char *title, const char *msg) { copy8(M->title, title); copy8(M->msg, msg); go(p); }

static void apply(void) {
    SETTING(12) = (M->music * 100 + 32) / 64;
    SETTING(11) = (M->sfx * 100 + 32) / 64;
    SETTING(16) = (s32)(M->bright * 100.f / 384.f + .5f);
    set_music(AUDIO, SETTING(12));
    set_sfx(AUDIO, SETTING(11));
    radio_auto(AUDIO, SETTING(13));
    radio_bass(AUDIO, opts() & O_BASS ? 1 : 0);
}

/* 0x233600; the game is paused by the stock InitForPause. save: 1 the script's save, 2 a failed mission, 3 a new photo */
void open_(s32 save) {
    s32 i;
    Menu *m = (Menu *)new_(sizeof(Menu));
    f32 h;
    if (!m) return;
    zero(m, 0, sizeof(Menu));
    M = m;
    if (!db_texture("ps2m00")) db_register(db_get("menu"));   /* the stock menu left it in the list, or not yet */
    for (i = 0; i < 37; i++) {
        char name[8];
        u32 t;
        name[0] = 'p'; name[1] = 's'; name[2] = '2'; name[3] = 'm'; two(name + 4, i); name[6] = 0;
        t = db_texture(name);
        if (t) ++*(s32 *)(t + 0x54);
        m->sprite[i] = t;
    }
    m->save = save == 3 ? 0 : save;
    m->shown = -1;
    m->brief = 3;
    m->half = 1100.f; m->cx = 320.f; m->cy = 224.f;
    m->speed = 150.f; m->statdir = 1; m->statcat = -1;
    m->tab = 3;
    m->music = (SETTING(12) * 64 + 50) / 100;
    m->sfx = (SETTING(11) * 64 + 50) / 100;
    m->bright = (f32)SETTING(16) * 3.84f;
    m->station = SETTING(14);
    if (m->station < 1 || m->station > 12) m->station = 1;
    h = m->half / K();
    if (m->cx - h > 0.f) m->cx = h;
    if (m->cx + h < 640.f) m->cx = 640.f - h;
    h = m->half;
    if (m->cy - h > 0.f) m->cy = h;
    if (m->cy + h < 448.f) m->cy = 448.f - h;
    if (save == 3) {
        m->keep = m->inside = photo_pack() > 0;
        m->tab = 7;
        go(6);
    } else if (save) { m->inside = 1; go(save == 1 ? 32 : 40); } else { m->page = 5; m->count = 2; }
    S->busy = 0;
    S->active = 1;
}

static void close_(void) {
    s32 i;
    if (M->page == 40 && REPLAY == 5) REPLAY = 0;       /* "no", 0xeefe8 */
    event(EV_START);
    radio_stop(AUDIO, 0, 0);
    apply();
    SETTING(14) = M->station;
    for (i = 0; i < 37; i++) if (M->sprite[i]) delete_sprite(&M->sprite[i]);
    if (M->picture) delete_sprite(&M->picture);
    if (M->file) free_(M->file);
    photo_drop();
    if (*(u32 *)(MOBILE + 0x2c)) pending(MOBILE);
    close_all(MOBILE);
    save_settings();
    S->active = 0;
    free_((u32)M);
    M = 0;
}

typedef struct { s16 lx, ly, rx, ry, l1, l2, r1, r2, up, down, left, right, start, select, square, triangle, cross, circle; } Keys;
#define NEW ((const Keys *)pad)
#define OLD ((const Keys *)(pad + 0x30))
#define PRESSED(k) (NEW->k > 0 && !OLD->k)

static void toggle(s32 act) {                           /* 0x23b3a0 */
    u32 o = opts();
    switch (act) {
    case SUBT: SETTING(24) = !SETTING(24); break;
    case HUDM:
        set_opts(o ^ O_NOHUD);
        HUD_ON = o & O_NOHUD ? 1 : 0;
        break;
    case ILU: SETTING(15) = !SETTING(15); break;
    case CDP: M->showcar ^= 1; break;
    case VIB:
        SETTING(29) = !SETTING(29);
        if (SETTING(29)) shake(pad_get(0), 300, 150, 0);
        break;
    case ART: SETTING(13) = !SETTING(13); radio_auto(AUDIO, SETTING(13)); break;
    case BAS: set_opts(o ^ O_BASS); radio_bass(AUDIO, opts() & O_BASS ? 1 : 0); break;
    case CSC: SETTING(34) = !SETTING(34); new_buttons(); break;     /* the table is built only when asked, as 0x666808 does */
    case TAR: SETTING(6) = !SETTING(6); break;
    case CAMH: SETTING(10) = !SETTING(10); break;
    }
}

static void enter(void) {                               /* 0x23a31c */
    s32 act = entry(M->cursor)->act, st;
    switch (act) {
    case GO: case BACK: case WORK: event(EV_SELECT); go(entry(M->cursor)->to); return;
    case ASK: event(EV_SELECT); go(7); return;
    case SLOT: case SSLOT:
        M->slot = M->cursor - 1;
        st = M->s[M->slot].state;
        if (act == SLOT && (st == 1 || st == 2 && M->page == 10)) { event(EV_ERROR); return; }
        event(EV_SELECT);
        go(act == SSLOT ? 18 : M->page == 10 ? 12 : 13);
        return;
    case NEWG: event(EV_SELECT); new_game(); start_loading(1, 0); close_(); return;
    case RETRY:                                         /* 0xeefb4; a checkpoint that is not there must not start a new game */
        event(EV_SELECT);
        retry_mission();
        if (TO_LOAD) start_loading(0, 0x1e); else REPLAY = 0;
        close_();
        return;
    case NORETRY: case CLOSE: close_(); return;
    }
}

static void change(s32 d) {                             /* 0x23ab0c.. and 0x23b5c0 */
    s32 act = entry(M->cursor)->act, r;
    switch (act) {
    case STAT:
        if (d > 0 ? !M->statdir : M->statdir) M->speed = M->speed == 0.f ? 150.f : 0.f;
        else if (M->speed == 0.f) M->speed = 150.f;
        else if (M->speed == 150.f) M->speed = 20.f;
        else return;
        M->statdir = d > 0;
        event(EV_MOVE);
        return;
    case BRI:
        M->bright = max_(0.f, min_(384.f, M->bright + 24.19f * (f32)d));
        SETTING(16) = (s32)(M->bright * 100.f / 384.f + .5f);
        return;
    case MUS:
        M->music = sum(M->music, 4 * d);
        if (M->music < 0) M->music = 0;
        if (M->music > 64) M->music = 64;
        apply();
        return;
    case SFX:
        M->sfx = sum(M->sfx, 4 * d);
        if (M->sfx < 0) M->sfx = 0;
        if (M->sfx > 64) M->sfx = 64;
        apply();
        return;
    case RSS:
        M->station = sum(M->station, d);
        if (M->station < 1) M->station = 12;
        if (M->station > 12) M->station = 1;
        radio_tune(AUDIO, M->station);
        event(EV_SELECT);
        return;
    case RDR:
        r = sum((s32)(opts() & O_RADAR), d);
        set_opts(opts() & ~O_RADAR | (u32)(r < 0 ? 2 : r > 2 ? 0 : r));
        event(EV_SELECT);
        return;
    }
    if (act == GO || act == ASK || act == SLOT) return;
    event(EV_SELECT);
    toggle(act);
}

static void map_limits(void) {                          /* no empty place inside the frame */
    f32 h = M->half / K();
    if (M->cx - h > 60.f) M->cx = 60.f + h;
    if (M->cx + h < 580.f) M->cx = 580.f - h;
    h = M->half;
    if (M->cy - h > 60.f) M->cy = 60.f + h;
    if (M->cy + h < 388.f) M->cy = 388.f - h;
}

/* The map opens on the player (diechrist's choice: the PS2 starts at the world's 0,0 and then keeps the last place).
   map_place is what the game's own arrow uses: inside a building it gives the place of its door. */
static void map_focus(void) {
    f32 v[4] __attribute__((aligned(8)));
    map_place(v, 0);
    M->wx = max_(-3000.f, min_(3000.f, v[0]));
    M->wy = max_(-3000.f, min_(3000.f, v[1]));
    M->cx = 320.f - M->half / K() * M->wx / 3000.f;
    M->cy = 224.f + M->half * M->wy / 3000.f;
    map_limits();
}

static void map_input(u32 pad) {                        /* 0x23bc70 */
    f32 k = K(), kx = 320.f - M->cx, ky = 224.f - M->cy, fx = kx / M->half, fy = ky / M->half, dx, dy, h;
    s32 lx = 0, ly = 0, n, step = 0;
    u32 t = ms();
    if (!M->mapready) return;
    if (M->blipmenu) {
        if (PRESSED(up)) { M->blipcur = (M->blipcur + 4) % 5; event(EV_MOVE); }
        if (PRESSED(down)) { M->blipcur = (M->blipcur + 1) % 5; event(EV_MOVE); }
        if (PRESSED(cross)) {
            event(EV_SELECT);
            set_opts(opts() ^ O_BLIPS << M->blipcur);
            M->blipcur = (M->blipcur + 1) % 5;
        }
        if (!NEW->r1) { M->blipmenu = 0; event(EV_BACK); }
        return;
    }
    if (PRESSED(circle) && !HIDE_BLIPS) {
        s32 *way = (s32 *)(MOBILE + 0x4c);
        if (*way) { event(EV_BACK); blip_clear(*way); *way = 0; }
        else {
            f32 v[4] __attribute__((aligned(8)));
            event(EV_SELECT);
            v[0] = M->wx; v[1] = M->wy; v[2] = 0.f; v[3] = 0.f;
            *way = blip_coord(4, v, 0, 2, (const char *)0x70a790);
            blip_sprite(*way, 41);
        }
    }
    if (t - M->t_zoom > 20) { step = 1; M->t_zoom = t; }
    if (step && (NEW->l2 && !NEW->r2 || NEW->r2 && !NEW->l2)) {
        if (NEW->l2) { dx = at_x(M->wx) - 320.f; dy = at_y(M->wy) - 224.f; kx -= dx; ky -= dy; }    /* towards the cursor */
        h = M->half;
        if (NEW->l2 && h < 1100.f) h += 7.f;
        if (NEW->r2 && h > 500.f) h -= 7.f;
        M->half = h;
        M->cx -= fx * h - kx;
        M->cy -= fy * h - ky;
        for (n = 0; n < 6000 && at_x(M->wx) > 576.f; n++) M->wx -= 1.f;
        for (n = 0; n < 6000 && at_x(M->wx) < 64.f; n++) M->wx += 1.f;
        for (n = 0; n < 6000 && at_y(M->wy) < 64.f; n++) M->wy -= 1.f;
        for (n = 0; n < 6000 && at_y(M->wy) > 384.f; n++) M->wy += 1.f;
    }
    lx = NEW->lx; ly = NEW->ly;
    if (NEW->up) ly = (s32)(-.6f * (f32)NEW->up);
    if (NEW->down) ly = (s32)(.6f * (f32)NEW->down);
    if (NEW->left) lx = (s32)(-.6f * (f32)NEW->left);
    if (NEW->right) lx = (s32)(.6f * (f32)NEW->right);
    h = M->half / k;
    if (step && lx > 0) {
        f32 s = (f32)lx / 128.f;
        if (M->cx + h <= 580.f || at_x(M->wx) < 320.f) { if (at_x(M->wx) < 576.f) M->wx += 14.f * s; }
        else {
            M->cx -= 7.f * s;
            for (n = 0; n < 600 && M->cx + h > 580.f && at_x(M->wx) < 320.f; n++) M->wx += 1.f;
        }
    }
    if (step && lx < 0) {
        f32 s = (f32)-lx / 128.f;
        if (M->cx - h >= 60.f || at_x(M->wx) > 320.f) { if (at_x(M->wx) > 64.f) M->wx -= 14.f * s; }
        else {
            M->cx += 7.f * s;
            for (n = 0; n < 600 && M->cx - h < 60.f && at_x(M->wx) > 320.f; n++) M->wx -= 1.f;
        }
    }
    h = M->half;
    if (step && ly > 0) {
        f32 s = (f32)ly / 128.f;
        if (M->cy + h <= 388.f || at_y(M->wy) < 224.f) { if (at_y(M->wy) < 384.f) M->wy -= 14.f * s; }
        else {
            M->cy -= 7.f * s;
            for (n = 0; n < 600 && M->cy + h > 388.f && at_y(M->wy) < 224.f; n++) M->wy -= 1.f;
        }
    }
    if (step && ly < 0) {
        f32 s = (f32)-ly / 128.f;
        if (M->cy - h >= 60.f || at_y(M->wy) > 224.f) { if (at_y(M->wy) > 64.f) M->wy += 14.f * s; }
        else {
            M->cy += 7.f * s;
            for (n = 0; n < 600 && M->cy - h < 60.f && at_y(M->wy) > 224.f; n++) M->wy += 1.f;
        }
    }
    map_limits();
    M->wx = max_(-3000.f, min_(3000.f, M->wx));
    M->wy = max_(-3000.f, min_(3000.f, M->wy));
    if (PRESSED(cross)) set_opts(opts() ^ O_LEGEND);
    if (PRESSED(r1)) { event(EV_SELECT); M->blipmenu = 1; M->blipcur = 0; }
}

static void gallery_input(u32 pad, s32 left, s32 right) {      /* 0x236ecc, 0x23d1.. */
    s32 n = shots(), at = M->photo;
    if (M->reading) return;
    if (PRESSED(triangle)) {
        if (M->keep) { M->leave = 1; return; }
        event(EV_BACK);
        M->inside = 0;
        return;
    }
    if (PRESSED(cross)) {
        event(EV_SELECT);
        M->slot = taken(at < M->photos ? at : -1);
        go(!M->keep ? 45 : at < M->photos ? 54 : 34);
        return;
    }
    if (left) at = sum(at, -1);
    if (right) at = sum(at, 1);
    if (PRESSED(l1)) at = sum(at, -10);
    if (PRESSED(r1)) at = sum(at, 10);
    if (at >= n) at = n - 1;
    if (at < 0) at = 0;
    if (at != M->photo) { M->photo = at; event(EV_MOVE); }
}

static void gallery_done(s32 p) {
    s32 i;
    M->shown = -1;
    if (p == 34) {
        if (S->result < 0) { go(53); return; }
        M->keep = 0;
        go(52);
        return;
    }
    M->photos = M->places = 0;
    for (i = 0; i < PHOTOS; i++) if (M->size[i]) { M->photos++; M->places = i + 1; }
    fail(37, "FEH_GAL", S->result < 0 ? "FES_DEE" : M->photos ? "FEG_PRS" : "FES_DSC");
}

static void files(void) {                               /* 0x23d160: the first frame shows the text, the next one works */
    s32 p = M->page;
    if (slot_page()) { if (M->scanned == 1 && !S->busy) M->scanned = 2; return; }
    if (p == 6) { gallery_files(); return; }
    if (!working()) return;
    if (M->work < 3) { M->work++; return; }
    if (M->work == 3) {
        M->work = 4;
        start_job(p == 34 ? P_SAVE : p == 36 || p == 35 && M->photos < 2 ? P_DELETE_ALL : p == 35 ? P_DELETE : p == 14 ? JOB_LOAD : p == 15 ? JOB_DELETE : JOB_SAVE, M->slot);
        return;
    }
    if (S->busy) return;
    if (p >= 34) { gallery_done(p); return; }
    if (p == 14) {
        if (S->result >= 0 && load_slot(8) & 0xff) { start_loading(0, 0x1e); close_(); }
        else fail(21, "FET_LG", "FES_LCE");
    } else if (p == 15) {
        *(u8 *)(MOBILE + 0x49) = 0;                     /* the system's list told the stock menu that it closed */
        if (M->s[M->slot].state == 1) go(16);
        else if (S->result < 0) fail(21, "FES_DEL", "FES_DEE");
        else go(11);
    } else {
        M->scanned = 0;
        if (S->result >= 0) go(20); else fail(22, "FET_SG", "FES_CMP");
    }
}

void update(void) {                                     /* 0x239fd0, 0x23ed40, 0x23ada0 */
    u32 pad = pad_get(0), t = ms();
    s32 up, down, left, right, act, p = M->page;
    static const u8 lefts[9] = {0, 4, 1, 2, 3, 8, 5, 6, 7}, rights[9] = {0, 2, 3, 4, 1, 6, 7, 8, 5}, tab_page[9] = {5, 1, 2, 5, 0, 24, 3, 6, 4};
    if (!M->opened) { M->opened = 1; M->oldx = NEW->lx; M->oldy = NEW->ly; return; }
    down = PRESSED(down) || NEW->ly >= 16 && M->oldy < 6;
    up = PRESSED(up) || NEW->ly < -15 && M->oldy >= -5;
    right = PRESSED(right) || NEW->lx >= 16 && M->oldx < 6;
    left = PRESSED(left) || NEW->lx < -15 && M->oldx >= -5;
    M->oldx = NEW->lx; M->oldy = NEW->ly;
    map_stream(1.f / 30.f, 0);
    files();
    if (!S->active) return;
    p = M->page;
    if (S->busy || working() || slot_page() && M->scanned != 2) return;
    if (M->leave) { if (NEW->triangle <= 0) close_(); return; }   /* Triangle gets into cars in the game: closed when it comes up */
    if (PRESSED(start)) { close_(); return; }
    if (!M->inside) {
        if (PRESSED(triangle)) { M->leave = 1; return; }
        if (PRESSED(cross)) {
            s32 ok = p == 6 ? M->listed == 2 && M->photos > 0 : p == 5 ? !HIDE_BLIPS : p == 2 ? brief_scrolls() : 1;
            if (ok) {
                event(EV_SELECT);
                M->inside = 1; M->cursor = 0;
                if (p == 3) radio_start(AUDIO, M->station, 0);
                if (p == 6) M->photo = M->photos - 1;
                if (p == 5) { M->mapready = 0; M->t_map = t; M->blipmenu = 0; map_focus(); }
            }
            return;
        }
        if (NEW->cross || !(left || right || up || down)) return;
        event(EV_MOVE);
        if (left) M->tab = lefts[M->tab];
        if (right) M->tab = rights[M->tab];
        if (up || down) M->tab = M->tab > 4 ? M->tab - 4 : M->tab + 4;
        go(tab_page[M->tab]);
        M->cursor = 0;
        return;
    }
    if (p == 6) { gallery_input(pad, left, right); return; }
    if (PRESSED(triangle)) {
        if (M->keep) { if (M->count >= 2) M->leave = 1; }
        else if (M->save) {
            if (p == 32 || p == 40) { M->leave = 1; return; }
            if (M->count >= 2) { event(EV_BACK); go(32); }
        } else if (M->count >= 2 || p == 2) {
            event(EV_BACK);
            M->speed = 150.f;
            if (p == 3) { radio_stop(AUDIO, 0, 0); event(35); }     /* 0x23f9f0 */
            M->inside = 0;
            M->blipmenu = 0;
        }
        return;
    }
    if (p == 5) { map_input(pad); return; }
    if (p == 2) {
        if (up && M->brief < 19 && BRIEF(M->brief + 1)->msg) { M->brief++; event(EV_MOVE); }
        else if (down && M->brief >= 4) { M->brief--; event(EV_MOVE); }
        return;
    }
    if ((up || down) && M->count >= 2) {                /* 0x23a050 */
        s32 first = has_text();
        event(EV_MOVE);
        if (down) { if (++M->cursor >= 11 || !entry(M->cursor)->act) M->cursor = first; }
        else if (--M->cursor < first) { M->cursor = 10; while (!entry(M->cursor)->act) M->cursor--; }
        return;
    }
    act = entry(M->cursor)->act;
    if (PRESSED(cross)) {
        if (act == RDR || act == RSS) change(1);
        else if (act == ILU || act == CDP || act == SUBT || act == HUDM || act == VIB || act == ART || act == BAS || act == CSC || act == TAR || act == CAMH) { event(EV_SELECT); toggle(act); }
        else if (act != STAT && act != BRI && act != MUS && act != SFX) enter();
        return;
    }
    if (p != 24 && p != 0 && p != 3 && p != 4) return;
    if (act == BRI || act == MUS || act == SFX) {       /* held: again every 201 ms; the sound when it is let go */
        if (NEW->left && t - M->t_left > 200) { M->t_left = t; left = 1; } else if (NEW->left) left = 0;
        if (NEW->right && t - M->t_right > 200) { M->t_right = t; right = 1; } else if (NEW->right) right = 0;
        if (!NEW->left && OLD->left || !NEW->right && OLD->right) event(EV_SELECT);
    }
    if (right && !left) change(1);
    if (left && !right) change(-1);
}

s32 idle(void) {                                       /* no menu on the screen: what the switches hold in place */
    if (opts() & O_NOHUD && HUD_ON) HUD_ON = 0;
    return photo_waits();                               /* a photo for the gallery: the menu opens */
}

/* which blips are drawn (0x26bb80): 1 locations, 2 contacts, 4 others */
s32 blip_shown(s32 n) {
    static const u8 group[64] = { 0,0,0,0,0,1,1,1,2,1,1,1,2,2,1,2,2,1,2,4,4,2,1,2,2,2,2,1,2,1,1,4,4,1,2,1,1,2,2,1,2,4,2,2,2,1,2,2,
        1,1,1,1,1,1,1,1,4,4,2,2,2,2,2,1 };
    u32 o = opts();
    if (n < 0 || n > 63 || !o) return 1;
    if (group[n] == 1) return !(o & O_BLIPS);
    if (group[n] == 2) return !(o & O_BLIPS << 1);
    if (group[n] == 4) return !(o & O_BLIPS << 3);
    return 1;
}

/* arrows and dots without a picture (switch 3) are left out on the menu's map only */
s32 trace_hidden(s32 i) {
    return *(u8 *)(MOBILE + 0x70) && opts() & O_BLIPS << 2 && !*(u8 *)(0xa9efa8 + i * 0x28 + 0x24);
}

s32 radar_mode(void) { return opts() & O_RADAR; }
s32 gangs_hidden(void) { return opts() & O_BLIPS << 4; }

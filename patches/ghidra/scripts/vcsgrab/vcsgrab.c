/* vcsgrab: the grab of GTA Vice City Stories (PS2, SLUS_215.90) for the player of San Andreas. PPC32 code without globals.
   VCS: a fight state has 64 bytes in GAME.DTZ { push x y z; -; place x y z; -; clips; ways out; ms; flags (8: partner is
   aligned) ... damage window, speed }, 0x123ba8 runs it, 0x1d6800 aligns the partner every frame, 0x1237a0 walks. The numbers
   below are its table; the state's number in it stands beside each row. Two tasks of our own do it here: the player's, which
   has the whole state (128 bytes, the size of the game's task pool), and the victim's. */
typedef unsigned char u8; typedef unsigned short u16; typedef short s16; typedef unsigned int u32; typedef int s32; typedef float f32;
typedef struct { f32 x, y, z; } V3;

#define U(p, o) (*(u32 *)((p) + (o)))
#define S(p, o) (*(s32 *)((p) + (o)))
#define F(p, o) (*(f32 *)((p) + (o)))
#define H(p, o) (*(u16 *)((p) + (o)))
#define B(p, o) (*(u8 *)((p) + (o)))
#define STEP F(0xa77e1c, 0)             /* 1.0 = 1/50 s */
#define MS U(0xa77df0, 0)
#define PI 3.14159265f

enum { CLUMP = 0x18, MATRIX = 0x14, SPEED = 0x44, NO_HIT = 0x128, INTEL = 0x43c, PLAYER = 0x440, STANDING = 0x480, BONES_DONE = 0x488,
       GROUP = 0x4dc, MOVE = 0x4e0, SLOPE = 0x530, HEALTH = 0x540, HEADING = 0x558, WANTED_HEADING = 0x55c };

extern u32 anim_block(const char *), anim_get(const char *, u32), blend(u32 clump, u32 hier, s32 flags, f32 delta);
extern u32 blend_id(u32 clump, u32 group, u32 id, f32 delta), assoc_of(u32 clump, s32 one, u32 hier), assoc_id(u32 clump, u32 id);
extern void anim_time(u32 assoc, f32 t);
extern u32 task_new(u32 size);
extern void set_task(u32 mgr, u32 task, s32 slot, s32 force), set_second(u32 mgr, u32 task, s32 slot);
extern u32 active_task(u32 mgr), sub_task(u32 mgr, s32 i), find_task(u32 mgr, s32 type);
extern s32 vcall(u32 object, u32 a, u32 b, u32 c, u32 offset);
extern void ref_add(u32 entity, u32 *at), ref_del(u32 entity, u32 *at);
extern void ped_state(u32 ped, s32 state), bone(u32 ped, V3 *out, s32 id, s32 update), to_frame(u32 ped), frame_done(u32 ped);
extern void calc_new(u32 *buf, u32 attacker, u32 pad, s32 weapon, s32 piece, s32 zero, f32 damage), calc_del(u32 *);
extern void calc_do(u32 *calc, u32 ped, u32 *response, s32 set);
extern void hurt_new(u32 *buf, u32 attacker, u32 time, s32 weapon, s32 piece, s32 side, s32 zero, s32 car), hurt_del(u32 *);
extern s32 hurt_affects(u32 *event, u32 ped);
extern void event_add(u32 group, u32 *event, s32 zero), crime(s32 kind, u32 victim, u32 player);
extern void sound(u32 audio, u32 event, u32 p1, u32 p2, u32 other, s32 a, s32 b, s32 c, f32 volume, f32 speed);
extern void say(u32 ped, s32 what, s32 delay, u32 p1, s32 a, s32 b, s32 c, f32 volume);
extern u32 ped_pad(u32 ped);
extern void clear_target(u32 ped);
extern s32 stick_x(u32 pad), stick_y(u32 pad), held(s32 action, u32 zero), tapped(s32 action, u32 zero), is_player(u32 ped);
extern s32 line_clear(const V3 *, const V3 *, s32 buildings, s32 cars, s32 peds, s32 objects, s32 dummies, s32 through);
extern f32 atan2_(f32 y, f32 x);
#define sqrt_ __builtin_sqrtf
extern const u32 vt_player[], vt_victim[];

/* ---- the clips (vcs_grab.py puts them in ped.ifp) and where a partner is held: bone and place.
   Sideways 1 to 3 cm other than in Vice City Stories: arms and shoulders of San Andreas are of another length, so that his chest is where it is there */
enum { GRAB, IDLE, IDLE_V, SHOVE, SHOVE_V, JAB, JAB_V, STOM, STOM_V, SHOVE_RE, FALL, FALL_END, KO, KO_V, KO_RE, KO_RE_V, FWD, FWD_V,
       R_GRAB, R_IDLE, R_IDLE_V, R_END, R_END_V, R_SNAP, R_SNAP_V, R_HI, R_HI_V, R_LO, R_LO_V, R_KNEE, R_KNEE_V, CLIPS };
typedef struct { char name[20]; u8 bone, loop; s16 at[3]; } Clip;       /* at: 1/100 m */
static const Clip clip[CLIPS] = {
    {"Fight_grab", 34, 0, {0, 20, -17}}, {"Fight_grab_idle", 34, 1, {17, 20, -17}}, {"Fight_grabbed_idle", 3, 1, {0, 0, 0}},
    {"Fight_shove", 34, 0, {17, 20, -17}}, {"Fight_shoved", 3, 0, {0, 0, 0}},
    {"Fight_grab_jab", 34, 0, {17, 23, -12}}, {"Fight_grabbed_jab", 3, 0, {0, 0, 0}},
    {"Fight_grab_stom", 24, 0, {-13, 23, -12}}, {"Fight_grabbed_stom", 3, 0, {0, 0, 0}},
    {"Fight_shove_re", 0, 0, {0, 0, 0}}, {"Fight_shoved_fall", 0, 1, {0, 0, 0}}, {"Fight_shoved_end", 0, 0, {0, 0, 0}},
    {"Fight_grab_ko", 34, 0, {17, 20, -17}}, {"Fight_grabbed_ko", 3, 0, {0, 0, 0}},
    {"Fight_grab_ko_re", 0, 0, {0, 0, 0}}, {"Fight_grabbed_ko_re", 0, 0, {0, 0, 0}},
    {"Fight_grab_fwd", 34, 1, {19, 20, -17}}, {"Fight_grabbed_fwd", 3, 1, {0, 0, 0}},
    {"Fight_grb_r", 24, 0, {0, 0, 0}}, {"Fight_grb_idl", 24, 1, {2, 0, 0}}, {"Fight_grbd_idl", 4, 1, {-10, 5, 10}},
    {"Fight_grb_r_end", 0, 0, {0, 0, 0}}, {"Fight_grbd_r_end", 0, 0, {0, 0, 0}},
    {"Fight_grb_snap", 24, 0, {2, 0, 0}}, {"Fight_grbd_r_snap", 4, 0, {-10, 5, 10}},
    {"Fight_grb_r_hi", 24, 0, {2, 0, 0}}, {"Fight_grbd_r_hi", 4, 0, {-10, 5, 10}},
    {"Fight_grb_r_lo", 24, 0, {2, 0, 0}}, {"Fight_grbd_r_lo", 4, 0, {-10, 5, 10}},
    {"Fight_grb_r_knee", 24, 0, {2, 0, 0}}, {"Fight_grbd_r_knee", 4, 0, {-10, 5, 10}}};

/* ---- the states: clips of the two, the hit (1/254 of the clip, 0 = none), its damage, the ways out by button and where a
   button pressed early takes effect (gate), what follows at the end, the speed (1/100) */
enum { S_GRAB, S_IDLE, S_WALK, S_JAB, S_STOM, S_KO, S_KO_RE, S_SHOVE, S_SHOVE_RE, S_RGRAB, S_RIDLE, S_SNAP, S_REND, S_RHI, S_RLO,
       S_RKNEE, S_OUT, NONE = 255 };
typedef struct { u8 mine, his, from, to, damage, light, heavy, grab, gate, next, held, speed; } State;
static const State state[S_OUT] = {
    /* 51 */ {GRAB, NONE, 76, 152, 0, NONE, NONE, NONE, 0, S_OUT, 0, 150},
    /* 52 */ {IDLE, IDLE_V, 0, 0, 0, S_JAB, S_KO, S_SHOVE, 0, S_IDLE, 1, 100},
    /* 53 */ {FWD, FWD_V, 0, 0, 0, S_JAB, S_KO, S_SHOVE, 0, S_WALK, 1, 130},
    /* 57 */ {JAB, JAB_V, 102, 254, 15, S_STOM, S_KO, NONE, 0x78, S_IDLE, 1, 139},
    /* 59 */ {STOM, STOM_V, 102, 254, 15, S_JAB, S_KO, NONE, 0x71, S_IDLE, 1, 139},
    /* 61 */ {KO, KO_V, 0, 0, 0, NONE, NONE, NONE, 0, S_KO_RE, 1, 130},
    /* 63 */ {KO_RE, KO_RE_V, 1, 254, 32, NONE, NONE, NONE, 0, S_OUT, 0, 100},
    /* 75 */ {SHOVE, SHOVE_V, 0, 0, 0, NONE, NONE, NONE, 0, S_SHOVE_RE, 1, 130},
    /* 77 */ {SHOVE_RE, FALL, 1, 254, 10, NONE, NONE, NONE, 0, S_OUT, 0, 100},
    /* 36 */ {R_GRAB, NONE, 152, 254, 0, NONE, NONE, NONE, 0, S_OUT, 0, 100},
    /* 37 */ {R_IDLE, R_IDLE_V, 0, 0, 0, S_RHI, S_RKNEE, S_SNAP, 0, S_RIDLE, 1, 100},
    /* 39 */ {R_SNAP, R_SNAP_V, 0, 0, 0, NONE, NONE, NONE, 0, S_REND, 1, 100},
    /* 41 */ {R_END, R_END_V, 1, 254, 0, NONE, NONE, NONE, 0, S_OUT, 0, 100},
    /* 45 */ {R_HI, R_HI_V, 152, 254, 15, S_RLO, NONE, NONE, 0xf7, S_RIDLE, 1, 100},
    /* 47 */ {R_LO, R_LO_V, 114, 254, 15, NONE, NONE, NONE, 0, S_RIDLE, 1, 100},
    /* 49 */ {R_KNEE, R_KNEE_V, 127, 254, 20, NONE, NONE, NONE, 0, S_RIDLE, 1, 115}};

typedef struct {                        /* the player's task */
    u32 vt, parent, ped, vic, vtask, block;
    u32 hier;
    f32 heading;
    u8 st, hit, press, keys, air, done, pad[2];
    f32 ease, from[4];                  /* 0 .. 1 since he was taken; where he stood and looked then */
} Player;
typedef struct {                        /* the victim's task */
    u32 vt, parent, ped, master, hier, until, by;
    u8 what, done, pad[2];
} Victim;
enum { LIGHT = 1, CROSS = 2, AIM = 0x24, HEAVY = 0x62 };          /* actions of the button table: Circle, Cross, aim, Triangle */
enum { V_HELD, V_THROWN, V_FALL, V_END, V_FLOOR, V_UP, V_NECK };
_Static_assert(sizeof(Player) <= 128 && sizeof(Victim) <= 128, "a task has 128 bytes");

static f32 *matrix(u32 ped) { return (f32 *)U(ped, MATRIX); }
static const V3 *place(u32 ped) { return U(ped, MATRIX) ? (const V3 *)(U(ped, MATRIX) + 0x30) : (const V3 *)(ped + 4); }
static f32 health(u32 ped) { return F(ped, HEALTH); }

static u32 play(u32 ped, u32 block, s32 n, s32 speed) {
    u32 h = anim_get(clip[n].name, block), a = h ? blend(U(ped, CLUMP), h, 0x41 | clip[n].loop << 1, 4.0f) : 0;
    if (a) {
        anim_time(a, 0.0f);
        H(a, 0x2e) = (H(a, 0x2e) & ~0xe) | 0x41 | clip[n].loop << 1;
        F(a, 0x24) = speed * 0.01f;
    }
    return a ? h : 0;
}

/* 0..254; past the end or gone: 255 */
static s32 progress(u32 ped, u32 hier) {
    u32 a = hier ? assoc_of(U(ped, CLUMP), 1, hier) : 0;
    f32 t;
    if (!a || F(a, 0x1c) < 0.0f) return 255;
    t = F(a, 0x20) / F(hier, 0x10);
    return t >= 0.999f ? 255 : (s32)(t * 254.0f);
}

/* the bone where the ped stands now; the flag "bones done" goes, so that the picture is made from the last place */
static void bone_now(u32 ped, V3 *out, s32 id) {
    to_frame(ped); frame_done(ped);
    U(ped, BONES_DONE) &= ~0x200000u;
    bone(ped, out, id, 1);
    U(ped, BONES_DONE) &= ~0x200000u;
}

static void stand(u32 ped) { blend_id(U(ped, CLUMP), U(ped, GROUP), 3, 4.0f); }

/* ---- damage ---- */
/* anim 0xc0: only what he thinks of it (fight, flee), no fall; 0xbf: the game chooses */
static void hurt(u32 vic, u32 by, f32 damage, s32 tell, s32 anim) {
    u32 calc[8], event[24];
    calc_new(calc, by, 0, 0, 3, 0, damage);
    hurt_new(event, by, MS, 0, 3, 0, 0, 0);
    if (hurt_affects(event, vic)) {
        if (damage > 0.0f) calc_do(calc, vic, event + 13, 1);
        if (tell) {
            event[10] = anim;
            if (anim != 0xbf) *(f32 *)&event[11] = 4.0f;
            event_add(U(vic, INTEL) + 0x68, event, 0);
        }
    }
    hurt_del(event);
    calc_del(calc);
}

static void strike(Player *g, s32 damage, s32 heavy) {
    if (!g->vic) return;
    hurt(g->vic, g->ped, damage, 0, 0);
    crime(2, g->vic, g->ped);
    sound(g->ped + 0x138, U(0xb89bb4 + 4 * 0x88 + 0x5c, heavy ? 8 : 0), 0, 0, g->vic, 0, 0, 0, 0.0f, 1.0f);  /* melee.dat UNARMED_1 */
    if (health(g->vic) >= 1.0f) say(g->vic, 0x159, 0, 0, 0, 0, 0, 1.0f);
}

/* ---- the victim ---- */
static void let_go(Player *g, s32 what) {
    u32 ped = g->ped, vic = g->vic;
    Victim *v = (Victim *)g->vtask;
    if (v) { v->master = 0; v->what = what; v->until = 0; if (what == V_HELD) v->done = 1; }
    if (ped) U(ped, NO_HIT) = 0;
    if (vic) { U(vic, NO_HIT) = 0; ref_del(vic, &g->vic); }
    g->vic = 0; g->vtask = 0;
}

static s32 take(Player *g) {
    u32 vic = g->vic, mgr = U(vic, INTEL) + 4, t = active_task(mgr), fight = sub_task(mgr, 0);
    Victim *v;
    if (!matrix(vic) || (t && !vcall(t, vic, 2, 0, 0x1c))) return 0;
    if (fight) { vcall(fight, vic, 2, 0, 0x1c); set_second(mgr, 0, 0); }
    v = (Victim *)task_new(sizeof *v);
    if (!v) return 0;
    v->parent = 0; v->vt = (u32)vt_victim;
    v->ped = vic; v->master = (u32)g; v->hier = 0; v->until = 0; v->by = g->ped; v->what = V_HELD; v->done = 0;
    if (v->by) ref_add(v->by, &v->by);
    set_task(mgr, (u32)v, 0, 1);
    g->vtask = (u32)v;
    U(vic, NO_HIT) = g->ped; U(g->ped, NO_HIT) = vic;
    g->ease = 0.0f;
    g->from[0] = matrix(vic)[12]; g->from[1] = matrix(vic)[13]; g->from[2] = matrix(vic)[4]; g->from[3] = matrix(vic)[5];
    return 1;
}

/* the held one's place, 0x1d6800: his bone at the holder's bone, both with the place of their clip. In Vice City Stories he is there at once,
   half a metre in one picture, and then swings round with the hand while the clips change; here he is drawn from where he stood
   in the 1/4 s the change takes (diechrist: it flickered) */
static s32 align(Player *g) {
    u32 ped = g->ped, vic = g->vic;
    const State *s = &state[g->st];
    const Clip *a = &clip[s->mine], *b = &clip[s->his];
    f32 *m = matrix(ped), *w = matrix(vic), k = g->st >= S_RGRAB ? 1.0f : -1.0f, p[3], l[3], h, x, e;
    V3 pa, pb;
    s32 i;
    if (!m || !w) return 0;
    bone_now(ped, &pa, a->bone); bone_now(vic, &pb, b->bone);
    p[0] = pb.x - w[12]; p[1] = pb.y - w[13]; p[2] = pb.z - w[14];
    for (i = 0; i < 3; i++) l[i] = p[0] * w[4 * i] + p[1] * w[4 * i + 1] + p[2] * w[4 * i + 2] + b->at[i] * 0.01f;
    if (g->ease < 1.0f) g->ease += STEP / 50.0f * 4.0f;
    if (g->ease > 1.0f) g->ease = 1.0f;
    e = g->ease * g->ease * (3.0f - 2.0f * g->ease);
    for (i = 0; i < 2; i++) {                           /* m[4 + i]: ahead; to the right is (y, -x) of it */
        x = (&pa.x)[i] + (m[i] * a->at[0] + m[4 + i] * a->at[1] + m[8 + i] * a->at[2]) * 0.01f - k * (m[i] * l[0] + m[4 + i] * l[1]);
        w[12 + i] = g->from[i] + (x - g->from[i]) * e;
        p[i] = g->from[2 + i] + (k * m[4 + i] - g->from[2 + i]) * e;
    }
    x = p[0] * p[0] + p[1] * p[1];
    if (x > 0.0001f) { x = 1.0f / sqrt_(x); p[0] *= x; p[1] *= x; } else { p[0] = k * m[4]; p[1] = k * m[5]; }
    w[0] = p[1]; w[1] = -p[0]; w[4] = p[0]; w[5] = p[1];
    w[2] = w[6] = w[8] = w[9] = 0.0f; w[10] = 1.0f;
    h = atan2_(-p[0], p[1]);
    F(vic, HEADING) = F(vic, WANTED_HEADING) = h;
    /* both go on together until the next frame */
    F(vic, SPEED) = F(ped, SPEED); F(vic, SPEED + 4) = F(ped, SPEED + 4);
    F(vic, MOVE) = k * F(ped, MOVE); F(vic, MOVE + 4) = k * F(ped, MOVE + 4);
    to_frame(vic); frame_done(vic);
    p[2] = w[14] - m[14];
    return p[2] < 1.0f && p[2] > -1.0f;
}

s32 victim_run(Victim *v, u32 ped) {
    s32 at;
    if (v->done || (v->what == V_HELD && !v->master)) { stand(ped); return 1; }
    U(ped, SLOPE) |= 8;
    if (v->what == V_HELD) return 0;                    /* the player's task moves him */
    F(ped, WANTED_HEADING) = F(ped, HEADING);
    at = progress(ped, v->hier);
    switch (v->what) {
    case V_THROWN:                                      /* 64, ends on the floor (95) */
    case V_NECK:                                        /* 42 */
        if (at < 255) return 0;
        v->what = V_FLOOR; v->until = MS + 1000;
        break;
    case V_FALL:                                        /* 78, 79: until he is on the ground */
        if (S(ped, STANDING) >= 0) return 0;
        v->hier = play(ped, anim_block("ped"), FALL_END, 100);
        v->what = V_END;
        return 0;
    case V_END:                                         /* 80 */
        if (at < 255) return 0;
        v->what = V_FLOOR; v->until = MS + 1000;
        break;
    case V_FLOOR:
        U(ped, BONES_DONE) |= 0x800;                    /* fallen down */
        if (health(ped) < 1.0f) {                       /* the game's own death, which keeps him lying */
            if (v->until) { hurt(ped, v->by, 0.0f, 1, 0x24); v->until = 0; }
            return 0;
        }
        if (MS < v->until) return 0;
        blend_id(U(ped, CLUMP), 0, 0x70, 4.0f);
        v->hier = 0; v->what = V_UP;
        return 0;
    case V_UP:
        if ((v->hier = assoc_id(U(ped, CLUMP), 0x70)) && F(v->hier, 0x20) < F(U(v->hier, 0x14), 0x10) * 0.98f) return 0;
        stand(ped);
        ped_state(ped, 1);
        if (v->by) hurt(ped, v->by, 0.0f, 1, 0xc0);
        return 1;
    }
    return 0;
}

static s32 kind_of(u32 event) { return vcall(event, 0, 0, 0, 8); }

/* the held one does nothing of his own; what is stronger than the grab gets through */
s32 victim_abort(Victim *v, u32 ped, s32 priority, u32 event) {
    s32 yes = priority == 2 || v->done;
    if (!yes && priority == 1 && event && (kind_of(event) == 0x42 || kind_of(event) == 0x5d || vcall(event, 0, 0, 0, 0xc) == 0x47))
        yes = 1;                                        /* in water, stuck in the air, a script's order: as CTaskSimpleFall's */
    else if (!yes && priority == 1 && event && kind_of(event) == 9)
        yes = health(ped) < 1.0f ? v->what == V_HELD || v->what == V_FLOOR : S(event, 0x18) >= 0x31 && S(event, 0x18) != 0x36;
    if (yes) v->done = 1;
    return yes;
}

void victim_gone(Victim *v) {
    if (v->master) { ((Player *)v->master)->vtask = 0; v->master = 0; }
    if (v->by) ref_del(v->by, &v->by);
}

/* ---- the player ---- */
static void enter(Player *g, s32 st) {
    const State *s;
    g->st = st; g->hit = 0; g->press = 0;
    if (st == S_OUT) return;
    s = &state[st];
    g->hier = play(g->ped, g->block, s->mine, s->speed);
    if (!g->hier) { g->done = 1; return; }
    if (g->vtask && s->his != NONE) ((Victim *)g->vtask)->hier = play(g->vic, g->block, s->his, s->speed);
}

/* 63, 77, 41: he leaves the hands */
static void throw_(Player *g, f32 ahead, f32 up, s32 what) {
    f32 *m = matrix(g->ped);
    u32 vic = g->vic;
    if (!vic) return;
    if (what == V_NECK) hurt(vic, g->ped, 1000.0f, 0, 0), crime(0x12, vic, g->ped), sound(g->ped + 0x138, U(0xb89bb4 + 4 * 0x88 + 0x5c, 8), 0, 0, vic, 0, 0, 0, 0.0f, 1.0f);
    else strike(g, state[g->st].damage, 1);
    let_go(g, what);
    if (ahead > 0.0f) {                                 /* CPhysical::ApplyMoveForce, a ped weighs 70 */
        F(vic, SPEED) = m[4] * ahead / 70.0f; F(vic, SPEED + 4) = m[5] * ahead / 70.0f; F(vic, SPEED + 8) = up / 70.0f;
        U(vic, STANDING) &= 0x7fffffffu;
    }
}

/* The stick, seen from the camera, says where they go: he turns there and the held one with him, and they walk where he looks. Wanted by
   diechrist: in Vice City Stories (0x1237a0) the stick only pushes, with 0x2d / 255 * 10, and he does not turn. The push is that one; the
   turn moves the held one, 0.57 m away, as fast as the walk does (1.26 m/s): 2.2 radians a second. From behind (no clip to walk) he turns only. */
static s32 walk(Player *g, u32 pad) {
    f32 x = stick_x(pad) / 128.0f, y = -stick_y(pad) / 128.0f, n = x * x + y * y, fx, fy, wx, wy, c, z, t, *m = matrix(g->ped);
    u32 cam = 0xa5ed98 + B(0xa5eb17, 0) * 0x210;
    const V3 *from = place(g->ped), *his = place(g->vic);
    V3 to;
    if (n < 0.01f || !m) return 0;
    fx = F(cam, 0); fy = F(cam, 4); c = sqrt_(fx * fx + fy * fy);
    if (c <= 0.01f) return 0;
    n = sqrt_(n); fx /= c * n; fy /= c * n;
    if (n > 1.0f) n = 1.0f;
    wx = fx * y + fy * x; wy = fy * y - fx * x;         /* the way to go, length 1 */

    c = wx * m[4] + wy * m[5]; z = m[4] * wy - m[5] * wx;                       /* cosine and sine of what is left to turn */
    t = 2.2f / 50.0f * STEP;
    if (t > 0.3f) t = 0.3f;
    if (c > 0.0f && z < t && z > -t) { fx = wx; fy = wy; }
    else {
        if (z < 0.0f) t = -t;
        c = sqrt_(1.0f - t * t);
        fx = m[4] * c - m[5] * t; fy = m[5] * c + m[4] * t;
    }
    c = his->x - from->x; z = his->y - from->y; t = sqrt_(c * c + z * z) + 0.3f;
    to.z = from->z;
    to.x = from->x + fx * t; to.y = from->y + fy * t;
    c = line_clear(from, &to, 1, 1, 0, 1, 0, 0) ? 1.0f : 0.0f;
    if (c == 0.0f) {                                    /* a wall there: only when he is in one already */
        to.x = from->x + m[4] * t; to.y = from->y + m[5] * t;
        if (!line_clear(from, &to, 1, 1, 0, 1, 0, 0)) c = 1.0f;
    }
    if (c != 0.0f) {
        m[0] = fy; m[1] = -fx; m[2] = 0.0f; m[4] = fx; m[5] = fy; m[6] = 0.0f; m[8] = m[9] = 0.0f; m[10] = 1.0f;
        g->heading = atan2_(-fx, fy);
        F(g->ped, HEADING) = F(g->ped, WANTED_HEADING) = g->heading;
    }
    c = wx * m[4] + wy * m[5];                          /* not while he still looks elsewhere */
    if (g->st == S_WALK && c > 0.0f) {
        to = *his;
        to.x += m[4] * 0.5f; to.y += m[5] * 0.5f;
        if (line_clear(from, &to, 1, 1, 0, 1, 0, 0)) F(g->ped, MOVE + 4) += 45.0f / 255.0f * 10.0f / 70.0f * STEP * n * c;
    }
    return 1;
}

static s32 reaches(Player *g) {
    const Clip *a = &clip[state[g->st].mine];
    f32 *m = matrix(g->ped), d = 0.0f, x;
    V3 pa, pb;
    s32 i;
    if (!m || S(g->vic, STANDING) >= 0 || health(g->vic) < 1.0f) return 0;
    bone_now(g->ped, &pa, a->bone); bone_now(g->vic, &pb, 3);
    for (i = 0; i < 3; i++) {
        x = (&pa.x)[i] + (m[i] * a->at[0] + m[4 + i] * a->at[1] + m[8 + i] * a->at[2]) * 0.01f - (&pb.x)[i];
        if (i < 2) d += x * x;
    }
    return d < 0.65f * 0.65f;                           /* the hit's ball of 0.3 m and a chest of 0.35 m */
}

s32 player_run(Player *g, u32 ped) {
    u32 pad = ped_pad(ped), pd = U(ped, PLAYER);
    const State *s;
    s32 at, keys, down, want = NONE;
    if (g->done || g->st == S_OUT || !pad) goto out;
    s = &state[g->st];
    U(ped, SLOPE) |= 8;
    F(ped, HEADING) = F(ped, WANTED_HEADING) = g->heading;
    if (pd) F(pd, 0xc) = F(pd, 0x10) = F(pd, 0x14) = 0.0f;
    g->air = S(ped, STANDING) < 0 ? 0 : g->air < 100 ? g->air + 1 : g->air;
    if (H(pad, 0x110) || g->air > 15) goto out;
    if (s->held && (!g->vic || !g->vtask)) goto out;    /* he is gone, or something stronger took him */
    at = progress(ped, g->hier);

    /* buttons: Cross grabs and shoves (Triangle in Vice City Stories), the light and the heavy attack are the game's two. From the button
       table itself: CPad::GetSprint says no while somebody is locked on, and the heavy attack wants the aim button held */
    keys = ((held(LIGHT, 0) & 255) != 0) | ((held(HEAVY, 0) & 255) != 0) << 1 | ((held(CROSS, 0) & 255) != 0) << 2;
    if (U(ped, 0x71c) && !(held(AIM, 0) & 255)) clear_target(ped);
    down = keys & ~g->keys;
    g->keys = keys;
    if (down & 4 && s->grab != NONE) want = s->grab;
    else if (down & 1 && s->light != NONE) want = s->light;
    else if (down & 2 && s->heavy != NONE) want = s->heavy;
    if (want != NONE) g->press = want + 1;

    if (!s->held && s->his == NONE) {                   /* reaching for him */
        if (!g->vic) { if (at == 255) goto out; return 0; }
        if (at != 255 && at >= s->from && at <= s->to && reaches(g)) {
            if (!take(g)) goto out;
            enter(g, g->st == S_GRAB ? S_IDLE : S_RIDLE);
            if (g->done) goto out;
            if (!align(g)) goto out;
            return 0;
        }
        if (at == 255) goto out;
        return 0;
    }
    if (s->held && s->damage && !g->hit && at >= s->from) {
        g->hit = 1;
        strike(g, s->damage, g->st == S_STOM || g->st == S_RKNEE);
        if (health(g->vic) < 1.0f) {                    /* dead in the hands: the game's own fall */
            u32 vic = g->vic;
            let_go(g, V_HELD);
            hurt(vic, ped, 0.0f, 1, 0xbf);
            goto out;
        }
    }
    if (g->st == S_RIDLE && !g->press) walk(g, pad);
    if (g->press && (clip[s->mine].loop || at >= s->gate)) enter(g, g->press - 1);
    else if (g->st == S_IDLE || g->st == S_WALK) {
        want = walk(g, pad) ? S_WALK : S_IDLE;
        if (want != g->st) enter(g, want);
    } else if (at == 255 && s->next != g->st) {         /* a clip that goes round needs no new start */
        want = s->next;
        if (want == S_OUT) goto out;
        enter(g, want);
        if (want == S_KO_RE) throw_(g, 7.0f, 5.0f, V_THROWN);
        if (want == S_SHOVE_RE) throw_(g, 9.0f, 7.0f, V_FALL);
        if (want == S_REND) throw_(g, 0.0f, 0.0f, V_NECK);
    }
    if (g->done) goto out;
    if (state[g->st].held && !align(g)) goto out;
    return 0;
out:
    if (g->vic) let_go(g, V_HELD);
    if (g->hier) { g->hier = 0; stand(ped); }
    g->st = S_OUT; g->done = 1;
    return 1;
}

s32 player_abort(Player *g, u32 ped, s32 priority, u32 event) {
    /* as CTaskSimpleFight's, but without an event no: with a car within 10 m CPlayerInfo::Process asks that every frame */
    s32 p = event ? vcall(event, 0, 0, 0, 0xc) : 0;
    if (priority != 2 && (priority != 1 || p <= 0x1f || p == 0x3c)) return 0;
    if (g->vic) let_go(g, V_HELD);
    if (g->hier) { g->hier = 0; stand(ped); }
    g->st = S_OUT; g->done = 1;
    return 1;
}

void player_gone(Player *g) { if (g->vic) let_go(g, V_HELD); }

/* a copy has nobody: it ends at once */
u32 player_copy(Player *g) {
    Player *n = (Player *)task_new(sizeof *n);
    if (n) { n->parent = 0; n->vt = (u32)vt_player; n->ped = n->vic = n->vtask = n->hier = 0; n->st = S_OUT; n->done = 1; }
    return (u32)n;
}
u32 victim_copy(Victim *g) {
    Victim *n = (Victim *)task_new(sizeof *n);
    if (n) { n->parent = 0; n->vt = (u32)vt_victim; n->ped = n->master = n->hier = n->by = 0; n->what = V_HELD; n->done = 1; }
    return (u32)n;
}

/* ---- the start: in the player's fight (0x529898), with a target and Cross ---- */
s32 try_grab(u32 ped, u32 vic, s32 weapon, u32 pad) {
    u32 mgr, t, i;
    const V3 *a, *b;
    f32 x, y, d, h, *m = matrix(ped), *w;
    Player *g;
    static const u16 busy[] = {205, 207, 210, 211, 212, 213, 214, 217, 218, 240, 241, 401};
    if (weapon > 1 || !vic || H(pad, 0x110) || !(tapped(CROSS, 0) & 255) || !m) return 0;
    if (B(vic, 0x36) >> 5 != 3 || is_player(vic) || health(vic) < 1.0f || S(vic, STANDING) >= 0 || U(vic, STANDING) >> 0x17 & 1 ||
        U(vic, 0xfc) || U(ped, 0xfc) || S(ped, STANDING) >= 0 || !(w = matrix(vic)) || (U(vic, BONES_DONE) & 0x800)) return 0;
    a = place(ped); b = place(vic);
    x = b->x - a->x; y = b->y - a->y; d = sqrt_(x * x + y * y);
    if (d > 1.6f || d < 0.05f || b->z - a->z > 0.7f || b->z - a->z < -0.7f) return 0;      /* melee.dat: RANGES 1.6 */
    if (!line_clear(a, b, 1, 1, 0, 1, 0, 0)) return 0;
    mgr = U(vic, INTEL) + 4;
    for (i = 0; i < sizeof busy / 2; i++) if (find_task(mgr, busy[i])) return 0;           /* falling, getting up, dying */
    mgr = U(ped, INTEL) + 4;
    if ((t = sub_task(mgr, 0))) { if (!vcall(t, ped, 2, 0, 0x1c)) return 0; set_second(mgr, 0, 0); }
    g = (Player *)task_new(sizeof *g);
    if (!g) return 0;
    h = atan2_(-x, y);
    g->parent = 0; g->vt = (u32)vt_player; g->ped = ped; g->vic = vic; g->vtask = 0; g->block = anim_block("ped");
    g->hier = 0; g->heading = h; g->press = 0; g->keys = 7; g->air = 0; g->done = 0;
    ref_add(vic, &g->vic);
    set_task(mgr, (u32)g, 3, 0);
    /* behind him: he looks the same way */
    enter(g, (w[4] * x + w[5] * y) / d > 0.5f ? S_RGRAB : S_GRAB);
    return 1;
}

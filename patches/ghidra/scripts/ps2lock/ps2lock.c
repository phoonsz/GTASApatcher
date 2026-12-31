/* How the PS2 (v1.03, SLUS-20946) takes, keeps, changes and loses a lock-on target, for the PS3 executable.
   lock_on         CTaskSimplePlayerOnFoot::ProcessPlayerWeapon 0x463bb0, the part 0x464efc..0x4654c0
   find_target     CPlayerPed::FindWeaponLockOnTarget 0x1a4260
   evaluate        CPlayerPed::EvaluateTarget 0x1a5520
   priority        CPlayerPed::FindTargetPriority 0x1a5420
   vehicle_wise    CPlayerPed::PedCanBeTargettedVehicleWise 0x1a4090 (the PS3's 0x46f40c always says yes)
   Compiled for PPC32 by patch_ps2lock.py; the functions declared here are the game's own. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
#define AT(t, p, o) (*(t *)((char *)(p) + (o)))
#define GLOBAL(t, a) (*(t *)(a))

/* the PS3 game's own functions (addresses in patch_ps2lock.py) */
int pressed_now(int action), pressed(int action, void *amount), walk_lr(void *pad), walk_ud(void *pad), coop_game(void), kicking_when_down(void);
int same_group(void *a, void *b), object_targettable(void *o), has_task(void *manager, int type);
int sight_blocked(void *from, void *to), must_be_broken(void *ped, void *target, void *weapon);
void clear_target(void *ped), set_target(void *ped, void *target), next_target(void *ped, void *target, int left);
void *find_tag(void *ped);
float range_multiplier(void *target, void *owner), angle_xy(float x, float y), angle_points(float, float, float, float);
float limit_angle(float a);

enum { AIM = 0x24, FIRE = 1, NEXT_TARGET = 0x50, PREV_TARGET = 0x51, SPRAYCAN = 0x29 };
enum { CANAIM = 1, REACH_ALL = 2, ONLYFREEAIM = 8 };
enum { VEHICLE = 2, PED = 3, OBJECT = 4, DIE = 0x36, DEAD = 0x37, MISSION = 2 };
#define PI 3.14159265f
#define FREE_AIM 0x10000000u
#define CLASSIC (GLOBAL(int, 0x7e5810) == 1)                                /* the control scheme of the menu */

#define MATRIX(e) AT(char *, e, 0x14)
#define POS(e) ((float *)(MATRIX(e) ? MATRIX(e) + 0x30 : (char *)(e) + 4))
#define FORWARD(e) ((float *)(MATRIX(e) + 0x10))
#define KIND(e) (AT(u8, e, 0x36) >> 5)
#define STATE(p) AT(int, p, 0x448)
#define TARGET(p) AT(char *, p, 0x71c)
#define AIMFLAGS(p) AT(u32, AT(char *, p, 0x440), 0x34)
#define WEAPON(p) ((char *)(p) + 0x5a0 + 0x1c * AT(u8, p, 0x718))

static float absf(float x) { return x < 0 ? -x : x; }

static float wrap(float a)
{
    while (a > PI) a -= 2 * PI;
    while (a < -PI) a += 2 * PI;
    return a;
}

static float distance(void *a, void *b)
{
    float *p = POS(a), *q = POS(b), x = q[0] - p[0], y = q[1] - p[1], z = q[2] - p[2];
    return __builtin_sqrtf(x * x + y * y + z * z);
}

int vehicle_wise(void *ped)
{
    if (!(AT(u32, ped, 0x480) >> 23 & 1)) return 1;                        /* not in a vehicle */
    char *car = AT(char *, ped, 0x58c);
    if (!car) return 0;
    /* PS2 car+0x5cc, the class (0x5d0 is the kind: a bicycle is class 9, kind 10); or the script allows it */
    return AT(int, car, 0x59c) == 9 || (AT(u8, car, 0x42d) >> 5 & 1);
}

int skip_ped(void *ped, void *player)                                      /* FindNextWeaponLockOnTarget's list */
{
    return !vehicle_wise(ped) || same_group(ped, player);
}

static float priority(void *player, void *e)
{
    float f = 0.1f;
    if (KIND(e) == OBJECT)
        return AT(u8, e, 0x13c) == 2 || AT(u8, e, 0x13c) == 6 ? f : 0.0f;  /* made by a mission */
    if (KIND(e) != PED) return f;
    if (AT(u8, e, 0x444) == MISSION) f = 0.25f;
    if (AT(int, e, 0x598) == 8) f = 0.06f;
    if (same_group(e, player)) f = 0.05f;
    if (has_task(AT(char *, e, 0x43c) + 4, 1000) || has_task(AT(char *, e, 0x43c) + 4, 0x44d)) f = 0.8f;
    if (AT(u32, e, 0x484) >> 2 & 1) f = 1.0f;
    return f;
}

static void evaluate(void *player, void *e, void **best, float *score, float range, float heading)
{
    float d = distance(player, e);
    if (!(d <= range) || must_be_broken(player, e, WEAPON(player))) return;
    float *p = POS(player), *q = POS(e);
    float a = absf(57.29578f * wrap(angle_xy(q[0] - p[0], q[1] - p[1]) - heading));
    float s = 1.0f - a / 140.0f;
    if (d > 1.0f) s *= 1.0f / __builtin_sqrtf(__builtin_sqrtf(d));
    s *= priority(player, e);
    if (s <= *score || sight_blocked(player, e)) return;
    *best = e;
    *score = s;
}

static int can_reach(void *player, void *e, char *info)                    /* CanIKReachThisTarget 0x1a5c10 */
{
    if (AT(u32, info, 0x18) & REACH_ALL) return 1;
    float *p = AT(char *, player, 0x14) ? (float *)(MATRIX(player) + 0x30) : POS(player), *q = POS(e);
    float x = q[0] - p[0], y = q[1] - p[1];
    return p[2] - q[2] <= __builtin_sqrtf(x * x + y * y);
}

static void find_target(void *player, void *pad, char *info)
{
    float range = AT(float, info, 4), score = -10000.0f, *f = FORWARD(player);
    void *best = 0;
    float heading = angle_xy(f[0], f[1]);
    int lr = walk_lr(pad), ud = walk_ud(pad);
    if (lr > 60 || lr < -60 || ud > 60 || ud < -60)                        /* the left stick chooses the side */
        heading = limit_angle(angle_points(0.0f, 0.0f, -(float)lr, (float)ud) - GLOBAL(float, 0xa5ec0c) + PI / 2);

    if (AT(int, WEAPON(player), 0) == SPRAYCAN) {
        void *tag = find_tag(player);
        if (tag) {
            AT(u8, AT(char *, player, 0x440), 0x85) = 1;
            set_target(player, tag);
            return;
        }
    }

    char **pool = GLOBAL(char **, 0x7bcf2c);
    for (int i = (int)pool[2] - 1; i >= 0; i--) {
        if ((u8)pool[1][i] & 0x80) continue;
        char *e = pool[0] + i * 0x7c8;
        if (e == player || STATE(e) == DIE || STATE(e) == DEAD || !vehicle_wise(e)) continue;
        if (AT(u32, e, 0x484) >> 3 & 1) continue;                          /* the script says never */
        if ((u32)AT(int, e, 0x598) <= 1 && GLOBAL(u8, 0x8ae7d9)) continue; /* the other player */
        if (same_group(e, player)) continue;
        float *p = POS(player), *q = POS(e), *w = FORWARD(player);
        if (!(absf(wrap(angle_xy(q[0] - p[0], q[1] - p[1]) - heading)) < 0.00872665f * 140.0f)) continue;
        float n = 3.0f / __builtin_sqrtf(w[0] * w[0] + w[1] * w[1] + w[2] * w[2]);     /* seen from 3 m behind */
        if (!(absf(wrap(angle_xy(q[0] - (p[0] - n * w[0]), q[1] - (p[1] - n * w[1])) - heading)) < 0.00872665f * 90.0f)) continue;
        float reach = range * range_multiplier(e, player);
        if (distance(player, e) < reach) evaluate(player, e, &best, &score, reach, heading);
    }

    pool = GLOBAL(char **, 0x7bcf38);
    for (int i = (int)pool[2] - 1; i >= 0; i--) {
        if ((u8)pool[1][i] & 0x80) continue;
        char *e = pool[0] + i * 0x1a0;
        if (!object_targettable(e) || (AT(u32, e, 0x140) >> 25 & 1) || !AT(int, e, 0x18)) continue;
        if (can_reach(player, e, info)) evaluate(player, e, &best, &score, range, heading);
    }

    if (coop_game()) {
        pool = GLOBAL(char **, 0x7bcf30);
        for (int i = (int)pool[2] - 1; i >= 0; i--) {
            if ((u8)pool[1][i] & 0x80) continue;
            char *e = pool[0] + i * 0xa28;
            if ((AT(u32, e, 0x40) >> 2 & 1) || AT(int, e, 0x5a0) == 10) continue;
            if (can_reach(player, e, info)) evaluate(player, e, &best, &score, range, heading);
        }
    }

    if (best) {
        AT(u8, AT(char *, player, 0x440), 0x85) = 1;
        set_target(player, best);
    }
}

static int must_lose(void *player, char *t, int on)
{
    if (on) {                                                              /* the aiming stick, 0x24b370 and 0x24b410 */
        float *axis = (float *)0x7cb52c;                                   /* pad 1: LX LY RX RY, 1 = 128 */
        float x = absf(axis[2]), y = absf(axis[3]);
        if (AT(int, player, 0xfc)) {                                       /* fixed to something: the left one too */
            if (absf(axis[0]) > x) x = absf(axis[0]);
            if (absf(axis[1]) > y) y = absf(axis[1]);
        }
        if ((x > 100.0f / 128.0f || y > 100.0f / 128.0f) && !coop_game()) return 1;
    }
    if (KIND(t) == PED) {
        if (!vehicle_wise(t)) return 1;
        if (!kicking_when_down() && (STATE(t) == DIE || STATE(t) == DEAD)) return 1;
    }
    return must_be_broken(player, t, WEAPON(player));
}

void lock_on(void *player, void *pad, char *info, char *task)
{
    int on = !AT(u16, pad, 0x110);                                         /* the script took the buttons away */
    int left = on && pressed_now(PREV_TARGET), right = on && pressed_now(NEXT_TARGET);
    u32 flags = AT(u32, info, 0x18);
    int aims = flags & CANAIM, is_free = (AIMFLAGS(player) & FREE_AIM) != 0;

    if (aims && !is_free) {
        if (!TARGET(player)) {
            /* only when aim goes down (0x24a540). Not on the PS2: with a jetpack, or without the controls patch, fire
               alone brings CJ here too, and then fire going down counts.
               Definitive: aim held is enough (phoonsz 2026-12-30: always lock on, only the stick makes it free). Aim is a trigger there:
               "went down" is worked out once a frame (0xdf6b0), "held" is read live from what another thread polls every 5 ms (0x18490),
               so a pull in the middle of a frame was held without having gone down, and nobody was looked for */
            if ((on && (pressed_now(AIM) || (!CLASSIC && pressed(AIM, 0)) || (!pressed(AIM, 0) && pressed_now(FIRE)))) || AT(u32, task, 0x24) < GLOBAL(u32, 0xa77e28) - 1)
                find_target(player, pad, info);
            if (!TARGET(player)) AIMFLAGS(player) |= FREE_AIM;
            return;
        }
        if (must_lose(player, TARGET(player), on)) {
            clear_target(player);
            AIMFLAGS(player) |= FREE_AIM;
        }
        if (TARGET(player) && left) next_target(player, TARGET(player), 1);
        if (TARGET(player) && right) next_target(player, TARGET(player), 0);
    } else if (is_free && aims && (left || right)) {
        if (!TARGET(player)) {
            next_target(player, 0, left);
            return;
        }
        if (left) next_target(player, TARGET(player), 1);
        if (right) next_target(player, TARGET(player), 0);
    } else if ((flags & ONLYFREEAIM) && !TARGET(player) && !is_free)
        AIMFLAGS(player) |= FREE_AIM;
}

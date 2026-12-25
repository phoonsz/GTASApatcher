/* ps2audio 1.2.1: the PS2's pan, voice mixing and radio bass for the PS3 game. PPC32 code without globals; called by the
   glue of patch_ps2audio.py. The same file builds on the PC for the tests (-DHOST, memory passed as pointers). */
#ifndef SCALE                  /* the patch script gives tables.h to the compiler by name */
#include "tables.h"
#endif
typedef unsigned char u8; typedef unsigned short u16; typedef short s16; typedef unsigned int u32; typedef int s32; typedef float f32;
#define U32(p, o) (*(u32 *)((u8 *)(p) + (o)))
#define S32(p, o) (*(s32 *)((u8 *)(p) + (o)))
#define F32(p, o) (*(f32 *)((u8 *)(p) + (o)))
#define U16(p, o) (*(u16 *)((u8 *)(p) + (o)))

/* ---------------------------------------------------------------- state, behind the CAEStreamingChannel object */
typedef struct {
    u32 set, mode;                      /* bass asked for (CAEStreamingChannel::SetBassEQ); in the buffers of this stream */
    u32 n;                              /* frames of the stream so far */
    f32 b[2][4];                        /* the four bass samples around the present moment */
    s32 angle[30];                      /* per channel: angle of the last frame + 1, 0 = a new sound */
    f32 pos[30][2];                     /* per channel: where the sound is (x right, y front) */
    f32 out[30][4];                     /* per channel: left, right gain, handed to OpenAL as the position */
    s16 ring[RING][2];
} State;

/* ---------------------------------------------------------------- pan: SLUS_209.46 0x558c40, 0x558f20, 0x558fc0 */
static double atan01(double z) {        /* Abramowitz & Stegun 4.4.49, error under 2e-8 */
    double q = z * z;
    return z * (1 + q * (-.3333314528 + q * (.1999355085 + q * (-.1420889944 + q * (.1065626393 + q * (-.0752896400
           + q * (.0429096138 + q * (-.0161657367 + q * .0028662257))))))));
}
static s32 degrees(f32 x, f32 y) {      /* atan2(x, y) as a whole number of degrees, 0..359 */
    double ax = x < 0 ? -x : x, ay = y < 0 ? -y : y, a;
    s32 v;
    if (ax == 0 && ay == 0) return 0;
    a = ax <= ay ? atan01(ax / ay) : 1.5707963267948966 - atan01(ay / ax);
    if (y < 0) a = 3.141592653589793 - a;
    a *= 57.29577951308232;
    if (x < 0) a = 360 - a;
    v = (s32)(a + .5);
    return v == 360 ? 0 : v;
}
/* vol: 0..16383, whole; the results are the two volumes the PS2 writes to the voice */
void pan(State *s, u32 ch, s32 vol, s32 *left, s32 *right) {
    s32 a = degrees(s->pos[ch][0], s->pos[ch][1]), i, l, r;
    if (s->angle[ch]) {                 /* a sound goes round by at most 15 degrees a frame */
        s32 p = s->angle[ch] - 1, d = a - p, v;
        if (d >= 181) d -= 360; else if (d < -180) d += 360;
        v = p + d;
        if (d > 0) { if (p + 15 < v) v = p + 15; } else if (v < p - 15) v = p - 15;
        if (v < 0) v += 360; else if (v >= 360) v -= 360;
        a = v;
    }
    s->angle[ch] = a + 1;
    i = a + 90;
    if (i >= 360) i -= 360;
    if (i >= 181) i = 360 - i;
    l = (s32)((f32)vol * COS[i]); r = (s32)((f32)vol * COS[180 - i]);
    if (l < 0) l = 0;
    if (r < 0) r = 0;
    /* output "Stereo" (the PS2's default): a tenth of each side goes to the other. The squares drop the signs. */
    l = (s32)__builtin_sqrtf((f32)l * (f32)l * .9f + (f32)r * (f32)r * .1f);
    r = (s32)__builtin_sqrtf((f32)r * (f32)r * .9f + (f32)l * (f32)l * .1f);
    *left = l; *right = r;
}
/* after RescaleChannelVolumes; hw = CAEAudioHardware */
void pan_all(u8 *hw, State *s) {
    u32 ch, n = U16(hw, 0x4A);
    for (ch = 0; ch < n && ch < 30; ch++) {
        s32 v = (s32)F32(hw, 0x100 + 4 * ch), l, r;
        if (v <= 0) v = 16383;          /* silent: the pan goes on all the same */
        pan(s, ch, v, &l, &r);
        s->out[ch][0] = (f32)l / (f32)v; s->out[ch][1] = (f32)r / (f32)v; s->out[ch][2] = 0;
        if (!ch) s->out[0][2] = s->mode ? 2 : 0;     /* the stream: its buffers are at half volume */
    }
}

/* ---------------------------------------------------------------- one voice, one block: in place of OpenAL's mixers */
#define SLIDE 1455                      /* a change of volume takes 33.0 ms at 44100 Hz (IOPAUDIO.IRX 0xacc) */
typedef struct { f32 to[4], at[4]; s32 left, since; u32 used; } Volume;      /* in ALsource, rows nothing uses in stereo */

/* 1.2.0: the same arithmetic, arranged for the console's processor. It waits some 40 cycles whenever a value is read back
   right after it was stored, and turning a whole number into a float goes through memory: 1.1.0 did that for every
   sample. Here a run of samples is converted first and read much later, and the volumes stay in registers. */
#define WINDOW 128                      /* source frames converted at a time */
#ifdef HOST
#define HIGH 1
#else
#define HIGH 0
#endif
static void convert(f32 *out, const s16 *in, u32 n) {
    union { double d; u32 w[2]; } t[2 * (WINDOW + 3)];
    u32 i;
    for (i = 0; i < n; i++) { t[i].w[HIGH] = 0x43300000; t[i].w[!HIGH] = (u32)(s32)in[i] ^ 0x80000000; }
    for (i = 0; i < n; i++) out[i] = (f32)(t[i].d - 4503601774854144.0);     /* 2^52 + 2^31: exact */
}
#define POINT(f, c) ((q[0] * (f)[0] + q[256] * (f)[c] + g[256] * (f)[2 * (c)] + g[0] * (f)[3 * (c)]) * SCALE)

/* one value of the voice, left and right */
static void value(const s16 *p, u32 stereo, u32 direct, u32 frac, const f32 *v, f32 *o) {
    f32 w[8], x, y;
    const f32 *g = GAUSS + (frac >> 6), *q = GAUSS + 255 - (frac >> 6);
    if (direct) { convert(w, p, 2); x = w[0] * SCALE; y = w[1] * SCALE; }
    else if (stereo) { convert(w, p - 2, 8); x = POINT(w, 2); y = POINT(w + 1, 2); }
    else {
        convert(w, p - 1, 4); x = POINT(w, 1);
        o[0] = x * v[0]; o[1] = x * v[1];
        return;
    }
    o[0] = x * v[0] + y * v[2]; o[1] = x * v[1] + y * v[3];
}

/* p - c. Written out, clang adds 2^32 - 2c: right in 32 bits, but the game runs in 64-bit mode, the sum passes 32 bits and
   the read crashes (1.2.0, at the first sound that is not a 48000 Hz stream). The barrier makes it a subtraction. */
static const s16 *back(const s16 *p, u32 c) {
#ifdef HOST
    return p - c;
#else
    u32 n = c * 2, a = (u32)p;
    __asm__("subf %0,%1,%0" : "+r"(a) : "r"(n));
    return (const s16 *)a;
#endif
}

/* returns 0 for a format it leaves to OpenAL. pos: whole part, 14 bit fraction */
u32 mix(u8 *src, u8 *dev, u32 format, const s16 *data, u32 *pos, u32 at, u32 todo, u32 size) {
    Volume *v = (Volume *)(src + 0x144);
    f32 *dry = (f32 *)(dev + 0x74 + 0x24 * at), *before = (f32 *)(dev + 0x28A04), *after = (f32 *)(dev + 0x28A28);
    u32 stereo = format >> 8, step = U32(src, 0xF8), frac = pos[1], k, c, direct, end = at + size;
    f32 to[4], inc[4], o[2], w[2 * (WINDOW + 3)], scale = 1;
    const s16 *p = data;
    if ((format & 255) != 2 || stereo > 1) return 0;
    c = stereo + 1;
    direct = stereo && step == 0x4000 && !frac;      /* the 48000 Hz streams are through the SPU2's filter already */
    if (stereo && F32(src, 0x30) == 2) scale = 2;
    to[0] = F32(src, 0xFC) * scale; to[1] = F32(src, 0x100) * scale;
    to[2] = F32(src, 0x120) * scale; to[3] = F32(src, 0x124) * scale;
    if (!v->used) {
        v->used = 1; v->left = 0; v->since = SLIDE;
        for (k = 0; k < 4; k++) v->to[k] = v->at[k] = to[k];
    } else if (to[0] != v->to[0] || to[1] != v->to[1] || to[2] != v->to[2] || to[3] != v->to[3]) {
        for (k = 0; k < 4; k++) v->to[k] = to[k];
        v->left = v->since; v->since = 0;
        if (!v->left) for (k = 0; k < 4; k++) v->at[k] = to[k];
    }
    for (k = 0; k < 4; k++) inc[k] = v->left > 0 ? (v->to[k] - v->at[k]) / (f32)v->left : 0;
    if (!at) { value(p, stereo, direct, frac, v->at, o); before[0] -= o[0]; before[1] -= o[1]; }
    v->since = v->since + (s32)size < SLIDE ? v->since + (s32)size : SLIDE;
    while (size) {
        f32 l = v->at[0], r = v->at[1], l2 = v->at[2], r2 = v->at[3];
        f32 dl = inc[0], dr = inc[1], dl2 = inc[2], dr2 = inc[3];
        u32 n = 1 + ((WINDOW << 14) - 1 - frac) / step, i;
        const f32 *f = w;
        if (n > size) n = size;
        if (v->left > 0) { if (n > (u32)v->left) n = v->left; } else dl = dr = dl2 = dr2 = 0;
        convert(w, direct ? p : back(p, c), (((frac + (n - 1) * step) >> 14) + (direct ? 1 : 4)) * c);
        if (direct)
            for (i = 0; i < n; i++, f += 2, dry += 9) {
                f32 x = f[0] * SCALE, y = f[1] * SCALE;
                dry[0] += x * l + y * l2; dry[1] += x * r + y * r2;
                l += dl; r += dr; l2 += dl2; r2 += dr2;
            }
        else if (stereo)
            for (i = 0; i < n; i++, dry += 9) {
                u32 t = frac + i * step, e = (t & 0x3FFF) >> 6;
                const f32 *g = GAUSS + e, *q = GAUSS + 255 - e;
                f32 x, y;
                f = w + (t >> 14) * 2;
                x = POINT(f, 2); y = POINT(f + 1, 2);
                dry[0] += x * l + y * l2; dry[1] += x * r + y * r2;
                l += dl; r += dr; l2 += dl2; r2 += dr2;
            }
        else
            for (i = 0; i < n; i++, dry += 9) {
                u32 t = frac + i * step, e = (t & 0x3FFF) >> 6;
                const f32 *g = GAUSS + e, *q = GAUSS + 255 - e;
                f32 x;
                f = w + (t >> 14);
                x = POINT(f, 1);
                dry[0] += x * l; dry[1] += x * r;
                l += dl; r += dr;
            }
        v->at[0] = l; v->at[1] = r;
        if (stereo) { v->at[2] = l2; v->at[3] = r2; }
        if (v->left > 0 && !(v->left -= n)) {
            for (k = 0; k < 4; k++) v->at[k] = v->to[k];
        }
        frac += n * step; p += (frac >> 14) * c; frac &= 0x3FFF;
        size -= n;
    }
    if (end == todo) { value(p, stereo, direct, frac, v->at, o); after[0] += o[0]; after[1] += o[1]; }
    pos[0] += (u32)(p - data) / c; pos[1] = frac;
    return 1;
}

/* ---------------------------------------------------------------- radio bass, on each buffer of the stream
   The PS2 plays two more voices with the radio: its left and right below 325 Hz, 750 Hz samples, one sample late. Bass
   setting 1 adds them, 2 subtracts them, 0 leaves them silent. The PS3 files do not have them, so they are made here
   with the filter measured on the disc (tables.h). Both kinds of voice are two samples late in the SPU2 (its four point
   interpolation): 2/750 s against 2/24000 s. Written at half volume, the mixer doubles it: no overload in 16 bits. */
void bass(State *s, s16 *d, u32 bytes, u32 first, u32 channels) {
    u32 i, c, j;
    if (first) {
        s->mode = channels == 2 && (s->set == 1 || s->set == 2) ? s->set : 0;
        s->n = 0;
        for (i = 0; i < RING; i++) s->ring[i][0] = s->ring[i][1] = 0;
        for (i = 0; i < 4; i++) s->b[0][i] = s->b[1][i] = 0;
    }
    if (!s->mode) return;
    for (i = 0; i < bytes / 4; i++, d += 2) {
        u32 n = s->n++, f = (n - 892) & 63;                       /* 892 = DELAY - 4 + 2 * 64 */
        const f32 *g = GAUSS + 4 * f, *q = GAUSS + 255 - 4 * f;
        s->ring[n & (RING - 1)][0] = d[0]; s->ring[n & (RING - 1)][1] = d[1];
        for (c = 0; c < 2; c++) {
            f32 *b = s->b[c], y;
            if (!f) {
                f32 a = LOW[0] * s->ring[(n - 828) & (RING - 1)][c];
                for (j = 1; j < 384; j++)
                    a += LOW[j] * (f32)(s->ring[(n - 828 - 2 * j) & (RING - 1)][c] + s->ring[(n - 828 + 2 * j) & (RING - 1)][c]);
                b[0] = b[1]; b[1] = b[2]; b[2] = b[3]; b[3] = a;
            }
            y = q[0] * b[0] + q[256] * b[1] + g[256] * b[2] + g[0] * b[3];
            if (s->mode == 2) y = -y;
            y = ((f32)s->ring[(n - DELAY) & (RING - 1)][c] + y) * .5f;
            d[c] = (s16)(y < -32768 ? -32768 : y > 32767 ? 32767 : y);
        }
    }
}

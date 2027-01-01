/* ps2photo: the photos of the camera and their files, for the Gallery of ps2tabs.c. PS2 (SLUS_209.46): 0x515d00 asks for the
   screen when L1 is held (or the script wants it), JPEG.NM 0x8a1b90 writes it as a JPEG with libjpeg's defaults (the whole
   screen, 4:2:0, quality 75) and the pause menu opens on the gallery. PPC32 code without globals. */
typedef unsigned char u8; typedef unsigned short u16; typedef short s16; typedef unsigned int u32; typedef int s32; typedef float f32;
#include "tables.h"

enum { W = 640, H = 448, CAP = 0x14000, LIST = 100 };
enum { P_LIST = 10, P_READ, P_SAVE, P_DELETE, P_DELETE_ALL };

typedef struct {                        /* PSTATE */
    volatile u32 yuv;                   /* the picture as the screen copy leaves it: W*H brightness, then the two colours */
    u32 jpg;
    s32 size;
    volatile u8 ready;                  /* the copy is there: the menu may open */
    u8 want, prev, flash, late, step, op, other; /* other: the folder counts as another console's */
    u32 list, buf, name;
    s32 slot, len;
} Photo;
#define P ((Photo *)PSTATE)

extern u32 malloc_(u32), pad_get(s32);
extern void free_(u32), set_target(void), mutex_lock(s32), mutex_unlock(s32), queue_run(u32), queue_wrap(u32), wait_a_bit(s32);
extern s32 needs_target(void), sprintf_(char *, const char *, ...);
extern void gcm_label(u32, u32, u32), gcm_flush(u32), gcm_room(u32, u32), gcm_offset(u32, u32 *);
extern s32 save_auto(const char *, u32 *, u32 stat, u32 file), save_load(const char *, u32 *, u32 stat, u32 file);
extern s32 auto_save(const char *, u32 *, u32 stat, u32 file, s32 type), fixed_delete(u32 *, u32 *, u32 fixed, u32 done, u32 container, u32 type);
extern s32 strcmp_(const char *, const char *);
extern void save_settings(void);
extern u32 raster_new(s32, s32, s32, s32), texture_new(u32), image_new(s32, s32, s32, s32, const char *);
extern void image_wrap(u32, s32, s32), image_level(u32, s32, u32), image_filter(u32, s32);
extern const u32 desc_stat[], desc_put[], desc_get[], desc_names[], desc_old[];

#define TAKEN (*(u8 *)0xc126e9)         /* CWeapon::ms_bTakePhoto */
#define SETTINGS_DATA (*(u32 *)0x7c2004)  /* the settings as they go into USR-DATA */
#define SCRIPT (*(u8 *)0xbd4823)        /* TAKE_PHOTO's parameter: into the gallery */

/* ---- the picture of the screen ---- */
/* before the last pass of the frame: 0x345040 */
void frame_start(void) {
    u8 taken = TAKEN;
    P->flash = taken || P->late;
    P->late = 0;
    if (taken && !P->prev && !P->yuv && (((const s16 *)pad_get(0))[4] > 0 || SCRIPT)) {
        P->ready = 0;
        P->yuv = malloc_(W * H * 3 / 2);
        if (P->yuv) { P->want = 1; P->flash = 0; P->late = 1; }     /* the flash comes after the picture */
    }
    P->prev = taken;
}

static void push(u32 v) {
    u32 q = *(u32 *)0x77ef5c;
    **(volatile u32 **)(q + 0x298) = v;
    *(u32 *)(q + 0x298) += 4;
}

/* after the last pass, before the HUD: the game's own command "rqReadPixels", which does nothing on the PS3 */
void frame_end(void) {
    u32 q, i, n, t;
    if (!P->want) return;
    P->want = 0;
    if (needs_target()) set_target();                   /* the scene goes to the screen now */
    q = *(u32 *)0x77ef5c;
    *(u32 *)(q + 0x29c) = 0x2e;
    push(0x2e);
    push(P->yuv);
    for (i = 0; i < 4; i++) push(0);
    if (*(u8 *)(q + 0x27d)) mutex_lock(*(s32 *)(q + 0x280));
    n = *(u32 *)(q + 0x298) - *(u32 *)(q + 0x294);
    __asm__ volatile("sync\n1: lwarx %0,0,%1\n add %0,%0,%2\n stwcx. %0,0,%1\n bne- 1b\n isync" : "=&r"(t) : "r"(q + 0x294), "r"(n) : "cr0", "memory");
    if (*(u8 *)(q + 0x27d)) mutex_unlock(*(s32 *)(q + 0x280));
    if (!*(u8 *)(q + 0x27c)) queue_run(q);
    if (*(u32 *)(q + 0x288) < *(u32 *)(q + 0x294) + 0x400) queue_wrap(q);
}

static void rsx_wait(u32 gcm) {                         /* as 0x19600 waits */
    u32 v = *(u32 *)0x7cbeb4;
    gcm_label(gcm, 0x46, v);
    gcm_flush(gcm);
    while (**(volatile u32 **)0x7cbea4 != v) wait_a_bit(30);
    *(u32 *)0x7cbeb4 = v + 1;
}

static s32 byte(s32 v) { return v < 0 ? 0 : v > 255 ? 255 : v; }

/* runs in the thread that feeds the graphics chip */
void read_pixels(u32 *pos) {
    u32 out = *(u32 *)*pos, gcm = *(u32 *)0xc255a8, t = *(u32 *)0x77ef2c, ring = *(u32 *)0x77edf0, *c, off, pitch;
    u8 *surf = (u8 *)(t ? t + 0x10 : 0x7cd404 + *(u32 *)0x7cbe9c * 0x3c), *luma, *cb, *cr;
    s32 w, h, x, y, i;
    *pos += 0x14;
    if (!out) return;
    rsx_wait(gcm);                                      /* everything before is drawn and the 3 MB of uploads are free */
    w = *(u16 *)(surf + 0x34); h = *(u16 *)(surf + 0x36);
    pitch = *(u32 *)(surf + 0x18);
    gcm_offset(ring, &off);
    if (*(u32 *)(gcm + 8) + 160 > *(u32 *)(gcm + 4)) gcm_room(gcm, 40);
    c = *(u32 **)(gcm + 8);
    /* cellGcmSetTransferImage (0x631390) with a scale: video memory -> main memory */
    *c++ = 0x4c184; *c++ = 0xfeed0000;                  /* from local */
    *c++ = 0x4c198; *c++ = 0x313371c3;
    *c++ = 0x46188; *c++ = 0xfeed0001;                  /* to main */
    *c++ = 0x4630c; *c++ = off;
    *c++ = 0x86300; *c++ = 10; *c++ = (W * 4) << 16 | W * 4;
    *c++ = 0x24c2fc; *c++ = 1; *c++ = 3; *c++ = 3;
    *c++ = 0; *c++ = H << 16 | W; *c++ = 0; *c++ = H << 16 | W;
    *c++ = ((u32)w << 20) / W; *c++ = ((u32)h << 20) / H;
    *c++ = 0x10c400; *c++ = (u32)h << 16 | (u32)w; *c++ = pitch | 0x20000 | 0x1000000; *c++ = *(u32 *)(surf + 8); *c++ = 0;
    *c++ = 0x40110; *c++ = 0;                           /* wait for idle */
    *(u32 **)(gcm + 8) = c;
    rsx_wait(gcm);
    luma = (u8 *)out; cb = luma + W * H; cr = cb + W * H / 4;
    for (y = 0; y < H; y += 2) for (x = 0; x < W; x += 2) {     /* libjpeg's rgb_ycc_convert and h2v2_downsample */
        s32 r = 0, g = 0, b = 0;
        for (i = 0; i < 4; i++) {
            s32 at = (y + (i >> 1)) * W + x + (i & 1);
            u32 v = ((const u32 *)ring)[at];
            s32 vr = v >> 16 & 255, vg = v >> 8 & 255, vb = v & 255;
            luma[at] = (19595 * vr + 38470 * vg + 7471 * vb + 32768) >> 16;
            r += vr; g += vg; b += vb;
        }
        *cb++ = byte((-11059 * r - 21709 * g + 32768 * b + (128 << 18) + (1 << 17)) >> 18);
        *cr++ = byte((32768 * r - 27439 * g - 5329 * b + (128 << 18) + (1 << 17)) >> 18);
    }
    __asm__ volatile("sync");
    P->ready = 1;
}

/* ---- JPEG ---- */
typedef struct {
    u16 code[4][256];
    u8 len[4][256];
    s32 max[4][18], from[4][18];        /* the reader's: last code of each length, first value */
    f32 quant[2][64], block[64], tmp[64];
    s32 pred[3];
    u8 *p, *end;
    u32 acc;
    s32 bits, bad;
} Jpeg;

static void tables(Jpeg *j) {
    s32 t, l, i;
    for (t = 0; t < 4; t++) {
        const u8 *b = head + huff[t], *v = b + 16;
        s32 code = 0, k = 0;
        for (l = 1; l <= 16; l++) {
            j->from[t][l] = k - code;
            for (i = 0; i < b[l - 1]; i++, k++, code++) { j->code[t][v[k]] = code; j->len[t][v[k]] = l; }
            j->max[t][l] = b[l - 1] ? code - 1 : -1;
            code <<= 1;
        }
    }
}

static void put(Jpeg *j, u32 v, s32 n) {
    j->acc = j->acc << n | v;
    j->bits += n;
    while (j->bits >= 8) {
        u32 b = j->acc >> (j->bits - 8) & 255;
        if (j->p + 2 > j->end) { j->bad = 1; j->bits = 0; return; }
        *j->p++ = b;
        if (b == 255) *j->p++ = 0;
        j->bits -= 8;
    }
}

static s32 size_of(s32 v) { s32 n = 0; if (v < 0) v = -v; while (v) { n++; v >>= 1; } return n; }

static void value(Jpeg *j, s32 t, s32 run, s32 v) {
    s32 n = size_of(v), k = run << 4 | n;
    put(j, j->code[t][k], j->len[t][k]);
    if (n) put(j, (u32)(v < 0 ? v - 1 : v) & ((1 << n) - 1), n);
}

static void write_block(Jpeg *j, const u8 *s, s32 stride, s32 c) {
    s32 x, y, u, k, run = 0, z[64], q = c ? 1 : 0;
    for (y = 0; y < 8; y++) for (u = 0; u < 8; u++) {
        f32 a = 0.f;
        for (x = 0; x < 8; x++) a += (f32)((s32)s[y * stride + x] - 128) * cosine[u][x];
        j->tmp[y * 8 + u] = a;
    }
    for (k = 0; k < 64; k++) {
        f32 a = 0.f;
        u = zigzag[k];
        for (y = 0; y < 8; y++) a += j->tmp[y * 8 + (u & 7)] * cosine[u >> 3][y];
        a /= j->quant[q][k];
        z[k] = (s32)(a < 0.f ? a - .5f : a + .5f);
    }
    value(j, q * 2, 0, z[0] - j->pred[c]);
    j->pred[c] = z[0];
    for (k = 1; k < 64; k++) {
        if (!z[k]) { run++; continue; }
        while (run > 15) { put(j, j->code[q * 2 + 1][0xf0], j->len[q * 2 + 1][0xf0]); run -= 16; }
        value(j, q * 2 + 1, run, z[k]);
        run = 0;
    }
    if (run) put(j, j->code[q * 2 + 1][0], j->len[q * 2 + 1][0]);
}

static s32 encode(Jpeg *j, const u8 *yuv, u8 *out, s32 cap, s32 coarse) {
    s32 i, k, mx, my;
    j->p = out; j->end = out + cap - 2;
    j->acc = 0; j->bits = j->bad = 0;
    j->pred[0] = j->pred[1] = j->pred[2] = 0;
    for (i = 0; i < HEAD; i++) *j->p++ = head[i];
    for (i = 0; i < 2; i++) for (k = 0; k < 64; k++) {
        s32 v = head[(i ? Q1 : Q0) + k] * coarse;
        if (v > 255) v = 255;
        out[(i ? Q1 : Q0) + k] = v;
        j->quant[i][k] = (f32)v;
    }
    for (my = 0; my < H / 16; my++) for (mx = 0; mx < W / 16; mx++) {
        const u8 *l = yuv + my * 16 * W + mx * 16, *c = yuv + W * H + my * 8 * (W / 2) + mx * 8;
        write_block(j, l, W, 0); write_block(j, l + 8, W, 0); write_block(j, l + 8 * W, W, 0); write_block(j, l + 8 * W + 8, W, 0);
        write_block(j, c, W / 2, 1); write_block(j, c + W * H / 4, W / 2, 2);
        if (j->bad) return 0;
    }
    put(j, 127, 7);
    *j->p++ = 0xff; *j->p++ = 0xd9;
    return j->bad ? 0 : (s32)(j->p - out);
}

/* the menu opens: the copy of the screen becomes the file. The PS2's file has 0x14000 bytes too; a picture that would not
   fit is written again with coarser steps */
s32 photo_pack(void) {
    Jpeg *j = (Jpeg *)malloc_(sizeof(Jpeg));
    s32 n;
    if (!SETTINGS_DATA) save_settings();                /* never saved yet: the folder comes first */
    P->size = 0;
    P->jpg = malloc_(CAP);
    if (j && P->jpg) {
        tables(j);
        for (n = 1; n < 9 && !P->size; n++) P->size = encode(j, (const u8 *)P->yuv, (u8 *)P->jpg, CAP - 5, n);
    }
    if (j) free_((u32)j);
    free_(P->yuv);
    P->yuv = 0;
    P->ready = 0;
    return P->size;
}

void photo_drop(void) {
    if (P->jpg) free_(P->jpg);
    P->jpg = 0;
    P->size = 0;
}

s32 photo_waits(void) { return P->yuv && P->ready && !*(u8 *)0xa4e89b; }     /* the last: the cutscene test of Start, 0xf4888 */

static s32 bit(Jpeg *j) {
    if (!j->bits) {
        if (j->p >= j->end) { j->bad = 1; return 0; }
        j->acc = *j->p++;
        if (j->acc == 255) {
            if (j->p >= j->end || *j->p) { j->bad = 1; return 0; }
            j->p++;
        }
        j->bits = 8;
    }
    j->bits--;
    return j->acc >> j->bits & 1;
}
static s32 bits(Jpeg *j, s32 n) { s32 v = 0; while (n-- > 0) v = v << 1 | bit(j); return v; }
static s32 number(Jpeg *j, s32 n) { s32 v = bits(j, n); return n && v < 1 << (n - 1) ? v - (1 << n) + 1 : v; }
static s32 symbol(Jpeg *j, s32 t) {
    s32 l, code = 0;
    for (l = 1; l <= 16; l++) {
        code = code << 1 | bit(j);
        if (code <= j->max[t][l]) return head[huff[t] + 16 + (j->from[t][l] + code & 255)];
    }
    j->bad = 1;
    return 0;
}

static void read_block(Jpeg *j, u8 *d, s32 stride, s32 c) {
    s32 k, x, y, u, q = c ? 1 : 0, last = 0;
    for (k = 0; k < 64; k++) { j->block[k] = 0.f; __asm__("" : : : "memory"); }
    j->pred[c] += number(j, symbol(j, q * 2) & 15);
    j->block[0] = (f32)j->pred[c] * j->quant[q][0];
    for (k = 1; k < 64; k++) {
        s32 s = symbol(j, q * 2 + 1), n = s & 15;
        if (j->bad || !n && s != 0xf0) break;
        k += s >> 4;
        if (!n) continue;
        if (k > 63) { j->bad = 1; break; }
        j->block[zigzag[k]] = (f32)number(j, n) * j->quant[q][k];
        if (zigzag[k] >> 3 > last) last = zigzag[k] >> 3;
    }
    for (x = 0; x < 8; x++) for (y = 0; y <= last; y++) {
        f32 a = 0.f;
        for (u = 0; u < 8; u++) a += j->block[y * 8 + u] * cosine[u][x];
        j->tmp[y * 8 + x] = a;
    }
    for (y = 0; y < 8; y++) for (x = 0; x < 8; x++) {
        f32 a = 128.5f;
        for (u = 0; u <= last; u++) a += j->tmp[u * 8 + x] * cosine[u][y];
        d[y * stride + x] = byte((s32)a);
    }
}

static s32 decode(Jpeg *j, const u8 *in, s32 len, u8 *rgba) {
    u8 mcu[384];                                        /* 16x16 of brightness, 2 x 8x8 of colour */
    s32 i, k, mx, my, x, y;
    if (len < HEAD + 2) return 0;
    for (i = 0; i < HEAD; i++) {
        if (i >= Q0 && i < Q0 + 64 || i >= Q1 && i < Q1 + 64) continue;
        if (in[i] != head[i]) return 0;                 /* not one of ours */
    }
    for (i = 0; i < 2; i++) for (k = 0; k < 64; k++) j->quant[i][k] = (f32)in[(i ? Q1 : Q0) + k];
    j->p = (u8 *)in + HEAD; j->end = (u8 *)in + len;
    j->acc = 0; j->bits = j->bad = 0;
    j->pred[0] = j->pred[1] = j->pred[2] = 0;
    for (my = 0; my < H / 16; my++) for (mx = 0; mx < W / 16; mx++) {
        read_block(j, mcu, 16, 0); read_block(j, mcu + 8, 16, 0); read_block(j, mcu + 128, 16, 0); read_block(j, mcu + 136, 16, 0);
        read_block(j, mcu + 256, 8, 1); read_block(j, mcu + 320, 8, 2);
        if (j->bad) return 0;
        for (y = 0; y < 16; y++) {
            u8 *d = rgba + ((my * 16 + y) * W + mx * 16) * 4;
            for (x = 0; x < 16; x++, d += 4) {
                s32 l = mcu[y * 16 + x], b = mcu[256 + (y >> 1) * 8 + (x >> 1)] - 128, r = mcu[320 + (y >> 1) * 8 + (x >> 1)] - 128;
                d[0] = byte(l + ((91881 * r + 32768) >> 16));
                d[1] = byte(l + ((-22554 * b - 46802 * r + 32768) >> 16));
                d[2] = byte(l + ((116130 * b + 32768) >> 16));
                d[3] = 255;
            }
        }
    }
    return 1;
}

/* a file on the screen: *texture is made the first time and filled again after that. 0: it cannot be shown */
s32 photo_show(u32 *texture, const u8 *file, s32 len) {
    Jpeg *j;
    u32 rgba, room, r, image;
    s32 ok = 0;
    room = malloc_(3 * W * H * 4);                      /* the game's upload keeps two more copies and does not ask */
    if (!room) return 0;
    free_(room);
    j = (Jpeg *)malloc_(sizeof(Jpeg));
    rgba = malloc_(W * H * 4);
    if (j && rgba) { tables(j); ok = decode(j, file, len, (u8 *)rgba); }
    if (ok && !*texture) {                              /* as 0x7e1c4 makes one from a texture database */
        r = raster_new(W, H, 32, 0x604);
        if (r) {
            u32 *ext = (u32 *)(r + *(u32 *)0x7cdae0);
            ((u8 *)ext)[0x14] = 1; ((u8 *)ext)[0x15] = 0; ((u8 *)ext)[0x16] = 0;
            image = image_new(0, W, H, 0, "ps2photo");
            *ext = image;
            image_wrap(image, 1, 1);
            image_filter(image, 0);
            *texture = texture_new(r);
        }
        if (!*texture) ok = 0;
    }
    if (ok) image_level(*(u32 *)(**(u32 **)texture + *(u32 *)0x7cdae0), 0, rgba);
    if (rgba) free_(rgba);
    if (j) free_((u32)j);
    return ok;
}

/* ---- the files: one JPEG for each place of the PS2's GALLERY.DAT. The PS2 has one folder on the memory card for its eight
   saves, the settings and the gallery; the PS3 has one for each save and one for the settings, which all saves share: the
   photos are in that one (the name is made for the disc at 0x4168b8). Until 1.4.1 they had a folder of their own ---- */
#define FOLDER ((const char *)0x7c546c)
#define OLD "NPUB31790GALLERY"
enum { NEEDS_FOLDER = 9 };

void names(s32 *result, const u8 *get, u32 *set) {      /* which places are taken */
    const u8 *f = *(const u8 **)(get + 0x664);
    s32 i, n = *(const s32 *)(get + 0x660);
    result[0] = 1; result[1] = 0;
    set[0] = 0; set[1] = 1;
    if (*(const s32 *)(get + 4)) return;
    P->step = 1;                                        /* the folder is there */
    for (i = 0; i < n; i++, f += 0x38) {
        const u8 *s = f + 0x28;
        s32 k;
        if (s[0] != 'P' || s[1] != 'H' || s[2] != 'O' || s[3] != 'T' || s[4] != 'O' || s[8] != '.' || s[9] != 'J') continue;
        k = (s[5] - '0') * 100 + (s[6] - '0') * 10 + s[7] - '0';
        if (k >= 0 && k < LIST) ((u32 *)P->list)[k] = *(const u32 *)(f + 0xc);
    }
}

void stat(s32 *result, u8 *get, u32 *set) {
    s32 fresh = *(s32 *)(get + 4), room;
    result[0] = 0; result[1] = 0;
    P->step = 0;
    P->other = 0;
    if (P->op == P_READ) {
        set[0] = 0; set[1] = 1;
        if (fresh) result[0] = -4;
        return;
    }
    set[0] = (u32)(get + 0x40);
    set[1] = 0;                                         /* never made anew from here: the settings are in it */
    if (P->op != P_SAVE) { if (fresh) result[0] = -4; return; }
    if (fresh) {                                        /* missing: the game makes it first */
        P->step = NEEDS_FOLDER;
        result[0] = -4;
        return;
    }
    room = *(s32 *)get - (CAP >> 10);
    __asm__("" : "+r"(room));                           /* the PS3 compares 64 bits: the subtraction must not set the flags */
    if (room < 0) { result[2] = room; result[0] = -1; return; }
    P->other = *(u32 *)(get + 0x650) != 0;              /* until 1.5.0 never tried; on a console where that stays so no photo was ever kept */
}

static void ask(u32 *set, s32 op, s32 slot, u32 buf, s32 size) {
    s32 i;
    set[0] = op; set[1] = 0; set[2] = 1;                /* read 0, write 1, delete 2; a plain file */
    for (i = 3; i < 7; i++) set[i] = 0;
    sprintf_((char *)P->name, "PHOTO%03d.JPG", slot);
    set[7] = P->name;
    set[8] = 0; set[9] = size; set[10] = size; set[11] = buf;
}

void put_file(s32 *result, u32 *get, u32 *set) {
    s32 i = P->step;
    result[0] = 0; result[1] = 0;
    if (P->op == P_DELETE_ALL) {
        while (i < LIST && !((u32 *)P->list)[i]) i++;
        P->step = i + 1;
        if (i < LIST) { ask(set, 2, i, 0, 0); return; }
    } else if (!i) {
        P->step = 1;
        if (P->op == P_SAVE) ask(set, 1, P->slot, P->jpg, P->size); else ask(set, 2, P->slot, 0, 0);
        return;
    }
    result[0] = 2;                                      /* finished, no question */
}

void get_file(s32 *result, u32 *get, u32 *set) {
    result[0] = 0; result[1] = 0;
    if (!P->step) { P->step = 1; ask(set, 0, P->slot, P->buf, ((u32 *)P->list)[P->slot]); return; }
    P->len = get[0];
    result[0] = 2;
}

/* The game's own writing of the settings (0x418a38): a folder of another console or user is made anew, and that deletes what is in it.
   Not with photos in it: then it was written to from here. r: 0 = as it is */
u32 settings_bind(const u8 *get, const s32 *result) {
    const u8 *f = *(const u8 *const *)(get + 0x664);
    u32 bind = *(const u32 *)(get + 0x650);
    s32 i, n = *(const s32 *)(get + 0x660);
    if (!bind || result[4] != 6) return bind;
    for (i = 0; i < n; i++, f += 0x38) if (f[0x28] == 'P' && f[0x29] == 'H' && f[0x2a] == 'O' && f[0x2b] == 'T' && f[0x2c] == 'O') return 0;
    return bind;
}

/* the folder of 1.4.1, for cellSaveDataFixedDelete */
void old_folder(s32 *result, const u32 *get, u32 *set) {
    u32 i;
    result[0] = -4;
    set[0] = 0; set[1] = 0; set[2] = 1;                 /* folder, no icon, no question */
    for (i = 0; i < get[1]; i++) {
        const char *name = (const char *)get[2] + 0x30 * i;
        if (strcmp_(name, OLD)) continue;
        set[0] = (u32)name;
        result[0] = 0;
    }
}

static s32 buffers(u32 *set, u32 folders) {
    s32 i;
    for (i = 0; i < 10; i++) { set[i] = 0; __asm__("" : : : "memory"); }
    set[0] = folders;
    set[1] = folders ? 0 : LIST + 10;                   /* a deletion must ask for no files (parameter error 9) */
    set[8] = 0x4000;
    set[9] = malloc_(0x4000 + 32);                      /* the system's part, then the file's name */
    P->name = set[9] + 0x4000;
    return set[9] != 0;
}

static void clear(u32 *list) {
    s32 i;
    for (i = 0; i < LIST; i++) { list[i] = 0; __asm__("" : : : "memory"); }
}

static s32 files(const char *folder, s32 op, s32 slot, u32 buf, u32 *list) {
    u32 set[10];
    s32 r;
    P->op = op; P->slot = slot; P->buf = buf; P->list = (u32)list; P->len = 0; P->step = 0;
    if (op == P_READ && (!buf || !list[slot] || list[slot] > CAP) || op == P_SAVE && !P->size) return -1;
    if (!buffers(set, 0)) return -1;
    if (op == P_LIST) {
        clear(list);
        r = save_load(folder, set, (u32)desc_names, (u32)desc_get);
    } else if (op == P_READ) {
        r = save_load(folder, set, (u32)desc_stat, (u32)desc_get);
        if (r >= 0) r = P->len;
    } else {
        r = save_auto(folder, set, (u32)desc_stat, (u32)desc_put);
        if (r >= 0) {
            if (op == P_SAVE) list[slot] = P->size;
            if (op == P_DELETE) list[slot] = 0;
            if (op == P_DELETE_ALL) clear(list);
        }
    }
    free_(set[9]);
    return r;
}

static s32 keep(s32 slot, u32 *list) {
    u32 set[10];
    s32 r = files(FOLDER, P_SAVE, slot, 0, list);
    if (r >= 0 || P->step != NEEDS_FOLDER && !P->other || !SETTINGS_DATA || !buffers(set, 0)) return r;
    *(s32 *)0x7c201c = 6;                               /* the settings' folder, as the game's thread 0x417a58 writes it */
    r = auto_save(FOLDER, set, 0x76ad60, 0x76ad68, 6);
    free_(set[9]);
    if (r < 0) return r;
    clear(list);
    return files(FOLDER, P_SAVE, slot, 0, list);
}

/* the photos of 1.4.1 come over one by one; their folder goes when nothing is left in it */
static void move_old(u32 *list) {
    u32 set[10], pick[4], buf = malloc_(CAP), jpg = P->jpg;
    u32 *old = (u32 *)malloc_(LIST * 4);
    s32 i, k = 0, n, size = P->size, left = 0;
    if (buf && old && files(OLD, P_LIST, 0, 0, old) >= 0 && P->step) {
        for (i = 0; i < LIST && !left; i++) {
            if (!old[i]) continue;
            while (k < LIST && list[k]) k++;
            n = k < LIST ? files(OLD, P_READ, i, buf, old) : 0;
            left = 1;
            if (n <= 0) break;
            P->jpg = buf; P->size = n;
            n = keep(k, list);
            P->jpg = jpg; P->size = size;
            if (n >= 0 && files(OLD, P_DELETE, i, 0, old) >= 0) left = 0;
        }
        if (!left && buffers(set, 10)) {
            pick[0] = pick[1] = pick[3] = 0;
            pick[2] = (u32)OLD;
            fixed_delete(pick, set, (u32)desc_old, 0x76ad78, 0xffffffff, 8);
            free_(set[9]);
        }
    }
    if (old) free_((u32)old);
    if (buf) free_(buf);
}

/* runs in the menu's thread; buf: 0x14000 bytes, only for P_READ; list: size of the file in each place, 0 none */
s32 photo_job(s32 op, s32 slot, u32 buf, u32 *list) {
    s32 r;
    if (op == P_SAVE) return keep(slot, list);
    r = files(FOLDER, op, slot, buf, list);
    if (op == P_LIST && r >= 0) move_old(list);
    return r;
}

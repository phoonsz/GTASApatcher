/* Grass plants on an SPU, made as the PS2 makes them on its VU1 (ghidra/GRASS-PS2-PIPELINE.md sections 1-10).
 * The PPU (grass_ps2.rs) walks the plant lists, culls the triangles and writes one record per (triangle, kind) into
 * main memory; this program makes every plant of every record with the PS2's random stream and formulas (the same
 * code as grass_ps2.rs vertex_stage / draw_plant / emit_kind, v19) and DMAs the vertices, CHUNK plants at a time, into
 * a ring of RING buffers that the PPU hands to the GPU while the next chunk is made.
 * Built by ../../scripts/patch_grassdraw_ps2.py with spu-gcc 9.5 (WSL ~/spu); spu_table.h is generated there.
 * Vertex (24 bytes): x, y, z (floats), r, g, b, a (bytes), u, v (floats).
 * Start: $3 = address of the control block. Then forever: read a frame number from the inbound mailbox, make that
 * frame's records, write the "done" line. */
#include <spu_intrinsics.h>
#include <spu_mfcio.h>
#include "spu_table.h" /* NMODELS, MODEL_VERTS[NMODELS][32][5], MODEL_GAIN/SLOT/BAND[NMODELS], JUMP_2/4/5/VERTEX_REST */

#define RING 4
#define CHUNK 64
#define VSTRIDE 24
#define CHUNK_BYTES (CHUNK * 32 * VSTRIDE) /* 49152 */
#define REC_BLOCK 32

typedef unsigned int u32;

typedef struct {
    float v[9];                 /* the triangle's three corners */
    float rgb[3];               /* surface colour * light + ambient (0..255) */
    float opacity, wind;        /* plants.dat A in the 255 scale; the PS2 wave */
    float scale_xy, scale_z, var_xy, var_z, bend, bend_var;
    u32 seed;                   /* triangle + 0x34 + 4 kind */
    unsigned short count, model;/* plants (multiple of 8); index in MODEL_VERTS */
    unsigned char intensity, intensity_var, pad[6];
} Record; /* 96 bytes, as grass_ps2.rs SpuRecord */

typedef struct {
    float cam[3];
    float fade_near2, fade_far2;
    u32 records_ea, nrecords, frame;
    u32 chunk_ea[RING];
    u32 produced_ea, consumed_ea, max_plants;
    u32 pad[17];
} Header; /* 128 bytes, control block + 0, written by the PPU */

typedef struct {
    u32 produced, done, frame, plants;
    u32 counts[RING];
    u32 busy, ring_wait; /* decrementer ticks this frame: whole frame, waiting for a free ring slot */
    u32 pad[22];
} Produced; /* 128 bytes, control block + 128, written by this program */

typedef struct {
    u32 consumed, frame;
    u32 pad[30];
} Consumed; /* 128 bytes, control block + 256, written by the PPU */

static Header hdr __attribute__((aligned(128)));
static Record recs[REC_BLOCK] __attribute__((aligned(128)));
static unsigned char out[2][CHUNK_BYTES] __attribute__((aligned(128)));
static Produced line __attribute__((aligned(128)));
static Consumed cons __attribute__((aligned(128)));

static u32 frame, produced, plants_total;
static u32 cur, nplants;
static u32 ring_wait;

static u32 dec(void) { return spu_readch(SPU_RdDec); }

static void wait_tag(u32 tag)
{
    mfc_write_tag_mask(1u << tag);
    mfc_read_tag_status_all();
}

/* ---- the VU's random register R (grass_ps2.rs Lfsr) */
static u32 R;

static void lfsr_new(u32 seed) { R = 0x3f800000u | (seed & 0x7fffffu); }

/* n steps at once: a 23x23 bit matrix over GF(2) (JUMP_n), same value as n single steps */
static void jump(const u32 *t)
{
    u32 s = R & 0x7fffffu, o = 0;
    int j;
    for (j = 0; j < 23; j++)
        o ^= t[j] & (0u - ((s >> j) & 1u));
    R = o | 0x3f800000u;
}

static float next(void)
{
    union { u32 u; float f; } x;
    u32 r = R;
    r = (r << 1) ^ ((r >> 4) & 1u) ^ ((r >> 22) & 1u);
    R = (r & 0x7fffffu) | 0x3f800000u;
    x.u = R;
    return x.f - 1.0f;
}

static float sqrt_n(float x)
{
    union { u32 u; float f; } y;
    int i;
    if (x <= 0.0f)
        return 0.0f;
    y.f = x;
    y.u = (y.u >> 1) + 0x1fbd1df5u;
    for (i = 0; i < 4; i++)
        y.f = 0.5f * (y.f + x / y.f);
    return y.f;
}

/* ---- output: one chunk to the ring, then the line that tells the PPU (fenced: lands after the vertices) */
static void emit_chunk(u32 last)
{
    u32 other = cur ^ 1u;
    wait_tag(other); /* the previous chunk and line are out: the line may change */
    if (nplants > 0) {
        u32 slot = produced & (RING - 1), ea, off, n;
        u32 w0 = dec();
        for (;;) { /* a free ring slot: the PPU has drawn all but RING - 1 */
            mfc_get(&cons, hdr.consumed_ea, sizeof(cons), 2, 0, 0);
            wait_tag(2);
            if (cons.frame == frame && produced - cons.consumed < RING)
                break;
        }
        ring_wait += w0 - dec();
        ea = hdr.chunk_ea[slot];
        n = nplants * 32u * VSTRIDE;
        for (off = 0; off < n; off += 16384)
            mfc_put(out[cur] + off, ea + off, (n - off) > 16384 ? 16384 : (n - off), cur, 0, 0);
        line.counts[slot] = nplants;
        produced++;
    }
    line.produced = produced;
    line.plants = plants_total;
    line.frame = frame;
    line.done = last ? frame : 0u;
    mfc_putf(&line, hdr.produced_ea, sizeof(line), cur, 0, 0);
    cur = other;
    nplants = 0;
}

/* grass_ps2.rs draw_plant */
static void make_plant(const Record *rec, float a, float b, float r1, float r3, float r2)
{
    float sb, w0, w1, w2, at[3], near, fade, alpha_f, k, xy, z, bend, lean, gain, c;
    u32 alpha, colour, cr, cg, cb;
    const float *mv;
    unsigned char *o;
    int i, ax;

    if (plants_total >= hdr.max_plants)
        return;
    /* position: (1 - sqrt b) v0 + a sqrt b v1 + (1 - a) sqrt b v2 */
    sb = sqrt_n(b);
    w0 = 1.0f - sb;
    w1 = a * sb;
    w2 = (1.0f - a) * sb;
    near = 0.0f;
    for (ax = 0; ax < 3; ax++) {
        float p = w0 * rec->v[ax] + w1 * rec->v[3 + ax] + w2 * rec->v[6 + ax];
        float d = p - hdr.cam[ax];
        at[ax] = p;
        near += d * d;
    }
    /* fade 5 m .. 78 m, linear in the squared distance; alpha = plants.dat A * fade */
    fade = (hdr.fade_far2 - near) / (hdr.fade_far2 - hdr.fade_near2);
    fade = fade > 1.0f ? 1.0f : (fade < 0.0f ? 0.0f : fade);
    alpha_f = rec->opacity * fade;
    alpha = alpha_f >= 255.0f ? 255u : (u32)(int)alpha_f;
    if (alpha == 0)
        return;
    /* intensity: the SAME draw a as the position */
    k = ((float)(int)rec->intensity + (float)(int)rec->intensity_var * a) * (1.0f / 256.0f);
    if (k > 1.0f)
        k = 1.0f;
    xy = rec->scale_xy + r1 * rec->var_xy;
    z = rec->scale_z + r3 * rec->var_z;
    bend = rec->wind * rec->bend * (1.0f + rec->bend_var * (2.0f * r2 - 1.0f));
    gain = MODEL_GAIN[rec->model];
    c = rec->rgb[0] * k * gain; cr = c >= 255.0f ? 255u : (u32)(int)c;
    c = rec->rgb[1] * k * gain; cg = c >= 255.0f ? 255u : (u32)(int)c;
    c = rec->rgb[2] * k * gain; cb = c >= 255.0f ? 255u : (u32)(int)c;
    colour = cr << 24 | cg << 16 | cb << 8 | alpha;
    /* vertex = root + ((mx + mz bend) sxy, (my + mz bend) sxy, mz sz) */
    lean = bend * xy;
    mv = &MODEL_VERTS[rec->model][0][0];
    o = out[cur] + nplants * 32u * VSTRIDE;
    for (i = 0; i < 32; i++, mv += 5, o += VSTRIDE) {
        float *of = (float *)o;
        of[0] = at[0] + mv[0] * xy + mv[2] * lean;
        of[1] = at[1] + mv[1] * xy + mv[2] * lean;
        of[2] = at[2] + mv[2] * z;
        *(u32 *)(o + 12) = colour;
        of[4] = (MODEL_SLOT[rec->model] + mv[3]) * 0.5f;
        of[5] = (MODEL_BAND[rec->model] + mv[4]) * 0.25f;
    }
    plants_total++;
    if (++nplants == CHUNK)
        emit_chunk(0);
}

typedef struct { float a, b; } Spot;

/* the vertex stage, queue order: 274 draws each; draw 6 = r1 (width), 12 = r3 (height), 18 = r2 (bend) */
static void vertex_stage(const Record *rec, const Spot *q, u32 n)
{
    u32 j;
    for (j = 0; j < n; j++) {
        float r1, r3, r2;
        jump(JUMP_5);
        r1 = next();
        jump(JUMP_5);
        r3 = next();
        jump(JUMP_5);
        r2 = next();
        jump(JUMP_VERTEX_REST);
        make_plant(rec, q[j].a, q[j].b, r1, r3, r2);
    }
}

/* one PS2 plant record, in the order of the VU1 program (grass_ps2.rs emit_kind) */
static void do_record(const Record *rec)
{
    Spot queue[16], pending;
    u32 n = 0, pass, i, count = rec->count;
    lfsr_new(rec->seed);
    /* start: 12 draws, plant 0 = (draw 6, draw 12) */
    jump(JUMP_5);
    pending.a = next();
    jump(JUMP_5);
    pending.b = next();
    for (pass = 0; pass < count / 8u; pass++) {
        if (n == 16) {
            jump(JUMP_4);
            vertex_stage(rec, queue, n);
            n = 0;
        } else {
            jump(JUMP_2);
        }
        queue[n++] = pending;
        /* body: 96 draws; plants 1..7 = (6 + 12 i, 12 + 12 i), the next pass's plant 0 = (90, 96) */
        for (i = 1; i < 8; i++) {
            jump(JUMP_5);
            queue[n].a = next();
            jump(JUMP_5);
            queue[n].b = next();
            n++;
        }
        jump(JUMP_5);
        pending.a = next();
        jump(JUMP_5);
        pending.b = next();
    }
    jump(JUMP_2);
    vertex_stage(rec, queue, n);
}

void spu_main(unsigned long long ctrl_ea)
{
    u32 ctrl = (u32)ctrl_ea, base;
    spu_writech(SPU_WrDec, 0xFFFFFFFFu); /* the decrementer only runs after a write (v21 read 0 on the PS3) */
    for (;;) {
        u32 t0;
        frame = spu_read_in_mbox();
        t0 = dec();
        ring_wait = 0;
        line.ring_wait = 0;
        line.busy = 0;
        mfc_get(&hdr, ctrl, sizeof(hdr), 0, 0, 0);
        wait_tag(0);
        produced = 0;
        plants_total = 0;
        nplants = 0;
        cur = 0;
        for (base = 0; base < hdr.nrecords; base += REC_BLOCK) {
            u32 n = hdr.nrecords - base, i;
            if (n > REC_BLOCK)
                n = REC_BLOCK;
            mfc_get(recs, hdr.records_ea + base * (u32)sizeof(Record), n * (u32)sizeof(Record), 3, 0, 0);
            wait_tag(3);
            for (i = 0; i < n; i++)
                do_record(&recs[i]);
        }
        line.busy = t0 - dec();
        line.ring_wait = ring_wait;
        emit_chunk(1);
        wait_tag(0);
        wait_tag(1);
    }
}

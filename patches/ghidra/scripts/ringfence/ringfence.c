/* In place of 0x194b8: puts vertices or indices of moving things into the 3 MB ring that the graphics chip reads (render thread only).
   The game, once a frame had put in more than 1.5 MB, waited until the chip had finished everything it had been given. Here it waits only
   until the chip is through with the part of the ring that comes next, and marks for that are left on the way, one every 256 KB.
   PPC32 code without globals. */
typedef unsigned char u8; typedef unsigned int u32;
#define U32(a) (*(volatile u32 *)(a))
#define RING 0x300000u
#define STEP 0x40000u                                   /* a mark at least every so many bytes */
#define PENDING 0x80000u                                /* data this near before a mark may belong to a draw that was not sent yet */
#define BASE U32(0x77edf0)
#define AT U32(0x7db49c)
#define NEXT U32(0x7cbeb4)                              /* number of the next mark; the first is 1 */
#define LABEL U32(U32(0x7cbea4))                        /* the last mark the chip has reached */
#define GCM U32(0xc255a8)
#define TOTAL U32(STATE)                                /* bytes put in since the start, skipped ends included */
#define DONE U32(STATE + 4)                             /* the last mark known to be reached */
#define PLACE(n) U32(STATE + 16 + 4 * ((n) & 15))       /* TOTAL when mark n was made */

void call3(u32 to, u32 a, u32 b, u32 c);                /* glue: a function of the game */
void nap(void);                                         /* glue: 30 microseconds, as the game's own wait */

/* a before b, also when the count has gone round. The barrier: in 64-bit mode the flags of a subtraction are not those of the 32 bit number */
static u32 before(u32 a, u32 b) {
    u32 d = a - b;
    __asm__("" : "+r"(d));
    return d >> 31;
}

static void mark(u32 total) {
    u32 n = NEXT;
    PLACE(n) = total;
    call3(0x6368ac, GCM, 0x46, n);                      /* written by the chip when all before it is drawn */
    call3(0x634a44, GCM, 0, 0);                         /* the chip may go up to here */
    NEXT = n + 1;
}

u32 ring_put(u32 from, u32 bytes) {
    u32 size = (bytes + 127) & ~127u, at = AT, total = TOTAL, need, n, k, to;
    if (size + at > RING - 1) { total += RING - at; at = 0; }
    if (total - PLACE(NEXT - 1) >= STEP) mark(total);
    need = total + size - RING + PENDING;               /* everything put in before this must have been read */
    n = NEXT - 1;
    if (before(PLACE(n), need)) { mark(total); n++; }
    for (k = 0; k < 14 && n && !before(PLACE(n - 1), need); k++) n--;
    if (before(DONE, n)) {
        while (before(k = LABEL, n)) nap();
        DONE = k;
    }
    to = BASE + at;
    call3(0x643874, to, from, bytes);
    AT = at + size;
    TOTAL = total + size;
    return to;
}

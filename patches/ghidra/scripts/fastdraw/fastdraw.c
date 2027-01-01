/* The constants of a shader select command (0x504e8), written to the render queue: the same words as the game's own loop
   0x505a0..0x50968, which writes every number byte by byte and reads the queue's pointer back from memory after each one.
   PPC32 code without globals. */
typedef unsigned char u8; typedef unsigned int u32;
#define U8(a) (*(u8 *)(a))
#define U32(a) (*(u32 *)(a))
#define QUEUE U32(0x77ef5c)                             /* +0x298: where the next word goes */
#define VECTORS 0x7db5e0                                /* 25 of 28 bytes: register, changed (byte), 4 numbers, how many */
#define MATRICES 0x7db4a0                               /* 4 of 80 bytes: register, changed (byte), 16 numbers, how many */

/* not 0 when lights of the patch ps2lights may follow (its own test: shader flags) */
u32 constants(void) {
    u32 *to = (u32 *)U32(QUEUE + 0x298), e, i, k, n, flags;
    for (i = 0, e = VECTORS; i < 25; i++, e += 28) {
        if (!U8(e + 4)) continue;
        n = U32(e + 24);
        if (n - 1 < 4) {
            to[0] = n - 1;
            to[1] = i;
            to += 2;
            for (k = 0; k < n; k++) *to++ = U32(e + 8 + 4 * k);
        }
        U8(e + 4) = 0;
    }
    for (i = 0, e = MATRICES; i < 4; i++, e += 80) {
        if (!U8(e + 4)) continue;
        to[0] = i == 3 ? 4 : 5;
        to[1] = i;
        to += 2;
        for (k = 0; k < 16; k += 4, to += 4) {
            u32 a = U32(e + 8 + 4 * k), b = U32(e + 12 + 4 * k), c = U32(e + 16 + 4 * k), d = U32(e + 20 + 4 * k);
            to[0] = a; to[1] = b; to[2] = c; to[3] = d;
        }
        U32(e + 76) = i == 3 ? 9 : 16;
        U8(e + 4) = 0;
    }
    U32(QUEUE + 0x298) = (u32)to;
    flags = U32(0x7d9938);
    return (flags & 0x28000000) && (flags & 0x8000);
}

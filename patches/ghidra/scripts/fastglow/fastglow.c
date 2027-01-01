/* The copy into a picture of the glow only needs a corner: the game's own scissor command (0x20, handler 0x55d60). See patch_fastglow.py */
typedef unsigned int u32; typedef unsigned char u8; typedef int s32;
#define U32(a) (*(volatile u32 *)(a))
extern void mutex_lock(s32), mutex_unlock(s32), queue_run(u32), queue_wrap(u32);
void cut(u32 by) {                                      /* 1: half the width and height, 2: a quarter; 8 points more, the next step looks one point further */
    u32 q = U32(0x77ef5c), p = U32(q + 0x298), t, k;
    U32(q + 0x29c) = 0x20;
    U32(p) = 0x20; U32(p + 4) = 0; U32(p + 8) = 0; U32(p + 12) = (U32(0xb89280) >> by) + 8; U32(p + 16) = (U32(0xb89284) >> by) + 8;
    U32(q + 0x298) = p + 20;
    if (*(volatile u8 *)(q + 0x27d)) mutex_lock(U32(q + 0x280));
    k = U32(q + 0x298) - U32(q + 0x294);
    __asm__ volatile("sync\n1: lwarx %0,0,%1\n add %0,%0,%2\n stwcx. %0,0,%1\n bne- 1b\n isync" : "=&r"(t) : "b"(q + 0x294), "r"(k) : "cr0", "memory");
    if (*(volatile u8 *)(q + 0x27d)) mutex_unlock(U32(q + 0x280));
    if (!*(volatile u8 *)(q + 0x27c)) queue_run(q);
    if (U32(q + 0x288) < U32(q + 0x294) + 0x400) queue_wrap(q);
}

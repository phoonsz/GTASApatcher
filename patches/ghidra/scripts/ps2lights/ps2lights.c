/* PS2 point lights: extra directional lights 3..6 for the ped / car shader copies (2026-12-23). Built by
   patch_ps2lights.py (clang PPC32, no writable data). Called on the game thread right before the end mark (8) of a
   shader select command (0x504e8). The render thread reads "3, id, x, y, z, w" items as
   setVertexConstant(*(0x7db5e0 + id * 28), 4 floats) (0x4f0d0), so ids past the game's 25 entries reach our own
   28-byte entries in .bss, whose first word is the register. */
typedef unsigned int u32;
#define P(a) ((unsigned long)(a))
#define W(a) (*(volatile u32 *)P(a))
#define F(a) (*(volatile float *)P(a))
#define TABLE 0x7db5e0u
#define SFLAGS 0x7d9938u      /* shader flags of the draw */
#define NEXTRA 0xc10344u      /* NumExtraDirLightsInWorld */
#define QUEUE 0x77ef5cu       /* render queue object; +0x298 write pointer */
#define TWINS 0x28000000u     /* ps2ped 0x08000000 | ps2cars 0x20000000 */
#define DIRLIGHT3 0x8000u
#define SCALE 0x7db798u       /* table entry 15 (c36) .w: surface diffuse * 255.00001 / 1.5, set by ps2ped / ps2cars */
#define REG0 400u             /* c400..c407: colour, direction x 4 (patch_ps2lightcache.py) */
/* st: +0 four lights of 6 floats (r, g, b, direction to the light), +0x60 six strengths, +0x78 sent state;
   ent: eight 28-byte entries */
void ps2lights_flush(u32 st, u32 ent)
{
    u32 sf = W(SFLAGS), q, p, i, k;
    int n = (int)W(NEXTRA) - 2;
    float scale;
    if (!(sf & TWINS) || !(sf & DIRLIGHT3))
        return;
    if (n < 0) n = 0;
    if (n > 4) n = 4;
    if (n == 0 && W(st + 0x78) == 1)          /* the registers already hold "no lights" */
        return;
    scale = F(SCALE);
    q = W(QUEUE);
    p = W(q + 0x298);
    for (i = 0; i < 8; i++) {
        u32 e = ent + 28 * i, l = st + 24 * (i >> 1) + ((i & 1) ? 12 : 0);
        W(e) = REG0 + i;
        W(p) = 3;
        W(p + 4) = (e - TABLE) / 28u;
        for (k = 0; k < 3; k++) {
            float v = 0.0f;
            if ((int)(i >> 1) < n)
                v = (i & 1) ? F(l + 4 * k) : F(l + 4 * k) * 1.5f * scale; /* the game's light setter stores colour x 1.5 */
            F(p + 8 + 4 * k) = v;
        }
        F(p + 20) = 1.0f;
        p += 24;
    }
    W(q + 0x298) = p;
    W(st + 0x78) = n == 0 ? 1 : 2;
}

/* A tile of the radar: the first to be read from the disc. See patch_radarahead.py */
typedef unsigned int u32; typedef unsigned short u16; typedef unsigned char u8; typedef int s32;
extern s32 find(u32, const char *, u8 *);
extern u32 get_texture(const char *);
u32 tile(const char *name) {
    u32 i, n = *(volatile u32 *)0x7e4b08, list = *(volatile u32 *)0x7e4b0c;      /* the open texture databases */
    for (i = 0; i < n; i++) {
        u32 db = *(volatile u32 *)(list + 4 * i);
        u8 flag = 0;
        s32 k = find(db, name, &flag);
        volatile u16 *mode;
        if (k == -1) continue;
        mode = (volatile u16 *)(*(volatile u32 *)(db + 0x1c) + k * 0x23 + 0x14);
        if (!(*mode & 0xf0)) *mode |= 0x20;             /* stream mode 2: its own list, read before all others */
    }
    return get_texture(name);
}

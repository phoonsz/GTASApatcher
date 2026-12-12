"""PS2 grass colour range on the PS3 (2026-12-10). The PS2 GS draws texture * vertex colour / 128, so a vertex colour up to
255 makes the grass up to 2x as bright as its texture. The PS3 multiplies by colour / 255, so the old code doubled the
vertex colour and clamped it at 255: bright plants (light ground, day, white plants.dat colours) lost up to half their
brightness and changed hue (green clamped before red). Here the 2x is split: each txgrass{slot}_{uv} texture is
brightened by gain = 255 / its brightest texel (no texel clamps), and the drawing code multiplies the vertex colour by
(255/128) / gain (written to grass_texgain_ps2.json). Product = the PS2's exactly, with far less clamping.
Input is never changed. Args: PS2_BANDS_DIR OUT_DIR"""
import json, os, struct, sys, zlib

def png_read(p):
    d = open(p, "rb").read(); pos = 8; idat = b""
    while pos < len(d):
        n = struct.unpack(">I", d[pos:pos + 4])[0]; t = d[pos + 4:pos + 8]; c = d[pos + 8:pos + 8 + n]
        if t == b"IHDR":
            w, h, bd, ct = struct.unpack(">IIBB", c[:10]); assert bd == 8 and ct == 6
        if t == b"IDAT": idat += c
        pos += 12 + n
    raw = zlib.decompress(idat); bpp = 4; st = w * bpp; out = bytearray(); prev = bytearray(st)
    for y in range(h):
        f = raw[y * (st + 1)]; line = bytearray(raw[y * (st + 1) + 1:(y + 1) * (st + 1)])
        for i in range(st):
            a = line[i - bpp] if i >= bpp else 0; b = prev[i]; c = prev[i - bpp] if i >= bpp else 0
            if f == 1: line[i] = (line[i] + a) & 255
            elif f == 2: line[i] = (line[i] + b) & 255
            elif f == 3: line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c; pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out += line; prev = line
    return w, h, out

def png_write(p, w, h, px):
    chunk = lambda t, c: struct.pack(">I", len(c)) + t + c + struct.pack(">I", zlib.crc32(t + c) & 0xffffffff)
    raw = b"".join(b"\0" + bytes(px[y * w * 4:(y + 1) * w * 4]) for y in range(h))
    open(p, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                        + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))

src, dst = sys.argv[1:3]
os.makedirs(dst, exist_ok=True)
gains = {}
for s in range(2):
    for u in range(4):
        name = "txgrass%d_%d" % (s, u)
        w, h, px = png_read(os.path.join(src, name + ".png"))
        top = max(max(px[i:i + 3]) for i in range(0, len(px), 4) if px[i + 3])
        g = 255.0 / top
        for i in range(0, len(px), 4):
            for k in range(3):
                px[i + k] = min(255, int(px[i + k] * g + 0.5))
        png_write(os.path.join(dst, name + ".png"), w, h, px)
        gains[name] = g
        print("%s brightest %3d  texture x%.3f  vertex x%.3f" % (name, top, g, 255.0 / 128.0 / g))
# --atlas: also the 128x256 atlas (column = slot, row = band, the PS2 txgrassbig layout) as txgrass0_0 in OUT_DIR/atlas
if "--atlas" in sys.argv:
    W, H = 128, 256
    atlas = bytearray(W * H * 4)
    for s_ in range(2):
        for u in range(4):
            w, h, px = png_read(os.path.join(dst, "txgrass%d_%d.png" % (s_, u)))
            assert (w, h) == (64, 64)
            for y in range(64):
                o = ((u * 64 + y) * W + s_ * 64) * 4
                atlas[o:o + 256] = px[y * 256:(y + 1) * 256]
    os.makedirs(os.path.join(dst, "atlas"), exist_ok=True)
    png_write(os.path.join(dst, "atlas", "txgrass0_0.png"), W, H, atlas)
    print("atlas written")
json.dump(gains, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ghidra", "scripts", "grass_texgain_ps2.json"), "w"), indent=1)

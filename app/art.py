"""The program's own art, drawn here (no third-party pictures): a sunset with palm silhouettes, and the icon.
python art.py OUT.ico writes the icon file for the exe."""
import math, os, random, sys

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    Image = None

FONTS = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
DARK = (19, 21, 24)


def _sky(w, h):
    stops = [(0.0, (34, 24, 58)), (0.45, (150, 58, 74)), (0.75, (232, 122, 58)), (1.0, (248, 196, 92))]
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / max(1, h - 1)
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if a <= t <= b:
                k = (t - a) / (b - a)
                d.line([(0, y), (w, y)], fill=tuple(int(x + (z - x) * k) for x, z in zip(ca, cb)))
    return im


def _palm(d, x, ground, height, lean, color=(14, 10, 16)):
    pts = [(x + lean * (i / 12.0) ** 2, ground - height * i / 12.0) for i in range(13)]
    for i in range(12):
        d.line([pts[i], pts[i + 1]], fill=color, width=max(2, int(height / 22 * (1 - i / 20.0))))
    tx, ty = pts[-1]
    for ang in (-170, -135, -100, -65, -30, 5):
        a = math.radians(ang)
        leaf = []
        for i in range(9):
            r = height * 0.42 * i / 8.0
            leaf.append((tx + r * math.cos(a), ty + r * math.sin(a) + (r * r) / (height * 0.5)))
        for i in range(8):
            d.line([leaf[i], leaf[i + 1]], fill=color, width=max(1, int(height / 16 * (1 - i / 8.0))))


def _scene(w, h):
    im = _sky(w, h)
    d = ImageDraw.Draw(im)
    r = int(h * 0.34)
    cx, cy = int(w * 0.74), int(h * 0.78)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 224, 140))
    rnd = random.Random(7)
    x = int(w * 0.35)
    while x < w:                                   # low skyline
        bw, bh = rnd.randint(14, 40), rnd.randint(int(h * 0.08), int(h * 0.26))
        d.rectangle([x, h - bh, x + bw, h], fill=(30, 18, 30))
        x += bw + rnd.randint(1, 8)
    for fx, fh, lean in ((0.62, 0.78, 14), (0.67, 0.6, -10), (0.86, 0.86, -18), (0.93, 0.62, 8)):
        _palm(d, int(w * fx), h, int(h * fh), lean)
    return im


def _font(name, size):
    try:
        return ImageFont.truetype(os.path.join(FONTS, name), size)
    except OSError:
        return ImageFont.load_default()


def banner(width, height, tagline):
    if not Image:
        return None
    im = _scene(width, height).convert("RGBA")
    shade = Image.new("RGBA", (width, height))
    d = ImageDraw.Draw(shade)
    for x in range(width):
        k = min(1.0, max(0.0, (x / width - 0.25) / 0.4))
        d.line([(x, 0), (x, height)], fill=DARK + (int(255 * (1 - k)),))
    im = Image.alpha_composite(im, shade)
    d = ImageDraw.Draw(im)
    d.text((28, 12), "San Andreas", font=_font("impact.ttf", 54), fill=(236, 230, 198), stroke_width=3, stroke_fill=(0, 0, 0))
    d.text((32, 76), "PS3  EBOOT  PATCHER", font=_font("bahnschrift.ttf", 19), fill=(85, 184, 90), stroke_width=1,
           stroke_fill=(0, 0, 0))
    d.text((32, 102), tagline, font=_font("segoeui.ttf", 14), fill=(180, 184, 174))
    return im.convert("RGB")


def icon(size=256):
    if not Image:
        return None
    s = 256
    im = _sky(s, s)
    d = ImageDraw.Draw(im)
    d.ellipse([60, 100, 196, 236], fill=(255, 224, 140))
    d.rectangle([0, 218, s, s], fill=(14, 10, 16))
    _palm(d, 98, 222, 160, 34)
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, s - 1, s - 1], radius=48, fill=255)
    out = Image.new("RGBA", (s, s))
    out.paste(im, (0, 0), mask)
    return out.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    icon(256).save(sys.argv[1], sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

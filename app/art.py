"""The program's own art, drawn here (no third-party pictures): a rounded green logo with a rewind mark.
python art.py OUT.ico writes the icon file for the exe."""
import sys

try:
    from PIL import Image, ImageDraw
except ImportError:
    Image = None

GREEN = (58, 154, 78)
WHITE = (247, 246, 240)


def logo(size=40, bg=None):
    """Rounded square with two left-pointing triangles (rewind). bg: colour behind the corners, or None for clear."""
    if not Image:
        return None
    s = 512
    im = Image.new("RGBA", (s, s), (bg + (255,)) if bg else (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * 0.28), fill=GREEN)
    h = s * 0.36                      # triangle height
    w = s * 0.27                      # triangle width
    cy = s / 2
    x = s / 2 - w + s * 0.047
    for k in (0, 1):
        tip = x + k * w * 0.92 - w * 0.12
        d.polygon([(tip, cy), (tip + w, cy - h / 2), (tip + w, cy + h / 2)], fill=WHITE)
    return im.resize((size, size), Image.LANCZOS)


def icon(size=256):
    return logo(size)


if __name__ == "__main__":
    icon(256).save(sys.argv[1], sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

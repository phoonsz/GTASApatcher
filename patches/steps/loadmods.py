"""The PS2's title and its 14 loading pictures in 1280x960 (4:3, the size of the PS3's own), made on the user's PC from the user's
own games (step loadscreens). No picture is in this file. How it works:
  1. the PS2's picture (512x512, shown 4:3) is made larger with filters for line art: the grain goes away, the lines stay sharp.
  2. six of them are also in the PS3 game, larger ("mobilesc0" .. "mobilesc6"): their detail goes on top where both show the
     same. The logo of all comes from those too.
  3. the panels of the title are the loading pictures made smaller: PANELS says where each lies in which, so they get the detail
     of the pictures just made; five more get that of the PC game's title when its folder is set.
  4. the legal text of the title is set again, line by line, exactly where it stands in the game's picture.
The work is done by a C# program, compiled with the compiler every Windows 10 / 11 has (.NET Framework 4, csc.exe), as in
soundmods.py. Made by diechrist."""
import os, shutil, subprocess

from grassmods import NOWIN
from soundmods import _compiler as compiler

# number, the PS3's larger drawing (-1: none), mirrored, where it lies, brightness of 4 x 4 fields
PICTURES = """
1 1 0 1.89757109 8.07228789e-05 -143.52594 -0.000412876747 1.8971144 -201.668549 218,212,189,218,199,156,109,202,179,96,66,142,159,56,54,131
2 2 1 1.51222479 -0.000144840204 -666.416199 -0.00044947589 1.51050925 22.8919201 214,217,184,205,173,159,159,188,95,73,59,93,51,55,27,51
3 -1 0 229,228,153,211,211,222,66,147,178,166,70,76,145,126,71,89
4 -1 0 225,214,128,225,225,198,99,224,202,141,68,96,190,102,83,92
5 -1 0 207,203,187,179,179,158,98,126,161,152,91,128,149,151,123,184
6 -1 0 222,222,143,219,215,199,79,191,182,142,85,149,171,154,75,153
7 6 1 1.28330183 9.49905661e-05 -3.2757082 7.38512608e-05 1.28247273 6.51756763 210,223,238,244,138,144,149,172,100,89,65,153,58,53,122,160
8 -1 0 174,174,132,166,152,152,122,136,157,151,138,143,155,162,154,165
9 -1 0 135,131,86,80,135,118,91,43,144,96,109,41,103,55,72,41
10 -1 0 29,30,55,29,29,41,122,30,81,56,85,55,55,50,40,38
11 4 0 1.34716856 0.000357175741 -3.3529298 0.000209225196 1.34557474 -5.61356323 196,196,143,188,196,196,109,179,181,173,116,109,144,142,73,76
12 3 1 1.29808176 -2.25433905e-06 -217.795624 -9.26288631e-05 1.29713094 73.9280624 79,89,167,212,79,64,118,189,112,75,87,170,90,78,97,170
13 -1 0 244,245,239,223,228,197,166,145,124,92,73,57,72,59,46,67
14 0 0 1.31786025 -2.63278016e-05 -4.21146059 1.63854456e-05 1.31726849 -0.605143547 229,222,149,231,234,181,81,107,207,130,45,102,120,61,47,85
"""
OWN = """
229,218,151,231,204,161,76,113,178,116,43,111,136,58,51,92
214,216,138,166,178,173,81,129,157,112,71,55,164,46,56,56
193,198,208,202,181,184,184,167,142,155,120,88,57,55,45,47
178,201,89,53,172,168,76,56,148,142,58,51,169,153,66,51
197,197,139,187,183,187,110,176,155,165,115,104,154,146,71,74
242,244,244,244,184,191,212,196,153,149,101,90,134,91,96,68
246,242,224,211,175,151,144,132,150,76,75,70,158,135,55,38
"""
# left, top, right, bottom in the title as 960x720; number of the loading picture or the PC's title; where it lies in it
PANELS = """
172 45 275 171 10 4.25823 -0.00471 -374.720 -0.00211 4.27238 -86.318
660 63 817 250 12 3.92501 0.00112 -2343.245 0.01733 3.89354 -261.242
138 180 255 317 11 4.60045 -0.01882 -182.964 0.04437 4.65143 -805.249
256 180 397 368 8 2.51076 -0.00171 -153.864 -0.00238 2.50100 -433.717
693 250 836 399 3 4.98341 0.00234 -3239.626 0.03165 4.97656 -1278.779
93 320 290 441 7 3.09998 -0.00789 7.251 0.00197 3.09561 -929.479
279 56 410 174 pc 0.98938 -0.01821 14.610 0.00940 0.99526 2.859
410 50 577 126 pc 1.17424 -0.00188 -49.705 0.00305 1.16488 -23.959
570 50 660 146 pc 1.17424 -0.00188 -49.705 0.00305 1.16488 -23.959
577 151 660 253 pc 1.45295 -0.02093 -230.319 -0.02178 1.44760 -42.257
371 368 540 458 pc 1.16162 -0.01390 -3.377 0.05662 1.10558 -23.433
540 368 690 458 pc 0.93409 0.00034 94.660 0.00539 0.96943 51.131
"""
TEXT = """
© 2004 Rockstar Games, Inc. Rockstar Games, Rockstar North, the R* logo, Grand Theft
Auto and the Grand Theft Auto logo are trademarks and/or registered trademarks of
Take-Two Interactive Software, Inc. The ratings icon is a trademark of the Entertainment
Software Association. All other marks and trademarks are properties of their respective
owners. All Rights Reserved. Note: The content of this videogame is purely fictional, and
is not intended to represent any actual person, business or organization. Any similarity
between any character, dialogue, event or plot element of this game and any actual
person, business or organization is purely coincidental. The makers and publishers of
this videogame do not in any way endorse, condone or encourage this kind of behavior.
"""
NUMBERS = list(range(15))
LARGER = ["mobilesc%d" % i for i in range(7)]


def make(work, ps2, ps3, title):
    """{loadscN: PNG} from {loadscN: PNG} of the PS2, {mobilescN: PNG} of the PS3 and the PC's title (or None)."""
    here = os.path.join(work, "loadscreens")
    shutil.rmtree(here, ignore_errors=True)
    os.makedirs(here)
    for n in NUMBERS:
        shutil.copyfile(ps2["loadsc%d" % n], os.path.join(here, "%d.png" % n))
    for i, name in enumerate(LARGER):
        shutil.copyfile(ps3[name], os.path.join(here, "m%d.png" % i))
    if title:
        shutil.copyfile(title, os.path.join(here, "title.png"))
    for name, text in (("list.txt", PICTURES), ("own.txt", OWN), ("panels.txt", PANELS), ("text.txt", TEXT), ("ps2screens.cs", CODE)):
        with open(os.path.join(here, name), "w", encoding="utf-8") as f:
            f.write(text.strip() + "\n")
    exe = os.path.join(here, "ps2screens.exe")
    for args, what in (([compiler(), "/nologo", "/optimize+", "/unsafe", "/platform:anycpu", "/r:System.Drawing.dll", "/out:" + exe,
                         os.path.join(here, "ps2screens.cs")], "the picture program could not be compiled"),
                       ([exe, here], "the loading pictures could not be made")):
        r = subprocess.run(args, capture_output=True, text=True, errors="replace", creationflags=NOWIN)
        if r.returncode:
            raise RuntimeError(what + ": " + (r.stdout + r.stderr).strip()[-600:])
    return {"loadsc%d" % n: os.path.join(here, "loadsc%d.png" % n) for n in NUMBERS}


CODE = r"""
// Makes the PS2's title and loading pictures larger from the user's own games. No picture is in here.
// arguments: folder with N.png (PS2, 512x512), mN.png (PS3, 1280x960), title.png (PC, optional), the lists *.txt; writes loadscN.png and loadscN.565 (the same, 16 bits a pixel)
using System; using System.IO; using System.Drawing; using System.Drawing.Drawing2D; using System.Drawing.Imaging;
using System.Runtime.InteropServices; using System.Threading.Tasks; using System.Collections.Generic; using System.Globalization;
unsafe class Img {
  public int w, h; public float[] p;
  public Img(int W, int H) { w = W; h = H; p = new float[W * H * 3]; }
  public int At(int x, int y) { x = x < 0 ? 0 : x >= w ? w - 1 : x; y = y < 0 ? 0 : y >= h ? h - 1 : y; return 3 * (y * w + x); }
}
static unsafe class Screens {
  static string dir;
  static byte[] Pixels(Bitmap i) {
    int w = i.Width, h = i.Height; var r = new byte[w * h * 3];
    var d = i.LockBits(new Rectangle(0, 0, w, h), ImageLockMode.ReadOnly, PixelFormat.Format24bppRgb);
    for (int y = 0; y < h; y++) Marshal.Copy(new IntPtr(d.Scan0.ToInt64() + y * (long)d.Stride), r, y * w * 3, w * 3);
    i.UnlockBits(d); return r;
  }
  // a picture drawn at x, y, w, h of a black one, with the .NET bicubic filter
  static Bitmap Drawn(string file, int W, int H, int x, int y, int w, int h) {
    var b = new Bitmap(W, H, PixelFormat.Format24bppRgb);
    using (var i = new Bitmap(file)) using (var g = Graphics.FromImage(b)) {
      g.Clear(Color.Black); g.InterpolationMode = InterpolationMode.HighQualityBicubic; g.PixelOffsetMode = PixelOffsetMode.HighQuality;
      var a = new ImageAttributes(); a.SetWrapMode(WrapMode.TileFlipXY);
      g.DrawImage(i, new Rectangle(x, y, w, h), 0, 0, i.Width, i.Height, GraphicsUnit.Pixel, a);
    }
    return b;
  }
  static void Save(byte[] r, int w, int h, string file) {
    using (var b = new Bitmap(w, h, PixelFormat.Format24bppRgb)) {
      var d = b.LockBits(new Rectangle(0, 0, w, h), ImageLockMode.WriteOnly, PixelFormat.Format24bppRgb);
      for (int y = 0; y < h; y++) Marshal.Copy(r, y * w * 3, new IntPtr(d.Scan0.ToInt64() + y * (long)d.Stride), w * 3);
      b.UnlockBits(d); b.Save(file, ImageFormat.Png);
    }
  }
  static Img Floats(byte[] r, int w, int h) { var o = new Img(w, h); for (int i = 0; i < r.Length; i++) o.p[i] = r[i]; return o; }
  static byte[] Bytes(Img a) { var r = new byte[a.p.Length]; for (int i = 0; i < r.Length; i++) { float v = a.p[i] + .5f; r[i] = (byte)(v < 0 ? 0 : v > 255 ? 255 : v); } return r; }
  static float Lum(float[] p, int i) { return .114f * p[i] + .587f * p[i + 1] + .299f * p[i + 2]; }
  static void Rows(int n, Action<int> f) { Parallel.For(0, n, f); }

  static void Bil(Img a, float x, float y, float* o) {
    int i = (int)Math.Floor(x), j = (int)Math.Floor(y); float u = x - i, v = y - j; var P = a.p;
    int p = a.At(i, j), q = a.At(i + 1, j), r = a.At(i, j + 1), s = a.At(i + 1, j + 1);
    for (int e = 0; e < 3; e++) o[e] = (P[p + e] * (1 - u) + P[q + e] * u) * (1 - v) + (P[r + e] * (1 - u) + P[s + e] * u) * v;
  }
  static float Cr(float x) { x = Math.Abs(x); return x < 1 ? 1.5f * x * x * x - 2.5f * x * x + 1 : x < 2 ? -.5f * x * x * x + 2.5f * x * x - 4 * x + 2 : 0; }
  static void Cub(Img a, float x, float y, float* o) {
    int i = (int)Math.Floor(x), j = (int)Math.Floor(y); o[0] = o[1] = o[2] = 0; var P = a.p;
    for (int m = -1; m < 3; m++) { float k = Cr(y - j - m);
      for (int n = -1; n < 3; n++) { float q = k * Cr(x - i - n); int p = a.At(i + n, j + m); o[0] += q * P[p]; o[1] += q * P[p + 1]; o[2] += q * P[p + 2]; } }
  }
  static Img Blur(Img a, double s) {
    int r = (int)Math.Ceiling(2.5 * s); var k = new float[2 * r + 1]; float n = 0;
    for (int i = -r; i <= r; i++) n += k[i + r] = (float)Math.Exp(-i * i / (2 * s * s));
    for (int i = 0; i <= 2 * r; i++) k[i] /= n;
    Img t = new Img(a.w, a.h), o = new Img(a.w, a.h);
    for (int q = 0; q < 2; q++) { Img S = q == 1 ? t : a, D = q == 1 ? o : t; bool down = q == 1;
      Rows(a.h, y => { for (int x = 0; x < a.w; x++) { float A = 0, B = 0, C = 0;
        for (int i = -r; i <= r; i++) { int p = down ? S.At(x, y + i) : S.At(x + i, y); float g = k[i + r]; A += g * S.p[p]; B += g * S.p[p + 1]; C += g * S.p[p + 2]; }
        int d = 3 * (y * a.w + x); D.p[d] = A; D.p[d + 1] = B; D.p[d + 2] = C; } }); }
    return o;
  }
  // mean of the pixels around with a like colour: takes the grain away, keeps the lines
  static Img Denoise(Img a, int R, float sc) {
    var o = new Img(a.w, a.h); var near = new float[(2 * R + 1) * (2 * R + 1)];
    for (int j = -R; j <= R; j++) for (int i = -R; i <= R; i++) near[(j + R) * (2 * R + 1) + i + R] = (float)Math.Exp(-(i * i + j * j) / (float)(R * R));
    var like = new float[4096]; for (int i = 0; i < 4096; i++) like[i] = (float)Math.Exp(-(i / 4.0) / (2 * sc * sc));
    Rows(a.h, y => { for (int x = 0; x < a.w; x++) { int c = 3 * (y * a.w + x); float A = 0, B = 0, C = 0, n = 0; int z = 0; var P = a.p;
      for (int j = -R; j <= R; j++) for (int i = -R; i <= R; i++, z++) { int p = a.At(x + i, y + j);
        float d0 = P[p] - P[c], d1 = P[p + 1] - P[c + 1], d2 = P[p + 2] - P[c + 2], d = (d0 * d0 + d1 * d1 + d2 * d2) * 4; if (d >= 4095) continue;
        int f = (int)d; float k = near[z] * (like[f] + (like[f + 1] - like[f]) * (d - f)); n += k; A += k * P[p]; B += k * P[p + 1]; C += k * P[p + 2]; }
      o.p[c] = A / n; o.p[c + 1] = B / n; o.p[c + 2] = C / n; } });
    return o;
  }
  // draws the pixels beside a line towards it: line art stays sharp when it is made larger
  static Img Sharp(Img a, float depth) {
    int w = a.w, h = a.h; Img e = new Img(w, h), o = new Img(w, h);
    Rows(h, y => { for (int x = 0; x < w; x++) { float gx = 0, gy = 0;
      for (int k = -1; k <= 1; k++) { float q = k == 0 ? 2 : 1; gx += q * (Lum(a.p, a.At(x + 1, y + k)) - Lum(a.p, a.At(x - 1, y + k))); gy += q * (Lum(a.p, a.At(x + k, y + 1)) - Lum(a.p, a.At(x + k, y - 1))); }
      float m = (float)Math.Sqrt(gx * gx + gy * gy) / 4; int p = 3 * (y * w + x); e.p[p] = e.p[p + 1] = e.p[p + 2] = m > 70 ? 70 : m; } });
    Img b = Blur(e, 1.6);
    Rows(h, y => { float* c = stackalloc float[3]; for (int x = 0; x < w; x++) {
      float dx = (b.p[b.At(x + 1, y)] - b.p[b.At(x - 1, y)]) / 2, dy = (b.p[b.At(x, y + 1)] - b.p[b.At(x, y - 1)]) / 2, m = (float)Math.Sqrt(dx * dx + dy * dy) * depth, k = depth;
      if (m > 2.2f) k *= 2.2f / m; Cub(a, x - dx * k, y - dy * k, c); int p = 3 * (y * w + x); o.p[p] = c[0]; o.p[p + 1] = c[1]; o.p[p + 2] = c[2]; } });
    return o;
  }
  const int W = 1440, H = 1080;
  static Img Larger(Img a) {
    var o = new Img(W, H);
    Rows(H, y => { float* c = stackalloc float[3]; for (int x = 0; x < W; x++) { Cub(a, (x + .5f) / 1.5f - .5f, (y + .5f) / 1.5f - .5f, c); int p = 3 * (y * W + x); o.p[p] = c[0]; o.p[p + 1] = c[1]; o.p[p + 2] = c[2]; } });
    return o;
  }

  // the PS2's picture as it is shown, 960x720
  static Img Shown(int n, string want) {
    using (var b = Drawn(dir + n + ".png", 960, 720, 0, 0, 960, 720)) { var a = Floats(Pixels(b), 960, 720); Own("loadsc" + n + " of LOADSCS.TXD", a, want); return a; }
  }
  // the logo with its opacity out of five drawings with a smooth ground: picture = (1 - a) * ground + a * logo
  const int LX = 50, LY = 275, LW = 450, LH = 420;
  static byte[] LA = new byte[LW * LH], LC = new byte[LW * LH * 3], cover = new byte[1280 * 960];
  static void Logo(Img[] big) {
    int n = big.Length; var I = new float[n][]; var B = new float[n][];
    Parallel.For(0, n, k => { var q = new float[LW * LH * 3]; for (int y = 0; y < LH; y++) Array.Copy(big[k].p, 3 * ((LY + y) * 1280 + LX), q, y * LW * 3, LW * 3);
      var b = (float[])q.Clone(); int row = LW * 3;
      for (int it = 0; it < 6000; it++) for (int y = 1; y < LH - 1; y++) for (int i = y * row + 3; i < y * row + row - 3; i++) b[i] += 1.9f * ((b[i - row] + b[i + row] + b[i - 3] + b[i + 3]) / 4 - b[i]);
      I[k] = q; B[k] = b; });
    for (int i = 0; i < LW * LH; i++) { double sxy = 0, sxx = 0; var mi = new double[3]; var mb = new double[3];
      for (int e = 0; e < 3; e++) { for (int k = 0; k < n; k++) { mi[e] += I[k][i * 3 + e] / n; mb[e] += B[k][i * 3 + e] / n; }
        for (int k = 0; k < n; k++) { double d = B[k][i * 3 + e] - mb[e]; sxy += (I[k][i * 3 + e] - mi[e]) * d; sxx += d * d; } }
      double a = (1 - (sxx > 0 ? sxy / sxx : 1) - .12) / .76; a = a < 0 ? 0 : a > 1 ? 1 : a; LA[i] = (byte)(a * 255 + .5);
      for (int e = 0; e < 3; e++) { double q = a > 0 ? (mi[e] - (1 - a) * mb[e]) / a : 0; LC[i * 3 + e] = (byte)((q < 0 ? 0 : q > 255 ? 255 : q) + .5); } }
    foreach (int i in Groups(i => LA[i] > 225)) for (int j = -12; j <= 12; j++) for (int k = -12; k <= 12; k++) cover[(LY + i / LW + j) * 1280 + LX + i % LW + k] = 1;
    // only the solid black and white of the letters, and the edges between them
    var kind = new int[LW * LH];
    for (int i = 0; i < kind.Length; i++) { int a = LC[3 * i], b = LC[3 * i + 1], c = LC[3 * i + 2], sum = a + b + c;
      kind[i] = LA[i] <= 215 || Math.Max(a, Math.Max(b, c)) - Math.Min(a, Math.Min(b, c)) > 16 ? 0 : sum < 135 ? 1 : sum > 600 ? 2 : 0; }
    var keep = Groups(i => kind[i] != 0); var core = new HashSet<int>(keep); int size = LW * LH;
    for (int i = 0; i < size; i++) { if (keep.Contains(i) || LA[i] < 150) continue; int s = 0;
      for (int x = -3; x <= 3; x++) for (int y = -3; y <= 3; y++) { int q = i + x + y * LW; if (x * x + y * y <= 9 && q >= 0 && q < size && keep.Contains(q)) s |= kind[q]; }
      if (s == 3) core.Add(i); }
    for (int i = 0; i < size; i++) { if (core.Contains(i)) { LA[i] = 255; continue; } int d = 99;
      for (int x = -3; x <= 3; x++) for (int y = -3; y <= 3; y++) if (x * x + y * y <= 9 && core.Contains(i + x + y * LW)) d = Math.Min(d, x * x + y * y);
      LA[i] = (byte)(d > 4 ? 0 : Math.Min((int)LA[i], d <= 1 ? 200 : 110)); LC[3 * i] = LC[3 * i + 1] = LC[3 * i + 2] = 0; }
  }
  static HashSet<int> Groups(Func<int, bool> on) {          // connected pixels, 60 or more
    var left = new HashSet<int>(); var keep = new HashSet<int>(); for (int i = 0; i < LW * LH; i++) if (on(i)) left.Add(i);
    for (int i = 0; i < LW * LH; i++) { if (!left.Remove(i)) continue; var g = new List<int> { i };
      for (int k = 0; k < g.Count; k++) foreach (int q in new[] { g[k] + 1, g[k] - 1, g[k] + LW, g[k] - LW }) if (left.Remove(q)) g.Add(q);
      if (g.Count >= 60) keep.UnionWith(g); }
    return keep;
  }
  static void Own(string name, Img a, string want) {         // the mean brightness of 4 x 4 fields says whether it is the game's own drawing
    var f = want.Split(','); int w = a.w / 4, h = a.h / 4;
    for (int i = 0; i < 16; i++) { double s = 0; for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) s += Lum(a.p, a.At(i % 4 * w + x, i / 4 * h + y));
      if (Math.Abs(s / w / h - int.Parse(f[i])) > 12) throw new Exception(name + " is not the game's own picture (this needs the original file)"); }
  }
  // Q: logo = picture (960x720) * Q0 + Q1 across, * Q2 + Q3 down
  static readonly float[] USUAL = { 1.5056f, -96.9128f, 1.5056f, -579.506f };
  static void PutLogo(byte[] p, float[] Q) {
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
      float u = ((x + .5f) / 1.5f - .5f) * Q[0] + Q[1], w = ((y + .5f) / 1.5f - .5f) * Q[2] + Q[3]; int i = (int)Math.Floor(u), j = (int)Math.Floor(w); if (i < 0 || j < 0 || i > LW - 2 || j > LH - 2) continue;
      float g = u - i, h = w - j, k = 0; var t = new float[3];
      for (int q = 0; q < 4; q++) { int c = (j + q / 2) * LW + i + q % 2; float z = (q % 2 == 1 ? g : 1 - g) * (q / 2 == 1 ? h : 1 - h) * LA[c]; k += z; for (int e = 0; e < 3; e++) t[e] += z * LC[c * 3 + e]; }
      if (k / 255 < .03f) continue; float m = k / 255;
      for (int e = 0; e < 3; e++) { int o = 3 * (y * W + x) + e; p[o] = (byte)(p[o] * (1 - m) + t[e] / k * m + .5f); } }
  }

  // detail of the PS3's larger drawing m (T: where it lies) on u, where both show the same
  static void Detail(Img bas, Img m0, bool flip, float[] T, Img u2, int[] at = null) {
    var tp = at == null ? cover : new byte[m0.w * m0.h];
    if (flip) { var f = new Img(1280, 960); tp = new byte[1280 * 960]; for (int y = 0; y < 960; y++) for (int x = 0; x < 1280; x++) { int a = y * 1280 + x, b = y * 1280 + 1279 - x; tp[a] = cover[b]; for (int e = 0; e < 3; e++) f.p[3 * a + e] = m0.p[3 * b + e]; } m0 = f; }
    Img bs = Blur(bas, .8), ms = Blur(m0, 1.2), F = new Img(60, 45);
    Rows(45, gy => { float* o = stackalloc float[3]; for (int gx = 0; gx < 60; gx++) { float bb = 1e9f, ox = 0, oy = 0;
      for (int dy = -6; dy <= 6; dy++) for (int dx = -6; dx <= 6; dx++) { float s = 0;
        for (int j = -8; j < 24; j += 2) for (int i = -8; i < 24; i += 2) { int x = gx * 16 + i, y = gy * 16 + j; float X = x + dx * .5f, Y = y + dy * .5f;
          Bil(ms, T[0] * X + T[1] * Y + T[2], T[3] * X + T[4] * Y + T[5], o); float d = Math.Abs(.114f * o[0] + .587f * o[1] + .299f * o[2] - Lum(bs.p, bs.At(x, y))); s += d < 40 ? d : 40; }
        s += .5f * (dx * dx + dy * dy); if (s < bb) { bb = s; ox = dx * .5f; oy = dy * .5f; } }
      F.p[3 * (gy * 60 + gx)] = ox; F.p[3 * (gy * 60 + gx) + 1] = oy; } });
    Img FF = Blur(F, .9), df = new Img(960, 720), va = new Img(960, 720), vn = new Img(960, 720), ww = new Img(960, 720);
    Rows(720, y => { float* f = stackalloc float[3]; for (int x = 0; x < 960; x++) { Bil(FF, (x + .5f) / 16 - .5f, (y + .5f) / 16 - .5f, f);
      float X = x + f[0], Y = y + f[1], u = T[0] * X + T[1] * Y + T[2], q = T[3] * X + T[4] * Y + T[5]; int p = 3 * (y * 960 + x);
      if (u < 2 || q < 2 || u > m0.w - 3 || q > m0.h - 3 || at != null && (x < at[0] || y < at[1] || x > at[2] || y > at[3]) || tp[(int)q * m0.w + (int)u] != 0) { df.p[p] = 120; continue; }
      Bil(ms, u, q, f); float d = 0; for (int e = 0; e < 3; e++) d = Math.Max(d, Math.Abs(f[e] - bs.p[p + e])); df.p[p] = d;
      if (d < 26) for (int e = 0; e < 3; e++) { va.p[p + e] = bs.p[p + e] - f[e]; vn.p[p + e] = 1; } } });
    Img ds = Blur(df, 3.5), vs = Blur(va, 9), vq = Blur(vn, 9);
    for (int i = 0; i < vs.p.Length; i++) vs.p[i] = vq.p[i] > .02f ? vs.p[i] / vq.p[i] : 0;
    for (int i = 0; i < 960 * 720; i++) { float q = 1 - (ds.p[3 * i] - 14) / 12; ww.p[3 * i] = q < 0 ? 0 : q > 1 ? 1 : q; }
    Img wb = Blur(ww, 2), M2 = Sharp(m0, .2f);
    Rows(H, y => { float* k = stackalloc float[3]; float* f = stackalloc float[3]; float* col = stackalloc float[3]; float* o = stackalloc float[3];
      for (int x = 0; x < W; x++) { float bx = (x + .5f) / 1.5f - .5f, by = (y + .5f) / 1.5f - .5f; Bil(wb, bx, by, k); if (k[0] <= .01f) continue; float K = k[0] < .98f ? k[0] : 1;
        Bil(FF, (bx + .5f) / 16 - .5f, (by + .5f) / 16 - .5f, f); Bil(vs, bx, by, col); float X = bx + f[0], Y = by + f[1]; Cub(M2, T[0] * X + T[1] * Y + T[2], T[3] * X + T[4] * Y + T[5], o);
        int p = 3 * (y * W + x); for (int e = 0; e < 3; e++) u2.p[p + e] = u2.p[p + e] * (1 - K) + K * (o[e] + col[e]); } });
  }
  static Img Enlarged(Img bas) {
    Img u2 = Sharp(Sharp(Larger(Denoise(Denoise(bas, 3, 9), 2, 7)), .35f), .3f);
    Img g = Larger(Denoise(bas, 2, 6)), s = Sharp(g, .10f), b = Blur(s, 1.4), m = new Img(W, H);   // small drawing (eyes, tattoos): softer
    Rows(H, y => { for (int x = 0; x < W; x++) { float gx = Lum(g.p, g.At(x + 1, y)) - Lum(g.p, g.At(x - 1, y)), gy = Lum(g.p, g.At(x, y + 1)) - Lum(g.p, g.At(x, y - 1)); m.p[3 * (y * W + x)] = gx * gx + gy * gy > 49 ? 1 : 0; } });
    Img d = Blur(m, 9);
    Rows(H, y => { for (int x = 0; x < W; x++) { int p = 3 * (y * W + x); float k = (d.p[p] - .26f) / .12f; if (k <= 0) continue; if (k > 1) k = 1;
      for (int q = 0; q < 3; q++) { float lo = 255, hi = 0; for (int j = -1; j < 2; j++) for (int i = -1; i < 2; i++) { float z = s.p[s.At(x + i, y + j) + q]; if (z < lo) lo = z; if (z > hi) hi = z; }
        float a = s.p[p + q]; a += .7f * (a - b.p[p + q]); a = a < lo ? lo : a > hi ? hi : a; u2.p[p + q] = u2.p[p + q] * (1 - k) + a * k; } } });
    return u2;
  }
  // 16 bits a pixel (5, 6, 5), what is lost given on to the pixels beside and below (Floyd-Steinberg, every second row backwards).
  // Not packed as DXT1 like the PS3's own: that leaves steps between 4x4 fields, which a real PS3 showed on a large screen
  static int Wide(int v, int top) { return top == 31 ? v << 3 | v >> 2 : v << 2 | v >> 4; }
  static void Bits16(byte[] r, int w, int h, string file) {
    var o = new byte[w * h * 2]; var p = new float[(w + 2) * (h + 1) * 3];
    for (int y = 0; y < h; y++) { int s = y % 2 == 0 ? 1 : -1; for (int n = 0; n < w; n++) { int x = s > 0 ? n : w - 1 - n, bits = 0;
      for (int e = 2; e >= 0; e--) { int top = e == 1 ? 63 : 31, at = (y * (w + 2) + x + 1) * 3 + e, below = at + (w + 2) * 3; float v = r[(y * w + x) * 3 + e] + p[at]; v = v < 0 ? 0 : v > 255 ? 255 : v;
        int q = (int)(v * top / 255 + .5f); if (q > 0 && Math.Abs(Wide(q - 1, top) - v) < Math.Abs(Wide(q, top) - v)) q--; else if (q < top && Math.Abs(Wide(q + 1, top) - v) < Math.Abs(Wide(q, top) - v)) q++;
        float d = v - Wide(q, top); bits = bits << (e == 1 ? 6 : 5) | q; p[at + 3 * s] += d * 7 / 16; p[below - 3 * s] += d * 3 / 16; p[below] += d * 5 / 16; p[below + 3 * s] += d / 16; }
      o[2 * (y * w + x)] = (byte)(bits >> 8); o[2 * (y * w + x) + 1] = (byte)bits; } }
    File.WriteAllBytes(file, o);
  }
  static void Small(byte[] r, string file) {     // 1280x960, the size of the PS3's own loading pictures
    Save(r, W, H, file + ".big.png"); using (var b = Drawn(file + ".big.png", 1280, 960, 0, 0, 1280, 960)) { b.Save(file, ImageFormat.Png); Bits16(Pixels(b), 1280, 960, Path.ChangeExtension(file, "565")); }
  }
  // a panel of the title is a loading picture made smaller (or the PC's title): T says where it lies in it, both as 960x720
  static void Panel(Img bas, string file, float[] T, int[] at, Img u2) {
    if (!File.Exists(file)) return; const float D = 1.9f; int w = (int)(960 * D / T[0] + .5f), h = (int)(720 * D / T[4] + .5f); float sx = w / 960f, sy = h / 720f;
    using (var b = Drawn(file, w, h, 0, 0, w, h)) Detail(bas, Floats(Pixels(b), w, h), false, new[] { T[0] * sx, T[1] * sx, T[2] * sx, T[3] * sy, T[4] * sy, T[5] * sy }, u2, at);
  }
  // where the logo lies in the title: found from a first guess by the brightness of its solid parts
  static float[] FindLogo(Img t) {
    var pts = new List<int>(); for (int y = 0; y < LH; y += 3) for (int x = 0; x < LW; x += 3) if (LA[y * LW + x] > 250) pts.Add(y * LW + x);
    Func<float[], double> val = q => { double sa = 0, sb = 0, aa = 0, bb = 0, ab = 0; float* o = stackalloc float[3];
      foreach (int i in pts) { Bil(t, (i % LW - q[1]) / q[0], (i / LW - q[3]) / q[2], o); double a = o[1], b = LC[3 * i + 1]; sa += a; sb += b; aa += a * a; bb += b * b; ab += a * b; }
      int n = pts.Count; return (ab - sa * sb / n) / Math.Sqrt((aa - sa * sa / n) * (bb - sb * sb / n)); };
    float[] best = null; double top = -2;
    for (int k = -3; k <= 3; k++) for (int dx = -12; dx <= 12; dx += 4) for (int dy = -12; dy <= 12; dy += 4) { float s = 1.265f + k * .03f; var q = new[] { s, 16 - 319 * s + dx, s, 20 - 115 * s + dy }; double e = val(q); if (e > top) { top = e; best = q; } }
    var step = new[] { .01f, 3, .01f, 3 };
    for (int it = 0; it < 60; it++) { bool up = false; for (int i = 0; i < 4; i++) for (int g = -1; g < 2; g += 2) { var q = (float[])best.Clone(); q[i] += g * step[i]; if (i % 2 == 0) q[i + 1] -= g * step[i] * (i == 0 ? 480 : 260); double e = val(q); if (e > top) { top = e; best = q; up = true; } }
      if (!up) for (int i = 0; i < 4; i++) step[i] *= .6f; }
    return best;
  }
  // the legal text, set again line by line exactly where it stands in the game's picture
  static void Text(byte[] p, string[] lines) {
    byte[] a; using (var b = new Bitmap(dir + "0.png")) a = Pixels(b);
    using (var b = new Bitmap(W, H, PixelFormat.Format24bppRgb)) {
      using (var g = Graphics.FromImage(b)) using (var fam = new FontFamily("Arial")) using (var white = new SolidBrush(Color.FromArgb(LEVEL, LEVEL, LEVEL))) {
        g.Clear(Color.Black); g.SmoothingMode = SmoothingMode.AntiAlias; g.PixelOffsetMode = PixelOffsetMode.HighQuality;
        for (int i = 0; i < lines.Length; i++) { float y0 = TOP + PITCH * i, x0 = 1e9f, x1 = 0;
          for (int y = (int)y0; y < y0 + 11; y++) for (int x = 0; x < 512; x++) { int v = a[3 * (y * 512 + x) + 1]; if (v > 60) { x0 = Math.Min(x0, x + 1 - Math.Min(1, v / 200f)); x1 = Math.Max(x1, x + Math.Min(1, v / 200f)); } }
          using (var path = new GraphicsPath()) { path.AddString(lines[i], fam, 0, 100, new PointF(0, 0), StringFormat.GenericTypographic); var r = path.GetBounds();
            float sy = CAP * H / 512f / 71.6f, sx = (x1 - x0) * W / 512f / r.Width;          // 71.6: the height of Arial's capitals
            using (var m = new Matrix(sx, 0, 0, sy, x0 * W / 512f - r.X * sx, (y0 + CAP) * H / 512f - 90.5f * sy)) path.Transform(m); g.FillPath(white, path); } } }
      var q8 = Pixels(b); for (int i = 3 * W * (330 * H / 512); i < q8.Length; i++) p[i] = q8[i]; }
  }
  const float TOP = 338.3f, PITCH = 16.03f, CAP = 10f; const int LEVEL = 225;
  static void Title() {
    Img t; using (var b = Drawn(dir + "0.png", 960, 720, 0, 0, 960, 720)) t = Floats(Pixels(b), 960, 720);
    var u = Enlarged(t);
    foreach (var line in File.ReadAllLines(dir + "panels.txt")) { var f = line.Split(' '); var T = new float[6]; for (int i = 0; i < 6; i++) T[i] = float.Parse(f[5 + i], CultureInfo.InvariantCulture);
      Panel(t, dir + (f[4] == "pc" ? "title.png" : "loadsc" + f[4] + ".png"), T, new[] { int.Parse(f[0]), int.Parse(f[1]), int.Parse(f[2]), int.Parse(f[3]) }, u); }
    var o = Bytes(u); PutLogo(o, FindLogo(t)); Text(o, File.ReadAllLines(dir + "text.txt")); Small(o, dir + "loadsc0.png");
  }
  static int Main(string[] v) {
    try {
      dir = v[0].TrimEnd('/', '\\') + "\\"; Img[] big = new Img[7];
      for (int i = 0; i < 7; i++) using (var b = new Bitmap(dir + "m" + i + ".png")) { if (b.Width != 1280 || b.Height != 960) throw new Exception("mobilesc" + i + " is not 1280x960"); big[i] = Floats(Pixels(b), 1280, 960); }
      var own = File.ReadAllLines(dir + "own.txt"); for (int i = 0; i < 7; i++) Own("mobilesc" + i, big[i], own[i]);
      Logo(new[] { big[0], big[2], big[3], big[4], big[5] });
      foreach (var line in File.ReadAllLines(dir + "list.txt")) {
        var f = line.Split(' '); int n = int.Parse(f[0]), m = int.Parse(f[1]); Img a = Shown(n, f[f.Length - 1]), u = Enlarged(a);
        if (m >= 0) { var T = new float[6]; for (int i = 0; i < 6; i++) T[i] = float.Parse(f[3 + i], CultureInfo.InvariantCulture);
          Detail(a, big[m], f[2] == "1", T, u); }
        var o = Bytes(u); PutLogo(o, USUAL); Small(o, dir + "loadsc" + n + ".png"); GC.Collect();
      }
      Title(); return 0;
    } catch (Exception e) { Console.Error.WriteLine(e.Message); return 1; }
  }
}
"""

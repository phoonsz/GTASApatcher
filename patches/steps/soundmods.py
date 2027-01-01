"""Two steps. ps2sounds: the PS2's effects, speech, cutscenes, ambience and minigame beats for USRDIR/mods/audio, made on the
user's PC from the user's own PS2 game. ps2songs: the radio tracks this version lost to licences (15 songs with their
intros and outros, and one of BEATS), which it ships as one same silent file; every other radio track stays as it is.
No sound is shipped: only this code.

Speed needs compiled code, and nothing may have to be installed: CODE below is C#, compiled with the compiler every
Windows 10 / 11 has (.NET Framework 4, csc.exe); the MP3 encoder is Windows' own (Media Foundation).

STREAMS (CUTSCENE, AMBIENCE, BEATS): 24000 Hz stereo SPU2 ADPCM -> 48000 Hz with the SPU2's own interpolation (GAUSS of
  ps2audio/tables.h) -> MP3 320 kbps stereo. The stock PS3 files are 22050 Hz mono, about 50 kbps.
  A track on the disc: 8000 bytes of beats, 8 x (bytes per channel, rate), channel count, then blocks of 64 KB L, 64 KB R,
  4 KB empty; radio: 4 KB of bass (the patch ps2audio makes it in the game), 64 KB L, 64 KB R. The first MP3 frame says the exact delay and padding, so loops and joints have no gap.
SFX: SPU2 ADPCM -> WAV at the sound's own rate. The first ADPCM block of each sound is silence that the PS3's table
  (SOUNDINF.DAT: sample counts, loop points, rates) does not have: dropped, and the length made that of the table. A
  sound the PS2 does not have in that form (three banks of GENRL have others) stays the stock one."""
import base64, concurrent.futures, os, re, shutil, struct, subprocess, zipfile, zlib

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
VERSION = "ps2sounds 1"                 # in the note next to the files: raise it when the output changes
NOTE = "audio/ps2sounds.txt"
SFX = ("FEET", "GENRL", "PAIN_A", "SCRIPT", "SPC_EA", "SPC_FA", "SPC_GA", "SPC_NA", "SPC_PA")      # PAKFILES.DAT's order
STREAMS = ("AMBIENCE", "BEATS", "CUTSCENE")
# PS3 track: PS2 track, where the disc has another order (found by comparing the loudness of all tracks; the PS3 plays the
# same recording in 44 and 45, the PS2 another one in 44).
ORDER = {"CUTSCENE": {44: 45, 65: 66, 66: 67, 67: 65, 132: 133, 133: 132, 135: 138, 136: 135, 137: 136, 138: 137},
         "MR": {128: 129, 129: 130, 130: 128}}
# The mission speech (SCRIPT) lies on the disc in another order, also inside its banks: for each PS3 sound the number of the
# PS2 sound (counted over the whole pack, from 1; 0 = none), as differences, 16 bit, zlib, base 85. Found by comparing the
# decoded sounds themselves with the PC game's; rate, headroom and length are checked again on the user's disc.
SCRIPT = """
c-rk-33OG(8UF8kFAFaT7$6!F2oOjD7#CF3paO!TR*%|6>xy-0&*`Z>YM0a2?)BKy_H?rz&uPWFcCpo3rCLQ%P(fTu1rf9{Ac#m!*n%-
3%X@$SfBu;}Gxxri1VOZ|ne*Q}ckaBov;P10e=`C2=<lOH_wV_N0Pe~xOZ)}{xRV63ixaam0jvmq0f7#;VE}IUajXCAhZif|r!%ts<=r14)yLOlVt;@4yRh<
YfVCBFTBW)!R5iLT*{Aw-2|aaUiI!)viPDzibdvX{Uc+D)vbbqOVD-
)bN?|h|0A(sAgYQPZUku%pQskv=$y>*&ivH@bE&Sa9Bx}_iNzpfHoSa<UxUnl=33K2HRmO?1BvJ>{bEoO&K3u4tr@=pT&LhISFND860$$Yd!{DVs_k1<H70W
vUwxft`XSuYRWGK9YL+QRN^1J1Q)4TcJva4Oa;e7IjXN8Q>?(jDU!VVnXPrcsIIY-lojt)~ds?-`U=Q^CI?yq6Jy8lb%si$YYPmGjXQ64}6-
Fwl$ci_s_3*irVA;o`>7m?WCd>a0YECHMg_o(zw!C&b9Nw_b}brviL<EO*lDgH5dSf`xAD@MiVf@u|BH{ruxAD%?A2>JfFN}mmjaW>tbz&TnZ-
z<0%XQ|j?w9g^|%!H@VpGz{In&8<mooABFrlVj5U5|u+q7i;S6;|rJQ(=s%X$_5D^B%5eyV6)Q1i<UD1QKu%v?9-
dHdWq8XD!)av`GMI=t8r4i|Kwgt;_pcD^xC1PB~Pl@gAvC+rk;)YmI#Me9N0_?tGg*$d=xctqcOFrPz8^*7*MQx$fmX58PKGwIv_4RoWlnx(<Jpx`AiY%Ol;
Cs76|m!(vwKj;7RUts<J%#9Gjf{!*Oajq7@P4!jvQAuO#K8$w}SG>NXS;^a^=9edj++tS=0h2gWTj+(^hQvVM#;(s@cC(L?vIJ5omD<|c&?V=IInu=EJR__Z
n=1A+DW|oNFv|&<a47`cP3Rzn#VHErujr3PvqtUO*&P%nUi?BEpsI`<*Yf5S%c%Y0dE#ow|jYZI-o=S(mvd<A?!Xk<ujcR-
I<u#ZmfUW)1gZpwfn%<YRD+}9l{$fM$YncC@>%MWD`y`{)9)71Z=Wp8ZKzId>O&v}sD~fa{D#XMHx&`Z0d2B^Fh1*a;qY%T}7${`h)Sl~$7UxC7mB<=%6Zr$
1QLc<_c#Or)&Y?Vvbmman6pB^B(>Q~y@j6QTEHn^`T}FB4EA88bJnPd6OU#Dn@L2ClPvd9c4zw1W(~ed1nsL$+JX+!8YL&M(Qp;CqesYhn4!=2U$xN-
y8A&e2OQ;p^;`3NdUnrqe`9hV#4l`*kmn!txfm^5zW?V)UF@8zIPAmes272ZgMAS(*dTY_M+oS!)Z4q4NqI$uH0X(Lj4~DhKG8^7T!PAToTk&O`dkV-
}I)P>cTOkqaZ_El;KF@*{LW4W8MgO)IUUx=xj2h!LI%O=aXU0nny6^ZZc&?6OJCXgN))D=Bm3kds<XPu5Ozs*(sFRWB2txQPl?QS-tWsY%6jtY)V+Q99cRa!
}{mxw}JVHUJc|=xG`LaUT5800SR=a4ltwpXr$>1%S{4LDqQ?AVW8?N~<Kum<|+GtN3wqk{n0A!sS{A=R}sXJ?KAAJXK{&vfk+)W<PEcy~+77gCHuV;o@dsYI
tkY>kHJb}hy6FohpXVX%;AFsT|r7Gn(ct)4OE0TSG@iH!eZ#ca$*}*_!0UAJj4W8ddtlx1M$trL3Szgc{!BLdfNHelA<aLgW_2@G=k7nYH^!{Rn<tEZdu0hd
#>vX9$_YQm=YaN8SaLC{^^fCH=ZRWbIrhgwV7N5klODySI$bH5dNY>$|u$_crRi8GK=3YZ0IG?Yp^~#Q>G<xIylFs#-
T7xa5QyS^(EjT^Qe=NBCjM#0nCIaov$3r=-=5o>^qf{*Zo)NLprFW+H)V7_H_;$w3zU!4Hm>c=V;-uV<QY}10^-
`mn5xzD^DbJ4U$}4<G=xz33Qmvx`5bI@fXLH6mEZVm3QQe4`W+`=gza#RFky3MUO4qlSR%nvy_{*SF%~8byI+ov{m0V$Sq~r>X4LJU_-
nd7aLBn3jcfMZeF%yZq+V`<%S9Wy{UiG-dNy#6^>|uc(#lYbcgiq@43*$1Am3^`vm|1(49kSN$aIzO0=swQjnAkejDDER(`oLVsjim{t(S<J)$(8R%y@EFxv
sG&QQ5C*rJy9NxzOWeWv2yM#zA6xeWSJ7nbqZ1~RQ^Cz_<chwTP%zFr3NNVEPOyXqf!YY|8-
$5!=8)^?OtV=laUEygIU2J@dEILY!cj!mdjd#K94nvEc0LS6IufJINVRyv*7_WT-
%wd?hmMMo(X?*JtTMpjR^ntC<^!XC<+%>2ZD91A78K5K(j(g^|T6JMZ?R^^lYEcB(vWl{dg$hHMUF4tKB}LLs_}9aD7{k%@@rbhUK0@v4y$VP=%Q~um|~@M&
#Q=W2NrK^NMA~xT7pwL0hL88PN*j=~yjw0Ql^!u@M%h+4dNn)vMz-
1yRpb`p8ATUHJK|(ffj>Oi%f}<@Q*h<Hx7%b2?(veESx_{H)>1qI~v9htp=OA(*utqY}WqeU~RqE7!EeSvV<qNazj9db7SbxBMriR^JQ%DH?4@=mnRA9)B9H
$p+p!HM;NZ%x!pCh;}Yf*V|FzyyrC!0)4+rA)Y|rf2V)pue<=xgFm4W;kTLF<~Pwa=DW|K^n37JM+^sk1^gCWuSM!3b&B%er)mz|?0y*E&oJA<b}z;=;Gr<z
sm||Y{TdE^2YF)#AFM#jVjGW1kmS8dJGadI5;nxHzJk#Dr8HhJmN1Ls+n4FDG&$Jz7~pRoO|j>Z<72d*7FI<(L(!mBo+cG-YFD2@bwQ|IMPC}x+AJZnG?&=*
YLJC6=c@{QYsdD=*N9@n)`!fdSiW)0S>Slsfa2>3Gi2Lm*&^;`@w5%DwcPoe=>9^G?&us^?ewzfOi$;vQS-X3|8Mq^EC<8)<=Ys2-
<$yW0r{V0frIX|3mnhu`XHATeheNY6ncZ&*BqTawb#_zw#c-
qCMKqg*Kr{3o;3#Rpt<iX!jqLRKi88WW~sz_O{0175Uq>=9t^)>yrVr2V*LzCDA!nWytfm0Aho7cU75q#fCrZ?z_YZyW&3Ny?s=Kmf>^E2cH;L&-m-
NyGPv3|YL6)%Cg}aj9eGL`<@n}fV20+)zyEHrqZ6X`MeJ^an&YF@{@lr=1*&7H$9QUX_4>P9QBPoKUcbxT)3&-#W=H^b)^L1Lq@^<;7<51S-
oaLdiRxmzW@hKGNqg0@D^lgOI^nZvNzvrf)ZX;bTFl<HAS8F!(Zu&A2#4d3dPCudkKwP)#&@w?bk&@6Q!h^L-
Pf+&zC$q(Y$vAjsTRUNqR~aCvPP?>(Q8pCZB@vLyrevA!*KR@lAzYxt#|d|8#q?&){oP|wj|K@Wq#0uZy?)QSNd;@i=o`T1HqVGg~CcLLl(nHO;_{vIJ%m2!
&5PP{G5KCtNGM;n5?dAF|Ijn7^_+;Vtqvump*nyPF#>p@3!8I>%GXy0eil}*ASP(tt#K8d3x!lL9U}I`fjx-
x0U%~*Gq2D@0gnxiM|(h+&_0AedPAjc!enZ8o0QmbI6BprRECFsXO}Y6Kk?5eP-
7<)$X1+Sx4<nf??L{!ZuF|`^fs9VtZC&yx%0$c>8nJF=nUI^S7<vEx|CtaYoAZI@r7VR+i^L7L$5rSPyyqUhm0$G0FUk%%p*HSLHYbq!~fwAMg%_^<CLlI9;
cjb5vd74ya*27owaQ3zTo?o}@BJ>Tu@g(MMH{>iV<PHtH37qC{+DZ^*q>s1;z@R~Ol{?pvv}FSlL%06B3|t;YP2a5RP4uc!LGtl0g7^!jYnjEp@$<DQE#e)y
tHGTf~x(0f|(o*fu3j&tI<XX04d*F?KJ#BK2z3AS=cn3OQ5oNB17BJFvNRt&t=hEa?>jOH67<ysmqbJpb*6l66yWFR_euX3E~1>+@+)O#LpQr=5bQPgdDwcQ
v;hc25TY^eB!{z<*r`m~i{gk+awuo`#Y?QAc7-
_CiQ*%?ilM5rOX$K^yhB!gzn=|A!6>iXipv|g{^I(J`gn6`*67iIZQ>xK2^ocn=iqXrIN&I<A`3r{B)R>()_No@hX)Xxscns(P>`nqll4tzqBb^cJjv-
u8+2HUCp(t>brkhMb(q2Lng!5;i+@~eI2V7wQz!?|IY*}Y8V{8BR6v`^1pG_?V&tDLZf{qp9@`YkP$=Vxvl^l9o;xBndN`+@9Iw2i_WOxs=W=xhJPmO&&YUQ
XPO&24Np?;b{3lZ^@+b)t*>0tW|+{uF#{@vwv&hVE@YHwKoAeIZZ({(M(7WqG<d$1b$7U$UPjewC4PXlL_;&0kRGqMu}Y<eg>P5W#WZNqo?V?U;^}!}Ag+g>
0kI<R^OPXZtT{sy>-u&&5hOSosI6-
7hP=t@|?aIdARmzob!vsJBJh{z+z@d0$EYccA4x4cFv2m1VKB8(u@p`sLeE5zX!L8&|w<v+<FPS=sOH_eu311o>Di!)|i;W}dU7-zyPDdVhto#D4&iH2-k
"""
KBPS = 320
CUT = 836                               # bytes of the silent file (0.15 s) the PS3 has in place of a track it lost
SPACE = 4 << 30                         # bytes that must be free: about 3 GB of files and the temporary tracks

CODE = r"""
using System; using System.IO; using System.Runtime.InteropServices;
static class P {
  /* COM without declarations of every interface: call entry i of the object's function table */
  static T V<T>(IntPtr o, int i) { return (T)(object)Marshal.GetDelegateForFunctionPointer(
      Marshal.ReadIntPtr(Marshal.ReadIntPtr(o), i * IntPtr.Size), typeof(T)); }
  static void CK(int h, string w) { if (h < 0) throw new Exception(w + ": error " + h.ToString("x8")); }
  delegate int F0(IntPtr o); delegate int F1P(IntPtr o, IntPtr a); delegate int F1L(IntPtr o, long a); delegate int F1I(IntPtr o, int a);
  delegate int FSetGuid(IntPtr o, ref Guid k, ref Guid v); delegate int FSetInt(IntPtr o, ref Guid k, int v);
  delegate int FGetInt(IntPtr o, ref Guid k, out int v); delegate int FActivate(IntPtr o, ref Guid iid, out IntPtr r);
  delegate int FAvail(IntPtr o, int s, int i, out IntPtr t); delegate int FSetType(IntPtr o, int s, IntPtr t, int f);
  delegate int FInfo(IntPtr o, int s, out OutInfo i); delegate int FMsg(IntPtr o, int m, IntPtr p);
  delegate int FIn(IntPtr o, int s, IntPtr sample, int f); delegate int FOut(IntPtr o, int f, int n, ref OutBuf b, out int st);
  delegate int FLock(IntPtr o, out IntPtr p, IntPtr max, out int len);
  [StructLayout(LayoutKind.Sequential)] struct OutInfo { public int flags, size, align; }
  [StructLayout(LayoutKind.Sequential)] struct OutBuf { public int id; public IntPtr sample; public int status; public IntPtr events; }
  [StructLayout(LayoutKind.Sequential)] struct Reg { public Guid major, sub; }
  [DllImport("mfplat.dll")] static extern int MFStartup(int v, int f);
  [DllImport("mfplat.dll")] static extern int MFTEnumEx(Guid cat, int f, IntPtr i, ref Reg o, out IntPtr act, out int n);
  [DllImport("mfplat.dll")] static extern int MFCreateMediaType(out IntPtr t);
  [DllImport("mfplat.dll")] static extern int MFCreateSample(out IntPtr s);
  [DllImport("mfplat.dll")] static extern int MFCreateMemoryBuffer(int n, out IntPtr b);
  static Guid MAJOR = new Guid("48eba18e-f8c9-4687-bf11-0a74c9f96a8f"), SUB = new Guid("f7e34c9a-42e8-4714-b74b-cb29d72c35e5"),
    CH = new Guid("37e48bf5-645e-4c5b-89de-ada9e29b696a"), RATE = new Guid("5faeeae7-0290-4c31-9e8a-c534f68d9dba"),
    BPS = new Guid("1aab75c8-cfef-451c-ab95-ac034b8e1731"), ALIGN = new Guid("322de230-9eeb-43bd-ab7a-ff412251541d"),
    BITS = new Guid("f2deb57f-40fa-4764-aa33-ed4f2d1ff669"), AUDIO = new Guid("73647561-0000-0010-8000-00aa00389b71"),
    PCM = new Guid("00000001-0000-0010-8000-00aa00389b71"), MP3 = new Guid("00000055-0000-0010-8000-00aa00389b71"),
    ENCODERS = new Guid("91c64bd0-f91e-4d8c-9276-db248279d975"), TRANSFORM = new Guid("bf94c121-5b05-4e6f-8000-ba598961414d");
  static void Set(IntPtr t, Guid k, int v) { CK(V<FSetInt>(t, 21)(t, ref k, v), "SetUINT32"); }
  static void Set(IntPtr t, Guid k, Guid v) { CK(V<FSetGuid>(t, 24)(t, ref k, ref v), "SetGUID"); }
  static int Get(IntPtr t, Guid k) { int v; V<FGetInt>(t, 7)(t, ref k, out v); return v; }

  static FOut output; static FIn input; static byte[] tmp = new byte[65536];
  static void Take(IntPtr e, int size, MemoryStream o) {
    for (;;) {
      IntPtr s, b; CK(MFCreateSample(out s), "sample"); CK(MFCreateMemoryBuffer(size, out b), "buffer"); CK(V<F1P>(s, 42)(s, b), "AddBuffer");
      OutBuf d = new OutBuf(); d.sample = s; int st; int h = output(e, 0, 1, ref d, out st);
      if (h == unchecked((int)0xC00D6D72)) { Marshal.Release(b); Marshal.Release(s); return; }        /* needs more input */
      CK(h, "ProcessOutput"); IntPtr p; int n; CK(V<FLock>(b, 3)(b, out p, IntPtr.Zero, out n), "Lock");
      if (n > tmp.Length) tmp = new byte[n];
      Marshal.Copy(p, tmp, 0, n); o.Write(tmp, 0, n); V<F0>(b, 4)(b); Marshal.Release(b); Marshal.Release(s);
    }
  }
  /* pcm: 16 bit stereo at 48000 Hz -> MP3 frames */
  static byte[] Encode(byte[] pcm, int kbps) {
    Reg r = new Reg(); r.major = AUDIO; r.sub = MP3; IntPtr act, e, t, i; int n;
    CK(MFTEnumEx(ENCODERS, 0x3F, IntPtr.Zero, ref r, out act, out n), "MFTEnumEx"); if (n == 0) throw new Exception("NO-ENCODER");
    IntPtr a = Marshal.ReadIntPtr(act); Guid iid = TRANSFORM; CK(V<FActivate>(a, 33)(a, ref iid, out e), "ActivateObject");
    for (int k = 0; ; k++) {
      if (V<FAvail>(e, 14)(e, 0, k, out t) < 0) throw new Exception("NO-ENCODER");
      if (Get(t, RATE) == 48000 && Get(t, CH) == 2 && Get(t, BPS) == kbps * 125) { CK(V<FSetType>(e, 16)(e, 0, t, 0), "SetOutputType"); break; }
      Marshal.Release(t);
    }
    CK(MFCreateMediaType(out i), "type"); Set(i, MAJOR, AUDIO); Set(i, SUB, PCM); Set(i, BITS, 16); Set(i, CH, 2); Set(i, RATE, 48000);
    Set(i, ALIGN, 4); Set(i, BPS, 192000); CK(V<FSetType>(e, 15)(e, 0, i, 0), "SetInputType");
    OutInfo si; CK(V<FInfo>(e, 7)(e, 0, out si), "GetOutputStreamInfo"); int size = Math.Max(si.size, 8192);
    output = V<FOut>(e, 25); input = V<FIn>(e, 24); FMsg msg = V<FMsg>(e, 23); msg(e, 0x10000000, IntPtr.Zero);
    MemoryStream o = new MemoryStream(); long total = pcm.Length / 4;
    for (long at = 0; at < total;) {
      int k = (int)Math.Min(1152, total - at); IntPtr s, b, p; int len;
      CK(MFCreateSample(out s), "sample"); CK(MFCreateMemoryBuffer(k * 4, out b), "buffer"); CK(V<FLock>(b, 3)(b, out p, IntPtr.Zero, out len), "Lock");
      Marshal.Copy(pcm, (int)(at * 4), p, k * 4); V<F0>(b, 4)(b); V<F1I>(b, 6)(b, k * 4); V<F1P>(s, 42)(s, b);
      V<F1L>(s, 36)(s, at * 10000000 / 48000); V<F1L>(s, 38)(s, (long)k * 10000000 / 48000);
      int h; while ((h = input(e, 0, s, 0)) == unchecked((int)0xC00D36B5)) Take(e, size, o);          /* not accepting */
      CK(h, "ProcessInput"); Take(e, size, o); Marshal.Release(b); Marshal.Release(s); at += k;
    }
    CK(msg(e, 1, IntPtr.Zero), "drain"); Take(e, size, o);
    Marshal.Release(e); Marshal.Release(i); Marshal.Release(t);
    for (int k = 0; k < n; k++) Marshal.Release(Marshal.ReadIntPtr(act, k * IntPtr.Size));
    Marshal.FreeCoTaskMem(act); return o.ToArray();
  }

  static readonly int[] F1 = {0, 60, 115, 98, 122}, F2 = {0, 0, -52, -55, -60};
  /* SPU2 ADPCM: 16 bytes -> 28 samples. at: first byte, n: bytes, s1 s2: the last two samples */
  static void Adpcm(byte[] b, int at, int n, ref int s1, ref int s2, short[] o, int to) {
    for (int i = at; i + 16 <= at + n; i += 16) {
      int p = b[i] >> 4, sh = b[i] & 15; if (p > 4) p = 0; if (sh > 12) sh = 9;
      for (int j = 0; j < 28; j++) {
        int x = b[i + 2 + j / 2] >> ((j & 1) * 4) & 15; if (x > 7) x -= 16;
        int v = ((x << 12) >> sh) + ((s1 * F1[p] + s2 * F2[p] + 32) >> 6);
        v = v < -32768 ? -32768 : v > 32767 ? 32767 : v; o[to++] = (short)v; s2 = s1; s1 = v;
      }
    }
  }
  static void Read(FileStream f, long at, byte[] b, int n) {
    f.Position = at; for (int k = 0; k < n;) { int g = f.Read(b, k, n - k); if (g <= 0) throw new Exception("short read in " + f.Name); k += g; }
  }
  static void Be32(byte[] p, int at, long v) { for (int i = 0; i < 4; i++) p[at + i] = (byte)(v >> (24 - 8 * i)); }

  const int ENC_DELAY = 672;                 /* samples the Windows encoder adds, without the 529 of the decoder (measured) */
  static void Stream(FileStream f, string line, string dir, int kbps, float[] G) {
    string[] a = line.Split(' '); int num = int.Parse(a[0]), size = int.Parse(a[2]) + 8068;      /* the table counts the blocks only */
    byte[] d = new byte[size]; Read(f, long.Parse(a[1]), d, size);
    int nc = BitConverter.ToUInt16(d, 8064), len = BitConverter.ToInt32(d, 8000 + 8 * nc - 8), rate = BitConverter.ToInt32(d, 8000 + 8 * nc - 4);
    if (nc != 2 && nc != 4 || rate != 24000) throw new Exception("track " + num + ": " + nc + " channels " + rate + " Hz");
    short[][] c = { new short[len / 16 * 28 + 64], new short[len / 16 * 28 + 64] }; int[] s1 = new int[2], s2 = new int[2]; int n = 0, bass = nc == 4 ? 4096 : 0;
    for (int p = 8068, done = 0; done < len; p += 135168) {
      int k = Math.Min(len - done, 65536) & ~15; if (k == 0 || p + bass + 65536 + k > size) throw new Exception("track " + num + ": cut at " + done);
      for (int q = 0; q < 2; q++) Adpcm(d, p + bass + 65536 * q, k, ref s1[q], ref s2[q], c[q], n);
      n += k / 16 * 28; done += k;
    }
    if (a[3] == "1") while (n > 24000 && c[0][n - 1] == 0 && c[1][n - 1] == 0) n--;                       /* silence at the end */
    int total = 2 * n, feed = (total + 5 * 1152) / 1152 * 1152; byte[] pcm = new byte[feed * 4];
    for (int q = 0; q < 2; q++) for (int i = 0; i < n; i++) for (int k = 0; k < 256; k += 128) {
      float x0 = i > 0 ? c[q][i - 1] : 0, a0 = G[255 - k] * x0, a1 = G[511 - k] * c[q][i], a2 = G[256 + k] * c[q][i + 1], a3 = G[k] * c[q][i + 2];
      a0 = (float)(a0 + a1); a0 = (float)(a0 + a2); a0 = (float)(a0 + a3); double v = Math.Floor((double)a0 + .5);
      short s = (short)(v < -32768 ? -32768 : v > 32767 ? 32767 : v); int at = 2 * (4 * i + k / 64 + q);
      pcm[at] = (byte)s; pcm[at + 1] = (byte)(s >> 8);
    }
    byte[] m = Encode(pcm, kbps); int fs = 144000 * kbps / 48000, frames = m.Length / fs; long pad = (long)frames * 1152 - ENC_DELAY - total;
    if (m.Length % fs != 0 || m[0] != 0xFF || (m[1] & 0xFE) != 0xFA) throw new Exception("track " + num + ": unexpected MP3 frames");
    while (pad >= 4096 - 1152) { frames--; pad -= 1152; }
    if (pad < 529) throw new Exception("track " + num + ": padding " + pad);
    byte[] x = new byte[fs]; Array.Copy(m, x, 4); x[2] &= 0xFD; x[1] |= 1; const int I = 36;
    x[I] = 73; x[I + 1] = 110; x[I + 2] = 102; x[I + 3] = 111; Be32(x, I + 4, 15); Be32(x, I + 8, frames); Be32(x, I + 12, (long)fs * (frames + 1));
    for (int i = 0; i < 100; i++) x[I + 16 + i] = (byte)(i * 256 / 100);
    byte[] tag = System.Text.Encoding.ASCII.GetBytes("LAME3.100"); Array.Copy(tag, 0, x, I + 120, 9); x[I + 129] = 1;
    x[I + 140] = (byte)Math.Min(kbps, 255); x[I + 141] = ENC_DELAY >> 4; x[I + 142] = (byte)((ENC_DELAY & 15) << 4 | pad >> 8); x[I + 143] = (byte)pad;
    using (FileStream g = File.Create(Path.Combine(dir, "Track_" + num.ToString("000") + ".mp3"))) { g.Write(x, 0, fs); g.Write(m, 0, fs * frames); }
  }
  /* a sound: its blocks from the second on, exactly `want` samples, 16 bit, to the output */
  static void Sound(FileStream f, string line, Stream o) {
    string[] a = line.Split(' '); int n = int.Parse(a[1]), want = int.Parse(a[2]), s1 = 0, s2 = 0; byte[] d = new byte[n]; Read(f, long.Parse(a[0]), d, n);
    short[] c = new short[n / 16 * 28]; Adpcm(d, 0, n, ref s1, ref s2, c, 0);
    byte[] w = new byte[want * 2]; Buffer.BlockCopy(c, 56, w, 0, Math.Min(w.Length, c.Length * 2 - 56)); o.Write(w, 0, w.Length);
  }
  static int Main(string[] a) {
    try {
      string l; using (FileStream f = File.OpenRead(a[1])) {
        if (a[0] == "sfx") { using (Stream o = new BufferedStream(Console.OpenStandardOutput(), 1 << 20)) while ((l = Console.ReadLine()) != null) Sound(f, l, o); }
        else { float[] g = Array.ConvertAll(a[4].Split(','), delegate(string s) { return int.Parse(s) / 32768f; }); CK(MFStartup(0x20070, 0), "MFStartup");
          while ((l = Console.ReadLine()) != null) Stream(f, l, a[2], int.Parse(a[3]), g); }
      }
      return 0;
    } catch (Exception e) { Console.Error.WriteLine(e is DllNotFoundException || e is EntryPointNotFoundException ? "NO-ENCODER" : e.Message); return 1; }
  }
}
"""


def _read(path):
    with open(path, "rb") as f:
        return f.read()


def _compiler():
    for d in ("Framework64", "Framework"):
        exe = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Microsoft.NET", d, "v4.0.30319", "csc.exe")
        if os.path.isfile(exe):
            return exe


def _build(work):
    """The converter, compiled in the work folder."""
    src, exe = os.path.join(work, "ps2sounds.cs"), os.path.join(work, "ps2sounds.exe")
    with open(src, "w", encoding="utf-8-sig") as f:
        f.write(CODE)
    r = subprocess.run([_compiler(), "/nologo", "/optimize+", "/platform:anycpu", "/out:" + exe, src], capture_output=True, text=True,
                       errors="replace", creationflags=NOWIN)
    if r.returncode:
        raise RuntimeError("the sound converter could not be compiled:\n" + (r.stdout + r.stderr)[-1500:])
    return exe


def _gauss(scripts):
    """The SPU2's 512 interpolation values, in 1/32768."""
    text = re.search(r"GAUSS\[512\] = \{(.*?)\}", _read(os.path.join(scripts, "ps2audio", "tables.h")).decode(), re.S).group(1)
    g = [round(float(x.strip().rstrip("f")) * 32768) for x in text.split(",") if x.strip()]
    if len(g) != 512:
        raise RuntimeError("ps2audio/tables.h: no interpolation table")
    return ",".join(map(str, g))


def index(path):
    """The .idx of a stored zip: count, then per file: offset of the data, size, name length, name."""
    out = []
    with zipfile.ZipFile(path) as z, open(path, "rb") as f:
        for i in z.infolist():
            f.seek(i.header_offset + 26)
            n, x = struct.unpack("<HH", f.read(4))
            name = i.filename.encode()
            out.append(struct.pack("<IIH", i.header_offset + 30 + n + x, i.file_size, len(name)) + name)
    return struct.pack("<I", len(out)) + b"".join(out)


class Out:
    """A new .osw (stored zip) next to its final place; done() puts it and its .idx there."""
    def __init__(self, path):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.zip = zipfile.ZipFile(path + ".new", "w", zipfile.ZIP_STORED)

    def add(self, name, data):
        self.zip.writestr(zipfile.ZipInfo(name, (2015, 1, 1, 0, 0, 0)), data)

    def drop(self):
        self.zip.close()
        if os.path.exists(self.path + ".new"):
            os.remove(self.path + ".new")

    def done(self, ours):
        self.zip.close()
        idx = index(self.path + ".new")
        for p in (self.path, self.path + ".idx"):                    # someone else's file stays, once, as .bak
            if os.path.exists(p) and not ours and not os.path.exists(p + ".bak"):
                os.replace(p, p + ".bak")
        os.replace(self.path + ".new", self.path)
        with open(self.path + ".idx", "wb") as f:
            f.write(idx)


def _stock(game, rel):
    """The .osw of the game's own archives (never the one in mods): zip object inside the stored archive."""
    if rel.lower() not in game.names:
        raise RuntimeError("the game folder has no " + rel)
    z, n = game.names[rel.lower()]
    f = open(z.filename, "rb")                                       # own handle: packs are read in parallel
    big = zipfile.ZipFile(f)
    return zipfile.ZipFile(big.open(n))


def _small(game, rel):
    z, n = game.names[rel.lower()]
    return z.read(n)


def _same(x, y):
    """(samples, rate, headroom) of a PS2 and a PS3 sound: the same recording?"""
    return abs(x[1] - y[1]) * 100 <= y[1] and x[2] == y[2] and 0 <= x[0] - y[0] <= 84


def _script_order():
    out, at = [], 0
    for (d,) in struct.iter_unpack("<H", zlib.decompress(base64.b85decode("".join(SCRIPT.split())))):
        at = (at + d) & 0xFFFF
        out.append(at - 1)
    return out


def match(a, b):
    """The PS2's sounds a for the PS3's b: both lists of (samples, rate, headroom); a list with an index into a, or None.
    Same order in both; the PS3 has a few more in three banks."""
    if len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b)):
        return list(range(len(b)))
    best = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) - 1, -1, -1):
        for j in range(len(b) - 1, -1, -1):
            best[i][j] = max(best[i + 1][j], best[i][j + 1], best[i + 1][j + 1] + 1 if _same(a[i], b[j]) else 0)
    out, i, j = [None] * len(b), 0, 0
    while i < len(a) and j < len(b):
        if _same(a[i], b[j]) and best[i][j] == best[i + 1][j + 1] + 1:
            out[j] = i
            i, j = i + 1, j + 1
        elif best[i + 1][j] >= best[i][j + 1]:
            i += 1
        else:
            j += 1
    return out


def _stop(proc, stopped):
    if stopped():
        proc.kill()
        raise InterruptedError


def _failed(name, err):
    err = err.decode("utf-8", "replace").strip() if isinstance(err, bytes) else err.strip()
    return NoEncoder() if "NO-ENCODER" in err else RuntimeError("%s: %s" % (name, err[-500:]))


class NoEncoder(Exception):
    """This Windows has no MP3 encoder (the N editions, without the Media Feature Pack)."""


def _sfx(name, s, exe, target, ours, stopped):
    """One pack of effects or speech."""
    number, pak = SFX.index(name), s.ps2_file("AUDIO/SFX/%s01.PAK" % name)
    look3, look2 = _small(s.game, "audio/CONFIG/BankLkup.dat"), _read(s.ps2_file("AUDIO/CONFIG/BANKLKUP.DAT"))
    info = _small(s.game, "audio/CONFIG/SOUNDINF.DAT")
    counts = struct.unpack_from("<%dI" % (1 + struct.unpack_from("<I", info)[0]), info)[1:]
    banks = lambda t: [(k, *struct.unpack_from("<II", t, 12 * k + 4)) for k in range(len(t) // 12) if t[12 * k] == number]
    jobs = []                                                        # (entry name, None or (offset, bytes, samples, rate))
    two, three = [], []                                              # per bank: (offset, bytes, samples, rate, headroom)
    with open(pak, "rb") as f:
        if len(banks(look2)) != len(banks(look3)):
            raise RuntimeError("%s of your PS2 game has another number of banks" % name)
        for (_, at, size), (k3, _, size3) in zip(banks(look2), banks(look3)):
            f.seek(at)
            head = f.read(4804)
            h = [struct.unpack_from("<IiHh", head, 4 + 12 * i) for i in range(struct.unpack_from("<H", head)[0])]
            two.append([(at + 4804 + x[0], (e - x[0]) & ~15, (e - x[0]) // 16 * 28 - 28, x[2], x[3])
                        for x, e in zip(h, [x[0] for x in h[1:]] + [size])])
            first = 4 + 4 * len(counts) + 12 * sum(counts[:k3])
            h = [struct.unpack_from("<IiHh", info, first + 12 * i) for i in range(counts[k3])]
            three.append([(0, 0, (e - x[0]) // 2, x[2], x[3]) for x, e in zip(h, [x[0] for x in h[1:]] + [size3])])
    if name == "SCRIPT":
        every, order = [x for bank in two for x in bank], iter(_script_order())
        pairs = [[every[i] if 0 <= i < len(every) and _same(every[i][2:], x[2:]) else None for x, i in zip(bank, order)] for bank in three]
    else:
        pairs = [[None if i is None else a[i] for i in match([x[2:] for x in a], [x[2:] for x in b])] for a, b in zip(two, three)]
    for n, (bank, found) in enumerate(zip(three, pairs), 1):
        jobs += [("Bank_%03d/sound_%03d" % (n, i), p and (p[0], p[1], x[2], x[3])) for i, (x, p) in enumerate(zip(bank, found), 1)]
    stock = _stock(s.game, "audio/SFX/%s.osw" % name)
    have = {i.filename.rsplit(".", 1)[0]: i for i in stock.infolist() if not i.filename.endswith("/")}
    if len(have) != len(jobs) or any(e not in have for e, _ in jobs):
        raise RuntimeError("%s: the PS3 game's sounds are not the ones of its table" % name)
    jobs = [(e, j if have[e].file_size and j and j[2] else None) for e, j in jobs]      # an empty sound stays what it was
    lines = os.path.join(s.work, name + ".txt")
    with open(lines, "w") as f:
        f.writelines("%d %d %d\n" % j[:3] for _, j in jobs if j)
    out = Out(target)
    try:
        with open(lines) as f, open(os.path.join(s.work, name + ".err"), "w+b") as err:
            with subprocess.Popen([exe, "sfx", pak], stdin=f, stdout=subprocess.PIPE, stderr=err, creationflags=NOWIN) as p:
                for n, (e, j) in enumerate(jobs):
                    if n % 200 == 0:
                        _stop(p, stopped)
                    if not j:
                        out.add(have[e].filename, stock.read(have[e]))
                        continue
                    pcm = p.stdout.read(2 * j[2])
                    if len(pcm) != 2 * j[2]:
                        break
                    out.add(e + ".wav", b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVEfmt " + struct.pack(
                        "<IHHIIHH", 16, 1, 1, j[3], j[3] * 2, 2, 16) + b"data" + struct.pack("<I", len(pcm)) + pcm)
                p.stdout.close()
            if p.returncode:
                err.seek(0)
                raise _failed(name, err.read())
        out.done(ours)
    finally:
        out.drop()
    made = sum(1 for _, j in jobs if j)
    return "%s: %d sounds from the PS2, %d kept" % (name, made, len(jobs) - made)


def _tracks(name, s, exe, gauss, stopped, threads, only=None):
    """The PS2's tracks of a pack as MP3 files in the work folder: {"track_001": path}. only: these PS3 numbers."""
    pak, table = s.ps2_file("AUDIO/STREAMS/%s.PAK" % name), _read(s.ps2_file("AUDIO/CONFIG/TRAKLKUP.DAT"))
    raw = _read(s.ps2_file("AUDIO/CONFIG/STRMPAKS.DAT"))
    number = [raw[i:i + 16].split(b"\0")[0].decode("latin1") for i in range(0, len(raw), 16)].index(name)
    tracks = sorted((o, z) for p, o, z in struct.iter_unpack("<B3xII", table) if p == number)
    trim = 1 if name in STREAMS else 0                               # the radio joins its tracks: their silence stays
    todo = [(n, *tracks[ORDER.get(name, {}).get(n, n) - 1], trim) for n in only or range(1, len(tracks) + 1)]
    folder = os.path.join(s.work, name)
    os.makedirs(folder)

    def run(part):
        with subprocess.Popen([exe, "stream", pak, folder, str(KBPS), gauss], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                              stderr=subprocess.PIPE, text=True, errors="replace", creationflags=NOWIN) as p:
            text = "".join("%d %d %d %d\n" % t for t in part)
            while True:
                try:
                    err = p.communicate(text, timeout=1)[1]
                    break
                except subprocess.TimeoutExpired:
                    text = None
                    _stop(p, stopped)
        if p.returncode:
            raise _failed(name, err)

    todo.sort(key=lambda t: -t[2])                                   # long tracks shared out evenly
    with concurrent.futures.ThreadPoolExecutor(threads) as ex:
        list(ex.map(run, [t for t in (todo[i::threads] for i in range(threads)) if t]))
    return {"track_%03d" % t[0]: os.path.join(folder, "Track_%03d.mp3" % t[0]) for t in todo}


def _stream(name, s, exe, gauss, target, ours, stopped, threads):
    """One pack of tracks."""
    made = _tracks(name, s, exe, gauss, stopped, threads)
    count = len(made)
    stock, out, kept = _stock(s.game, "audio/STREAMS/%s.osw" % name), Out(target), 0
    try:
        for i in stock.infolist():
            if i.filename.endswith("/"):
                continue
            new = made.pop(i.filename.rsplit(".", 1)[0].lower(), None)
            kept += not new
            out.add(i.filename, _read(new) if new else stock.read(i))
        if made:
            raise RuntimeError("%s: the PS3 game has no %s" % (name, ", ".join(sorted(made)[:5])))
        out.done(ours)
    finally:
        out.drop()
    shutil.rmtree(os.path.join(s.work, name))
    return "%s: %d tracks from the PS2, %d kept" % (name, count, kept)


def missing(s):
    """The note key of what this PC or the PS2 folder lacks, or None."""
    need = ["AUDIO/CONFIG/" + n for n in ("BANKLKUP.DAT", "TRAKLKUP.DAT", "STRMPAKS.DAT")] + \
           ["AUDIO/SFX/%s01.PAK" % n for n in SFX] + ["AUDIO/STREAMS/%s.PAK" % n for n in STREAMS]
    if not all(s.ps2_file(n) for n in need):
        return "need_ps2"
    if not _compiler():
        return "need_net"


def build(s):
    """All packs into mods/audio. Returns a note key if the PC cannot do it, None when the files are there."""
    lack = missing(s)
    if lack:
        return lack
    targets = {n: s.game.modded("audio/%s/%s.osw" % ("SFX" if n in SFX else "STREAMS", n)) for n in SFX + STREAMS}
    note, sources = s.game.modded(NOTE), [s.ps2_file("AUDIO/SFX/%s01.PAK" % n) for n in SFX] + [
        s.ps2_file("AUDIO/STREAMS/%s.PAK" % n) for n in STREAMS]
    crc = 0
    for p in sources:                                                # the PS2 game: sizes, and the start of each pack
        with open(p, "rb") as f:
            crc = zlib.crc32(b"%d" % os.path.getsize(p) + f.read(65536), crc)
    old = _read(note).decode("utf-8", "replace").splitlines() if os.path.isfile(note) else []
    line = lambda n: "%s %d" % (n, os.path.getsize(targets[n]))
    there = lambda n: os.path.isfile(targets[n]) and os.path.isfile(targets[n] + ".idx")
    head = "%s %08x" % (VERSION, crc)
    todo = [n for n in SFX + STREAMS if not (old[:1] == [head] and there(n) and line(n) in old)]
    if not todo:
        s.log("  the PS2 sounds are already there")
        return None
    os.makedirs(os.path.dirname(note), exist_ok=True)
    if shutil.disk_usage(os.path.dirname(note)).free < SPACE or shutil.disk_usage(s.work).free < SPACE // 4:
        return "need_space"
    exe, gauss = _build(s.work), _gauss(s.scripts)
    ours = {n: there(n) and line(n) in old for n in todo}
    done = [n for n in SFX + STREAMS if n not in todo]
    ctx, quit = getattr(s, "ctx", None), [False]
    stopped = lambda: quit[0] or bool(ctx and getattr(ctx, "cancelled", None) and ctx.cancelled())

    def finished(n, text):
        s.log("  " + text)
        done.append(n)
        with open(note, "w", encoding="utf-8", newline="\n") as f:   # after each pack: a stopped build goes on from there
            f.write("\n".join([head] + [line(n) for n in done]) + "\n")

    cores = os.cpu_count() or 2
    try:
        for n in STREAMS:
            if n in todo:
                finished(n, _stream(n, s, exe, gauss, targets[n], ours[n], stopped, max(1, min(cores - 1, 8))))
        size = lambda n: -os.path.getsize(s.ps2_file("AUDIO/SFX/%s01.PAK" % n))
        with concurrent.futures.ThreadPoolExecutor(max(1, min(cores // 2, 4))) as ex:
            work = {ex.submit(_sfx, n, s, exe, targets[n], ours[n], stopped): n for n in sorted(SFX, key=size) if n in todo}
            try:
                for f in concurrent.futures.as_completed(work):
                    finished(work[f], f.result())
            except BaseException:
                quit[0] = True
                raise
    except NoEncoder:
        return "need_mp3"
    except InterruptedError:
        s.log("  stopped; the packs already made stay and the next build goes on from there")
    return None


def _packs(s):
    raw = _read(s.ps2_file("AUDIO/CONFIG/STRMPAKS.DAT"))
    return [n for n in (raw[i:i + 16].split(b"\0")[0].decode("latin1") for i in range(0, len(raw), 16)) if n]


def _stock_track(data):
    """A track as this version ships it: MPEG 2, 22050 Hz (ours are MPEG 1, 48000 Hz)."""
    at = 10 + sum((data[6 + k] & 127) << 21 - 7 * k for k in range(4)) if data[:3] == b"ID3" else 0
    while at + 2 < len(data) and not (data[at] == 255 and data[at + 1] & 0xE0 == 0xE0):
        at += 1
    return at + 2 < len(data) and data[at + 1] >> 3 & 3 != 3


def songs(s):
    """The PS2's tracks into the packs of mods/audio/STREAMS: all of the radio, and the ones this version lost in the other packs. What is
    there already stays. Returns a note key if it cannot be done, or None."""
    if not all(s.ps2_file("AUDIO/CONFIG/" + n) for n in ("TRAKLKUP.DAT", "STRMPAKS.DAT")) or \
       not all(s.ps2_file("AUDIO/STREAMS/%s.PAK" % n) for n in _packs(s)):
        return "need_ps2"
    if not _compiler():
        return "need_net"
    todo = []                                                        # (pack, its file in mods, the open pack, track numbers)
    try:
        for n in _packs(s):
            rel = "audio/STREAMS/%s.osw" % n
            target = s.game.modded(rel)
            pack = zipfile.ZipFile(target) if os.path.isfile(target) else _stock(s.game, rel)
            cut = []
            for i in pack.infolist():
                m = re.search(r"track_(\d+)\.mp3$", i.filename, re.I)
                if m and i.file_size != CUT and n not in STREAMS:
                    with pack.open(i) as f:
                        old = _stock_track(f.read(8192))
                    if old:
                        cut.append(int(m[1]))
                elif m and i.file_size == CUT:
                    cut.append(int(m[1]))
            if cut:
                todo.append((n, target, pack, cut))
            else:
                pack.close()
        if not todo:
            s.log("  the songs are already there")
            return None
        os.makedirs(os.path.dirname(todo[0][1]), exist_ok=True)
        if min(shutil.disk_usage(d).free for d in (os.path.dirname(todo[0][1]), s.work)) < SPACE:
            return "need_space"
        exe, gauss, ctx = _build(s.work), _gauss(s.scripts), getattr(s, "ctx", None)
        stopped = lambda: bool(ctx and getattr(ctx, "cancelled", None) and ctx.cancelled())
        for n, target, pack, cut in todo:
            made = _tracks(n, s, exe, gauss, stopped, max(1, min((os.cpu_count() or 2) - 1, 8)), cut)
            out = Out(target)
            try:
                for i in pack.infolist():
                    if not i.filename.endswith("/"):
                        new = made.get(i.filename.rsplit(".", 1)[0].lower())
                        out.add(i.filename, _read(new) if new else pack.read(i))
                pack.close()
                out.done(False)
            finally:
                out.drop()
            shutil.rmtree(os.path.join(s.work, n))
            s.log("  %s: %d tracks from the PS2" % (n, len(cut)))
    except NoEncoder:
        return "need_mp3"
    except InterruptedError:
        s.log("  stopped; the stations already made stay and the next build goes on from there")
    finally:
        for _, _, pack, _ in todo:
            pack.close()
    return None

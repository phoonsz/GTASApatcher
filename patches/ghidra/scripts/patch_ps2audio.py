"""Sound like the PS2: clean output, no dry cuts, stereo streams, the PS2's levels, pan, voice filter and radio bass.
Args: IN.ELF OUT.ELF (IN is never changed).
New code in C: ps2audio\\ps2audio.c (C:\\msys64\\ucrt64\\bin, clang)

What the PS3 build does (all of it comes from the mobile version) and what this changes:
 1. The whole game was mixed at 22050 Hz (alcCreateContext, 0x2ba1dc) and the output thread 0x102a0 stretched it to the
    console's 48000 Hz by REPEATING samples (117 or 118 frames -> 256, no interpolation): a harsh sound all the time and
    nothing above 11 kHz. Now OpenAL mixes at 48000 Hz and the thread copies its 256 frames as they are.
 2. The short fades of the PC code (CAESmoothFadeThread, 28-35 ms when a sound stops or jumps) were switched off and
    their thread never started, so every stopped sound ended in a dry cut. Fades are on again and the thread runs.
    Streams stay out of it: there the mobile code queues the next track on the same source right after the request.
 3. A one-shot sound shorter than 1 s lost everything under 2048 (-24 dB) at both ends: a 528 ms footstep played 128 ms.
    Now only the 576 samples of MP3 encoder delay go (every one-shot MP3); looped MP3s keep the game's trim, they were
    made for it, and WAV sounds were never trimmed.
 4. Where a radio track follows another, everything under -24 dB around the joint was dropped, and up to 1151 bytes were
    left silent. Now the tracks are joined as decoded.
 5. Streams were always handed to OpenAL as mono. Now with the channels of the file (the stock files are mono, the ones
    tools\\ps3audio makes from the PS2 disc are stereo), and the play time counts them, in 64 bits (it wrapped).

1.1.0, read from SLUS_209.46 v1.03 (CAEAudioHardware 0x5585b0..0x559390) and IOPAUDIO.IRX:
 6. Levels: the limit for the sum of all sounds was cut from 4.8 to 3.0 in the mobile version and OpenAL's output was
    halved (listener gain 0.5). Now 4.8 and 1.0; the stream counts as the PS2's two voices (four with bass).
 7. Pan: a whole number of degrees, height ignored, at most 15 degrees a frame, constant power, and a tenth of each side
    into the other (the PS2's "Stereo" output, its default). Radio and cutscenes too.
 8. Voices: the SPU2's four point Gaussian interpolation instead of straight lines, and volumes that slide for 33 ms
    instead of jumping (ps2audio\\ps2audio.c mix(), in place of OpenAL's mixers for 16 bit mono and stereo).
 9. Radio bass of each car (setting 1 more, 2 less): the PS2 plays two bass voices, the mobile version dropped them and
    kept only the volume change. Made again from the radio itself (bass()).
10. 30 channels instead of 25, all that the game's lists hold (the PS2 has 48).

1.2.0, clicks and gaps heard on a real console (never in RPCS3, where every thread has a processor of its own):
11. The output thread 0x102a0 has the highest priority (1), but it shares OpenAL's lock with the thread that loads the
    sounds (BankLoader, 1100, below the main thread's 1001). That one held the lock while it copied a whole sound; when
    the main and the render thread filled both hardware threads, the copy stood still and the output waited with it,
    longer than the 21 ms it had in reserve. Now whoever hands a sound to OpenAL has priority 2 for that moment
    (syscalls 48 and 47), and the reserve is 8 blocks of 256 frames instead of 4 (43 ms; the ring has 16).
12. mix() gives the same values with a fraction of the waiting (see ps2audio.c; tools\\ps2sim\\check_mixer.py).

The small helpers lie in 0x2d97b0..0x2d9828, CAESmoothFadeThread::InitialiseRequestSlots, which nothing calls
(Initialise has its own inlined copy).
1.2.1: the mixer of 1.2.0 crashed at the first sound that is not a 48000 Hz stream: p - c became p + (2^32 - 2c), an address
    past 32 bits in 64-bit mode (see back() in ps2audio.c).
1.3.0: another sound now and then in place of "mission passed". PrepareStream (0x2def28) stopped the source only when it was starting, playing or
    ending. A track that was ready but had not begun (state -2) kept its first buffer in the queue: it was heard first, and a mono buffer
    after a stereo one (or the other way) was refused by OpenAL, so the old one was heard alone. Now that state is stopped too.
    And no radio bass in cutscene tracks, beats and ambience: the game switches it off when they begin, but the first buffer is made before. """
import os, shutil, struct, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib

NOP = 0x60000000
D = lambda op, t, a, i: op << 26 | t << 21 | a << 16 | i & 0xFFFF
li = lambda t, i: D(14, t, 0, i)
addic = lambda t, a, i: D(12, t, a, i)
lis = lambda t, i: D(15, t, 0, i)
addi = lambda t, a, i: D(14, t, a, i)
addis = lambda t, a, i: D(15, t, a, i)
lwz = lambda t, i, a: D(32, t, a, i)
stw = lambda t, i, a: D(36, t, a, i)
cmpwi = lambda a, i: D(11, 0, a, i)
cmplwi = lambda a, i: D(10, 0, a, i)
mulli = lambda t, a, i: D(7, t, a, i)
ori = lambda a, s, i: D(24, s, a, i)
mr = lambda a, s: ori(a, s, 0)
std = lambda t, i, a: D(62, t, a, i)
stdu = lambda t, i, a: D(62, t, a, i | 1)
ld = lambda t, i, a: D(58, t, a, i)
b = lambda frm, to, lk=0: 18 << 26 | (to - frm) & 0x3FFFFFC | lk
bc = lambda bo, bi, frm, to: 16 << 26 | bo << 21 | bi << 16 | (to - frm) & 0xFFFC
mullw = lambda t, a, c: 31 << 26 | t << 21 | a << 16 | c << 11 | 235 << 1
divdu = lambda t, a, c: 31 << 26 | t << 21 | a << 16 | c << 11 | 457 << 1
sldi = lambda a, s, n: 30 << 26 | s << 21 | a << 16 | n << 11 | (63 - n) << 5 | 1 << 2
MFLR0, MTLR0, BLR = 0x7C0802A6, 0x7C0803A6, 0x4E800020

slwi = lambda a, s, n: 21 << 26 | s << 21 | a << 16 | n << 11 | (31 - n) << 1
add = lambda t, a, c: 31 << 26 | t << 21 | a << 16 | c << 11 | 266 << 1
sub = lambda t, a, c: 31 << 26 | t << 21 | c << 16 | a << 11 | 40 << 1         # t = a - c
or_ = lambda a, s, c: 31 << 26 | s << 21 | a << 16 | c << 11 | 444 << 1
stwx = lambda s, a, c: 31 << 26 | s << 21 | a << 16 | c << 11 | 151 << 1
lhz = lambda t, i, a: D(40, t, a, i)
sth = lambda t, i, a: D(44, t, a, i)
lfs = lambda t, i, a: D(48, t, a, i)
stfs = lambda t, i, a: D(52, t, a, i)
fmuls = lambda t, a, c: 59 << 26 | t << 21 | a << 16 | c << 6 | 25 << 1
fadds = lambda t, a, c: 59 << 26 | t << 21 | a << 16 | c << 11 | 21 << 1
cmpw = lambda a, c: 31 << 26 | a << 16 | c << 11
flt = lambda v: struct.unpack(">I", struct.pack(">f", v))[0]
BEQLR, BNELR = 0x4D820020, 0x4C820020
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ps2audio")
TOOLS = r"C:\msys64\ucrt64\bin"


def compiled():
    """ps2audio.c as an object file (clang; SA_Patcher replays the recorded output and needs no compiler)"""
    obj = os.path.join(tempfile.mkdtemp(prefix="ps2audio_"), "ps2audio.o")
    env = dict(os.environ, PATH=TOOLS + os.pathsep + os.environ["PATH"])
    subprocess.run([os.path.join(TOOLS, "clang.exe"), "--target=powerpc-unknown-none-elf", "-mcpu=970", "-mno-altivec",
                    "-O2", "-ffreestanding", "-fno-builtin", "-fno-math-errno", "-ffp-contract=fast", "-fno-pic",
                    "-fno-jump-tables", "-c", "-include", os.path.join(HERE, "tables.h"), os.path.join(HERE, "ps2audio.c"),
                    "-o", obj], check=True, env=env, capture_output=True, text=True)
    o = open(obj, "rb").read()
    shutil.rmtree(os.path.dirname(obj), ignore_errors=True)
    return o

# state of ps2audio.c, put behind the CAEStreamingChannel object (0x24068 bytes, hardware object + 0xB88)
ST = 0x4068                                          # after addis 2
MODE, ANGLE, POS, OUT, STATE_SIZE = 4, 0x2C, 0xA4, 0x194, 0x374 + 2048 * 4

FREE, FREE_END = 0x2D97B0, 0x2D9828
NEWBUF, LOOPBUF, THREAD_LAUNCH = 0xD2F34, 0xD30D4, 0x1A90C      # OALBuffer(data, bytes, rate, channels), with a loop
GET_ID, SC = 0x6FDA6C, 0x44000002                    # sys_ppu_thread_get_id (import stub)
FADE_PROC, THREAD_NAME = 0x764A30, 0x71E530         # descriptor of CAESmoothFadeThread::SmoothFadeProc


def link32(o, base):
    """.text and .rodata* of an ELF32 PPC object placed at base: (bytes, {function: address})"""
    shoff, = struct.unpack_from(">I", o, 0x20)
    size, num, strndx = struct.unpack_from(">HHH", o, 0x2E)
    secs = [struct.unpack_from(">10I", o, shoff + i * size) for i in range(num)]
    name = lambda off, t: o[t[4] + off:o.index(b"\0", t[4] + off)].decode()
    place, out = {}, bytearray()
    for i, s in enumerate(secs):
        nm = name(s[0], secs[strndx])
        if nm == ".text" or nm.startswith(".rodata"):
            out += bytes(-len(out) % max(s[8], 4))
            place[i] = base + len(out)
            out += o[s[4]:s[4] + s[5]]
        assert not (nm.startswith((".data", ".bss", ".sdata", ".sbss", ".got", ".toc")) and s[5]), nm
    tab = [s for s in secs if s[1] == 2][0]
    syms = [struct.unpack_from(">IIIBBH", o, tab[4] + k) for k in range(0, tab[5], 16)]
    for s in secs:
        for k in range(0, s[5] if s[1] == 4 and s[7] in place else 0, 12):
            off, info, more = struct.unpack_from(">IIi", o, s[4] + k)
            sy, kind = syms[info >> 8], info & 255
            to, p = place[sy[5]] + sy[1] + more, place[s[7]] + off
            if kind == 10:
                w, = struct.unpack_from(">I", out, p - base)
                struct.pack_into(">I", out, p - base, w & 0xFC000003 | (to - p) & 0x3FFFFFC)
            else:
                struct.pack_into(">H", out, p - base, {4: to, 5: to >> 16, 6: (to + 0x8000) >> 16}[kind] & 0xFFFF)
    return bytes(out), {name(sy[0], secs[tab[6]]): place[sy[5]] + sy[1] for sy in syms if sy[3] & 15 == 2}


F, SAVE, ARGS = 0x160, 0x80, 0x110
ENTER = [stdu(1, -F, 1), MFLR0, std(0, F + 0x10, 1)] + [std(r, SAVE + 8 * (r - 14), 1) for r in range(14, 32)]
BACK = [ld(r, SAVE + 8 * (r - 14), 1) for r in range(14, 32)]      # the C code is PPC32: it keeps only the low halves
LEAVE = [ld(0, F + 0x10, 1), MTLR0, addi(1, 1, F)]


def far(base):
    """the C code and its glue, for the patch's code slot"""
    blob, c = link32(compiled(), base)
    blob += bytes(-len(blob) % 4)
    code, at = [], {}

    def put(name, words):                            # words; (to) = bl; (to, "b"); (bo, bi, label); a string = a label
        labels, n = {}, 0
        for w in words:
            if isinstance(w, str):
                labels[w] = n
            else:
                n += 1
        start = at[name] = base + len(blob) + 4 * len(code)
        for w in words:
            p = base + len(blob) + 4 * len(code)
            if isinstance(w, str):
                continue
            if isinstance(w, tuple):
                w = b(p, w[0], 1) if len(w) == 1 else b(p, w[0]) if len(w) == 2 else bc(w[0], w[1], p, start + 4 * labels[w[2]])
            code.append(w)
    args = [std(r, ARGS + 8 * (r - 3), 1) for r in range(3, 11)]
    stock = [ld(r, ARGS + 8 * (r - 3), 1) for r in range(3, 11)]
    # one voice, one block; what the C code leaves alone goes to OpenAL's four point mixers
    put("mix", ENTER + args + [slwi(5, 5, 8), or_(5, 5, 6), mr(6, 7), mr(7, 8), mr(8, 10), lwz(9, F + 0x74, 1),
        lwz(10, F + 0x7C, 1), (c["mix"],)] + BACK + [cmpwi(3, 0), (12, 2, "stock")] + LEAVE + [BLR, "stock"] + stock
        + LEAVE + [(0x18B2AC, "b")])
    # Service: volumes, then every channel's pan, before new sounds start
    put("pan", ENTER + [mr(31, 3), (0x2BA690,), lwz(30, 0xB88, 31), cmpwi(30, 0), (12, 2, "end"), addis(30, 30, 2),
        addi(30, 30, ST), mr(3, 31), mr(4, 30), (c["pan_all"],), li(29, 0), "next", slwi(28, 29, 2), add(5, 31, 28),
        lwz(3, 0xBCC, 5), cmpwi(3, 0), (12, 2, "none"), slwi(4, 29, 4), add(4, 4, 30), addi(4, 4, OUT), (0x2B9594,),
        "none", addi(29, 29, 1), lhz(0, 0x4A, 31), cmpw(29, 0), (12, 0, "next"), "end"] + BACK + LEAVE + [BLR])
    # SetChannelPosition: r3 = hardware + r5, r4 = vector, r5 = 4 * channel
    put("position", [sub(6, 3, 5), lwz(6, 0xB88, 6), cmpwi(6, 0), BEQLR, addis(6, 6, 2), add(6, 6, 5), add(6, 6, 5),
        lwz(0, 0, 4), stw(0, ST + POS, 6), lwz(0, 4, 4), stw(0, ST + POS + 4, 6), BLR])
    # PlaySound: the angle starts anew. r30 = hardware, r26 = channel
    put("play", [sth(31, 0, 3), lwz(5, 0xB88, 30), cmpwi(5, 0), BEQLR, addis(5, 5, 2), slwi(6, 26, 2), add(5, 5, 6),
        li(6, 0), stw(6, ST + ANGLE, 5), BLR])
    # sum of the sounds that are not turned down: channel 0 = the PS2's two stream voices, four with bass
    put("sum", [fadds(28, 28, 1), cmpwi(24, 0), BNELR, fadds(28, 28, 1), lwz(3, 0xB88, 29), addis(3, 3, 2),
        lwz(3, ST + MODE, 3), cmpwi(3, 0), BEQLR, fadds(28, 28, 1), fadds(28, 28, 1), BLR])
    # new CAEStreamingChannel, with the state behind it, all zero
    put("new", ENTER + [std(3, ARGS, 1), (0x65AA0C,), NOP, mr(31, 3), cmpwi(3, 0), (12, 2, "end"), li(4, 0),
        ld(5, ARGS, 1), (0x64E470,), NOP, "end", mr(3, 31)] + BACK + LEAVE + [BLR])
    put("nobass", [lwz(11, 0xB88, 3), cmpwi(11, 0), (12, 2, "go"), addis(11, 11, 2), li(0, 0), stw(0, ST, 11), "go", (0x2BB924, "b")])
    put("basseq", [addis(3, 3, 2), stw(4, ST, 3), BLR])
    # a buffer of the stream: r3 = OALBuffer, r4 = data, r5 = bytes, r6 = rate, r7 = CAEStreamingChannel
    body = ENTER + args + [addis(9, 7, 2), lwz(7, 0x4038, 9), lwz(7, 0x14, 7), stw(7, 0x4060, 9), std(7, ARGS + 0x20, 1),
        addi(3, 9, ST), mr(6, 8), (c["bass"],)] + BACK + stock[:5] + LEAVE + [(NEWBUF, "b")]
    # OALBuffer(...) at a high priority: OpenAL's lock is held during the copy and the output thread needs it
    ID, PRIO, RET = 0x70, 0x78, 0x7C
    raised = lambda real: ENTER + args + [li(0, 0), stw(0, PRIO, 1), addi(3, 1, ID), (GET_ID,), ld(2, 0x28, 1),
        ld(3, ID, 1), addi(4, 1, PRIO), li(11, 48), SC, lwz(31, PRIO, 1), cmpwi(31, 2), (4, 1, "plain"),
        ld(3, ID, 1), li(4, 2), li(11, 47), SC, "plain"] + stock + [(real,), stw(3, RET, 1), cmpwi(31, 2),
        (4, 1, "end"), ld(3, ID, 1), mr(4, 31), li(11, 47), SC, "end", lwz(3, RET, 1)] + BACK + LEAVE + [BLR]
    put("buffer", raised(NEWBUF))
    put("looped", raised(LOOPBUF))
    body[-1] = (at["buffer"], "b")
    put("first", [li(8, 1)] + body)
    put("more", [li(8, 0)] + body)
    return blob + struct.pack(">%dI" % len(code), *code), at


def build(far_at):
    code, at = [], {}

    def put(name, words):
        start = at[name] = FREE + 4 * len(code)
        code.extend([w(start + 4 * i) if callable(w) else w for i, w in enumerate(words)])
    # r28 = samples, r27 = bytes of a decoded one-shot MP3
    put("oneshot", [addi(28, 28, 0x480), addi(27, 27, -0x480), lambda p: b(p, 0x660088)])
    # r3 = the fade object: launch its thread
    put("start", [stdu(1, -0x80, 1), MFLR0, std(0, 0x90, 1), std(31, 0x78, 1), mr(31, 3), mr(4, 3),
                  lis(3, FADE_PROC >> 16), addi(3, 3, FADE_PROC & 0xFFFF), lis(6, (THREAD_NAME + 0x8000) >> 16),
                  addi(6, 6, THREAD_NAME & 0xFFFF), li(5, 3), li(7, 0), li(8, 2), lambda p: b(p, THREAD_LAUNCH, 1),
                  stw(3, 0, 31), ld(0, 0x90, 1), MTLR0, ld(31, 0x78, 1), addi(1, 1, 0x80), BLR])
    assert len(code) * 4 <= FREE_END - FREE
    edits = {
        # 1 output at 48000 Hz
        0x2BA1DC: ([0x38A05622, 0x3BA00000], [li(29, 0), ori(5, 29, 48000)]),
        0x1042C: ([li(5, 0x75)], [li(5, 0x100)]),
        0x10450: ([mulli(3, 3, 0x75)], [mulli(3, 3, 0x100)]),
        0x104E4: ([li(5, 0x76)], [li(5, 0x100)]),
        0x10518: ([0x7C633010, 0x7C671810], [NOP, sldi(3, 3, 8)]),
        # 11 reserve of the output thread; sounds handed to OpenAL at a high priority
        0x103D0: ([addic(3, 3, 4)], [addic(3, 3, 8)]),
        0x105A0: ([addic(3, 3, 4)], [addic(3, 3, 8)]),
        0x66014C: ([b(0x66014C, NEWBUF, 1)], [b(0x66014C, far_at["buffer"], 1)]),
        0x66010C: ([b(0x66010C, LOOPBUF, 1)], [b(0x66010C, far_at["looped"], 1)]),
        # 2 fades on, except on a source of type 3 (streaming)
        0x2D98A8: ([0x98650810], [0x98850810]),                                    # stb r3 -> stb r4 (0)
        0x2D98EC: ([BLR], [b(0x2D98EC, at["start"])]),
        0x2D9940: ([0x887E0810, cmpwi(3, 0), bc(12, 2, 0x2D9948, 0x2D9954)],
                   [lwz(3, 0xC, 31), cmpwi(3, 3), bc(4, 2, 0x2D9948, 0x2D9954)]),
        # 3 one-shot MP3s
        0x65FFC0: ([lwz(3, 0xC, 25), cmplwi(3, 0x3E8), bc(4, 0, 0x65FFC8, 0x6600A8)],
                   [cmplwi(27, 0x480), bc(4, 1, 0x65FFC4, 0x6600A8), b(0x65FFC8, at["oneshot"])]),
        # 4 joints between tracks
        0x2DECF4: ([bc(4, 1, 0x2DECF4, 0x2DED44)], [b(0x2DECF4, 0x2DED44)]),
        0x2DED4C: ([cmplwi(5, 0x47F)], [cmplwi(5, 3)]),
        0x2DED78: ([bc(12, 2, 0x2DED78, 0x2DED84)], [b(0x2DED78, 0x2DED84)]),
        0x2DEDC0: ([bc(12, 2, 0x2DEDC0, 0x2DEE0C)], [b(0x2DEDC0, 0x2DEE0C)]),
        # 5 channels of the stream
        0x2DF140: ([li(7, 1), b(0x2DF144, NEWBUF, 1)], [mr(7, 28), b(0x2DF144, far_at["first"], 1)]),
        0x2DF88C: ([li(7, 1), b(0x2DF890, NEWBUF, 1)], [mr(7, 26), b(0x2DF890, far_at["more"], 1)]),
        # 6 levels
        0x2BA678: ([flt(3.0)], [flt(4.8)]),
        0x2BA1A8: ([flt(0.5)], [flt(1.0)]),
        0x2BA948: ([fadds(28, 28, 1)], [b(0x2BA948, far_at["sum"], 1)]),
        # 7 pan
        0x2BA3A0: ([ori(3, 3, 0x4068), b(0x2BA3A4, 0x65AA0C, 1)],
                   [ori(3, 3, 0x4068 + STATE_SIZE), b(0x2BA3A4, far_at["new"], 1)]),
        0x2BAC90: ([b(0x2BAC90, 0x2BA690, 1)], [b(0x2BAC90, far_at["pan"], 1)]),
        0x2BB87C: (None, [b(0x2BB87C, far_at["position"], 1)] + [NOP] * 6),
        0x2BB718: ([sth(31, 0, 3)], [b(0x2BB718, far_at["play"], 1)]),
        #   OpenAL, mono: the position of the source holds the two gains; rows 2.. of the gains are ours
        0x170164: ([cmpwi(8, 9)], [cmpwi(8, 2)]),
        0x17016C: (None, [lfs(1, 0x28, 29), lfs(2, 0x2C, 29), fmuls(1, 1, 30), fmuls(2, 2, 30), stfs(1, 0xFC, 29),
                          stfs(2, 0x100, 29), b(0x170184, 0x1701C8)]),
        #   OpenAL, stereo: left voice at (-1, 0), right voice at (1, 0)
        0x16EE50: ([cmpwi(6, 9)], [cmpwi(6, 2)]),
        0x16EEA0: ([bc(4, 2, 0x16EEA0, 0x16EEB4)], [b(0x16EEA0, 0x16EEB4)]),
        0x16EEB4: (None, STEREO),
        # 8 voices
        0x18B504: ([bc(12, 2, 0x18B504, 0x18B50C), lwz(30, 0x54, 17)], [NOP, li(30, 2)]),
        0x18BB7C: ([b(0x18BB7C, 0x18B2AC, 1)], [b(0x18BB7C, far_at["mix"], 1)]),
        # 9 bass
        0x2DFE6C: ([BLR], [b(0x2DFE6C, far_at["basseq"])]),
        0x2BEE18: ([b(0x2BEE18, 0x2BB924, 1)], [b(0x2BEE18, far_at["nobass"], 1)]),      # cutscene tracks and beats: PlayTrack
        0x2B8DC8: ([b(0x2B8DC8, 0x2BB924, 1)], [b(0x2B8DC8, far_at["nobass"], 1)]),      # ambience
        #   a new stream: stop the source in the states -4 .. -1, also -2, ready but not begun
        0x2DEF8C: ([0x2F03FFFC, cmpwi(3, -3), 0x4C42D382, 0x2C83FFFF, bc(12, 2, 0x2DEF9C, 0x2DEFA4), 0x40860070],
                   [addi(3, 3, 4), cmplwi(3, 3), bc(12, 1, 0x2DEF94, 0x2DF010), NOP, NOP, NOP]),
        # 10 channels
        0x2BA3DC: ([li(3, 0x19)], [li(3, 0x1E)]),
    }
    for p, this in ((0x2DE734, 31), (0x2DE820, 30)):                               # bytes * 500 / (rate * channels)
        edits[p] = (None, [addis(5, this, 2), lwz(5, 0x4060, 5), mullw(4, 4, 5), mulli(3, 3, 500), NOP, divdu(3, 3, 4)])
    edits[FREE] = (None, code)
    return edits


def stereo():
    l1 = .9 ** .5                                    # left voice: L' = sqrt(.9), R' = sqrt(.1 * L' * L')
    r2 = .1 ** .5                                    # right voice: L' = sqrt(.1), R' = sqrt(.9 + .1 * L' * L')
    gains = [l1, (.1 * l1 * l1) ** .5, r2, (.9 + .1 * r2 * r2) ** .5]
    k = 0x16EEB4 + 4 * 16
    w = [fmuls(1, 1, 31), lis(3, (k + 0x8000) >> 16), addi(3, 3, k & 0xFFFF)]
    for i, to in enumerate((0xFC, 0x100, 0x120, 0x124)):
        w += [lfs(3, 4 * i, 3), fmuls(3, 3, 1), stfs(3, to, 24)]
    return w + [b(0x16EEB4 + 4 * 15, 0x16EFFC)] + [flt(g) for g in gains]


STEREO = stereo()
# the words replaced where the table above says None (six at each play time, the unused function)
STOCK = {0x2DE734: "OLD_TIME", 0x2DE820: "OLD_TIME", FREE: "OLD_FREE",
         0x2BB87C: "OLD_POS", 0x17016C: "OLD_GAIN", 0x16EEB4: "OLD_STEREO"}


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    base = cavelib.cave(d, 0x749000)
    blob, at = far(base)
    cavelib.commit(d, base, blob)
    for va, (old, new) in build(at).items():
        o = va - 0x10000
        cur = list(struct.unpack_from(">%dI" % len(new), d, o))
        want = old if old is not None else OLD[STOCK[va]][:len(new)]
        assert cur == want, "0x%x: %s, expected %s" % (va, [hex(x) for x in cur], [hex(x) for x in want])
        struct.pack_into(">%dI" % len(new), d, o, *new)
    open(dst, "wb").write(d)
    print("ps2audio: PS2 levels, pan, voices and bass at 0x%x (%d bytes); 48000 Hz, fades, stereo streams" % (base, len(blob)))


OLD = {"OLD_POS": [
        0x30630BCC, 0x78630020, 0x80630000, 0x2C030000, 0x4182000C, 0x4BFFDD05, 0x60000000],
    "OLD_GAIN": [
        0x7C7F282E, 0x63070000, 0x2C030000, 0x40810050, 0x63E80000, 0x3C600002, 0x606341DC],
    "OLD_STEREO": [
        0x281F0003, 0x41810010, 0x281F0001, 0x4081001C, 0x48000028, 0x281F0004, 0x40810048,
        0x281F0005, 0x40810068, 0x48000124, 0xEC2107F2, 0xD03800FC, 0xD0380124, 0x48000114,
        0x3C600017, 0x3863EBB8, 0xC063000C, 0xEC2100F2, 0xEC2107F2, 0xD03800FC],
    "OLD_TIME": [
        0x7CA31814, 0x78664DA4, 0x7C632814, 0x78631764, 0x7C633010, 0x7C632396],
    "OLD_FREE": [
        0x38A00010, 0x38800000, 0x7CA903A6, 0x30A3001C, 0x30C30004, 0x78A50020,
        0x30E30024, 0x78C60020, 0x78E70020, 0x3123003C, 0x90850000, 0x3103005C,
        0x79250020, 0x90860000, 0x30C30044, 0x90870000, 0x3143007C, 0x79070020,
        0x78C60020, 0x90850000, 0x31030064, 0x79450020, 0x79080020, 0x90870000,
        0x90860000, 0x30630080, 0x90850000, 0x90880000, 0x4200FF9C, 0x4E800020]}

if __name__ == "__main__":
    main(*sys.argv[1:3])

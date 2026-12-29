"""phone_calls.py IN.SCM OUT.SCM: the three telephone calls of Sweet about the pushers in Ganton (MSWE02 to 04, sounds 29013 to 29041).

Texts and recordings are in the game, no script asks for them. The table of calls (0871 on $5748) knows 0 to 69 but 26, 27 and 28: these three.
The code stands in main, which must not grow (saves): in the empty place dance_script.py left before IMPEXPM. MOB_LA1, the thread of the
calls in Los Santos, goes through it at the end of its round. As in the other calls: ring, talk, and a call that was not taken comes again.
When they come is ours, the original's rule is gone: after more than 3, 5 and 6 missions of Sweet ($1804), one after the other. $5480, a
variable no script uses between the marks of the other calls, counts them; it is saved."""
import struct, sys
BASE = 61500                                            # file place = label of the exported main script + this
ROOM, END = 129434, 132958 - 40                         # dance_script.py's empty place, up to IMPEXPM
HOOK, NEXT, LOOP = (BASE + x for x in (132669, 132683, 130979))
RING, TALK, HANGUP = (BASE + x for x in (142341, 145092, 144932))
CALLS = ((29013, "ABCDEFGHJKL", 3), (29024, "ABCDEFGHJK", 5), (29034, "ABCDEFGH", 6))
op = lambda n, *a: struct.pack("<H", n) + b"".join(a)
var = lambda v: b"\2" + struct.pack("<H", v)
i8 = lambda v: b"\4" + struct.pack("<b", v)
i16 = lambda v: b"\5" + struct.pack("<h", v)
at = lambda v: b"\1" + struct.pack("<i", v)
IF = op(0xD6, i8(0))


def code(start):
    def build(lab):
        out, new = b"", {}
        def put(*x):
            nonlocal out
            for y in x: out += y
        no = op(0x4D, at(NEXT))
        put(IF, op(0x38, var(152), i8(1)), no, IF, op(0x1C, var(740), var(5780)), no)       # as before every other call
        for k, (sound, letters, passed) in enumerate(CALLS):
            put(op(0xD6, i8(1)), op(0x38, var(5480), i8(k)), op(0x18, var(1804), i8(passed)), op(0x4D, at(lab.get("n%d" % k, 0))))
            put(op(0x04, var(5748), i8(26 + k)), op(0x50, at(RING)))
            put(IF, op(0x38, var(5756), i8(1)), op(0x4D, at(lab.get("a%d" % k, 0))))
            for i, c in enumerate(letters):
                put(op(0x5A9, b"\x0a" + struct.pack("<H", 5880 + 8 * i), b"\x09" + b"MSWE0%d%s\0" % (k + 2, c.encode())))
            for i in range(len(letters)):
                put(op(0x4AE, var(5796 + 4 * i), i16(sound + i)))
            put(op(0x04, var(5788), i8(len(letters) - 1)), op(0x50, at(TALK)))
            new["a%d" % k] = start + len(out)
            put(IF, op(0x38, var(5756), i8(1)), op(0x4D, at(lab.get("b%d" % k, 0))), op(0x04, var(5480), i8(k + 1)))
            new["b%d" % k] = start + len(out)
            put(op(0x50, at(HANGUP)), op(0x02, at(LOOP)))
            new["n%d" % k] = start + len(out)
        put(op(0x02, at(NEXT)))
        return out, new
    return build(build({})[1])[0]


def main(src, dst):
    d = bytearray(open(src, "rb").read())
    assert d[ROOM - 2:ROOM] == b"\x4e\0" and not any(d[ROOM:END]), "the empty place is not there or used"
    assert d[HOOK:HOOK + 7] == op(2, at(NEXT)), "MOB_LA1 is another one"
    assert d[5480:5484] == bytes(4)
    for place, first in ((RING, op(4, var(5736), i8(0))), (TALK, op(4, var(5784), i8(0)))):
        assert d[place:place + len(first)] == first, "%x" % place
    new = code(ROOM)
    assert ROOM + len(new) <= END
    d[ROOM:ROOM + len(new)] = new
    d[HOOK:HOOK + 7] = op(2, at(ROOM))
    open(dst, "wb").write(d)
    print("three calls, %d bytes in place" % len(new))


if __name__ == "__main__":
    main(*sys.argv[1:3])

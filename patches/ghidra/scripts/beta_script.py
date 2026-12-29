"""Lost PS2 parts, cut lines and the two player characters in the mission script, in one go (SA_Patcher steps ps2scenes, cutlines, ps2coop).

usage: beta_script.py MAINPS3.SCM OUT.SCM SCRIPTPS3.IMG OUT.IMG STOCK.SCM PART[,PART ...]     PART: scenes, lines, coop
       beta_script.py AMERICAN.GXT OUT.GXT --text PART[,PART ...] [PS2_AMERICAN.GXT]        (the PS2's text file: only for coop)

STOCK.SCM = the game's own mainPS3.scm. Runs after every other step that writes the mission script, on a script that does not have these parts yet:
gamesteps.py puts the files back that were there before an earlier run. Each mission is changed as a whole or not at all: when another
patch has changed the place, that mission stays as it is and is named. No trophy command (0a8e) and no checkpoint is touched, the main script
keeps its length. Needs no GTASAtool (scmtext.py). Edits: ps2scenes.py, cutlines/ (dates, beta_lines, smoke2, phone_calls), ps2coop.py.
Running Dog's ride home and the five lines of cutlines/extra.py are phoonsz's work."""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "cutlines")]
for _n in ("dates", "extra", "smoke2", "beta_lines", "phone_calls", "ps2coop"):       # SA_Patcher runs all scripts in one program
    sys.modules.pop(_n, None)
import scmtext, ps2scenes


def values():
    by = {}
    for f, k, n, old, new in ps2scenes.values():
        by.setdefault(f, []).append((k, n, old, new))
    return by


def with_values(rows, part):
    def edit(t):
        L = t.split("\n")
        first = list(L)                                 # all places first: two lines may trade values
        for k, n, old, new in rows:
            at = [i for i, x in enumerate(first) if x == old]
            if len(at) == n:
                L[at[k - 1]] = new
            else:                                       # another patch has put the PS2's number there already
                assert first.count(new) >= n, "%d lines instead of %d: %s" % (len(at), n, old)
        return part("\n".join(L)) if part else "\n".join(L)
    return edit


def scenes():
    by = values()
    return {**{"missions/%03d" % m: with_values(by.pop("missions/%03d" % m, []), f) for m, f in ps2scenes.PARTS.items()},
            **{f: with_values(rows, None) for f, rows in by.items()}}


def lines():
    import beta_lines, dates, smoke2
    return {"streamed/gf_date": dates.edit, **{"missions/%03d" % m: f for m, f in beta_lines.PARTS.items()}, "missions/028": smoke2.edit}


def coop():
    import ps2coop
    return {"missions/%03d" % m: f for m, f in ps2coop.PARTS.items()}


PARTS = {"scenes": scenes, "lines": lines, "coop": coop}


def guarded(t):
    """what must be there as often as before: trophies, checkpoints' saves, missions passed"""
    return [len(re.findall(r"(?m)^%s:" % op, t)) for op in ("0A8E", "0318", "0A3E")]


def main(scm, scm_out, img, img_out, stock, parts):
    assert len({os.path.abspath(p) for p in (scm, img, scm_out, img_out, stock)}) == 5
    g, left = scmtext.Game(scm, img, stock), []
    text, was = {}, {}
    parts = [p for p in PARTS if p in parts.split(",")]
    for part in parts:
        done = 0
        for name, edit in PARTS[part]().items():
            if name not in text:
                data = bytearray(g.bytes(name))
                n = ps2scenes.unhook(data, 0, len(data)) if name.startswith("missions/") else 0
                t = g.text(name, bytes(data))
                text[name] = was[name] = ps2scenes.hook(t, n) if n else t
            try:
                new = edit(text[name])
                assert guarded(new) == guarded(text[name]), "a trophy or save command"
                size = len(scmtext.to_bytes(new, g.base, g.starts, name == "main"))
                assert name[0] != "m" or name == "main" or size <= g.LIMIT, "%d bytes" % size
            except (AssertionError, ValueError, IndexError, TypeError, AttributeError, KeyError, StopIteration, SystemExit) as e:
                left.append("%s %s (%s)" % (part, name, str(e).strip().split("\n")[0][:90]))
                continue
            text[name] = new
            done += 1
        print("%s: %d scripts changed" % (part, done))
    if "coop" in parts and any(x.startswith("coop") for x in left):
        # patch_ps2coop.py starts a rampage alone: the script must know it
        if not all("\n0084: $620 $12\n" in text["missions/%03d" % m] for m in range(135, 140)):
            raise SystemExit("ps2coop: another patch or mod has changed its missions: " + "; ".join(left))
    for name, t in text.items():
        if t != was[name]:
            g.put(name, t)
    g.save(scm_out, img_out)
    if "lines" in parts:
        import phone_calls
        try:
            phone_calls.main(scm_out, scm_out)
        except AssertionError as e:
            left.append("telephone calls (%s)" % e)
    for x in left:
        print("left as it was: " + x)


def words(src, dst, parts, ps2=None):
    parts, now = parts.split(","), src
    if "coop" in parts:
        import ps2coop
        ps2coop.text(now, dst, ps2)
        now = dst
    if "scenes" in parts:
        try:
            ps2scenes.text(now, dst)
        except SystemExit as e:                         # the words are the PS2's already
            print(e)


if __name__ == "__main__":
    words(*sys.argv[1:3], *sys.argv[4:]) if sys.argv[3] == "--text" else main(*sys.argv[1:7])

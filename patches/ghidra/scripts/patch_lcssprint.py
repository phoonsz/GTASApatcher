"""CJ sprints with a two-handed weapon, as the player of GTA Liberty City Stories (2026-12-29). Args: IN.ELF OUT.ELF [GAME.DTZ]. NOT as on the PS2: optional.

The rule for sprinting is the same in both games (Android PlayerControlZelda; LCS 0x3494b0): not with a heavy weapon (weapon.dat flag 0x200:
minigun, flame thrower, rocket launchers). San Andreas has one test more: the group's run and sprint must be two different animations. For
the shotgun, combat shotgun, AK-47, M4, country rifle and sniper rifle (groups player2armed, player2armedf, player2armedm) both are run_armed,
so CJ never sprints. Liberty City Stories gives that group an animation of its own, playersprint_armed (its table 0x3997f8).
Change: the sprint of the three groups, 0x798974, 0x79898c (fat), 0x7989a4 (muscular), names the animation "start_armed", which lcs_sprint.py
adds to the blocks ped, fat and muscular from the player's own Liberty City Stories disc. The name is the end of the text "walk_start_armed" at 0x71d260,
so that no new text is needed. Everything else (energy, tapping Cross, speed) is the game's own sprint.
WITHOUT the two files of lcs_sprint.py the game does not find the animation and stops: never install this patch alone.
With GAME.DTZ (SA_Patcher gives it) the script first looks whether the animation is in it, so that a wrong disc stops the build, not the game."""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavelib, lcs_sprint

src, dst = sys.argv[1:3]
if len(sys.argv) > 3:
    lcs_sprint.check(sys.argv[3])
d = bytearray(open(src, "rb").read())
at = lambda a: cavelib.fileoff(d, a)
word = lambda a: struct.unpack_from(">I", d, at(a))[0]
NAME = 0x71d265
assert d[at(0x71d260):at(0x71d260) + 17] == b"walk_start_armed\0", "the text walk_start_armed is not there"
for run, text in ((0x798970, b"run_armed\0"), (0x798988, b"fatrun_armed\0"), (0x7989a0, b"musclerun_armed\0")):
    a = word(run)
    assert word(run + 4) == a and d[at(a):at(a) + len(text)] == text, "armed run not found at 0x%x" % run
    struct.pack_into(">I", d, at(run + 4), NAME)
open(dst, "wb").write(d)
print("lcssprint: the three armed groups have a sprint of their own")

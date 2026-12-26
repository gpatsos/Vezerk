r"""test_sfx.py: VEZERK 64 in py65: the sound effects (sound64.s): each one sounds,
ends with all gates off, takes few cycles a frame; no pitch wraps round;
quieter while the robots talk; sid_quiet; two effects at the same time."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from c64sim import Sim  # noqa: E402

NAMES = "shot rshot boom dead exit bonus spark life laser alarm item tick blast step1 step2 mgun".split()
s = Sim()
s.run(3)
s.raw[s.L["mus_on"]] = 0
s.raw[s.L["sfx_vol"]] = 15
s.call("sid_init")
ok = True


def check(what, cond):
    global ok
    print("%-72s %s" % (what, "ok" if cond else "FAILED"))
    ok &= bool(cond)


def play(n):
    s.m.a, s.m.x = n, 0x5A
    s.call("sfx_play")
    return s.m.x == 0x5A


top = 0
for n, name in enumerate(NAMES):
    keeps = play(n)
    gates, wrap, end, old = [0, 0, 0], [], None, [None] * 3
    for f in range(120):
        top = max(top, s.call("sfx_run"))
        for v in range(3):
            c = s.raw[0xD404 + 7 * v]
            if c & 1:
                gates[v] += 1
                fr = s.raw[0xD400 + 7 * v] | s.raw[0xD401 + 7 * v] << 8
                st = s.v("sv_dl", v) | s.v("sv_dh", v) << 8
                st -= 65536 * (st > 32767)
                if s.v("sv_cnt", v) and not 0 <= fr + st < 65536:
                    wrap.append((v + 1, f, hex(fr)))
        if end is None and not any(s.v("sv_on", v) for v in range(3)):
            end = f
    off = not any(s.raw[0xD404 + 7 * v] & 1 for v in range(3))
    check("%-6s frames with sound %s, over after %s%s" % (name, gates, end, " wraps %s" % wrap[:2] if wrap else ""),
          keeps and max(gates) >= 2 and end is not None and off and not wrap)
check("at most %d cycles a frame" % top, top < 1100)
play(0)
play(1)
play(2)
for _ in range(4):
    s.call("sfx_run")
check("your shot, a robot's and a burst at the same time", all(s.raw[0xD404 + 7 * v] & 1 for v in range(3)))
s.raw[s.L["sfx_vol"]] = 4
s.call("sfx_run")
check("quieter while the robots talk", s.raw[0xD418] == 4)
s.call("sid_quiet")
s.call("sfx_run")
check("sid_quiet: silence", not any(s.raw[0xD404 + 7 * v] & 1 for v in range(3)))
print("all ok" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)

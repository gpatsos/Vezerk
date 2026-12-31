r"""test_chatter.py [game.prg game.lbl]: the pauses between the robots' sentences
in seconds, a minute and a half in one room (nothing hurts you)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from c64sim import Sim  # noqa: E402

s = Sim(*sys.argv[1:3]) if len(sys.argv) > 2 else Sim()
L, raw = s.L, s.raw


def fire():
    s.joy[0] = 0xEF
    s.run(3)
    s.joy[0] = 0xFF
    s.run(5)


s.run(60)
fire()
s.run(5)
fire()
s.run(10)
gaps, q = [], 0
for f in range(4500):
    raw[L["inv_t"]] = 60
    raw[L["room_t"]] = 200
    for i in range(12):                         # (they stand still)
        raw[L["r_t"] + i] = 250
    s.run(1)
    if s.v("sp_busy") or s.v("sp_wait") or s.v("sp_qhead") != s.v("sp_qtail"):
        if q > 5:
            gaps.append(q / 50)
        q = 0
    else:
        q += 1
print("game %d, robots %d, pauses (s): %s" % (
    s.v("game"), s.v("robots_left"), " ".join("%.1f" % g for g in gaps)))
if s.by_nmi:
    print("%d NMIs, %d words" % (s.nmis, s.sp["words"]))

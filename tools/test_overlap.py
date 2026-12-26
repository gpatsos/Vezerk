r"""test_overlap.py [seed]: full rooms, you walk at random and cannot die:
robots stay 3 cells apart (their 14 x 14 pictures never overlap; you: test_touch.py), the pictures stay out of the walls' cells, the robots still move,
footsteps sound"""
import os
import random
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vzsim import Sim, B

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
R = random.Random(seed)
s = Sim()
raw, L = s.raw, s.L
s.run(20 + seed * 7)
for i in range(9):
    raw[L["lv_robots"] + i] = 11
def fire():
    s.joy[0] = 0xBF; s.run(3); s.joy[0] = 0xFF; s.run(3)
fire()
raw[L["mission"]] = seed % 4
s.run(20); fire()
while s.v("game") != 1:
    s.run(2)
n0 = s.v("robots_left")
close = touch = merged = wall_shown = over = moves = taps = 0
last = None
worst = []
for fr in range(1500):
    if fr % 12 == 0:
        s.joy[0] = 0xFF & ~(1 << R.randrange(4))
    if s.v("game") != 1:
        s.joy[0] = 0xFF; s.run(1); continue
    raw[L["inv_t"]] = 60                    # you cannot die (robots only)
    raw[L["room_t"]] = 100                  # no spark
    s.run(1)
    taps += raw[0xFF11] == 0x43
    rob = [(s.v("r_x", i), s.v("r_y", i)) for i in range(12) if s.v("r_on", i)]
    p = (s.v("px"), s.v("py"))
    close += sum(1 for i, a in enumerate(rob) for b in rob[:i] if max(abs(a[0] - b[0]), abs(a[1] - b[1])) < 3)
    touch += sum(1 for a in rob if max(abs(a[0] - p[0]), abs(a[1] - p[1])) < 2)
    if last and last != rob:
        moves += 1
    last = rob
    # pictures as drawn: do their pixels overlap?
    d = [(raw[L["d_x"] + i] * 2, raw[L["d_y"] + i]) for i in range(14) if raw[L["d_act"] + i] and i < 12]
    over += sum(1 for i, a in enumerate(d) for b in d[:i] if abs(a[0] - b[0]) < 14 and abs(a[1] - b[1]) < 14)
    if "-v" in sys.argv:
        ix = [i for i in range(14) if raw[L["d_act"] + i] and i < 12]
        cell = lambda i: p if i == 13 else (s.v("r_x", i), s.v("r_y", i))
        for i in ix:
            for j in ix:
                if j < i:
                    a, b = [(raw[L["d_x"] + k] * 2, raw[L["d_y"] + k]) for k in (i, j)]
                    if abs(a[0] - b[0]) < 14 and abs(a[1] - b[1]) < 14:
                        print(fr, i, j, "cells", cell(i), cell(j), "drawn - cell",
                              *[(q[0] - cell(k)[0] * 8, q[1] - cell(k)[1] * 8) for q, k in ((a, i), (b, j))], "on", i > 12 or s.v("r_on", i), s.v("r_on", j))
    mat = (raw[0xFF14] & 0xF8) << 8
    for i in range(40, 960):
        if 64 <= raw[0x0C00 + i] < 80:
            wall_shown += 1
            merged += raw[mat + 0x400 + i] >= 128
s.render(os.path.join(B, "overlap_%d.png" % seed))
bad = 0
for t, ok in (("robots: %d at first; closer than 3 cells: %d" % (n0, close), close == 0),
              ("pictures that overlap (gliding too): %d" % over, over == 0),
              ("wall cells with a figure in them: %d of %d" % (merged, wall_shown), merged < wall_shown / 1000),
              ("the robots walk (%d frames with a step)" % moves, moves > 50),
              ("footsteps: %d" % taps, taps > 5)):
    print("%-66s %s" % (t, "ok" if ok else "WRONG")); bad += not ok
print("all ok" if not bad else "%d WRONG" % bad)
sys.exit(bad)

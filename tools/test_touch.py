r"""test_touch.py [seed]: you walk into robots, robots into you, from all sides: you are
hit exactly when drawn pixels meet, not before; with the shield the robot goes"""
import os
import random
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vzsim import Sim, B

R = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
s = Sim(); raw, L = s.raw, s.L
pic = {}
def figure(o, p, x, y):
    """the lit double pixels of picture p at (x, y)"""
    if p not in pic:
        a = L["fig_pic"] + p * 28
        pic[p] = [(c, r) for r in range(14) for c in range(7)
                  if ((raw[a + 2 * r] << 8 | raw[a + 2 * r + 1]) >> (14 - 2 * c)) & 3]
    return {(x + c, y + r) for c, r in pic[p]}
def lit():
    """what stands on the shown screen: your pixels, the robot's (by their pictures;
    robots: any eye, both steps: the eye is always lit)"""
    man = {q for p in (32, 33, 34, 35) if p - 32 == raw[0x0C00 + raw[L["py"]] * 40 + raw[L["px"]]] - 80
           for q in figure(13, p, raw[L["d_x"] + 13], raw[L["d_y"] + 13])}
    return man, [figure(0, raw[L["r_k"]] * 8 + st, raw[L["d_x"]], raw[L["d_y"]]) for st in (0, 1)]
s.run(60)
def fire():
    s.joy[0] = 0xBF; s.run(3); s.joy[0] = 0xFF; s.run(3)
fire(); s.run(30); fire()
while s.v("game") != 1:
    s.run(2)
D = ((0, -1), (0, 1), (-1, 0), (1, 0))
NT = int(sys.argv[2]) if len(sys.argv) > 2 else 24
bad = hits = early = late = shielded = 0
gaps = []
for t in range(NT):
    # an empty room but for the two
    for i in range(12):
        if raw[L["r_on"] + i]:
            raw[0x0C00 + raw[L["r_y"] + i] * 40 + raw[L["r_x"] + i]] = 32
            raw[L["r_on"] + i] = 0
    for i in range(4):
        raw[L["rb_on"] + i] = 0
    raw[L["rb_count"]] = 0
    raw[0x0C00 + raw[L["py"]] * 40 + raw[L["px"]]] = 32
    free = lambda x, y: all(raw[0x0C00 + (y + b) * 40 + x + a] == 32 for a in range(-1, 2) for b in range(-1, 2))
    while True:
        d = R.randrange(4); dx, dy = D[d]; side = R.randrange(-1, 2)
        x, y = R.randrange(8, 32), R.randrange(7, 18)
        rx, ry = x + 5 * dx + side * (dy != 0), y + 5 * dy + side * (dx != 0)
        if all(free(x + k * dx, y + k * dy) and free(rx - k * dx, ry - k * dy) for k in range(6)):
            break
    raw[L["px"]], raw[L["py"]], raw[0x0C00 + y * 40 + x] = x, y, 80
    raw[L["r_x"]], raw[L["r_y"]], raw[L["r_k"]], raw[L["r_on"]] = rx, ry, t % 4, 1
    raw[L["r_t"]] = 10 if t // 4 % 2 else 200; raw[L["r_cool"]] = 9
    raw[0x0C00 + ry * 40 + rx] = 108 + t % 4
    raw[L["robots_left"]] = 2; raw[L["fig_new"]] = 1; raw[L["inv_t"]] = 0; raw[L["lives"]] = 3
    shield = t % 6 == 5
    raw[L["shield"]] = int(shield)
    s.run(8)
    walk = t // 4 % 2 == 0                      # you walk into it, or it into you
    before = []
    for k in range(260):
        raw[L["room_t"]] = 100; raw[L["r_cool"]] = 9
        if not walk: raw[L["r_t"]] = min(raw[L["r_t"]], 8)
        man, rob = lit()
        before.append(max(len(man & r) for r in rob))
        if walk:
            s.joy[0] = 0xFF & ~(1 << d)
        s.run(1)
        if s.v("game") != 1 or shield and (not raw[L["shield"]]):
            break
    s.joy[0] = 0xFF
    if s.v("game") != 1 or shield and not raw[L["shield"]]:
        hits += 1
        ov = max(before[-4:])
        first = next((i for i, o in enumerate(before) if o), len(before))
        gaps.append(len(before) - first)
        early += ov == 0 and not shield          # (the ring is bigger than you)
        late += len(before) - first > 8
        if shield:
            shielded += raw[L["r_on"]] == 0 and s.v("game") == 1
        if "-v" in sys.argv:
            print(t, "walk" if walk else "robot", "kind", t % 4, "dir", d, "side", side, "shield", shield, "pixels", before[-6:], "you", raw[L["px"]], raw[L["py"]], raw[L["d_x"]+13], raw[L["d_y"]+13], "robot", raw[L["r_x"]], raw[L["r_y"]], raw[L["d_x"]], raw[L["d_y"]], "frames", len(before), "on", raw[L["r_on"]], len(man), len(rob[0]), hex(raw[0x0C00 + raw[L["py"]] * 40 + raw[L["px"]]]))
    elif side and walk:
        pass                                    # (walked past beside it: checked below)
    else:
        bad += 1; print(t, "never touched", walk, d, side, "WRONG")
    if s.v("game") != 1:                        # alive again
        raw[L["game"]] = 1; raw[L["g_timer"]] = 0; raw[L["flash"]] = 0
for w, ok in (("touched %d of %d times" % (hits, NT), hits >= NT * 0.6), ("without any pixel in common: %d" % early, early == 0),
              ("more than 8 frames after the first common pixel: %d (frames: %s)" % (late, sorted(gaps)), late == 0),
              ("the shield takes it, the robot is gone: %d of %d" % (shielded, NT // 6), shielded >= NT // 6 - 1)):
    print("%-90s %s" % (w, "ok" if ok else "WRONG")); bad += not ok
print("all ok" if not bad else "%d WRONG" % bad)
sys.exit(bad)

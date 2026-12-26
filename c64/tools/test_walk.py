r"""test_walk.py: VEZERK 64 in py65, room after room through the base: the
player walks out along a path found on the screen, through a door of the
room picked at random (robots off, no spark).  Checks that each door of the
map can be reached, that leaving starts the room behind that door, that you
come in on the opposite side, and that a room looks the same at each visit.

usage: python tools\test_walk.py [rooms] [outdir]
"""
import os
import random
import sys
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from c64sim import Sim, B  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 12
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(B, "test")
os.makedirs(OUT, exist_ok=True)
SCR = 0x4800
EXITS = {0: [(x, 1) for x in range(18, 22)], 1: [(x, 23) for x in range(18, 22)],
         2: [(0, y) for y in range(11, 14)], 3: [(39, y) for y in range(11, 14)]}
OPP = [1, 0, 3, 2]
DI = [-10, 10, -1, 1]
BIT = {(0, -1): 0, (0, 1): 1, (-1, 0): 2, (1, 0): 3}       # joystick up, down, left, right
NAMES = ["top", "bottom", "left", "right"]
ENT_I = 94

s = Sim()
L, raw = s.L, s.raw
s.run(70)
for _ in range(2):              # fire: the briefing, fire: the entrance room
    s.joy[0] = 0xEF
    s.run(3)
    s.joy[0] = 0xFF
    s.run(30)


def robots_off():
    for i in range(12):
        if s.v("r_on", i):
            raw[SCR + s.v("r_y", i) * 40 + s.v("r_x", i)] = 32
            raw[L["r_on"] + i] = 0
    for i in range(4):
        if s.v("rb_on", i):
            raw[SCR + s.v("rb_y", i) * 40 + s.v("rb_x", i)] = 32
            raw[L["rb_on"] + i] = 0
    raw[L["rb_count"]] = 0


def path_to(side):
    start = (s.v("px"), s.v("py"))
    goal = set(EXITS[side])
    prev = {start: None}
    q = deque([start])
    while q:
        c = q.popleft()
        if c in goal:
            p = []
            while prev[c] is not None:
                p.append(c)
                c = prev[c]
            return p[::-1]
        x, y = c
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if (0 <= n[0] < 40 and 1 <= n[1] <= 23 and n not in prev
                    and raw[SCR + n[1] * 40 + n[0]] == 32):
                prev[n] = c
                q.append(n)
    return None


def walk(p):
    for x, y in p:
        dx, dy = x - s.v("px"), y - s.v("py")
        s.joy[0] = 0xFF & ~(1 << BIT[(dx, dy)])
        for _ in range(30):
            s.run(1)
            if (s.v("px"), s.v("py")) == (x, y) or s.v("game") != 1:
                break
        if s.v("game") != 1:
            break
        if (s.v("px"), s.v("py")) != (x, y):
            s.joy[0] = 0xFF
            return "stuck at %d,%d (wanted %d,%d)" % (s.v("px"), s.v("py"), x, y)
    s.joy[0] = 0xFF
    return None


def layout():
    return bytes(raw[L["WMAP"] + 40:L["WMAP"] + 24 * 40])


rng = random.Random(3)
ok = s.v("game") == 1 and s.v("m_i") == ENT_I
seen = {ENT_I: layout()}
steps = revisits = 0
for k in range(N):
    room, side_in = s.v("m_i"), s.v("entry_side")
    doors = [d for d in range(4) if s.v("m_conn", room) & (1 << d)]
    ahead = [d for d in doors if d != side_in]
    side_out = rng.choice(ahead if ahead else doors)
    robots_off()
    raw[L["room_t"]] = 255
    if k < 4:
        s.render(os.path.join(OUT, "walk_%02d.png" % k))
    p = path_to(side_out)
    if p is None:
        print("room %d: no way from the %s to the %s door" % (room, NAMES[side_in], NAMES[side_out]))
        s.render(os.path.join(OUT, "walk_fail.png"))
        ok = False
        break
    err = walk(p)
    steps += len(p)
    if err or s.v("game") != 3:
        print("room %d: %s, game %d" % (room, err or "not out", s.v("game")))
        s.render(os.path.join(OUT, "walk_fail.png"))
        ok = False
        break
    s.run(40)
    new = s.v("m_i")
    good = (s.v("game") == 1 and new == room + DI[side_out] and s.v("entry_side") == OPP[side_out]
            and s.v("m_x") == new % 10 and s.v("m_y") == new // 10
            and (s.v("px"), s.v("py")) == (s.v("entry_x", OPP[side_out]), s.v("entry_y", OPP[side_out])))
    same = ""
    if new in seen:
        revisits += 1
        same = "same layout" if seen[new] == layout() else "OTHER LAYOUT"
        good &= seen[new] == layout()
    seen[new] = layout()
    print("room %c%d: in from the %-6s out at the %-6s (%2d steps) -> %c%d, in from the %-6s %s %s"
          % (65 + room % 10, room // 10, NAMES[side_in], NAMES[side_out], len(p),
             65 + new % 10, new // 10, NAMES[s.v("entry_side")], same, "ok" if good else "FAILED"))
    ok &= good
    if not good:
        break
print("%d rooms walked through (%d different, %d visits again), %d steps"
      % (k + 1, len(seen), revisits, steps))
print("all ok" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)

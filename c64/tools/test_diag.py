r"""test_diag.py: walking diagonally (player_diag), and the cursor keys.

In the first room the stick is held on each diagonal for a while.
Checks: steps go straight across (column and row change in one step) on
every diagonal; no step lands on a wall; a single direction still walks
straight.

usage: python tools\test_diag.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from c64sim import Sim  # noqa: E402

ok = True
UP, DOWN, LEFT, RIGHT = 1, 2, 4, 8


def check(what, cond):
    global ok
    print("%-66s %s" % (what, "ok" if cond else "FAILED"))
    ok &= bool(cond)
    return cond


s = Sim()
s.run(60)
for _ in range(2):                      # fire: the briefing, the room
    s.joy[0] = 0xEF
    s.run(3)
    s.joy[0] = 0xFF
    s.run(20)
G_PLAY = 1                              # (game: playing)
L, raw, SCR = s.L, s.raw, 0x4800


def robots_off():
    """as test_walk: no robots, no shots, no spark (room_t)"""
    for i in range(12):
        if s.v("r_on", i):
            raw[SCR + s.v("r_y", i) * 40 + s.v("r_x", i)] = 32
            raw[L["r_on"] + i] = 0
    for i in range(4):
        if s.v("rb_on", i):
            raw[SCR + s.v("rb_y", i) * 40 + s.v("rb_x", i)] = 32
            raw[L["rb_on"] + i] = 0
    raw[L["rb_count"]] = 0
    raw[L["room_t"]] = 255


def free(x, y):
    return 0 < x < 39 and 1 < y < 23 and raw[SCR + y * 40 + x] == 32
CH_WALL = None
for line in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "build", "game_data.inc")):
    if line.startswith("CH_WALL ="):
        CH_WALL = int(line.split("=")[1])


KEYS = {DOWN: [(0, 0x80)], RIGHT: [(0, 0x04)], UP: [(0, 0x80), (1, 0x80)],      # cursor keys: left and
        LEFT: [(0, 0x04), (1, 0x80)]}                                           # up with SHIFT


def hold(bits, frames, most=1, keys=False):
    """hold the stick (or the cursor keys): the steps (dx, dy) made (at
    most `most`: walls kill)"""
    robots_off()
    steps = []
    if keys:
        for b, lines in KEYS.items():
            if bits & b:
                for r, m in lines:
                    s.rows[r] &= ~m & 0xFF
    else:
        s.joy[0] = 0xFF & ~bits
    for _ in range(frames):
        x, y = s.v("px"), s.v("py")
        s.run(1)
        if s.v("game") != G_PLAY:
            break
        nx, ny = s.v("px"), s.v("py")
        if (nx, ny) != (x, y):
            steps.append((nx - x, ny - y))
            if len(steps) >= most:
                break
    s.joy[0] = 0xFF
    s.rows[0] = s.rows[1] = 0xFF
    s.run(5)
    return steps


start = (s.v("px"), s.v("py"))
diag = {}
for bits, want in ((UP | RIGHT, (1, -1)), (DOWN | RIGHT, (1, 1)),
                   (DOWN | LEFT, (-1, 1)), (UP | LEFT, (-1, -1))):
    robots_off()
    x, y = s.v("px"), s.v("py")
    can = free(x + want[0], y + want[1]) and (free(x + want[0], y) or free(x, y + want[1]))
    st = hold(bits, 40, 2 if can else 1)
    diag[want] = sum(1 for d in st if d == want)
    bad = [d for d in st if abs(d[0]) + abs(d[1]) not in (1, 2)]
    first = st[0] if st else None
    check("stick %s from (%d,%d): first step %s (across possible: %s), %d across, odd %s"
          % (want, x, y, first, can, diag[want], bad),
          (first == want if can else first != want) and not bad)
robots_off()
x, y = s.v("px"), s.v("py")
st = hold(RIGHT, 30, 2 if free(x + 1, y) and free(x + 2, y) else 0)
check("right alone: straight steps %s" % st[:6], all(d == (1, 0) for d in st))
for bits, want in ((DOWN | RIGHT, (1, 1)), (UP | LEFT, (-1, -1))):    # the cursor keys
    robots_off()
    x, y = s.v("px"), s.v("py")
    can = free(x + want[0], y + want[1]) and (free(x + want[0], y) or free(x, y + want[1]))
    st = hold(bits, 40, 1, keys=True)
    first = st[0] if st else None
    check("cursor keys %s from (%d,%d): first step %s (across possible: %s)" % (want, x, y, first, can),
          first is not None and (first == want if can else first != want))
for bits, want in ((LEFT, (-1, 0)), (RIGHT, (1, 0)), (UP, (0, -1)), (DOWN, (0, 1))):
    robots_off()
    x, y = s.v("px"), s.v("py")
    if not free(x + want[0], y + want[1]):
        continue
    st = hold(bits, 40, 1, keys=True)
    check("cursor key %s from (%d,%d): step %s" % (want, x, y, st), st == [want])
row = s.v("py")
x = s.v("px")
c = s.raw[0x4800 + row * 40 + x]
check("the player stands on its own cell (char %d), still playing (game %d)" % (c, s.v("game")),
      s.v("game") == G_PLAY)
print("all ok" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)

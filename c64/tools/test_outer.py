r"""test_outer.py [seed]: VEZERK 64 in py65: the laser at the outer walls: a new door
only at the place of doors, on both sides, for good; not at the edge of the
base, not through the red door; the gun and the counter pulse."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from c64sim import Sim, B, consts  # noqa: E402

C = consts()
SCR, G_PLAY, G_EXIT = 0x4800, 1, 3
DX, DY, DI = (0, 0, -1, 1), (-1, 1, 0, 0), (-10, 10, -1, 1)
JOY = (0xFE, 0xFD, 0xFB, 0xF7)
PLACE = ([(x, 1) for x in range(18, 22)], [(x, 23) for x in range(18, 22)],
         [(0, y) for y in range(11, 14)], [(39, y) for y in range(11, 14)])
s = Sim()
L, raw = s.L, s.raw
ok = True


def check(what, cond):
    global ok
    print("%-72s %s" % (what, "ok" if cond else "FAILED"))
    ok &= bool(cond)


def fire():
    s.joy[0] = 0xEF
    s.run(3)
    s.joy[0] = 0xFF
    s.run(5)


def wmap(x, y):
    return raw[L["WMAP"] + y * 40 + x]


def quiet():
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


def enter(room, side):
    raw[L["m_i"]], raw[L["m_x"]], raw[L["m_y"]] = room, room % 10, room // 10
    raw[L["entry_side"]] = side
    raw[L["game"]], raw[L["g_timer"]] = G_EXIT, 1
    s.run(30)
    quiet()


def shoot(d, x, y):
    """you at (x, y), a laser shot in direction d"""
    raw[SCR + s.v("py") * 40 + s.v("px")] = 32
    raw[L["px"]], raw[L["py"]], raw[L["pdir"]], raw[L["pcool"]] = x, y, d, 0
    raw[SCR + y * 40 + x] = C["CH_PR0"]
    raw[L["laser"]] = 0x50
    s.joy[0] = 0xEF
    s.run(2)
    s.joy[0] = 0xFF
    s.run(45)


def border():
    return [wmap(x, y) for y in (1, 23) for x in range(40)] + [wmap(x, y) for x in (0, 39) for y in range(1, 24)]


s.run(70)
seed = int(sys.argv[1]) if len(sys.argv) > 1 else 4660
raw[0x12], raw[0x13] = seed & 255, seed >> 8
fire()
s.run(5)
fire()
s.run(30)
quiet()
for d in range(4):
    # a room in the middle of the base without a door that way
    room = next(r for r in range(11, 89) if 1 <= r % 10 <= 8 and not raw[L["m_conn"] + r] & 1 << d)
    enter(room, d)
    nb = room + DI[d]
    before, c0 = border(), [raw[L["m_conn"] + i] for i in range(100)]
    tx, ty = PLACE[d][0]
    # one cell beside the place: the wall holds
    bx, by = (tx - 1, ty) if d < 2 else (tx, ty - 1)
    shoot(d, bx - 2 * DX[d], by - 2 * DY[d])
    held = border() == before and [raw[L["m_conn"] + i] for i in range(100)] == c0
    check("direction %d, beside the place: the wall holds" % d, held and s.v("game") == G_PLAY)
    fx, fy = PLACE[d][-1]
    shoot(d, fx - 2 * DX[d], fy - 2 * DY[d])
    check("   at the place: a new door, free, on the map from both sides",
          all(wmap(*p) == 0 and raw[SCR + p[1] * 40 + p[0]] == 32 for p in PLACE[d])
          and raw[L["m_conn"] + room] == c0[room] | 1 << d
          and raw[L["m_conn"] + nb] == c0[nb] | 1 << (d ^ 1)
          and sum(a != b for a, b in zip(before, border())) == len(PLACE[d]))
    if d == 0:
        s.render(os.path.join(B, "test", "outer.png"))
    s.joy[0] = JOY[d]
    s.run(24)
    s.joy[0] = 0xFF
    s.run(40)
    quiet()
    check("   out through it: room %d, its door open too" % nb, s.v("game") == G_PLAY
          and s.v("m_i") == nb and all(wmap(*p) == 0 for p in PLACE[d ^ 1]))
    enter(room, d)
    check("   back later: still there", all(wmap(*p) == 0 for p in PLACE[d]))
for d, room in ((0, 4), (1, 96), (2, 30), (3, 39), (1, 94)):
    enter(room, d ^ 1)
    before, c0 = border(), [raw[L["m_conn"] + i] for i in range(100)]
    x, y = PLACE[d][1]
    shoot(d, x - 2 * DX[d], y - 2 * DY[d])
    check("room %d, direction %d: %s" % (room, d, "the red door holds" if room == 94 else "the edge of the base holds"),
          border() == before and [raw[L["m_conn"] + i] for i in range(100)] == c0)
s.run(20)


def look():
    """the gun red?, the counter's colour, over 32 frames"""
    r = set()
    for _ in range(32):
        s.run(1)
        r.add((s.v("lg_now"), raw[0xD800 + 30] & 15))
    return r


check("with laser shots: gun and counter pulse %s" % sorted(look()), look() == {(0, C.get("COL_LASER", 10)), (8, 1)}
      or {a for a, b in look()} == {0, 8} and len(look()) == 2)
s.render(os.path.join(B, "test", "gun_on.png"))
raw[L["laser"]] = 0
s.run(3)
check("without: the plain gun", {a for a, b in look()} == {0}
      and bytes(raw[0x4C00:0x4C00 + 46 * 64]) == open(os.path.join(B, "sprites.bin"), "rb").read())
print("all ok" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)

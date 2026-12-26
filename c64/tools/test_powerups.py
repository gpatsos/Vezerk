r"""test_powerups.py: VEZERK 64 in py65: the power-ups EMP, shield and time capsule.

- the briefing page: the 8 power-ups in two rows, their lines;
- the base: 3 EMP, 2 shields, 2 time capsules on the map;
- EMP (walked onto): the robots grey, standing still, their eyes too, the
  robot shots gone; blinking at the end, then they walk again;
- the shield: in the status row, you cyan; a robot's shot: you live, the
  shield gone, you blink and are safe a moment; a robot you walk into
  with the shield is fried (its points); the spark: you live, it is gone;
- the time capsule before the alarm: kept, 20 s more when the countdown
  starts; after the alarm: 20 s more at once;
- without the shield a shot kills.

usage: python tools\test_powerups.py [outdir]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from c64sim import Sim, B, ROOT, consts  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(B, "test")
os.makedirs(OUT, exist_ok=True)
SCR, ATR, CHARSET = 0x4800, 0xD800, 0x4000
C = consts()
C.update(consts(os.path.join(ROOT, "vezerk64.s")))
G_PLAY, G_DYING, G_BRIEF = 1, 2, 6
SPR_BASE = 0xC00 // 64
DX, DY = (0, 0, -1, 1), (-1, 1, 0, 0)
JOY = (0xFE, 0xFD, 0xFB, 0xF7)                  # up, down, left, right
s = Sim()
L, raw = s.L, s.raw
ok = True


def check(what, cond):
    global ok
    print("%-66s %s" % (what, "ok" if cond else "FAILED"))
    ok &= bool(cond)
    return cond


def shot(name):
    s.render(os.path.join(OUT, name))


def fire(n=3):
    s.joy[0] = 0xEF
    s.run(n)
    s.joy[0] = 0xFF
    s.run(5)


def scr(x, y):
    return raw[SCR + y * 40 + x]


def atr(x, y):
    return raw[ATR + y * 40 + x] & 0x0F


def secs():
    return s.v("esc_m") * 60 + (s.v("esc_s") >> 4) * 10 + (s.v("esc_s") & 15)


def call(name, a=None, x=None):
    """a routine, then the game runs on where it was"""
    cpu = (s.m.pc, s.m.a, s.m.x, s.m.y, s.m.p)
    if a is not None:
        s.m.a = a
    if x is not None:
        s.m.x = x
    s.call(name)
    s.m.pc, s.m.a, s.m.x, s.m.y, s.m.p = cpu


def robots():
    return [i for i in range(12) if s.v("r_on", i)]


def clear_robots():
    for i in robots():
        raw[SCR + s.v("r_y", i) * 40 + s.v("r_x", i)] = 32
        raw[L["r_on"] + i] = 0


def free_dir(n=1):
    """a direction from you with n free cells, not on the border"""
    px, py = s.v("px"), s.v("py")
    for d in range(4):
        cells = [(px + DX[d] * k, py + DY[d] * k) for k in range(1, n + 1)]
        if all(2 <= y <= 22 and 1 <= x <= 38 and scr(x, y) == 32 for x, y in cells):
            return d
    return None


def take(it, ch):
    """power-up it (its char ch) next to you, you walk onto it"""
    d = free_dir()
    x, y = s.v("px") + DX[d], s.v("py") + DY[d]
    raw[L["m_item"] + s.v("m_i")] = it
    raw[L["it_type"]] = it
    raw[SCR + y * 40 + x] = ch
    s.joy[0] = JOY[d]
    for _ in range(12):
        s.run(1)
        if (s.v("px"), s.v("py")) == (x, y):
            break
    s.joy[0] = 0xFF
    s.run(2)
    return (s.v("px"), s.v("py")) == (x, y) and s.v("m_item", s.v("m_i")) == 0


def shoot_at_you(dist=3):
    """a robot's shot on its way to you, from dist cells (a free line)"""
    d = free_dir(dist)
    px, py = s.v("px"), s.v("py")
    bx, by = px + DX[d] * dist, py + DY[d] * dist
    for b in range(4):
        raw[L["rb_on"] + b] = 0
    raw[L["rb_on"]], raw[L["rb_x"]], raw[L["rb_y"]], raw[L["rb_d"]] = 1, bx, by, d ^ 1
    raw[L["rb_count"]] = 1
    raw[SCR + by * 40 + bx] = C["CH_RB"]
    for _ in range(60):
        s.run(1)
        if not s.v("rb_on") or s.v("game") != G_PLAY:
            break
    s.run(1)


# ---------------------------------------------------------------- the briefing
s.run(60)
fire()
check("the briefing (game %d)" % s.v("game"), s.v("game") == G_BRIEF)
icons = [(3, 11, "CH_IBON"), (13, 11, "CH_ILAS"), (23, 11, "CH_ILIFE"), (32, 11, "CH_IMAP"),
         (3, 13, "CH_IEMP"), (13, 13, "CH_ISHLD"), (23, 13, "CH_ITIME"), (32, 13, "CH_IGUN")]
check("the power-ups in two rows, with their names",
      all(scr(x, y) == C[k] for x, y, k in icons) and "EMP" in s.text(13)
      and "SHIELD" in s.text(13) and "TIME" in s.text(13) and "LASER" in s.text(11))
check("their lines: EMP, shield, time; PRESS FIRE at the bottom",
      "EMP FREEZES" in s.text(17) and "SHIELD TAKES" in s.text(18)
      and "20 SECONDS" in s.text(19) and "PRESS FIRE" in s.text(23))
shot("brief_powerups.png")
items = [s.v("m_item", i) for i in range(100)]
check("the base: %d EMP, %d shields, %d time capsules" % (
    items.count(C["IT_EMP"]), items.count(C["IT_SHIELD"]), items.count(C["IT_TIME"])),
    (items.count(C["IT_EMP"]), items.count(C["IT_SHIELD"]), items.count(C["IT_TIME"])) == (3, 2, 2))
fire()
s.run(30)
check("the game, the entrance room (%d robots)" % len(robots()), s.v("game") == G_PLAY and robots())

# ---------------------------------------------------------------- EMP
d = free_dir(4)
px, py = s.v("px"), s.v("py")
bx, by = px + DX[d] * 4, py + DY[d] * 4         # a robot's shot in the air (away)
raw[L["rb_on"]], raw[L["rb_x"]], raw[L["rb_y"]], raw[L["rb_d"]] = 1, bx, by, d
raw[L["rb_count"]] = 1
raw[L["rb_tick"]] = 120                         # (it waits)
raw[SCR + by * 40 + bx] = C["CH_RB"]
check("walked onto the EMP", take(C["IT_EMP"], C["CH_IEMP"]))
act = robots()
pos0 = [(s.v("r_x", i), s.v("r_y", i)) for i in act]
check("EMP: the robots grey, the shot gone, the message (%r)" % s.text(24).strip(),
      all(atr(x, y) == C["COL_FROZEN"] for x, y in pos0) and not s.v("rb_on")
      and s.v("rb_count") == 0 and scr(bx, by) != C["CH_RB"] and "EMP" in s.text(24))
shot("emp.png")
s.run(2)                                        # (the eye: bits 1, 2 of the picture)
glyph0 = [s.v("s_p", i) - SPR_BASE & 6 for i in act]
s.run(250)
check("5 s later: none moved, eyes still (emp_t %d)" % s.v("emp_t"),
      [(s.v("r_x", i), s.v("r_y", i)) for i in act] == pos0 and s.v("emp_t") > 0
      and [s.v("s_p", i) - SPR_BASE & 6 for i in act] == glyph0 == [6] * len(act))
cols = set()
while s.v("emp_t") and s.v("game") == G_PLAY:
    if s.v("emp_t") < C["EMP_WARN"]:
        cols.add(atr(*pos0[0]))
    s.run(1)
check("the end: blinking %s, then their own colours" % sorted("$%02X" % c for c in cols),
      C["COL_FROZEN"] in cols and len(cols) == 2 and all(
          atr(x, y) == s.v("rk_color", s.v("r_k", i)) for (x, y), i in zip(pos0, act)))
moved = False
for _ in range(300):
    s.run(1)
    if [(s.v("r_x", i), s.v("r_y", i)) for i in act if s.v("r_on", i)] != \
            [p for p, i in zip(pos0, act) if s.v("r_on", i)]:
        moved = True
        break
check("they walk again", moved)

# ---------------------------------------------------------------- the shield
clear_robots()
check("walked onto the shield", take(C["IT_SHIELD"], C["CH_ISHLD"]))
check("shield: on (%r), in the status row, you cyan" % s.text(24).strip(),
      s.v("shield") == 1 and scr(33, 0) == C["CH_ISHLD"] and atr(33, 0) == C["COL_SHIELD"]
      and atr(s.v("px"), s.v("py")) == C["COL_SHIELD"] and "SHIELD" in s.text(24))
seen = set()
for _ in range(20):
    s.run(1)
    f, b = s.v("sm_front"), 8 * s.v("sm_front")
    x = s.v("i_x", b) + 256 * (s.v("i_mx", f) & 1)
    seen.add((x - s.v("d_xl", 12) - 256 * s.v("d_xh", 12), s.v("i_y", b) - s.v("d_y", 12),
              42 <= s.v("i_p", b) - SPR_BASE < 46, s.v("i_c", b) & 15))
check("the ring around you, in place, two colours", seen == {(-4, -3, True, 3), (-4, -3, True, 14)})
shot("shield.png")
shoot_at_you()
check("a shot: you live, the shield gone (%r)" % s.text(24).strip(),
      s.v("game") == G_PLAY and s.v("shield") == 0 and s.v("inv_t") > 0
      and scr(33, 0) == 32 and "SHIELD TOOK" in s.text(24))
seen = set()
for _ in range(16):
    seen.add(atr(s.v("px"), s.v("py")))
    s.run(1)
check("you blink (colours %s)" % sorted("$%02X" % c for c in seen),
      C["COL_FLASH"] in seen and C["COL_PLAYER"] in seen)
shoot_at_you(2)
check("no ring any more", s.v("i_p", 8 * s.v("sm_front")) - SPR_BASE < 38)
check("a shot in the safe moment: you live", s.v("game") == G_PLAY)
for _ in range(100):
    s.run(1)
    if not s.v("inv_t"):
        break
check("then you have your own colour again", atr(s.v("px"), s.v("py")) == C["COL_PLAYER"])

check("walked onto another shield", take(C["IT_SHIELD"], C["CH_ISHLD"]))
d = free_dir()
rx, ry = s.v("px") + DX[d], s.v("py") + DY[d]   # a hunter next to you
raw[L["r_on"]], raw[L["r_x"]], raw[L["r_y"]], raw[L["r_k"]], raw[L["r_t"]] = 1, rx, ry, 2, 250
raw[SCR + ry * 40 + rx] = C["CH_ROBOT"] + 2
raw[L["robots_left"]] = 1
raw[L["bonus_done"]] = 1
sc0 = int("%02X%02X%02X" % (s.v("score", 2), s.v("score", 1), s.v("score")))
s.joy[0] = JOY[d]
s.run(7)
s.joy[0] = 0xFF
s.run(2)
sc1 = int("%02X%02X%02X" % (s.v("score", 2), s.v("score", 1), s.v("score")))
check("walked into a robot: it is fried (+%d), you live, the shield gone" % (sc1 - sc0),
      s.v("game") == G_PLAY and not s.v("r_on") and sc1 - sc0 == 200 and s.v("shield") == 0)
for _ in range(100):
    s.run(1)
    if not s.v("inv_t"):
        break

check("walked onto a third shield", take(C["IT_SHIELD"], C["CH_ISHLD"]))
clear_robots()
raw[L["room_t"]] = 1                            # the spark now
raw[L["room_pre"]] = 1
s.run(3)
check("the spark is out", s.v("sk_on") == 1)
for _ in range(900):
    s.run(1)
    if not s.v("sk_on") or s.v("game") != G_PLAY:
        break
p = (s.v("px"), s.v("py"))
check("the spark hits you: you live, it is gone, a new one later (room_t %d)" % s.v("room_t"),
      s.v("game") == G_PLAY and not s.v("sk_on") and s.v("shield") == 0 and s.v("room_t") > 50
      and scr(*p) in range(C["CH_PR0"], C["CH_PD1"] + 1)
      and not any(raw[SCR + i] == C["CH_SPARK"] for i in range(40, 24 * 40)))
shot("shield_spark.png")
for _ in range(100):
    s.run(1)
    if not s.v("inv_t"):
        break

# ---------------------------------------------------------------- the time capsule
check("walked onto a time capsule (before the alarm)", take(C["IT_TIME"], C["CH_ITIME"]))
check("kept for the countdown (t_bank %d, %r)" % (s.v("t_bank"), s.text(24).strip()),
      s.v("t_bank") == 1 and s.v("alert") == 0 and "+20 SECONDS" in s.text(24))
dist = s.v("m_dist", s.v("m_i"))
want = 30
for _ in range(dist):
    if want >= 9 * 60:
        break
    want += 15
want = min(want + 20, 9 * 60 + 59)
call("term_touch")
check("the alarm: the countdown %d:%02d (%d s with the capsule)" % (want // 60, want % 60, want),
      s.v("alert") == 1 and secs() == want and s.v("t_bank") == 0)
s.run(2)
t0 = secs()
check("walked onto a time capsule (after the alarm)", take(C["IT_TIME"], C["CH_ITIME"]))
t1 = secs()
check("20 seconds more at once (%d -> %d), in the status row (%r)" % (t0, t1, s.text(0)[23:27]),
      19 <= t1 - t0 <= 20 and s.text(0)[23:27] == "%d:%02d" % (t1 // 60, t1 % 60))
shot("time_capsule.png")

# ---------------------------------------------------------------- no shield
clear_robots()
shoot_at_you()
check("without the shield a shot kills (game %d)" % s.v("game"), s.v("game") == G_DYING)
print("all ok" if ok else "SOME FAILED")

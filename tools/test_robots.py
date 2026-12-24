r"""test_robots.py: VEZERK in py65: the robot kinds (KINDS in gen_vezerk.py).

- the title: the robot row (the kinds and their points) fades in, one
  robot after the other, each up to its colour;
- a room: every robot drawn in the char and colour of its kind;
- the mix of the kinds by level (pick_kind, lv_mix);
- how often each kind shoots when in line with you, its pace (robot_act);
- the points for each kind (kill_robot).

usage: python tools\test_robots.py [outdir]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vzsim import Sim, B, consts  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(B, "test")
os.makedirs(OUT, exist_ok=True)
SCR, ATR = 0x0C00, 0x0800
C = consts()
CH_ROBOT, NK = C["CH_ROBOT"], C["NKIND"]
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


def tab(name, n=NK):
    return [s.v(name, i) for i in range(n)]


def bcd(v):
    return (v >> 4) * 10 + (v & 15)


def score():
    return int("%02X%02X%02X" % (s.v("score", 2), s.v("score", 1), s.v("score")))


color, t0, tx = tab("rk_color"), tab("rk_t0"), tab("rk_tx")
fire, cool, dper = tab("rk_fire"), tab("rk_cool"), [d - 256 if d > 127 else d for d in tab("rk_dper")]
pts = [bcd(s.v("rk_p100", k)) * 100 + bcd(s.v("rk_p1", k)) for k in range(NK)]
print("kinds: points %s, colours %s" % (pts, ["$%02X" % c for c in color]))


def fade(k, clock):
    """the colour rk_reveal gives kind k at title frame clock"""
    d = clock - t0[k]
    if d < 0 or d // 4 == 0:
        return 0
    lum = (min(d // 4, 8) - 1) * 16
    return min(lum, color[k] & 0x70) | (color[k] & 0x0F)


# ---------------------------------------------------------------- the title
for _ in range(400):
    s.run(1)
    if s.v("game") == 0 and 0 < s.v("rk_clock") < 5:
        break
row = next((y for y in range(25) if all(
    raw[SCR + y * 40 + tx[k]] == CH_ROBOT + k for k in range(NK))), None)
check("the title: the robot row (chars %d.. at %s)" % (CH_ROBOT, tx), row is not None)
txt = s.text(row)
check("their points: %s" % " ".join(txt[x + 2:x + 5].strip() for x in tx),
      all(txt[x + 2:x + 5].strip() == str(p) for x, p in zip(tx, pts)))
bad, seen = [], {}
while s.v("rk_clock") < 255:
    c = s.v("rk_clock")
    for k in range(NK):
        cells = [raw[ATR + row * 40 + tx[k] + i] for i in (0, 2, 3, 4)]
        if any(v != fade(k, c) for v in cells):
            bad.append((c, k, cells, fade(k, c)))
        seen.setdefault(k, set()).add(cells[0])
    if c == 75:
        shot("title_robots_fading.png")
    s.run(1)
check("fade in: every frame as rk_reveal should (%d wrong)" % len(bad), not bad)
if bad:
    print("   first wrong:", bad[:3])
order = [min(c for c in range(256) if fade(k, c)) for k in range(NK)]
check("one after the other (lit from frame %s)" % order, order == sorted(order) and
      len(set(order)) == NK and all(len(seen[k]) >= 4 for k in range(NK)))
check("at the end: each in its colour", all(
    raw[ATR + row * 40 + tx[k]] == color[k] for k in range(NK)))
shot("title_robots.png")

# ---------------------------------------------------------------- F: the font
CHARSET = 0xC000
BOLD = bytes(raw[L["charset"]:L["charset"] + 512])
THIN = bytes(raw[L["font_thin"]:L["font_thin"] + 512])


def font_now(sim):
    return bytes(sim.raw[CHARSET:CHARSET + 512])


def press_f(sim):
    sim.rows[2] = 0xDF                          # F: keyboard row 2, bit 5
    sim.run(3)
    sim.rows[2] = 0xFF
    sim.run(3)


check("the font at the start: bold", font_now(s) == BOLD and BOLD != THIN)
QUIET = [y for y in range(24) if y != 20]     # (20: PRESS FIRE blinks, 24: the robot)
before = [s.text(y) for y in QUIET]
press_f(s)
check("F on the title: the thin font", font_now(s) == THIN and s.v("font_sel") == 1)
shot("title_thin.png")
press_f(s)
check("F again: bold again", font_now(s) == BOLD and s.v("font_sel") == 0)
check("nothing on the screen about it (the title as before)",
      [s.text(y) for y in QUIET] == before)

# ---------------------------------------------------------------- a room
s.joy[0] = 0xBF                 # fire: the briefing, fire: the entrance room
s.run(3)
s.joy[0] = 0xFF
s.run(10)
s.joy[0] = 0xBF
s.run(3)
s.joy[0] = 0xFF
s.run(30)
check("the game, the entrance room (level %d)" % s.v("level"), s.v("game") == 1)
act = [i for i in range(C.get("MAXR", 12)) if s.v("r_on", i)]
cells = [(raw[SCR + s.v("r_y", i) * 40 + s.v("r_x", i)], raw[ATR + s.v("r_y", i) * 40 + s.v("r_x", i)],
          s.v("r_k", i)) for i in act]
check("%d robots, each in its kind's char and colour (kinds %s)" % (len(act), [c[2] for c in cells]),
      act and all(k < NK and ch == CH_ROBOT + k and co == color[k] for ch, co, k in cells))
for n, i in enumerate(act):     # the picture: all the kinds in the room
    k = n % NK
    raw[L["r_k"] + i] = k
    raw[SCR + s.v("r_y", i) * 40 + s.v("r_x", i)] = CH_ROBOT + k
    raw[ATR + s.v("r_y", i) * 40 + s.v("r_x", i)] = color[k]
s.run(2)
shot("room_kinds.png")

# from here routines are called directly (no frames run any more)
# ---------------------------------------------------------------- the mix
thr = tab("lv_mix", 27)
for lv in (0, 4, 8):
    raw[L["level"]] = lv
    n = 2000
    cnt = [0] * NK
    for _ in range(n):
        s.call("pick_kind")
        cnt[s.m.a] += 1
    t = [0] + thr[lv * 3:lv * 3 + 3] + [128]
    want = [(t[k + 1] - t[k]) / 128 for k in range(NK)]
    got = [c / n for c in cnt]
    check("level %d: the mix %s (wanted %s)" % (lv, " ".join("%.0f%%" % (g * 100) for g in got),
                                                " ".join("%.0f%%" % (w * 100) for w in want)),
          all(abs(g - w) < 0.04 and (w > 0 or g == 0) for g, w in zip(got, want)))

# ---------------------------------------------------------------- shooting, pace
raw[L["level"]] = 8
raw[L["rob_shots"]] = 4
rp = s.v("rob_period")
px, py = s.v("px"), s.v("py")
rx = px + 3 if px < 30 else px - 3
for i in range(12):
    raw[L["r_on"] + i] = 0


def trial(k, cool0):
    """robot 0 of kind k, 3 cells from you in your row: robot_act once"""
    for x in range(min(px, rx), max(px, rx) + 1):
        if x != px:
            raw[SCR + py * 40 + x] = 32
    for b in range(4):
        raw[L["rb_on"] + b] = 0
    raw[L["rb_count"]] = 0
    raw[L["r_on"]], raw[L["r_x"]], raw[L["r_y"]], raw[L["r_k"]] = 1, rx, py, k
    raw[L["r_cool"]] = cool0
    raw[SCR + py * 40 + rx] = CH_ROBOT + k
    raw[L["cur_r"]] = 0
    s.m.x = 0
    s.call("robot_act")
    return s.v("r_cool"), s.v("r_t")


rates, paces = [], []
for k in range(NK):
    n, fired, tt, wrong_cool = 300, 0, [], 0
    for _ in range(n):
        c, t = trial(k, 0)
        fired += c != 0
        wrong_cool += c not in (0, cool[k])
        tt.append(t)
    lo = max(6, rp + dper[k])
    rates.append(fired / n)
    paces.append((min(tt), max(tt)))
    check("kind %d: shoots %3.0f%% (aim %d/256), then waits %d, %d..%d frames a step" % (
        k, fired / n * 100, fire[k], cool[k], min(tt), max(tt)),
        abs(fired / n - fire[k] / 256) < 0.08 and (fire[k] or not fired) and not wrong_cool
        and min(tt) >= lo and max(tt) <= lo + 7)
check("the harder the kind, the more it shoots and the faster it walks",
      rates == sorted(rates) and [p[0] for p in paces] == sorted([p[0] for p in paces], reverse=True))

# ---------------------------------------------------------------- points
raw[L["bonus_done"]] = 1
gains = []
for k in range(NK):
    raw[L["robots_left"]] = 5
    raw[L["r_on"]], raw[L["r_x"]], raw[L["r_y"]], raw[L["r_k"]] = 1, rx, py, k
    raw[L["score"]] = raw[L["score"] + 1] = raw[L["score"] + 2] = 0
    s.m.a, s.m.x = 1, 0
    s.call("kill_robot")
    gains.append(score())
check("shot: the points of each kind %s" % gains, gains == pts)
raw[L["robots_left"]] = 5
raw[L["r_on"]], raw[L["r_k"]] = 1, 3
raw[L["score"]] = raw[L["score"] + 1] = raw[L["score"] + 2] = 0
s.m.a, s.m.x = 0, 0
s.call("kill_robot")
check("killed by a spark or a robot's shot: no points", score() == 0 and s.v("r_on") == 0)

# ---------------------------------------------------------------- the font in the game
s2 = Sim()                                      # a new start: thin, then play
s2.run(60)
press_f(s2)
for _ in range(2):                              # fire: the briefing, the room
    s2.joy[0] = 0xBF
    s2.run(3)
    s2.joy[0] = 0xFF
    s2.run(15)
s2.run(20)
check("thin chosen on the title: still thin in the game (game %d)" % s2.v("game"),
      s2.v("game") == 1 and font_now(s2) == THIN)
s2.render(os.path.join(OUT, "room_thin.png"))
print("all ok" if ok else "SOME FAILED")

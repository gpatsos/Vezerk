r"""test_robots.py: VEZERK 64 in py65: the robot kinds (KINDS in gen_game.py).

- the title: the robot row: the kinds, their points and colours;
- a room: every robot drawn in the char and colour of its kind,
  its sprite there too;
- the mix of the kinds by level (pick_kind, lv_mix);
- how often each kind shoots when in line with you, its pace (robot_act);
- the points for each kind (kill_robot).

usage: python tools\test_robots.py [outdir]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from c64sim import Sim, B, consts  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(B, "test")
os.makedirs(OUT, exist_ok=True)
SCR, ATR = 0x4800, 0xD800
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


color, tx = tab("rk_color"), tab("rk_tx")
fire, cool, dper = tab("rk_fire"), tab("rk_cool"), [d - 256 if d > 127 else d for d in tab("rk_dper")]
pts = [bcd(s.v("rk_p100", k)) * 100 + bcd(s.v("rk_p1", k)) for k in range(NK)]
print("kinds: points %s, colours %s" % (pts, ["$%02X" % c for c in color]))


# ---------------------------------------------------------------- the title
s.run(190)                          # (the kinds fade in one after the other)
row = next((y for y in range(25) if all(
    raw[SCR + y * 40 + tx[k]] == C["CH_BOT"] + k for k in range(NK))), None)
check("the title: the robot row at %s" % tx, row is not None)
txt = s.text(row)
check("their points: %s" % " ".join(txt[x + 2:x + 5].strip() for x in tx),
      all(txt[x + 2:x + 5].strip() == str(p) for x, p in zip(tx, pts)))
check("each in its colour", all(raw[ATR + row * 40 + tx[k]] == color[k] for k in range(NK)))
shot("title.png")


def sprites_ok():
    """every robot (at most 7 side by side) has its sprite: near its cell, picture and colour of its kind"""
    spr, bad = s.sprites(), []
    for i in range(12):
        if s.v("r_on", i):
            x, y, k = s.v("r_x", i) * 8 - 3, s.v("r_y", i) * 8 - 3, s.v("r_k", i)
            if not any(abs(sx - x) <= 9 and abs(sy - y) <= 9 and (p - 48) // 8 == k and c == color[k] and mc
                       for sx, sy, p, c, mc in spr):
                bad.append((i, x, y, k))
    return bad


# ---------------------------------------------------------------- a room
s.joy[0] = 0xEF                 # fire: the briefing, fire: the entrance room
s.run(3)
s.joy[0] = 0xFF
s.run(10)
s.joy[0] = 0xEF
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
check("their sprites: place, picture, colour (wrong: %s)" % sprites_ok(), not sprites_ok())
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

print("all ok" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)

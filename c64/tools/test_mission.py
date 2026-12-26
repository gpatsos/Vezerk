r"""test_mission.py: VEZERK 64 in py65: the mission on the 10 x 10 map.
The player walks (robots taken away) along the shortest way to the terminal,
steals the data, walks back and out through the outside door; then the time
bonus and the next mission.  Then: power-ups, the laser (hole in a wall, a
robot in the way), the map screen, the red door, the base exploding.

usage: python tools\test_mission.py walk|items [outdir] [seed]   (two halves, to run side by side)
seed: another base; 4660: 18 rooms to the terminal, 39058: 20, none: 42 (3 minutes)
"""
import os
import sys
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from c64sim import Sim, B, consts  # noqa: E402

PART = sys.argv[1] if len(sys.argv) > 1 else "walk"
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(B, "test")
os.makedirs(OUT, exist_ok=True)
SCR, ATR = 0x4800, 0xD800
EXITS = {0: [(x, 1) for x in range(18, 22)], 1: [(x, 23) for x in range(18, 22)],
         2: [(0, y) for y in range(11, 14)], 3: [(39, y) for y in range(11, 14)]}
OPP = [1, 0, 3, 2]
DI = [-10, 10, -1, 1]
JOY = {0: 0xFE, 1: 0xFD, 2: 0xFB, 3: 0xF7}                  # up, down, left, right
STEP = {(0, -1): 0, (0, 1): 1, (-1, 0): 2, (1, 0): 3}
G_PLAY, G_DYING, G_EXIT, G_OVER, G_MAP, G_BRIEF, G_WIN = 1, 2, 3, 4, 5, 6, 7
ENT_I = 94
C = consts()
CH_PR0, CH_ROBOT, CH_LZH, CH_LZV, CH_TERM0, CH_TERM1 = (
    C[k] for k in ("CH_PR0", "CH_ROBOT", "CH_LZH", "CH_LZV", "CH_TERM0", "CH_TERM1"))

s = Sim()
L, raw = s.L, s.raw
ok = True


def check(what, cond):
    global ok
    print("%-62s %s" % (what, "ok" if cond else "FAILED"), flush=True)
    ok &= bool(cond)
    return cond


def shot(name):
    s.render(os.path.join(OUT, name))


def fire(n=3):
    s.joy[0] = 0xEF
    s.run(n)
    s.joy[0] = 0xFF
    s.run(5)


def key_m():
    s.rows[4] = 0xEF
    s.run(3)
    s.rows[4] = 0xFF
    s.run(5)


def arr(name, n=100):
    return [raw[L[name] + i] for i in range(n)]


def wmap(y, x):
    return raw[L["WMAP"] + y * 40 + x]


def scr(x, y):
    return raw[SCR + y * 40 + x]


def bcd(v):
    return (v >> 4) * 10 + (v & 15)


def esc_secs():
    return 60 * s.v("esc_m") + bcd(s.v("esc_s"))


def quiet_room():
    """no robots, no robot shots, no spark for a while"""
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


def path_to(goals):
    start = (s.v("px"), s.v("py"))
    goals = set(goals)
    prev = {start: None}
    q = deque([start])
    while q:
        c = q.popleft()
        if c in goals:
            p = []
            while prev[c] is not None:
                p.append(c)
                c = prev[c]
            return p[::-1]
        x, y = c
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= n[0] < 40 and 1 <= n[1] <= 23 and n not in prev and scr(*n) == 32:
                prev[n] = c
                q.append(n)
    return None


def walk(p):
    for x, y in p:
        dx, dy = x - s.v("px"), y - s.v("py")
        s.joy[0] = JOY[STEP[(dx, dy)]]
        for _ in range(30):
            s.run(1)
            if (s.v("px"), s.v("py")) == (x, y) or s.v("game") != G_PLAY:
                break
        if s.v("game") != G_PLAY:
            break
        if (s.v("px"), s.v("py")) != (x, y):
            s.joy[0] = 0xFF
            return "stuck at %d,%d (wanted %d,%d)" % (s.v("px"), s.v("py"), x, y)
    s.joy[0] = 0xFF
    return None


def push(d, frames=12):
    s.joy[0] = JOY[d]
    s.run(frames)
    s.joy[0] = 0xFF


def room_path(a, b):
    """directions of the shortest way from room a to room b (through the doors)"""
    conn = arr("m_conn")
    prev = {a: None}
    q = deque([a])
    while q:
        r = q.popleft()
        if r == b:
            break
        for d in range(4):
            if conn[r] & (1 << d) and r + DI[d] not in prev:
                prev[r + DI[d]] = (r, d)
                q.append(r + DI[d])
    out = []
    r = b
    while prev[r] is not None:
        r, d = prev[r]
        out.append(d)
    return out[::-1]


layouts = {}


def same_layout():
    w = bytearray(raw[L["WMAP"] + 40:L["WMAP"] + 24 * 40])
    i = s.v("m_i")
    if i == ENT_I:                      # the outside door: red, later open
        for x in range(18, 22):
            w[22 * 40 + x] = 0
    w = bytes(w)
    if i in layouts:
        return layouts[i] == w
    layouts[i] = w
    return True


def go(d):
    """out of this room in direction d: the next room on the map"""
    i, mx, my = s.v("m_i"), s.v("m_x"), s.v("m_y")
    quiet_room()
    p = path_to(EXITS[d])
    if p is None:
        return "no way to the exit %d in room %d" % (d, i)
    err = walk(p)
    if err:
        return err
    if s.v("game") != G_EXIT:
        return "not out (game %d)" % s.v("game")
    s.run(40)
    if s.v("game") != G_PLAY:
        return "no new room (game %d)" % s.v("game")
    want = (i + DI[d], mx + [0, 0, -1, 1][d], my + [-1, 1, 0, 0][d], OPP[d])
    got = (s.v("m_i"), s.v("m_x"), s.v("m_y"), s.v("entry_side"))
    if want != got:
        return "room/side %s, wanted %s" % (got, want)
    if (s.v("px"), s.v("py")) != (s.v("entry_x", OPP[d]), s.v("entry_y", OPP[d])):
        return "player not at the entry point"
    if not same_layout():
        return "room %d looks different on the second visit" % s.v("m_i")
    return None


# ---------------------------------------------------------------- start
s.run(70)
if len(sys.argv) > 3:
    raw[0x12], raw[0x13] = int(sys.argv[3]) & 255, int(sys.argv[3]) >> 8
fire()
check("fire on the title: the briefing (game %d)" % s.v("game"), s.v("game") == G_BRIEF)
check("briefing: 'YOUR MISSION', the goal (mission %02X)" % s.v("mission_bcd"),
      "YOUR MISSION" in s.text(3) and "TERMINAL" in s.text(5) and s.v("mission_bcd") == 1)
shot("mission_brief.png")
fire()
s.run(30)
check("fire: the entrance room E9 (room %d)" % s.v("m_i"),
      s.v("game") == G_PLAY and s.v("m_i") == ENT_I and s.text(0)[24:26] == "E9")
check("the outside door below is red (door cells in the wall map)",
      all(wmap(23, x) == 2 for x in range(18, 22)))
same_layout()
conn, dist, item = arr("m_conn"), arr("m_dist"), arr("m_item")
term = item.index(4)
check("map: doors both ways", all(
    not (conn[r] & (1 << d)) or (conn[r + DI[d]] & (1 << OPP[d])) for r in range(100) for d in range(4)))
check("map: no doors through the edge", all(
    not (conn[r] & 1 and r < 10 or conn[r] & 2 and r >= 90 or conn[r] & 4 and r % 10 == 0
         or conn[r] & 8 and r % 10 == 9) for r in range(100)))
check("map: all rooms reachable, terminal the farthest (%d rooms)" % dist[term],
      max(dist) < 255 and dist[term] == max(dist))
check("map: 8 bonus, 4 laser, 2 lives, 1 terminal, 1 map, none at the entrance",
      [item.count(k) for k in (1, 2, 3, 4, 5)] == [8, 4, 2, 1, 1] and item[ENT_I] == 0)
check("the map power-up 3..8 rooms from the entrance (%d)" % dist[item.index(5)],
      3 <= dist[item.index(5)] <= 8)
shot("mission_room1.png")

if PART == "walk":
    # ---------------------------------------------------------------- to the terminal
    way = room_path(ENT_I, term)
    check("the shortest way to the terminal: %d rooms" % len(way), len(way) == dist[term])
    err = None
    for k, d in enumerate(way):
        err = go(d)
        if err:
            break
        if k == 0:
            s.run(5)
            key_m()
            check("M: the map (game %d)" % s.v("game"), s.v("game") == G_MAP and "BASE MAP" in s.text(1))
            shot("mission_map.png")
            cols = set()
            for _ in range(40):
                s.run(1)
                cols.add(s.v("sm_col") & 15)
            at = (s.v("d_xl", 12) + 256 * s.v("d_xh", 12), s.v("d_y", 12))
            check("you on the map: your figure on your room, blinking %s" % sorted(cols),
                  at == ((6 + 3 * s.v("m_x")) * 8 + 21, (3 + 2 * s.v("m_y")) * 8 + 47)
                  and len(cols) == 2 and s.v("sm_en") == 1)
            key_m()
            s.run(1)
            at = (s.v("d_xl", 12) + 256 * s.v("d_xh", 12), s.v("d_y", 12))
            check("back: your figure on your cell",
                  at == (s.v("px") * 8 + 21, s.v("py") * 8 + 47))
            check("M again: back in the room (game %d)" % s.v("game"), s.v("game") == G_PLAY)
    check("walked to the terminal room %d%s" % (s.v("m_i"), ": " + err if err else ""),
          not err and s.v("m_i") == term)
    tx, ty = s.v("it_x"), s.v("it_y")
    check("the terminal on the screen", scr(tx - 1, ty) == CH_TERM0 and scr(tx, ty) == CH_TERM1)
    shot("mission_terminal.png")
    quiet_room()
    nb = {(tx - 2, ty): 3, (tx + 1, ty): 2, (tx - 1, ty - 1): 1, (tx, ty - 1): 1,
          (tx - 1, ty + 1): 0, (tx, ty + 1): 0}
    p = path_to(nb)
    err = walk(p) if p is not None else "no way to the terminal"
    sc0 = bcd(s.v("score", 1)) * 100
    if not err:
        push(nb[(s.v("px"), s.v("py"))], 8)
    want = min(30 + 15 * dist[term], 540)       # (at most 9 minutes)
    check("touched: alarm, countdown %d:%02d (%d rooms away)" % (want // 60, want % 60, dist[term]),
          not err and s.v("alert") == 1 and abs(esc_secs() - want) <= 1)
    check("the data: +1000 points", bcd(s.v("score", 1)) * 100 - sc0 == 1000
          or bcd(s.v("score", 2)) > 0)
    check("all rooms full of robots again", all(v == 255 for v in arr("m_rob")))
    check("the message on the subtitle row", "DATA STOLEN" in s.text(24))
    check("the time in the status row", s.text(0)[23:27] == "%d:%02d" % (s.v("esc_m"), bcd(s.v("esc_s"))))
    shot("mission_alert.png")

    # ---------------------------------------------------------------- back out
    t0 = esc_secs()
    back = room_path(term, ENT_I)
    err = None
    for d in back:
        err = go(d)
        if err:
            break
    check("walked back to the entrance%s" % (": " + err if err else ""), not err and s.v("m_i") == ENT_I)
    check("the time runs: %d s left of %d" % (esc_secs(), t0), esc_secs() < t0)
    check("the outside door is open now", all(wmap(23, x) == 0 for x in range(18, 22)))
    shot("mission_back.png")
    quiet_room()
    p = path_to(EXITS[1])
    err = walk(p) if p else "no way to the outside door"
    check("out through the outside door: mission complete (game %d)" % s.v("game"),
          not err and s.v("game") == G_WIN and "MISSION COMPLETE" in s.text(9))
    left = esc_secs()
    score0 = s.v("score") | s.v("score", 1) << 8 | s.v("score", 2) << 16
    s.run(5)
    shot("mission_win.png")
    s.run(left + 20)
    score1 = s.v("score") | s.v("score", 1) << 8 | s.v("score", 2) << 16
    gain = int("%06X" % score1) - int("%06X" % score0)
    check("time bonus: about 10 points a second (%d for %d s)" % (gain, left), abs(gain - 10 * left) <= 20)
    s.run(160)
    check("then the next mission (game %d, mission %02X)" % (s.v("game"), s.v("mission_bcd")),
          s.v("game") == G_BRIEF and s.v("mission_bcd") == 2 and "YOUR MISSION" in s.text(3))
    check("a new map", arr("m_conn") != conn)
    fire()
    s.run(30)
    check("mission 2: harder robots (level %d)" % s.v("level"), s.v("level") == 2)
    print("all ok" if ok else "SOME FAILED")
    sys.exit(0 if ok else 1)

# ---------------------------------------------------------------- the red door
quiet_room()
lives = s.v("lives")
p = path_to([(x, 22) for x in range(18, 22)])
walk(p)
push(1, 20)
check("into the red outside door: dead (game %d)" % s.v("game"), s.v("game") == G_DYING)
s.run(160)
check("back at the entrance, a life less", s.v("game") == G_PLAY and s.v("m_i") == ENT_I
      and s.v("lives") == lives - 1)


# ---------------------------------------------------------------- power-ups
def enter(room, side=2):
    """jump into a room (as if in through side)"""
    raw[L["m_i"]] = room
    raw[L["m_x"]] = room % 10
    raw[L["m_y"]] = room // 10
    raw[L["entry_side"]] = side
    raw[L["game"]] = G_EXIT
    raw[L["g_timer"]] = 1
    s.run(30)
    quiet_room()


def take(kind):
    item = arr("m_item")
    room = item.index(kind)
    enter(room)
    x, y = s.v("it_x"), s.v("it_y")
    if s.v("it_type") != kind:
        return "no item"
    nbs = {(x - 1, y): 3, (x + 1, y): 2, (x, y - 1): 1, (x, y + 1): 0}
    p = path_to(nbs)
    if p is None:
        return "no way to the item"
    err = walk(p)
    if err:
        return err
    push(nbs[(s.v("px"), s.v("py"))], 8)
    if s.v("m_item", room) != 0:
        return "not taken"
    return None


lz0, lv0 = bcd(s.v("laser")), s.v("lives")
err = take(2)
check("laser power-up: 50 shots%s (laser %d)" % (", " + err if err else "", bcd(s.v("laser"))),
      not err and bcd(s.v("laser")) == min(lz0 + 50, 99) and "50 SHOTS" in s.text(24))
check("the laser in the status row (%r)" % s.text(0)[29:32],
      s.text(0)[30:32] == "%02d" % bcd(s.v("laser")))
shot("mission_item.png")
err = take(5)
check("map power-up%s (map_all %d)" % (", " + err if err else "", s.v("map_all")),
      not err and s.v("map_all") == 1 and "WHOLE BASE" in s.text(24))
key_m()
known = sum(1 for y in range(10) for x in range(10) if scr(6 + 3 * x, 3 + 2 * y) != 32
            or (x, y) == (s.v("m_x"), s.v("m_y")))
check("the map shows the whole base (%d of 100 rooms)" % known,
      s.v("game") == G_MAP and known == 100)
shot("mission_fullmap.png")
key_m()
err = take(3)
check("extra life%s (lives %d)" % (", " + err if err else "", s.v("lives")),
      not err and s.v("lives") == min(lv0 + 1, 5))
sc0 = int("%06X" % (s.v("score") | s.v("score", 1) << 8 | s.v("score", 2) << 16))
err = take(1)
sc1 = int("%06X" % (s.v("score") | s.v("score", 1) << 8 | s.v("score", 2) << 16))
check("bonus: +500%s (+%d)" % (", " + err if err else "", sc1 - sc0), not err and sc1 - sc0 == 500)


# ---------------------------------------------------------------- the laser
def laser_spot():
    """a free cell with an inner wall straight ahead (>= 4 cells away, room
    for a robot in between)"""
    for y in range(3, 22):
        for x in range(3, 37):
            if scr(x, y) != 32:
                continue
            for d, (dx, dy) in enumerate(((0, -1), (0, 1), (-1, 0), (1, 0))):
                cx, cy, n = x + dx, y + dy, 0
                while scr(cx, cy) == 32:
                    cx, cy, n = cx + dx, cy + dy, n + 1
                if n >= 4 and 2 <= cy <= 22 and 1 <= cx <= 38 and wmap(cy, cx) == 1:
                    return x, y, d, (cx, cy), n
    return None


quiet_room()
spot = laser_spot()
check("a place to try the laser", spot is not None)
x, y, d, (wx, wy), n = spot
raw[SCR + s.v("py") * 40 + s.v("px")] = 32
raw[L["px"]], raw[L["py"]], raw[L["pdir"]] = x, y, d
raw[SCR + y * 40 + x] = CH_PR0
dx, dy = ((0, -1), (0, 1), (-1, 0), (1, 0))[d]
rx, ry = x + 2 * dx, y + 2 * dy                 # a robot in the way
raw[L["r_on"]], raw[L["r_x"]], raw[L["r_y"]], raw[L["r_t"]] = 1, rx, ry, 250
raw[L["r_k"]] = 1                               # (a guard)
raw[SCR + ry * 40 + rx] = CH_ROBOT + 1
raw[L["robots_left"]] = 1
raw[L["pcool"]] = 0
lz0 = bcd(s.v("laser"))
s.joy[0] = 0xEF
s.run(2)
s.joy[0] = 0xFF
beam = [scr(x + k * dx, y + k * dy) for k in [1] + list(range(3, n + 1))]
check("fire: the beam (%d cells), a shot less (%d)" % (len(beam), bcd(s.v("laser"))),
      all(c in (CH_LZH, CH_LZV) for c in beam) and bcd(s.v("laser")) == lz0 - 1)
check("the robot in the way is gone", s.v("r_on") == 0)
side = [(wx - dy, wy - dx), (wx + dy, wy + dx)] if False else (
    [(wx - 1, wy), (wx + 1, wy)] if d < 2 else [(wx, wy - 1), (wx, wy + 1)])
check("a hole in the wall at %d,%d" % (wx, wy), wmap(wy, wx) == 0)
check("3 cells wide (where there was wall)", all(
    wmap(cy, cx) == 0 for cx, cy in side if 1 <= cx <= 38 and 2 <= cy <= 22))
shot("mission_laser.png")
s.run(12)
check("the beam is gone again", all(scr(x + k * dx, y + k * dy) not in (CH_LZH, CH_LZV)
                                    for k in range(1, n + 1)))
s.run(30)
check("the hole is free on the screen", scr(wx, wy) == 32)
shot("mission_hole.png")

# ---------------------------------------------------------------- tester: T
if "cheat_goal" not in L:                       # only in a build with -D CHEAT
    print("T (tester): not in this build (build.bat -D CHEAT), skipped")
else:
    term = arr("m_item").index(4)
    s.rows[2] = 0xBF                                # T
    s.run(3)
    s.rows[2] = 0xFF
    s.run(10)
    tx, ty = s.v("it_x"), s.v("it_y")
    check("T (tester): in the terminal room %d, no robots" % s.v("m_i"),
          s.v("game") == G_PLAY and s.v("m_i") == term and s.v("robots_left") == 0
          and scr(tx - 1, ty) == CH_TERM0 and scr(tx, ty) == CH_TERM1)
    shot("mission_tester_t.png")
    nb = {(tx - 2, ty): 3, (tx + 1, ty): 2, (tx - 1, ty - 1): 1, (tx, ty - 1): 1,
          (tx - 1, ty + 1): 0, (tx, ty + 1): 0}
    p = path_to(nb)
    err = walk(p) if p is not None else "no way to the terminal"
    if not err:
        push(nb[(s.v("px"), s.v("py"))], 8)
    check("walked to the terminal: the alarm%s" % (", " + err if err else ""),
          not err and s.v("alert") == 1)
    s.run(10)
    s.rows[2] = 0xBF                                # T again: the last room
    s.run(3)
    s.rows[2] = 0xFF
    s.run(10)
    check("T after the alarm: in the entrance room, no robots, door open",
          s.v("game") == G_PLAY and s.v("m_i") == ENT_I and s.v("robots_left") == 0
          and all(wmap(23, x) == 0 for x in range(18, 22)))
    shot("mission_tester_t2.png")
    p = path_to(EXITS[1])
    err = walk(p) if p else "no way to the outside door"
    check("out through the outside door: mission complete%s" % (", " + err if err else ""),
          not err and s.v("game") == G_WIN)
    for _ in range(60):                             # the time bonus, then the briefing
        s.run(20)
        if s.v("game") == G_BRIEF:
            break
    fire()
    s.run(30)
    check("the next mission, in its entrance room", s.v("game") == G_PLAY and s.v("m_i") == ENT_I)

# ---------------------------------------------------------------- the base explodes
raw[L["alert"]] = 1
raw[L["esc_m"]], raw[L["esc_s"]], raw[L["esc_f"]] = 0, 0, 1
s.run(3)
check("time up: the base explodes, game over (game %d)" % s.v("game"),
      s.v("game") == G_OVER and "EXPLODED" in s.text(10))
s.run(5)
shot("mission_boom.png")
print("all ok" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)

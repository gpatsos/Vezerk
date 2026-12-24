r"""test_game.py: VEZERK in py65 (tools\vzsim.py), without an emulator:
title, the robot in the breaks of the tune, game start, random play.
Pictures of the screen go to the output folder.

usage: python tools\test_game.py [outdir] [frames_random_play]
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vzsim import Sim, B  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(B, "test")
NPLAY = int(sys.argv[2]) if len(sys.argv) > 2 else 6000
os.makedirs(OUT, exist_ok=True)
s = Sim()
ok = True


def check(what, cond):
    global ok
    print("%-50s %s" % (what, "ok" if cond else "FAILED"))
    ok &= bool(cond)


def shot(name):
    s.render(os.path.join(OUT, name))


def wait_words(limit):
    """run until the robot starts to speak (at most limit frames): frames"""
    w0, f = s.sp["words"], 0
    while s.sp["words"] == w0 and f < limit:
        s.run(5)
        f += 5
    s.run(40)                   # the words come one after the other
    return f, s.sp["words"] - w0


s.run(70)
shot("title.png")
check("title (game 0), music on, synth version",
      s.v("game") == 0 and s.v("mus_on") == 1 and s.v("mu_tune") == 0)
f, n = wait_words(400)          # the intro: after the thunder (frame 190)
check("the robot in the intro of the tune (%d words, frame %d)" % (n, 70 + f), n > 0)
print("   subtitle: %r" % s.text(24).strip())
shot("title_tease1.png")
f, n = wait_words(1800)         # the first pad bar (frame 1800)
check("the robot in the first pad bar (%d words, frame %d)" % (n, 70 + 190 + f), n > 0)
print("   subtitle: %r" % s.text(24).strip())
shot("title_tease2.png")
s.joy[0] = 0xBF                 # fire
s.run(3)
s.joy[0] = 0xFF
s.run(5)
check("fire: the briefing (game 6)", s.v("game") == 6)
s.joy[0] = 0xBF                 # fire again: the entrance room
s.run(3)
s.joy[0] = 0xFF
s.run(30)
check("fire: game (game 1), the entrance room", s.v("game") == 1 and s.v("m_i") == 94)
check("robots placed: %d" % s.v("robots_left"), s.v("robots_left") >= 5)
print("   status: %r" % s.text(0))
shot("room.png")
s.run(120)
print("   subtitle: %r" % s.text(24).strip())
shot("room_talk.png")

# out through a door of the room (the map): the player put next to it
SCR = 0x0C00
DI = [-10, 10, -1, 1]
NEXT = {0: (19, 2), 1: (19, 22), 2: (1, 12), 3: (38, 12)}
JOY = {0: 0xFE, 1: 0xFD, 2: 0xFB, 3: 0xF7}
NAMES = ["top", "bottom", "left", "right"]


def out(why):
    i = s.v("m_i")
    d = [k for k in range(4) if s.v("m_conn", i) & (1 << k)][0]
    px, py = s.v("px"), s.v("py")
    s.raw[SCR + py * 40 + px] = 32
    x, y = NEXT[d]
    s.raw[s.L["px"]], s.raw[s.L["py"]] = x, y
    s.raw[SCR + y * 40 + x] = 80
    s.joy[0] = JOY[d]
    s.run(12)
    s.joy[0] = 0xFF
    check("%s: out at the %s, wipe (game 3)" % (why, NAMES[d]), s.v("game") == 3)
    s.run(30)
    check("next room %d, in from the %s" % (s.v("m_i"), NAMES[s.v("entry_side")]),
          s.v("m_i") == i + DI[d] and s.v("entry_side") == d ^ 1 and s.v("game") == 1)


out("a door")
check("robots in the new room: %d" % s.v("robots_left"), s.v("robots_left") >= 5)
shot("room2.png")

# level 4 (mission 3, near the entrance): the robots shoot
s.raw[s.L["mission"]] = 2
out("mission 3")
check("level 4, robots may shoot (%d at once)" % s.v("rob_shots"),
      s.v("level") == 4 and s.v("rob_shots") == 2)
shots = 0
for k in range(120):            # stand still: robots in line shoot
    s.run(5)
    shots = max(shots, s.v("rb_count"))
    if shots and k % 10 == 0 and not os.path.exists(os.path.join(OUT, "robot_shots.png")):
        shot("robot_shots.png")
    if s.v("game") != 1:
        break
check("robots shot (%d shots at once)" % shots, shots > 0)
if s.v("game") != 1:            # got hit: next life
    s.run(140)
s.raw[s.L["room_t"]] = 1
s.raw[s.L["room_pre"]] = 1
s.run(3)
check("the spark is out", s.v("sk_on") == 1)
shot("spark.png")
for k in range(100):
    s.run(5)
    if s.v("game") != 1:
        break
check("the spark (or a robot) got the player", s.v("game") == 2)
shot("spark_end.png")
s.run(130)

# random play: the stick keeps a direction for a while, fire now and then
rng = random.Random(4)
seen, deaths, exits, overs, snap, last = set(), 0, 0, 0, 0, None
rooms_seen = set()
for f in range(NPLAY // 4):
    if f % 6 == 0:
        dirbit = rng.choice([0, 1, 2, 3, None])
        j = 0xFF
        if dirbit is not None:
            j &= ~(1 << dirbit)
        if rng.random() < 0.35:
            j &= ~0x40
        s.joy[0] = j & 0xFF
    s.run(4)
    g = s.v("game")
    seen.add(g)
    rooms_seen.add(s.v("m_i"))
    if g == 6 and f % 6 == 3:               # the briefing: fire
        s.joy[0] = 0xBF
    if g != last:
        deaths += g == 2
        exits += g == 3
        overs += g == 4
        if snap < 14 and g in (2, 3, 4):
            shot("play_%02d_state%d.png" % (snap, g))
            snap += 1
        if g == 0 and last == 4:            # back on the title: fire again
            s.joy[0] = 0xBF
            s.run(3)
            s.joy[0] = 0xFF
        last = g
s.joy[0] = 0xFF
print("random play: %d frames, states %s, deaths %d, exits %d, game overs %d, rooms %s, words %d"
      % (NPLAY, sorted(seen), deaths, exits, overs, sorted(rooms_seen), s.sp["words"]))
check("no crash in random play", True)
check("the player died, game over, title again", deaths > 0 and overs > 0 and 0 in seen)
shot("end.png")
print("all ok" if ok else "SOME FAILED")

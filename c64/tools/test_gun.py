r"""test_gun.py: the machine gun: on the briefing, in the base, taking it (100 shots),
fire held = a burst, the counter, robots hit, with the laser: the last one taken
first, empty: the pistol again"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from c64sim import Sim, B, ROOT, consts

C = consts()
C.update(consts(os.path.join(ROOT, "vezerk64.s")))
s = Sim(); raw, L = s.raw, s.L
SCR = 0x4800
bad = 0
def check(t, ok):
    global bad
    bad += not ok
    print("%-76s %s" % (t, "ok" if ok else "WRONG"))
def fire():
    s.joy[0] = 0xEF; s.run(3); s.joy[0] = 0xFF; s.run(3)
s.run(60); fire(); s.run(30)
check("briefing: %r" % s.text(20).strip(), "MACHINE GUN: 100 SHOTS" in s.text(20) and raw[SCR + 13 * 40 + 32] == C["CH_IGUN"])
s.render(os.path.join(B, "test", "gun_brief.png"))
check("4 in the base", [raw[L["m_item"] + i] for i in range(100)].count(9) == 4)
fire()
while s.v("game") != 1:
    s.run(2)
def quiet():
    for i in range(12):
        if raw[L["r_on"] + i]:
            raw[SCR + raw[L["r_y"] + i] * 40 + raw[L["r_x"] + i]] = 32; raw[L["r_on"] + i] = 0
    raw[L["robots_left"]] = 3; raw[L["room_t"]] = 200
quiet()
raw[SCR + raw[L["py"]] * 40 + raw[L["px"]]] = 32
y, x = next((y, x) for y in range(4, 22) for x in range(3, 12) if all(raw[SCR + y * 40 + x + k] == 32 for k in range(-1, 23)))
raw[L["px"]], raw[L["py"]], raw[L["pdir"]], raw[L["pface"]] = x, y, 3, 0
raw[SCR + y * 40 + x] = 80
raw[SCR + y * 40 + x + 1] = C["CH_IGUN"]; raw[0xD800 + y * 40 + x + 1] = C["COL_GUN"]
def shots():
    return s.v("mg_h") * 100 + (s.v("mg") >> 4) * 10 + (s.v("mg") & 15)
s.joy[0] = 0xF7; s.run(4); s.joy[0] = 0xFF; s.run(8)
check("taken: %d shots, %r, status %r" % (shots(), s.text(24).strip(), s.text(0)[28:32]),
      shots() == 100 and "MACHINE GUN" in s.text(24) and s.text(0)[29:32] == "100" and raw[SCR + 28] == C["CH_IGUN"])
s.joy[0] = 0xEF; most = 0; noise = 0
for k in range(40):
    s.run(1); most = max(most, sum(raw[L["pb_on"] + i] for i in range(8))); noise += raw[0xD404] & 1
    if k == 25: s.render(os.path.join(B, "test", "gun.png"))
n = 100 - shots()
check("fire held 40 frames: %d shots, %d at once, sound in %d frames, status %r" % (n, most, noise, s.text(0)[29:32]),
      9 <= n <= 11 and most >= 5 and noise > 15 and s.text(0)[29:32] == "%03d" % shots())
s.joy[0] = 0xFF; s.run(60)
check("let go: no more", shots() == 100 - n and not any(raw[L["pb_on"] + i] for i in range(8)))
for i, k in enumerate((5, 11, 17)):                     # three robots in a row
    raw[L["r_x"] + i], raw[L["r_y"] + i], raw[L["r_k"] + i], raw[L["r_t"] + i] = x + k, y, 0, 250
    raw[SCR + y * 40 + x + k] = C["CH_ROBOT"]; raw[L["r_on"] + i] = 1
raw[L["robots_left"]] = 5
s.joy[0] = 0xEF; s.run(45); s.joy[0] = 0xFF
check("three robots in a row: %d left" % sum(raw[L["r_on"] + i] for i in range(3)), not any(raw[L["r_on"] + i] for i in range(3)))
s.run(30)
# with the laser
raw[SCR + y * 40 + raw[L["px"]] + 1] = C["CH_ILAS"]
s.joy[0] = 0xF7; s.run(4); s.joy[0] = 0xFF; s.run(8)
g = shots(); fire(); s.run(30)
check("the laser taken after it: it shoots first (laser %02x, gun %d), status %r" % (s.v("laser"), shots(), s.text(0)[28:32]),
      s.v("laser") == 0x49 and shots() == g and s.text(0)[30:32] == "49" and raw[SCR + 29] == C["CH_ILAS"])
raw[L["laser"]] = 1; fire(); s.run(40); s.joy[0] = 0xEF; s.run(9); s.joy[0] = 0xFF; s.run(3)
check("the laser empty: the machine gun again (%d), status %r" % (shots(), s.text(0)[29:32]), s.v("laser") == 0 and shots() < g and s.text(0)[29:32] == "%03d" % shots())
raw[L["mg"]], raw[L["mg_h"]] = 2, 0
s.joy[0] = 0xEF; s.run(40); s.joy[0] = 0xFF; s.run(40)
check("empty: %d, no sign; the pistol: a shot a press" % shots(), shots() == 0 and s.text(0)[28:32] == "    ")
fire(); a = sum(raw[L["pb_on"] + i] for i in range(8))
check("   %d shot" % a, a == 1 and shots() == 0)
raw[L["mg_h"]] = 1; raw[L["weapon"]] = 1
s.run(40); s.joy[0] = 0xEF & ~8
worst = 0
for k in range(430):
    raw[L["room_t"]] = 200; raw[L["inv_t"]] = 50; s.run(1)
check("held to the end: %d left, the game goes on (%d)" % (shots(), s.v("game")), shots() == 0 and s.v("game") in (1, 3))
print("all ok" if not bad else "%d WRONG" % bad)
sys.exit(bad)

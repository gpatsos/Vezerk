r"""shot_extra.py: pictures of the ring, the laser gun, shots behind the figures and
the map -> build/extra.png; checks that nothing of them stays on the screens"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image
from vzsim import Sim, B

s = Sim(); raw, L = s.raw, s.L
s.run(60)
def fire():
    s.joy[0] = 0xBF; s.run(3); s.joy[0] = 0xFF; s.run(3)
fire(); s.run(30); fire()
while s.v("game") != 1:
    s.run(2)
for i in range(12):                     # no robots but one, far away
    if raw[L["r_on"] + i]:
        raw[0x0C00 + raw[L["r_y"] + i] * 40 + raw[L["r_x"] + i]] = 32
        raw[L["r_on"] + i] = 0
raw[L["robots_left"]] = 1
def hold(n=1):
    for _ in range(n):
        raw[L["room_t"]] = 100; s.run(1)
def walk(d, n):                         # 0 up 1 down 2 left 3 right
    s.joy[0] = 0xFF & ~(1 << d); hold(n); s.joy[0] = 0xFF; hold(8)
bad = 0
def clean(what):
    """what is shown = the game's screen, but for the cells under you"""
    global bad
    hold(6)
    for d, cs in ((0xC800, 0xD000), (0xE000, 0xD800)):
        n = 0
        own = 0
        for i in range(40, 960):
            c = raw[d + 0x400 + i]; g = raw[0x0C00 + i]
            own += c >= 112
            if c < 112 and c != raw[L["ch_map"] + g]:
                n += 1
        ok = n == 0 and own <= 16
        bad += not ok
        print("%-28s screen %04X: %d cells wrong, %2d with you   %s" % (what, d, n, own, "ok" if ok else "WRONG"))
ims = []
def shot():
    ims.append(s.render())
walk(0, 12); clean("plain")
raw[L["shield"]] = 1; raw[L["laser"]] = 0x50
hold(6); shot(); clean("ring")
walk(3, 11); walk(0, 11); clean("ring, moved")
inwall = 0
for k in range(40):                     # on the way, frame by frame: never into the walls
    s.joy[0] = 0xFF & ~(8 if k < 20 else 2); hold()
    for d in (0xC800, 0xE000):
        for i in range(40, 960):
            if 64 <= raw[0x0C00 + i] < 80 and raw[d + 0x400 + i] >= 112:
                inwall += 1
s.joy[0] = 0xFF; hold(8); clean("ring, moved again")
print("in walls' cells on the way: %d" % inwall); bad += inwall > 4
# at a wall: put you there
raw[0x0C00 + raw[L["py"]] * 40 + raw[L["px"]]] = 32
x, y = next((x, y) for y in range(3, 23) for x in range(1, 37) if raw[0x0C00 + y * 40 + x] == 32
            and 64 <= raw[0x0C00 + y * 40 + x - 1] < 80 and 64 <= raw[0x0C00 + (y + 1) * 40 + x] < 80)
raw[L["px"]], raw[L["py"]] = x, y
raw[L["shield"]] = 1; raw[L["inv_t"]] = 1; hold(12); shot(); clean("ring at a corner")
raw[L["shield"]] = 0; raw[L["inv_t"]] = 1; hold(14); clean("the ring away")
raw[L["laser"]] = 0
def cells():                            # does the figure keep all its cells while it shoots?
    a = (raw[0xFF14] & 0xF8) << 8
    return sum(raw[a + 0x400 + i] >= 112 for i in range(40, 960))
n0 = cells(); low = 99
s.joy[0] = 0xBF & ~8
for k in range(30):
    hold(); low = min(low, cells())
    if k == 20: shot()
s.joy[0] = 0xFF
hold(60)
ok = low >= n0; bad += not ok
print("shooting: %d cells with you, never less than %d   %s" % (n0, low, "ok" if ok else "WRONG"))
clean("after the shots")
raw[L["map_all"]] = 1
s.rows[4] = 0xEF; s.run(3); s.rows[4] = 0xFF; s.run(20)
print("game", s.v("game")); shot(); s.run(16); shot()
t = next(r for r in range(100) if raw[L["m_item"] + r] == 4)        # the terminal blinks
seen = set()
for k in range(40):
    s.run(1); a = (raw[0xFF14] & 0xF8) << 8
    seen.add(raw[a + (3 + 2 * (t // 10)) * 40 + 6 + 3 * (t % 10)])
ok = seen == {0, 0x52}; bad += not ok
print("the terminal on the map blinks %s   %s" % (sorted(seen), "ok" if ok else "WRONG"))
s.rows[4] = 0xEF; s.run(3); s.rows[4] = 0xFF; s.run(12)
print("game", s.v("game")); clean("back from the map")
out = Image.new("RGB", (1290, 1220))
for i, im in enumerate(ims[:6]):
    out.paste(im, (i % 2 * 650, i // 2 * 410))
out.save(os.path.join(B, "extra.png"))
print("all ok" if not bad else "%d WRONG" % bad)

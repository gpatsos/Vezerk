r"""test_maze.py: the room generator of VEZERK (build_maze, 6502 code in
py65) on many random seeds, with random doors (as the map gives them), now
and then the entrance room (its outside door below: red, open after the
alarm).  For each room a flood fill on the wall map from the player's entry
point checks:
  - the entry point is free,
  - every door of the room is open and can be reached,
  - the sides without a door are wall; the outside door is red (value 2)
    before the alarm, open (and reachable) after it,
  - no free place is cut off (robots there could never be reached).

usage: python tools\test_maze.py [rooms] [--gallery out.png]
                                 [--prg file.prg --lbl file.lbl]
The gallery shows the first 12 rooms (or the first 12 bad ones, if any);
the entry is marked green, a door that cannot be reached red.
"""
import argparse
import os
import random
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from c64sim import Sim, B  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("n", nargs="?", type=int, default=2000)
ap.add_argument("--gallery")
ap.add_argument("--prg", default=os.path.join(B, "vezerk64.prg"))
ap.add_argument("--lbl", default=os.path.join(B, "vezerk64.lbl"))
a = ap.parse_args()

s = Sim(a.prg, a.lbl)
s.run(3)                                # through the start-up, on the title
RND = 0x12
W = s.L["WMAP"]
ENT_I = 94
EXITS = {0: [(x, 1) for x in range(18, 22)], 1: [(x, 23) for x in range(18, 22)],
         2: [(0, y) for y in range(11, 14)], 3: [(39, y) for y in range(11, 14)]}
NAMES = ["top", "bottom", "left", "right"]


def analyse(side, mask, ent, alert):
    wm = [s.raw[W + y * 40:W + y * 40 + 40] for y in range(25)]
    ex, ey = s.v("entry_x", side), s.v("entry_y", side)
    seen = {(ex, ey)}
    todo = [(ex, ey)]
    while todo:
        x, y = todo.pop()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < 40 and 1 <= ny <= 23 and (nx, ny) not in seen and wm[ny][nx] == 0:
                seen.add((nx, ny))
                todo.append((nx, ny))
    errs = []
    for k in range(4):
        cells = [wm[y][x] for x, y in EXITS[k]]
        if mask & (1 << k) or (ent and k == 1 and alert):
            if any(cells) or not all(c in seen for c in EXITS[k]):
                errs.append("door %s shut" % NAMES[k])
        elif ent and k == 1:
            if any(c != 2 for c in cells):
                errs.append("outside door not red")
        elif any(c != 1 for c in cells):
            errs.append("no door %s, but open" % NAMES[k])
    lost = sum(1 for y in range(2, 23) for x in range(1, 39)
               if wm[y][x] == 0 and (x, y) not in seen)
    if lost:
        errs.append("%d cut off" % lost)
    if wm[ey][ex]:
        errs.append("entry point on a wall")
    return errs


rng = random.Random(1)
rooms = bad = 0
kinds = {}
cycles = []
pics = []
bad_pics = []
for t in range(a.n):
    seed = rng.randrange(1, 65536)
    ent = rng.random() < 0.25
    room = ENT_I if ent else rng.choice([r for r in range(100) if r != ENT_I])
    mask = rng.randrange(1, 16)
    if ent:
        mask &= ~2                      # below the entrance: the outside door
        if not mask:
            mask = 1
    alert = rng.randrange(2)
    sides = [k for k in range(4) if mask & (1 << k)] + ([1] if ent else [])
    side = rng.choice(sides)
    s.raw[RND], s.raw[RND + 1] = seed & 0xFF, seed >> 8
    s.raw[s.L["m_i"]] = room
    s.raw[s.L["m_conn"] + room] = mask
    s.raw[s.L["alert"]] = alert
    s.raw[s.L["entry_side"]] = side
    cycles.append(s.call("build_maze"))
    errs = analyse(side, mask, ent, alert)
    rooms += 1
    bad += bool(errs)
    for e in errs:
        k = e.split(" ", 1)[1] if e[0].isdigit() else e
        kinds[k] = kinds.get(k, 0) + 1
    if a.gallery and len(bad_pics if errs else pics) < 12:
        for i in range(40, 24 * 40):        # rows 1..23 empty
            s.raw[0x4800 + i] = 32
        s.call("render_maze")
        im = s.render()
        d = ImageDraw.Draw(im)
        ex, ey = s.v("entry_x", side), s.v("entry_y", side)
        d.rectangle([ex * 16, ey * 16, ex * 16 + 15, ey * 16 + 15], outline=(0, 255, 0), width=3)
        d.text((4, 2), "seed %d, room %d, doors %d%s%s" % (
            seed, room, mask, ", alarm" if alert else "", ", " + ", ".join(errs) if errs else ""),
            fill=(255, 255, 255))
        (bad_pics if errs else pics).append(im)

print("rooms: %d (build_maze %d..%d cycles, mean %d)"
      % (rooms, min(cycles), max(cycles), sum(cycles) // len(cycles)))
print("  bad rooms: %d" % bad)
for k, v in sorted(kinds.items()):
    print("    %-30s %d" % (k, v))
if a.gallery:
    show = bad_pics if bad_pics else pics
    g = Image.new("RGB", (4 * 320 + 3 * 4, 3 * 200 + 2 * 4), (60, 60, 60))
    for i, im in enumerate(show[:12]):
        g.paste(im.resize((320, 200)), ((i % 4) * 324, (i // 4) * 204))
    g.save(a.gallery)
    print("gallery (%s rooms): %s" % ("bad" if bad_pics else "first", a.gallery))
print("all ok" if not bad else "SOME FAILED")
sys.exit(0 if not bad else 1)

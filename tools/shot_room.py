r"""shot_room.py: pictures of the room with the new figures -> build/room_*.png,
and what the drawing costs (CPU cycles, without the TED's own)"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image
from vzsim import Sim, B

s = Sim()
s.run(60)
s.render(os.path.join(B, "title.png"))
def fire():
    s.joy[0] = 0xBF; s.run(3); s.joy[0] = 0xFF; s.run(3)
fire(); s.run(30)
print("state after the title:", s.v("game"))
fire()
for i in range(60):
    if s.v("game") == 1: break
    s.run(5)
print("state:", s.v("game"), "robots", s.v("robots_left"))
s.run(20)
ims = []
for i in range(4):
    ims.append(s.render()); s.run(12)
out = Image.new("RGB", (1290, 810))
for i, im in enumerate(ims):
    out.paste(im, (i % 2 * 650, i // 2 * 410))
out.save(os.path.join(B, "room_1.png"))
# all 12 robots of all kinds, the spark, at level 3
raw, L = s.raw, s.L
print("disp_on", s.v("disp_on") if "disp_on" in L else raw[0x4B])

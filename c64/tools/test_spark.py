r"""test_spark.py: VEZERK 64 in py65: the spark without the shield.
usage: python tools\test_spark.py [seeds]
stand: you wait; into: you walk into it; pass: you walk to and fro
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from c64sim import Sim, consts
C = consts()
SCR = 0x4800
JOY = (0xFE, 0xFD, 0xFB, 0xF7)
DX, DY = (0, 0, -1, 1), (-1, 1, 0, 0)
ok = True

def run(mode, wait):
    global ok
    s = Sim(); L, raw = s.L, s.raw
    def fire():
        s.joy[0] = 0xEF; s.run(3); s.joy[0] = 0xFF; s.run(5)
    s.run(60 + wait); fire(); s.run(5); fire(); s.run(30)
    for i in range(12):
        if s.v("r_on", i):
            raw[SCR + s.v("r_y", i) * 40 + s.v("r_x", i)] = 32
            raw[L["r_on"] + i] = 0
    raw[L["robots_left"]] = 0
    raw[L["room_t"]] = 1; raw[L["room_pre"]] = 1
    s.run(3)
    on = s.v("sk_on"); touch = 0; near = 0; first = None; d = 0
    for f in range(2500):
        px, py, kx, ky = (s.v(n) for n in ("px", "py", "sk_x", "sk_y"))
        g = s.v("game")
        if g != 1: break
        ax = s.v("d_xl", 12) + 256 * s.v("d_xh", 12) - s.v("d_xl", 13) - 256 * s.v("d_xh", 13)
        ay = s.v("d_y", 12) - s.v("d_y", 13)
        if f > 3 and abs(ax) < 7 and abs(ay) < 11: touch += 1
        if (px, py) == (kx, ky): near += 1
        s.joy[0] = 0xFF
        if mode == "into" and abs(px-kx) + abs(py-ky) < 6:
            d = (3 if kx > px else 2) if abs(kx-px) >= abs(ky-py) else (1 if ky > py else 0)
            x, y = px + DX[d], py + DY[d]
            if raw[SCR+y*40+x] in (32, C["CH_SPARK"]): s.joy[0] = JOY[d]
        if mode == "pass":
            for k in range(4):
                e = (d + k) % 4
                x, y = px + DX[e], py + DY[e]
                if 2 <= y <= 22 and 1 <= x <= 38 and raw[SCR+y*40+x] in (32, C["CH_SPARK"]):
                    d = e; s.joy[0] = JOY[e]; break
        s.run(1)
    dead = s.v("game") == 2
    ok &= dead and touch < 30
    print("%-5s %3d: spark %d, game %d after %4d frames, pictures touching %3d frames, same cell %d, step %d %s"
          % (mode, wait, on, s.v("game"), f, touch, near, s.v("sk_per"), "ok" if dead else "FAILED"), flush=True)

print({k: v for k, v in C.items() if k.startswith("CH_")})
for w in range(int(sys.argv[2]) if len(sys.argv) > 2 else 3):
    run(sys.argv[1], w * 7)
print("all ok" if ok else "SOME FAILED")

"""test_input.py: read_input / read_m of the game in a 6502 simulator with a model of the C64
keyboard and joysticks (needs py65; run build.bat first)"""
import os, re, sys
from py65.devices.mpu6502 import MPU
from py65.memory import ObservableMemory
B = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build")
lab = {m[2]: int(m[1], 16) for m in re.finditer(r"al (\w+) \.(\S+)", open(os.path.join(B, "vezerk64.lbl")).read())}
prg = open(os.path.join(B, "vezerk64.prg"), "rb").read()
mem = ObservableMemory()
mem[0x801:0x801 + len(prg) - 2] = list(prg[2:])
keys, joy = set(), [0, 0]               # keys: (row of $DC00, bit of $DC01); joysticks 1, 2
row = [0xFF]


def rd_a(_):
    v = row[0] & ~joy[1] & 0xFF
    for r, b in keys:                   # a key joins its two lines
        if joy[0] >> b & 1:
            v &= ~(1 << r)
    return v


def rd_b(_):
    sel = rd_a(0)
    v = 0xFF & ~joy[0]
    for r, b in keys:
        if not sel >> r & 1:
            v &= ~(1 << b)
    return v


mem.subscribe_to_read([0xDC00], rd_a)
mem.subscribe_to_read([0xDC01], rd_b)
mem.subscribe_to_write([0xDC00], lambda a, v: row.__setitem__(0, v))
cpu = MPU(memory=mem)


def call(name):
    cpu.sp, cpu.pc = 0xFD, lab[name]
    mem[0x1FE], mem[0x1FF] = 0xFF, 0x02     # returns to $0300
    for _ in range(5000):
        if cpu.pc == 0x300:
            return
        cpu.step()
    raise SystemExit(name + " does not return")


UP, DOWN, LEFT, RIGHT, FIRE = 1, 2, 4, 8, 16
SH_L, SH_R, CR, CD, SPC, M = (1, 7), (6, 4), (0, 2), (0, 7), (7, 4), (4, 4)
bad = 0
for what, k, j, inp, m in [
        ("nothing", [], (0, 0), 0, 0), ("joystick 2 up", [], (0, UP), UP, 0),
        ("joystick 2 left + fire", [], (0, LEFT | FIRE), LEFT | FIRE, 0),
        ("joystick 1 right + fire", [], (RIGHT | FIRE, 0), RIGHT | FIRE, 0),
        ("joystick 1 down", [], (DOWN, 0), DOWN, 0),
        ("cursor right", [CR], (0, 0), RIGHT, 0), ("cursor down", [CD], (0, 0), DOWN, 0),
        ("cursor left (right shift)", [SH_R, CR], (0, 0), LEFT, 0),
        ("cursor up (left shift)", [SH_L, CD], (0, 0), UP, 0),
        ("space", [SPC], (0, 0), FIRE, 0), ("space + right", [SPC, CR], (0, 0), FIRE | RIGHT, 0),
        ("M", [M], (0, 0), 0, 1), ("joystick 1 fire is not M", [], (FIRE, 0), FIRE, 0)]:
    keys.clear()
    keys.update(k)
    joy[:] = j
    for v in ("inp", "fire_old", "fire_new", "m_old", "key_m"):
        mem[lab[v]] = 0
    call("read_input")
    call("read_m")
    got = mem[lab["inp"]], mem[lab["key_m"]]
    ok = got == (inp, m) and bool(mem[lab["fire_new"]]) == bool(inp & FIRE)
    bad += not ok
    print("%-28s %s %s" % (what, "ok" if ok else "WRONG", "" if ok else got))
sys.exit(bad)

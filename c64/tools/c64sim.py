r"""c64sim.py: VEZERK 64 in py65, for the tests (the interface of ..\tools\vzsim.py).

Models: the frame interrupt and the raster interrupts that use sprites again
(injected in frame_wait's loop), keyboard matrix and joysticks, the colour RAM
(only 4 bits, the others read as 1), a Magic Voice that takes 24 nibbles a TV
frame and ends the word behind its last byte (chip=False: no module).
joy[0] = port 2, joy[1] = port 1: active low, up 1, down 2, left 4, right 8, fire 16.
rows[]: keyboard rows ($DC00), active low.
Not modelled: how long the code takes; that is tested in VICE.
"""
import os
import re

from PIL import Image
from py65.devices.mpu6502 import MPU
from py65.memory import ObservableMemory

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.join(ROOT, "build")
SCR, ATR, CHARSET = 0x4800, 0xD800, 0x4000
PAL = [(0, 0, 0), (255, 255, 255), (129, 51, 56), (117, 206, 200), (142, 60, 151), (86, 172, 77), (46, 44, 155),
       (237, 241, 113), (142, 80, 41), (85, 56, 0), (196, 108, 113), (74, 74, 74), (123, 123, 123), (169, 255, 159),
       (112, 109, 235), (178, 178, 178)]


def consts(path=os.path.join(B, "game_data.inc")):
    """the constants (NAME = number) of a source file: not in the labels"""
    c = {}
    for ln in open(path):
        p = ln.split(";")[0].split("=")
        if len(p) == 2 and p[0].strip().isidentifier():
            try:
                c[p[0].strip()] = int(p[1].strip().replace("$", "0x"), 0)
            except ValueError:
                pass
    return c


class Sim:
    def __init__(self, prg=os.environ.get("SIM_PRG", os.path.join(B, "vezerk64.prg")), lbl=None, chip=True):
        lbl = lbl or prg[:-4] + ".lbl"
        self.L = {m[2]: int(m[1], 16) for m in re.finditer(r"al (\w+) \.(\S+)", open(lbl).read())}
        self.raw = raw = [0] * 65536
        self.rows, self.joy = [0xFF] * 8, [0xFF, 0xFF]
        self.sel, self.raster, self.line, self.in_irq = 0xFF, 0, 0, False
        self.timer = self.d019 = 0
        self.chip, self.cmd = chip, 0
        self.sp = dict(busy=False, words=0, room=0, end=0, eos=False, strobe=0)
        mem = ObservableMemory(subject=raw)
        self.m = MPU()
        self.m.memory = mem
        rd, wr = mem.subscribe_to_read, mem.subscribe_to_write
        rd([0xDC00], lambda a: self.sel & (self.joy[0] | 0xE0))
        rd([0xDC01], self.r_keys)
        wr([0xDC00], lambda a, v: setattr(self, "sel", v))
        rd([0xD012], self.r_line)
        wr([0xD012], lambda a, v: setattr(self, "line", v))
        rd([0xD019], lambda a: self.d019)
        wr([0xD019], lambda a, v: setattr(self, "d019", self.d019 & ~v))
        rd([0xDC0D], self.r_icr)
        wr(range(ATR, ATR + 1024), lambda a, v: v & 15)
        rd(range(ATR, ATR + 1024), lambda a: raw[a] | 0xF0)
        rd([0xDF80], self.r_mv)
        wr([0xDF80], self.w_mv)
        wr([0xDF81], self.w_cmd)
        rd([0xDF82], lambda a: 4 if self.sp["eos"] else 0)
        wr([0xDF82], lambda a, v: self.sp.__setitem__("eos", False))
        rd([0xDF83], lambda a: 0x1F if chip else 0xFF)
        rd([0xDF84], lambda a: 0x7F if chip else 0xFF)
        rd([0xDF85], lambda a: self.mask if chip else 0xFF)
        wr([0xDF85], self.w_mask)
        rd([0xDF87], self.r_air)
        self.mask, self.nmis, self.tick, self.owed, self.by_nmi = 0, 0, 0, 0, False
        d = open(prg, "rb").read()
        raw[0x0801:0x0801 + len(d) - 2] = list(d[2:])
        for i in range(0x0801 + len(d) - 2, 0xC000):    # free RAM: garbage
            raw[i] = 0xA5
        self.m.pc = self.L["start"]
        self.wait = self.L["frame_wait"] + 2
        self.frames, self.waited = 0, False

    # ------------------------------------------------------------- I/O
    def r_keys(self, a):
        r = self.joy[1] | 0xE0
        for i in range(8):
            if not (self.sel & (self.joy[0] | 0xE0)) >> i & 1:
                r &= self.rows[i]
        return r

    def r_line(self, a):
        if not self.in_irq:                             # sp_timer looks for the last line
            self.raster = (self.raster + 1) % (263 if os.environ.get("NTSC") == "1" else 312)
        return self.raster & 0xFF

    def r_icr(self, a):
        t, self.timer = self.timer, 0
        return t

    def r_mv(self, a):
        if not self.chip:
            return 0xFF
        return 0x40 | (0x80 if self.sp["busy"] and self.sp["room"] > 0 else 0)

    def w_mv(self, a, v):
        if v & 0x10 and not self.sp["strobe"]:
            self.sp["room"] -= 1
        self.sp["strobe"] = v & 0x10

    def w_cmd(self, a, v):
        if not v & 0x10:
            return
        if v & 15 == 2:                                 # STOP
            self.sp["busy"] = False
        elif v & 15 == 1:                               # START: where does the word end?
            p, voc = self.word_ptr(), self.L["w_vice"]
            n = ((self.raw[voc] << 8 | self.raw[voc + 1]) - 4) // 2
            ends = [voc + (self.raw[voc + 4 + 2 * i] << 8 | self.raw[voc + 5 + 2 * i]) for i in range(1, n)]
            self.sp.update(busy=True, words=self.sp["words"] + 1, eos=False,
                           end=min([e for e in ends if e > p], default=len(self.raw)) - 2)
            if self.sp["end"] > voc + 0x4000:           # (the last word)
                self.sp["end"] = p + 200

    # the version for a real module (REALMV): each place in the FIFO makes an NMI
    def w_mask(self, a, v):
        self.mask = v & 0x1F
        self.by_nmi |= bool(v)

    def r_air(self, a):
        if self.sp["eos"]:
            self.sp["eos"] = False
            return 4
        return 8 if self.sp["busy"] and self.sp["room"] > 0 else 0

    def nmi(self):
        if not self.by_nmi:
            return
        self.tick += 1
        if self.owed and self.tick % 40 == 0:       # (spread over the frame, anywhere in the program)
            self.owed -= 1
            self.sp["room"] += 1
        if not (self.mask & 8 and self.sp["busy"] and self.sp["room"] > 0 or self.mask & 4 and self.sp["eos"]):
            return
        m, sp0 = self.m, self.m.sp
        regs = m.a, m.x, m.y, m.p | 0x30, m.pc
        for b in (m.pc >> 8, m.pc & 0xFF, m.p & ~0x10 | 0x20):
            m.memory[0x100 + m.sp] = b
            m.sp = (m.sp - 1) & 0xFF
        m.pc = self.raw[0xFFFA] | self.raw[0xFFFB] << 8
        self.nmis += 1
        for _ in range(3000):
            self.check()
            m.step()
            if m.sp == sp0:
                assert regs == (m.a, m.x, m.y, m.p | 0x30, m.pc), "the NMI changed a register"
                return
        raise SystemExit("HANG in the NMI at $%04X" % m.pc)

    def word_ptr(self):
        return self.raw[0x0A] | self.raw[0x0B] << 8

    # ------------------------------------------------------------- running
    def irq(self):
        m = self.m
        for b in (m.pc >> 8, m.pc & 0xFF, m.p & ~0x10 | 0x20):
            m.memory[0x100 + m.sp] = b
            m.sp = (m.sp - 1) & 0xFF
        m.p |= 0x04
        m.pc = self.raw[0xFFFE] | self.raw[0xFFFF] << 8
        sp0 = (m.sp + 3) & 0xFF
        self.in_irq = True
        for _ in range(20000):
            self.nmi()
            self.check()
            m.step()
            if m.sp == sp0:
                self.in_irq = False
                return
        raise SystemExit("HANG in the interrupt at $%04X" % m.pc)

    def check(self):
        pc = self.m.pc
        if self.raw[pc] == 0 or not (0x0801 <= pc < 0x4000 or 0x5780 <= pc < 0xA000):
            raise SystemExit("CRASH: pc=$%04X op=$%02X after %d frames" % (pc, self.raw[pc], self.frames))

    def frame(self):
        """the interrupts of one TV frame: at the bottom, then each sprite used again"""
        self.raster, self.d019, self.timer = self.line, 1, 1
        sp = self.sp
        if self.by_nmi:
            self.owed = 24
        else:
            sp["room"] = 24
        if sp["busy"] and self.word_ptr() >= sp["end"]:
            sp["busy"], sp["eos"] = False, True
        # (NTSC: one frame in 6 is no step of the game: run counts the steps)
        free = os.environ.get("NTSC") == "1" and self.v("sp_ntsc") and not self.v("six")
        self.irq()
        for _ in range(20):
            if self.v("ev_i") == self.v("ev_end"):
                break
            self.raster, self.d019 = self.line, 1
            self.irq()
        else:
            raise SystemExit("the sprite interrupts do not end")
        self.frames += not free

    def run(self, n):
        """n TV frames"""
        m = self.m
        target, steps = self.frames + n, 0
        while self.frames < target:
            if m.pc == self.wait:
                if not self.waited and not m.p & 4:
                    self.waited = True
                    self.frame()
                    continue
                self.waited = False
            self.nmi()
            self.check()
            m.step()
            steps += 1
            if steps > 400000 * n + 2000000:
                raise SystemExit("HANG at $%04X" % m.pc)

    def call(self, name, maxsteps=3000000):
        """JSR to a routine (no interrupts meanwhile); returns the CPU cycles it took"""
        m, ret = self.m, 0xFFF0
        for b in ((ret - 1) >> 8, (ret - 1) & 0xFF):
            m.memory[0x100 + m.sp] = b
            m.sp = (m.sp - 1) & 0xFF
        m.pc, c0 = self.L[name], m.processorCycles
        for _ in range(maxsteps):
            if m.pc == ret:
                return m.processorCycles - c0
            m.step()
        raise SystemExit("HANG in %s at $%04X" % (name, m.pc))

    def v(self, name, off=0):
        return self.raw[self.L[name] + off]

    def text(self, row):
        return "".join(chr(c + 64) if 1 <= c <= 26 else chr(c) if 32 <= c < 64 else "."
                       for c in self.raw[SCR + row * 40:SCR + row * 40 + 40])

    # ------------------------------------------------------------- the picture
    def sprites(self):
        """(x, y, picture, colour, multicolour) of all the figures of the frame shown, in screen pixels"""
        f = self.v("sm_front")
        b, out = f * 8, []
        mc = self.v("i_mc", f)
        for i in range(8):
            if self.v("i_en", f) >> i & 1:
                out.append((self.v("i_x", b + i) + (self.v("i_mx", f) >> i & 1) * 256 - 24, self.v("i_y", b + i) - 50,
                            self.v("i_p", b + i), self.v("i_c", b + i), mc >> i & 1))
        for i in range(b, b + self.v("e_cnt", f)):
            out.append((self.v("e_x", i) + (256 if self.v("e_xh", i) else 0) - 24, self.v("e_y", i) - 50,
                        self.v("e_p", i), self.v("e_c", i), mc >> self.v("e_hw", i) & 1))
        return out

    def render(self, path=None):
        """the screen as a 640 x 400 picture: saved, or returned if path is None"""
        raw = self.raw
        im = Image.new("RGB", (320, 200))
        px = im.load()
        for cy in range(25):
            for cx in range(40):
                c, fg = raw[SCR + cy * 40 + cx], PAL[raw[ATR + cy * 40 + cx] & 15]
                for y in range(8):
                    bits = raw[CHARSET + c * 8 + y]
                    for x in range(8):
                        if bits & 0x80 >> x:
                            px[cx * 8 + x, cy * 8 + y] = fg
        for sx, sy, p, col, multi in reversed(self.sprites()):
            for y in range(21):
                bits = int.from_bytes(bytes(raw[0x4000 + p * 64 + y * 3:0x4000 + p * 64 + y * 3 + 3]), "big")
                for x in range(24):
                    if multi:
                        k = bits >> (22 - (x & ~1)) & 3
                        c = (None, raw[0xD025], col, raw[0xD026])[k]
                    else:
                        c = col if bits >> (23 - x) & 1 else None
                    if c is not None and 0 <= sx + x < 320 and 0 <= sy + y < 200:
                        px[sx + x, sy + y] = PAL[c & 15]
        im = im.resize((640, 400), Image.NEAREST)
        if path is None:
            return im
        im.save(path)

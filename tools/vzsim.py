r"""vzsim.py: VEZERK in py65 (used by test_game.py, test_maze.py and for probing).

Models: raster IRQ (injected in frame_wait's loop), keyboard matrix and
joysticks ($FD30 / $FF08),
a speech chip that asks for data like the T6721A (SP_RATE bytes a frame;
not the word's last 2 bytes $FF $FF behind its end code) and ends a word
2 frames later (EOS IRQ), or with
chip=False a plain Plus/4 (random values at $FD21).
VZ VOICE (build/vz_voice.prg) is put at its address unless voice=False.
render() draws the screen ($0C00 chars, $0800 attributes, charset $C000)
with VICE's yape-pal.vpl.
"""
import glob
import os
import random

from PIL import Image
from py65.devices.mpu6502 import MPU
from py65.memory import ObservableMemory

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.join(ROOT, "build")
VICE = os.environ.get("VICE", r"D:\Emulatoren\GTK3VICE-3.6.1-win64")
SP_RATE = 10                    # bytes the chip asks for a frame (~500 a second)

pal = []
for ln in open(os.path.join(VICE, "PLUS4", "yape-pal.vpl")):
    p = ln.split()
    if len(p) >= 3 and not ln.startswith("#"):
        pal.append(tuple(int(v, 16) for v in p[:3]))


def consts(path=os.path.join(B, "vz_data.inc")):
    """the constants (NAME = number) of build/vz_data.inc: not in the labels"""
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
    def __init__(self, prg=os.path.join(B, "vezerk.prg"), lbl=os.path.join(B, "vezerk.lbl"),
                 voice=True, chip=True, sid=False):
        """chip: True = the speech chip (it asks for data like the T6721A,
        SP_RATE bytes a frame, never the word's last 2 bytes $FF $FF, and
        ends it 2 frames after its end code); False = a plain Plus/4: $FD20-$FD22 read random
        values (open bus)"""
        self.L = {}
        for line in open(lbl):
            p = line.split()
            if len(p) == 3:
                self.L[p[2].lstrip(".")] = int(p[1], 16)
        self.raw = raw = [0] * 65536
        mem = ObservableMemory(subject=raw)
        self.m = MPU()
        self.m.memory = mem
        self.rows = [0xFF] * 8
        self.joy = [0xFF, 0xFF]
        self.st = {"sel": 0xFF, "latch": 0xFF, "irq": 0}
        self.sp = {"busy": 0, "en": 0, "stat": 0x40, "words": 0, "nib": [], "bytes": 0,
                   "log": [], "want": 0, "ff": 0, "end": 0}
        self.chip = chip
        self.packed = "wm_map" in self.L                # build.bat packed
        self.bad, self.good, self.got, self.word = [], 0, [], None
        self.rnd = random.Random(364)
        mem.subscribe_to_write([0xFD30], self.w_row)
        mem.subscribe_to_write([0xFF08], self.w_kbd)
        mem.subscribe_to_read([0xFF08], lambda a: self.st["latch"])
        mem.subscribe_to_read([0xFF09], lambda a: self.st["irq"])
        mem.subscribe_to_write([0xFF09], self.w_irqst)
        # tv_find looks at the raster lines: NTSC=1 in the environment: 262, else 312
        tv = lambda: self.L["tv_find"] <= self.m.pc < self.L["tv_end"]
        mem.subscribe_to_read([0xFF1C], lambda a: self.m.processorCycles // 400 & 1 if tv() else None)
        mem.subscribe_to_read([0xFF1D], lambda a: (0 if os.environ.get("NTSC") == "1" else 40) if tv() else None)
        mem.subscribe_to_write([0xFD20], self.w_spcmd)
        mem.subscribe_to_write([0xFD21], self.w_spstat)
        mem.subscribe_to_read([0xFD21], self.r_spstat)
        if sid:     # a SID card at $FD40: OSC3 is 0 while voice 3's test bit is on
            mem.subscribe_to_read([0xFD5B], lambda a: 0 if self.raw[0xFD52] & 8
                                  else self.rnd.randrange(256))
        mem.subscribe_to_write([0xFD22], self.w_spdata)
        d = open(prg, "rb").read()
        for i, b in enumerate(d[2:]):
            raw[0x1001 + i] = b
        for i in range(0x1001 + len(d) - 2, 0x8000):     # free RAM: garbage (BSS
            raw[i] = 0xA5                                # is at $8988 now, cleared)
        if self.packed:     # what the chip has to get: words/unpacked.prg
            u = open(os.path.join(ROOT, "words", "unpacked.prg"), "rb").read()[2:]
            k = ((u[0] << 8 | u[1]) - 4) // 2
            o = [u[4 + 2 * i] << 8 | u[5 + 2 * i] for i in range(k)] + [len(u)]
            self.words = [u[o[j] + 1:o[j + 1]] for j in raw[self.L["wm_map"]:self.L["wm_map"] + k]]
        hi_len = ini_len = 0
        for hp in glob.glob(os.path.join(B, "hi_*.bin")):   # the SID music, figures
            h = open(hp, "rb").read()
            a = int(os.path.basename(hp)[3:7], 16)
            raw[a:a + len(h)] = list(h)
            if a == 0xA000:
                hi_len = len(h)
            if a == 0xC800:                 # (fig_init, runs once)
                ini_len = len(h)
        vp = os.path.join(B, "vz_voice.prg")             # VZ VOICE (VZ LOGO loads it)
        if voice and os.path.exists(vp):
            v = open(vp, "rb").read()
            a = v[0] | v[1] << 8
            raw[a:a + len(v) - 2] = list(v[2:])
        self.m.pc = self.L["start"]
        self.wait = self.L["frame_wait"] + 2
        self.code = (0x1001, 0x1001 + len(d))
        self.hi = (0xA000, 0xA000 + hi_len)     # the SID music (sid.s)
        self.init = (0xC800, 0xC800 + ini_len)
        self.frames = 0
        self.in_irq = False
        self.waited = False

    # ------------------------------------------------------------- I/O
    def w_row(self, a, v):
        self.st["sel"] = v

    def w_kbd(self, a, v):
        r = 0xFF
        for i in range(8):
            if not self.st["sel"] >> i & 1:
                r &= self.rows[i]
        if not v & 4:           # joystick 1: data bit 2 (fire = bit 6)
            r &= self.joy[0]
        if not v & 2:           # joystick 2: data bit 1 (fire = bit 7)
            r &= self.joy[1]
        self.st["latch"] = r

    def w_irqst(self, a, v):
        self.st["irq"] &= ~v & 0xFF

    def r_spstat(self, a):
        if not self.chip:
            return self.rnd.randrange(256)          # nothing there: open bus
        return self.sp["stat"]

    def w_spcmd(self, a, v):
        if not self.chip:
            return
        sp = self.sp
        if v & 0x80:
            sp["nib"].append(v & 15)
            if v & 15 == 2:                         # STOP
                sp["busy"] = 0
                self.got = []
            if v & 15 == 1 and len(sp["nib"]) >= 10:   # START after the setup
                sp["busy"] = 1
                sp["words"] += 1
                sp["stat"] = 0x40
                sp["nib"] = []
                sp["want"] = sp["end"] = 0
                sp["ff"] = 0
                sp["left"] = self.word_left()

    def word_left(self):
        """bytes the chip still asks for: up to the word's end code, i.e.
        all but the last 2 bytes ($FF $FF), which the real chip never
        takes (the driver's pointer SP_PTR is behind the first byte now)"""
        if self.packed:
            self.word = self.v("sp_word")
            return len(self.words[self.word]) - 3
        if "vw_lo" not in self.L:
            return None
        ptr = self.raw[0x0A] | self.raw[0x0B] << 8
        for k in range(256):
            a = self.raw[self.L["vw_lo"] + k] | self.raw[self.L["vw_hi"] + k] << 8
            if a >= ptr:
                return max(a - 2 - ptr, 0)
        return None

    def w_spstat(self, a, v):
        if not self.chip:
            return
        self.sp["en"] = v
        if v == 0:
            self.sp["stat"] = 0x40

    def w_spdata(self, a, v):
        if not self.chip:
            return
        sp = self.sp
        sp["bytes"] += 1
        self.got.append(v)
        if not sp["busy"]:
            return
        sp["ff"] = sp["ff"] + 1 if v == 0xFF else 0
        if sp.get("left") is not None:
            sp["left"] -= 1
            done = sp["left"] <= 0                  # the end code: no more requests
        else:
            done = sp["ff"] >= 4                    # (no word table: 4 bytes $FF)
        if done and not sp["end"]:
            sp["end"] = 2
            sp["want"] = 0
        if sp["want"]:
            sp["want"] -= 1
        if not sp["want"]:
            sp["stat"] &= ~0x81                     # no more data request

    def sp_frame(self):
        """the chip, once per TV frame"""
        sp = self.sp
        if not self.chip or not sp["busy"]:
            return
        if sp["end"]:
            sp["end"] -= 1
            if not sp["end"]:                       # EOS' low (IRQ if on)
                sp["busy"] = 0
                if self.packed:                     # was every byte right?
                    w = self.words[self.word]
                    if bytes(self.got[:len(w) - 2]) == w[:-2]:
                        self.good += 1
                    else:
                        self.bad.append((self.frames, self.word))
                sp["stat"] = 0x02 if sp["en"] & 2 else 0x00
            return
        sp["want"] = SP_RATE                        # it asks for data
        sp["stat"] = 0xC0 | (0x01 if sp["en"] & 1 else 0)

    # ------------------------------------------------------------- running
    def irq(self):
        m = self.m
        m.memory[0x100 + m.sp] = m.pc >> 8
        m.sp = (m.sp - 1) & 0xFF
        m.memory[0x100 + m.sp] = m.pc & 0xFF
        m.sp = (m.sp - 1) & 0xFF
        m.memory[0x100 + m.sp] = m.p & ~0x10
        m.sp = (m.sp - 1) & 0xFF
        m.p |= 0x04
        m.pc = self.raw[0xFFFE] | self.raw[0xFFFF] << 8

    def run(self, n):
        """n TV frames"""
        m, raw = self.m, self.raw
        target = self.frames + n
        steps = 0
        while self.frames < target:
            pc = m.pc
            if pc == self.wait and not self.in_irq and not m.p & 0x04 and not self.waited:
                self.waited = True      # once per wait: then cmp ticks runs
                self.st["irq"] = 0x82
                self.sp_frame()
                # (NTSC: one frame in 6 is no step of the game: n counts the steps)
                free = os.environ.get("NTSC") == "1" and self.v("ntsc") and not self.v("six")
                self.irq()
                self.in_irq = True
                self.frames += not free
                continue
            op = raw[pc]
            if op == 0x00 or not (self.code[0] <= pc < self.code[1]
                                  or self.hi[0] <= pc < self.hi[1]
                                  or self.init[0] <= pc < self.init[1]):
                raise SystemExit("CRASH: pc=$%04X op=$%02X after %d frames" % (pc, op, self.frames))
            if pc == self.wait and not self.in_irq:
                self.waited = False
            m.step()
            steps += 1
            if op == 0x40:
                self.in_irq = False
            if steps > 400000 * n + 2000000:
                raise SystemExit("HANG at $%04X" % m.pc)

    def call(self, name, maxsteps=3000000):
        """JSR to a routine (no IRQs meanwhile); returns the CPU cycles it took"""
        m = self.m
        ret = 0xFFF0                    # never executed: the RTS lands here
        for b in ((ret - 1) >> 8, (ret - 1) & 0xFF):
            m.memory[0x100 + m.sp] = b
            m.sp = (m.sp - 1) & 0xFF
        m.pc = self.L[name]
        c0 = m.processorCycles
        for _ in range(maxsteps):
            if m.pc == ret:
                return m.processorCycles - c0
            m.step()
        raise SystemExit("HANG in %s at $%04X" % (name, m.pc))

    def v(self, name, off=0):
        return self.raw[self.L[name] + off]

    def text(self, row):
        s = ""
        for x in range(40):
            c = self.raw[0x0C00 + row * 40 + x]
            s += chr(c + 64) if 1 <= c <= 26 else (chr(c) if 32 <= c < 64 else ".")
        return s

    def render(self, path=None):
        """the screen as a 640 x 400 picture: saved, or returned if path is None"""
        raw = self.raw
        im = Image.new("RGB", (320, 200))
        px = im.load()
        mat = (raw[0xFF14] & 0xF8) << 8         # what the TED shows
        cset = (raw[0xFF13] & 0xF8) << 8
        mc = raw[0xFF07] & 0x10
        shared = [(0, 0, 0), pal[raw[0xFF16] & 0x7F], pal[raw[0xFF17] & 0x7F]]
        for cy in range(25):
            for cx in range(40):
                c = raw[mat + 0x400 + cy * 40 + cx]
                at = raw[mat + cy * 40 + cx]
                multi = mc and at & 8
                fg = pal[at & (0x77 if mc else 0x7F)]
                for y in range(8):
                    b = raw[cset + c * 8 + y]
                    for x in range(8):
                        if multi:
                            q = b >> (6 - (x & 6)) & 3
                            px[cx * 8 + x, cy * 8 + y] = fg if q == 3 else shared[q]
                        else:
                            px[cx * 8 + x, cy * 8 + y] = fg if b & (0x80 >> x) else (0, 0, 0)
        im = im.resize((640, 400), Image.NEAREST)
        if path is None:
            return im
        im.save(path)

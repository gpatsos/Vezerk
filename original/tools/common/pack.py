r"""Packs a Plus/4 program into a self-unpacking PRG (shorter load).

prg ($1001..$7FFF) and the code areas build/hi_XXXX.bin of the current
project folder (loaded at $XXXX) -> LZ stream build/stream.bin ->
common/depack.s (stub, mover, 6502 depacker) -> out.  The result is
checked: py65 runs the packed PRG until it jumps to `start` (from the
label file, ca65 -g / ld65 -Ln) and compares memory with the input.
Stream format: see depack.s.
usage (in the project folder):
    python tools\common\pack.py prg lbl out [--save-drive] [--top=XXXX]
--save-drive: the mover keeps the load drive ($AE) at $FFF0 (a game that
loads more files).  --top=XXXX: the stream and the depacker end below
$XXXX instead of $DA00 (RAM from there up is kept, e.g. a file loaded
before the game).  As a module: pack(lbl, out, segs, save_drive, top).
"""
import glob, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))     # common/
ROOT = os.getcwd()                                    # the project
B = os.path.join(ROOT, "build")
def cc65_bin():
    # CC65 may name the cc65 folder or its bin folder (or be unset)
    for d in (os.environ.get("CC65", ""), r"c:\cc65"):
        for b in (os.path.join(d, "bin"), d):
            if d and os.path.exists(os.path.join(b, "ca65.exe")):
                return b
    sys.exit("pack.py: cc65 not found (CC65)")
CC65_BIN = cc65_bin()

OB = 6                          # raw low bits of a distance
MAXL = 254                      # longest match (gamma 255 = segment end)

def gbits(v):
    return 2 * (v.bit_length() - 1) + 1

class Out:
    """bits and bytes in the order the depacker reads them: a bit byte
    is taken from the stream when the previous one is used up"""
    def __init__(self):
        self.b = bytearray(); self.bp = 0; self.nb = 8
    def bit(self, v):
        if self.nb == 8:
            self.b.append(0); self.bp = len(self.b) - 1; self.nb = 0
        if v:
            self.b[self.bp] |= 0x80 >> self.nb
        self.nb += 1
    def byte(self, v):
        self.b.append(v)
    def gamma(self, v):           # interlaced Elias gamma: (0 bit)* 1
        for c in bin(v)[3:]:
            self.bit(0); self.bit(int(c))
        self.bit(1)

def lz(data, out):
    """optimal parse (fewest bits) of data into out, then the end mark"""
    n = len(data)
    heads = {}; prev = [-1] * n
    for i in range(n - 1):
        k = data[i] | data[i + 1] << 8
        prev[i] = heads.get(k, -1); heads[k] = i
    cands = [()] * n               # (length, distance), longer with distance
    for i in range(n - 1):
        p = prev[i]; t = 0; best = 1; lst = []
        while p >= 0 and t < 64:
            lim = min(MAXL, n - i)
            L = 0
            while L < lim and data[i + L] == data[p + L]:
                L += 1
            if L > best:
                lst.append((L, i - p)); best = L
                if L == lim:
                    break
            p = prev[p]; t += 1
        cands[i] = lst
    F = [0] * (n + 1); ch = [None] * n
    for i in range(n - 1, -1, -1):
        b = 9 + F[i + 1]; c = None; lo = 2
        for L, d in cands[i]:
            oc = gbits(((d - 1) >> OB) + 1) + OB
            for l in range(lo, L + 1):
                v = 1 + gbits(l - 1) + oc + F[i + l]
                if v < b:
                    b = v; c = (l, d)
            lo = L + 1
        F[i] = b; ch[i] = c
    i = 0
    while i < n:
        if ch[i] is None:
            out.bit(0); out.byte(data[i]); i += 1
        else:
            l, d = ch[i]
            out.bit(1); out.gamma(l - 1)
            out.gamma(((d - 1) >> OB) + 1)
            for k in range(OB - 1, -1, -1):
                out.bit((d - 1) >> k & 1)
            i += l
    out.bit(1); out.gamma(255)

def hi_segs():
    """build/hi_XXXX.bin, sorted by address: their targets may lie in the
    stream area ($9F40, $BF40), written only after the depacker has read
    past them (the check below runs it)"""
    segs = []
    for f in sorted(glob.glob(os.path.join(B, "hi_*.bin"))):
        d = open(f, "rb").read()
        if d:
            segs.append((int(os.path.basename(f)[3:7], 16), d))
    return segs

def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if len(a) != 3:
        sys.exit(__doc__)
    pname, lname, oname = a
    prg = open(pname, "rb").read()
    assert prg[0] | prg[1] << 8 == 0x1001
    top = 0xDA00
    for x in sys.argv[1:]:
        if x.startswith("--top="):
            top = int(x[6:].lstrip("$"), 16)
    pack(lname, oname, [(0x1001, prg[2:])] + hi_segs(),
         "--save-drive" in sys.argv, top)

def pack(lname, oname, segs, save_drive=False, top=0xDA00):
    """segs: [(address, bytes)] in stream order; the stream and the
    depacker end below top (default $DA00, as pack.cfg)"""
    assert 0x8000 <= top <= 0xDA00 and top & 0xFF == 0, "top: $8000..$DA00, page"
    segs = [(a, d) for a, d in segs if d]
    out = Out()
    for a, d in segs:
        out.byte(a & 255); out.byte(a >> 8)
        lz(d, out)
    out.byte(0); out.byte(0)
    stream = out.b
    open(os.path.join(B, "stream.bin"), "wb").write(stream)
    entry = None
    for line in open(lname):
        p = line.split()
        if len(p) == 3 and p[2] == ".start":
            entry = int(p[1], 16)
    assert entry
    run = lambda *a: subprocess.run(a, check=True, cwd=ROOT)
    # stream + depacker (< 256 bytes) end below top, page aligned start
    high = (top - len(stream) - 0x100) & 0xFF00
    run(os.path.join(CC65_BIN, "ca65.exe"), "-D", "ENTRY=$%04X" % entry,
        *(["-D", "SAVE_DRIVE"] if save_drive else []),
        "--bin-include-dir", B,
        "-o", os.path.join(B, "depack.o"), os.path.join(HERE, "depack.s"))
    run(os.path.join(CC65_BIN, "ld65.exe"), "-C", os.path.join(HERE, "pack.cfg"),
        "-D", "__HIGH__=$%04X" % high,
        "-o", oname, os.path.join(B, "depack.o"))
    out = open(oname, "rb").read()
    total = sum(len(d) for _, d in segs)
    print("packed %d -> %d bytes (stream %d), PRG ends $%04X, runs from $%04X, %s"
          % (total, len(out) - 2, len(stream), 0x1001 + len(out) - 2, high,
             " ".join("$%04X+%d" % (a, len(d)) for a, d in segs)))
    # the mover copies backwards: its target may overlap the PRG (it lies
    # above it); the PRG must end below $8000 (YAPE / ROM banking at SYS)
    assert high > 0x1100, "stream too long"
    assert 0x1001 + len(out) - 2 <= 0x8000, "PRG reaches $8000"
    # check in py65: run until the jump to start
    from py65.devices.mpu6502 import MPU
    m = MPU()
    m.memory = [0] * 65536
    for a in range(top, 0xFD00):        # must stay as it is (see below)
        m.memory[a] = 0x5A
    for i, b in enumerate(out[2:]):
        m.memory[0x1001 + i] = b
    m.pc = 0x100D
    steps = 0
    while steps == 0 or m.pc != entry:
        m.step()
        steps += 1
        assert steps < 20_000_000, "depacker runs away"
    bad = 0
    mine = set()
    for a, d in segs:
        mine.update(range(a, a + len(d)))
        for i, b in enumerate(d):
            if m.memory[a + i] != b:
                bad += 1
    kept = sum(1 for a in range(top, 0xFD00) if a not in mine and m.memory[a] != 0x5A)
    if kept:
        print("depack check: %d bytes at or above $%04X written" % (kept, top))
        bad += kept
    print("depack check: %d cycles (~%.1f s), %d wrong bytes"
          % (m.processorCycles, m.processorCycles / 1.1e6, bad))
    if bad:
        sys.exit(1)

if __name__ == "__main__":
    main()
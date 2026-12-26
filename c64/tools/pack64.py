r"""pack64.py: packs the C64 game into a self-unpacking PRG (shorter load), and
checks it: py65 runs it up to the game's start and compares the memory.
The packer (pack.py) is the one of the Plus/4 version, only read.
usage: python tools\pack64.py game.prg game.lbl out.prg"""
import os, subprocess, sys

sys.dont_write_bytecode = True                  # (nothing new in the folder above)
Z = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.join(Z, "build")
sys.path.insert(0, os.path.join(Z, "..", "tools", "common"))
from pack import Out, lz, cc65_bin  # noqa: E402
from py65.devices.mpu6502 import MPU  # noqa: E402

TOP = 0xCC00                                    # from here on: the loading screen
pname, lname, oname = sys.argv[1:4]
prg = open(pname, "rb").read()
assert prg[:2] == b"\x01\x08"
data = prg[2:]
o = Out()
o.byte(0x01)
o.byte(0x08)
lz(data, o)
o.byte(0)
o.byte(0)
open(os.path.join(B, "stream.bin"), "wb").write(o.b)
entry = next(int(p[1], 16) for p in map(str.split, open(lname)) if len(p) == 3 and p[2] == ".start")
high = (TOP - len(o.b) - 0x100) & 0xFF00
cfg = os.path.join(B, "pack64.cfg")
open(cfg, "w").write("""MEMORY {
    LOADADDR: file = %%O, start = $07FF, size = $0002;
    MAIN:     file = %%O, start = $0801, size = $77FF;
    HIGH:     file = "", start = $%04X, size = $%04X;
}
SEGMENTS {
    LOADADDR: load = LOADADDR, type = ro;
    STUB:     load = MAIN, type = ro;
    DEP:      load = MAIN, run = HIGH, type = rw, define = yes;
}
""" % (high, TOP - high))
bin_ = cc65_bin()
obj = os.path.join(B, "depack64.o")
subprocess.run([os.path.join(bin_, "ca65.exe"), "-D", "ENTRY=$%04X" % entry, "--bin-include-dir", B,
                "-o", obj, os.path.join(Z, "depack64.s")], check=True)
subprocess.run([os.path.join(bin_, "ld65.exe"), "-C", cfg, "-o", oname, obj], check=True)
out = open(oname, "rb").read()
end = 0x0801 + len(out) - 2
assert high > 0x0900 and end <= 0x8000, (hex(high), hex(end))
m = MPU()
m.memory = [0x5A] * 65536
m.memory[0x0801:end] = list(out[2:])
m.pc = 0x080D
while m.pc != entry or m.memory[1] != 0x35:
    m.step()
    assert m.processorCycles < 20_000_000, "the depacker runs away"
bad = sum(a != b for a, b in zip(m.memory[0x0801:0x0801 + len(data)], data))
kept = all(v == 0x5A for v in m.memory[TOP:])
print("packed %d -> %d bytes, unpacks in %.1f s, %d wrong bytes, loading screen %s"
      % (len(data), len(out) - 2, m.processorCycles / 0.95e6, bad, "kept" if kept else "OVERWRITTEN"))
sys.exit(1 if bad or not kept else 0)

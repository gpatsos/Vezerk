r"""interleave.py: lays a file on a 1541 disk image out again with another
distance between its sectors, so that the fast loader (fast64.s) finds the next
one just coming.  usage: python tools\interleave.py disk.d64 "FILE NAME" distance [out.d64]"""
import sys

disk, name, il = sys.argv[1], sys.argv[2].encode("ascii"), int(sys.argv[3])
d = bytearray(open(disk, "rb").read())
assert len(d) == 174848
size = lambda t: 21 if t < 18 else 19 if t < 25 else 18 if t < 31 else 17
at = lambda t, s: 256 * (sum(map(size, range(1, t))) + s)
BAM = at(18, 0)


def bit(t, s, free=None):
    """is the sector free?  Or make it free / taken"""
    p, m = BAM + 4 * t + 1 + s // 8, 1 << s % 8
    if free is None:
        return bool(d[p] & m)
    assert bool(d[p] & m) != free
    d[p] ^= m
    d[BAM + 4 * t] += 1 if free else -1


def chain(t, s):
    while t:
        yield t, s
        t, s = d[at(t, s)], d[at(t, s) + 1]


ent = next(p + e for t, s in chain(18, 1) for p in [at(t, s)] for e in range(0, 256, 32)
           if d[p + e + 2] & 0x80 and d[p + e + 5:p + e + 21] == name.ljust(16, b"\xa0"))
old = list(chain(d[ent + 3], d[ent + 4]))
data = [bytes(d[at(*b) + 2:at(*b) + 256]) for b in old]
last = d[at(*old[-1]) + 1]
for b in old:
    bit(*b, free=True)
    d[at(*b):at(*b) + 256] = bytes(256)
new, s = [], 0
for t in list(range(17, 0, -1)) + list(range(19, 36)):      # from the directory outwards
    while len(new) < len(old) and any(bit(t, x) for x in range(size(t))):
        s %= size(t)
        while not bit(t, s):
            s = (s + 1) % size(t)
        bit(t, s, free=False)
        new.append((t, s))
        s += il
assert len(new) == len(old)
for i, b in enumerate(new):
    nxt = new[i + 1] if i + 1 < len(new) else (0, last)
    d[at(*b):at(*b) + 256] = bytes(nxt) + data[i]
d[ent + 3:ent + 5] = bytes(new[0])
assert [bytes(d[at(*b) + 2:at(*b) + 256]) for b in chain(*new[0])] == data
open(sys.argv[4] if len(sys.argv) > 4 else disk, "wb").write(d)
print("%s: %d blocks, distance %d" % (sys.argv[2], len(new), il))

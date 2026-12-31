r"""from_real.py: words\vocab.prg from c64\words\real_clean.prg, the robot words made for the
real T6721A (tested on a C64C with Magic Voice; YAPE from 1.4.1 on plays them right too).
They are in alphabetical order there, here in the order of words.txt, which is written anew.
The words before (for YAPE 1.2.1, which plays the chip wrong): git, before this change."""
import os

H = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(H, "..", "c64", "words", "real_clean.prg")


def read(path):
    t = open(path, "rb").read()[2:]
    n = ((t[0] << 8 | t[1]) - 4) // 2
    o = [t[4 + 2 * i] << 8 | t[5 + 2 * i] for i in range(n)] + [len(t)]
    return t[2:4], [t[o[i]:o[i + 1]] for i in range(n)]


def frames(w):
    """voiced, unvoiced, silent frames of a word (after its header and the zero byte)"""
    bits, p, n = int.from_bytes(w[2:], "little"), 0, [0, 0, 0]
    while True:
        e = bits >> p & 127
        if e == 0 or e == 127:                      # (nothing / the end; 126 is the loudest)
            return n
        pitch = bits >> (p + 7) & 127
        kind = 2 if e == 1 and pitch == 127 else 1 if pitch == 0 else 0
        n[kind] += 1
        p += 52 if kind == 1 else 96


if __name__ == "__main__":
    txt = os.path.join(H, "words.txt")
    lines = open(txt).read().split("\n")
    names = [x.split()[3] for x in lines if len(x.split()) > 4 and x.split()[1] == "SAY"]
    head, words = read(SRC)
    assert len(names) == len(words) == len(set(names))
    by = dict(zip(sorted(n.upper() for n in names), words))
    new = [by[n.upper()] for n in names]
    pos, tab, body = 4 + 2 * len(new), b"", b""
    for w in new:
        tab += bytes([pos >> 8, pos & 255])
        body += w
        pos += len(w)
    n = 4 + 2 * len(new)
    open(os.path.join(H, "vocab.prg"), "wb").write(b"\x00\x60" + bytes([n >> 8, n & 255]) + head + tab + body)
    out = lines[:3]
    for i, (name, w) in enumerate(zip(names, new)):
        v, u, s = frames(w)
        out.append("%3d  SAY %5d  %-20s %5d bytes  %5.2f s  voiced %d unvoiced %d silent %d"
                   % (i, 1024 + i, name, len(w), (v + u + s) / 50, v, u, s))
    open(txt, "w").write("\n".join(out) + "\n")
    print("vocab.prg: %d words, %d bytes" % (len(new), pos + 2))

r"""test_music.py: the title music of VEZERK (6502 player in py65) against
its note streams.  Runs the title through the synth version, into the
traditional one, and logs the TED sound registers every frame.  Checks:
  - every note of both voices sounds at its pitch (middle of the note,
    vibrato allowed), arpeggios play their chord, the echo follows voice 1,
  - the robot speaks at the markers, the music ducks under the speech,
  - after the synth version the traditional one follows; M switches.

usage: python tools\test_music.py [seconds_of_traditional]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vzsim import Sim  # noqa: E402

TRAD_S = float(sys.argv[1]) if len(sys.argv) > 1 else 40
s = Sim()
raw = s.raw
L = s.L
ok = True


def check(what, cond):
    global ok
    print("%-62s %s" % (what, "ok" if cond else "FAILED"))
    ok &= bool(cond)


def decode(addr):
    """the events of a stream: (frame, kind, value, frames)"""
    t, a, out = 0, addr, []
    while True:
        b = raw[a]
        if b < 0x40:
            out.append((t, "note", b, raw[a + 1]))
            t += raw[a + 1]
            a += 2
        elif b in (0x60, 0xE0, 0xF0):
            out.append((t, {0x60: "rest", 0xE0: "hold", 0xF0: "strum"}[b], None, raw[a + 1]))
            t += raw[a + 1]
            a += 2
        elif b == 0xF1:
            out.append((t, "tick", raw[a + 1], raw[a + 2]))
            t += raw[a + 2]
            a += 3
        elif b == 0xFF:
            out.append((t, "end", None, 0))
            return out
        elif b == 0xE6:
            out.append((t, "vol", (raw[a + 1], raw[a + 2]), 0))
            a += 3
        elif b == 0xE8:
            out.append((t, "chord", raw[a + 1:a + 5], 0))
            a += 5
        elif 0xE1 <= b <= 0xEB:
            out.append((t, "set%02X" % b, raw[a + 1], 0))
            a += 2
        else:
            raise ValueError("$%02X at $%04X" % (b, a))


NOTE = [raw[L["note_lo"] + i] | raw[L["note_hi"] + i] << 8 for i in range(48)]


def nearest(v):
    f = 111860.78 / (1024 - v)
    best = min(range(48), key=lambda n: abs(111860.78 / (1024 - NOTE[n]) - f))
    return best


log = []        # per frame: (v1, v1on, v2, v2bits, vol, words, tune)


def sample():
    snd = raw[0xFF11]
    log.append((raw[0xFF0E] | (raw[0xFF12] & 3) << 8, snd & 0x10,
                raw[0xFF0F] | (raw[0xFF10] & 3) << 8, snd & 0x60, snd & 15,
                s.sp["words"], s.v("mu_tune"), s.sp["busy"]))


streams = {0: (decode(L["mus_s1"]), decode(L["mus_s2"])),
           1: (decode(L["mus_t1"]), decode(L["mus_t2"]))}
lens = {k: v[0][-1][0] for k, v in streams.items()}
print("synth %d frames (%.1f s), traditional %d frames (%.1f s)"
      % (lens[0], lens[0] / 50, lens[1], lens[1] / 50))

# run: the title, the synth version to its end and on into the other one
n = lens[0] + int(TRAD_S * 50) + 80
for i in range(n):
    s.run(1)
    sample()
    if i % 1500 == 0:
        print("  frame %d" % i)
t0 = next(i for i, e in enumerate(log) if e[3])         # the thunder (noise) starts
t1 = next(i for i, e in enumerate(log) if e[6] == 1)    # the other version
print("synth starts at frame %d, traditional at %d (after %d frames)" % (t0, t1, t1 - t0))
check("the traditional version follows the synth one", abs((t1 - t0) - lens[0]) <= 2)
if len(log) > t1 + lens[1] + 10:
    t2 = next(i for i in range(t1, len(log)) if log[i][6] == 0)
    check("then the synth version again (after %d frames)" % (t2 - t1), abs((t2 - t1) - lens[1]) <= 2)


def verify(name, base, tune, upto):
    c1, c2 = streams[tune]
    bad = []
    nchk = 0
    chord = None
    echo = 8
    mode = 0
    for ch, evs in ((1, c1), (2, c2)):
        for t, kind, val, d in evs:
            if kind == "chord":
                chord = list(val)
            if kind == "setEA":
                echo = val
            if kind == "setE7":
                mode = val
            if t + d >= upto:
                break
            if kind == "note" and d >= 8 and not (ch == 2 and mode == 1):    # (noise: no pitch)
                mid = base + t + min(d // 2, 40)
                v, on = (log[mid][0], log[mid][1]) if ch == 1 else (log[mid][2], log[mid][3])
                nchk += 1
                if not on or nearest(v) != val:
                    bad.append((ch, t, val, nearest(v) if on else "off"))
            elif kind == "strum" and ch == 2 and d >= 8:
                for k in range(base + t + 1, base + t + min(d, 30)):
                    nchk += 1
                    if not log[k][3] or nearest(log[k][2]) not in chord:
                        bad.append((ch, t, "chord", nearest(log[k][2]) if log[k][3] else "off"))
                        break
            elif kind == "hold" and ch == 2 and mode == 3:
                for k in range(base + t + 20, base + t + d, 7):
                    nchk += 1
                    p = log[k - echo]
                    if p[1] and not (log[k][3] and abs(log[k][2] - p[0]) <= 1):
                        bad.append((ch, t, "echo", k))
                        break
    check("%s: %d notes / chords / echo frames at their pitch (%d wrong)"
          % (name, nchk, len(bad)), not bad)
    for b in bad[:8]:
        print("     voice %d, frame %d: wanted %s, got %s" % b)


verify("synth", t0, 0, lens[0])
verify("traditional", t1, 1, int(TRAD_S * 50))

# volume: the thunder swells and falls, the drone comes up
vols = [e[4] for e in log[t0:t0 + 360]]
print("   synth intro, volume every 20 frames:", vols[::20])
check("intro: thunder up to 5, down, then 6 for the drone",
      max(vols[:110]) == 5 and min(vols[150:200]) <= 1 and vols[-1] in (1, 6))

# the robot: a phrase in the intro, a sentence in the first pad bar
words = [(i - t0, log[i][5] - log[i - 1][5]) for i in range(t0 + 1, len(log)) if log[i][5] > log[i - 1][5]]
starts = []
for f, k in words:
    if not starts or f - starts[-1][0] > 120:
        starts.append([f, 0])
    starts[-1][1] += k
print("   the robot speaks (frame in the synth version, words):", starts)
marks = [t for t, kind, val, d in streams[0][0] if kind == "setEB"]
marks += [lens[0] + t for t, kind, val, d in streams[1][0] if kind == "setEB"]
heard = [m for m in marks if m < len(log) - t0 - 60 and any(0 <= f - m <= 6 for f, _ in starts)]
check("teasers at the markers: %d of %d (frames %s)"
      % (len(heard), len([m for m in marks if m < len(log) - t0 - 60]), marks),
      len(heard) == len([m for m in marks if m < len(log) - t0 - 60]))
talk = [i for i in range(t0, len(log)) if log[i][7] and log[i - 3][7]]   # speaking for 3 frames
duck = [log[i][4] for i in talk]
check("the music ducks while the robot speaks (%d frames, volume %d..%d)"
      % (len(duck), min(duck), max(duck)), duck and max(duck) <= 1)


def row(r):
    return s.text(r).strip()


NAME = {0: "SYNTH", 1: "TRADITIONAL"}
tune = s.v("mu_tune")
print("   row 22:", repr(row(22)))
check("row 22 names the version playing, row 21 empty, row 23 the music hint or empty",
      NAME[tune] in row(22) and row(21) == "" and row(23) in ("", "CURSOR KEYS: CHANGE MUSIC"))
for k in range(2):
    s.rows[6] = 0xF7                    # cursor right (row 6, bit 3), held for 3 frames
    s.run(3)
    s.rows[6] = 0xFF
    s.run(5)
    tune ^= 1
    check("cursor right: the %s version (%r)" % (NAME[tune].lower(), row(22)),
          s.v("mu_tune") == tune and NAME[tune] in row(22))
print("all ok" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)

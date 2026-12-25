r"""test_sid.py: the SID versions of the title music (sid.s, SID card at $FD40).

Checks:
- without a SID card: none found, the cursor keys only switch the two TED
  versions; M does nothing on the title;
- with one (Sim(sid=True)): found; M goes TED synth, TED traditional,
  SID synth, SID traditional, TED synth; row 22 names the version; the
  TED versions still play on the TED;
- each SID version (40 s): the TED voices silent, all three SID voices
  play (gate on), notes start on a table frequency, the volume rises,
  the robot speaks at the markers, the player takes few cycles a frame;
- traditional: the bouzouki picks (a noise frame at each note) and its
  tremolo (picked again within a long note); the zeibekiko "tsak";
- synth: the filter sweeps, the pad's pulse width moves;
- back to TED or into the game: the SID silent (volume 0).

usage: python tools\test_sid.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vzsim import Sim  # noqa: E402

# cycles, of at least 17700 a frame; the packed build also unpacks words
BUDGET = 14000 if Sim().packed else 12000

ok = True
SID = 0xFD40
SID_CLOCK = 985248
FREQ = {int(round(440.0 * 2 ** ((33 + n - 69) / 12) * 16777216 / SID_CLOCK)) for n in range(72)}


def check(what, cond):
    global ok
    print("%-72s %s" % (what, "ok" if cond else "FAILED"))
    ok &= bool(cond)
    return cond


def press_m(s):
    s.rows[6] = 0xF7                    # cursor right (row 6, bit 3): the next
    s.run(3)
    s.rows[6] = 0xFF
    s.run(5)


def name(s):
    return s.text(22).strip()[12:]      # (after "MANDALENA - ")


s = Sim()
s.run(100)
check("no SID card: none found", s.v("sid_ok") == 0)
seen = []
for _ in range(4):
    press_m(s)
    seen.append((s.v("mu_sid"), s.v("mu_tune")))
check("no SID card: cursor right only TED synth / traditional %s" % seen,
      seen == [(0, 1), (0, 0), (0, 1), (0, 0)])

s = Sim(sid=True)
bits = 0
for _ in range(300):
    s.run(1)
    bits |= s.raw[0xFF11] & 0x70
check("SID card: found", s.v("sid_ok") == 1)
check("start: %r on the TED (bits %02X)" % (name(s), bits), name(s) == "SYNTH (TED)" and bits & 0x30)
order = []
for _ in range(4):
    press_m(s)
    order.append(name(s))
check("cursor right: %s" % order, order == ["TRADITIONAL (TED)", "SYNTH (SID)",
                                 "TRADITIONAL (SID)", "SYNTH (TED)"])
check("back to TED: SID volume 0", s.raw[SID + 0x18] == 0)


def press_key(s, row, mask):
    s.rows[row] = 0xFF & ~mask          # a cursor key, held for 3 frames
    s.run(3)
    s.rows[row] = 0xFF
    s.run(5)


def press_stick(s, bits):
    s.joy[0] = 0xFF & ~bits
    s.run(3)
    s.joy[0] = 0xFF
    s.run(5)


arrows = []
press_key(s, 6, 0x08)                   # right: the next
arrows.append(name(s))
press_key(s, 6, 0x01)                   # left: the one before
arrows.append(name(s))
press_key(s, 5, 0x08)                   # up: the one before (round to the last)
arrows.append(name(s))
press_stick(s, 2)                       # the joystick down: the next
arrows.append(name(s))
check("cursor right, left, up, stick down: %s" % arrows,
      arrows == ["TRADITIONAL (TED)", "SYNTH (TED)", "TRADITIONAL (SID)", "SYNTH (TED)"])
before = (s.v("mu_sid"), s.v("mu_tune"))
s.rows[4] = 0xEF                        # M (row 4, bit 4): no longer on the title
s.run(3)
s.rows[4] = 0xFF
s.run(5)
check("M on the title: nothing (%r)" % name(s), (s.v("mu_sid"), s.v("mu_tune")) == before)

TEASE = [0]                             # teaser markers set (mu_tease)
s.m.memory.subscribe_to_write([s.L["mu_tease"]], lambda a, v: TEASE.__setitem__(0, TEASE[0] + (v != 0)))


def play(s, frames):
    """frames of the SID version playing: what the SID did"""
    r = {"ted": 0, "gate": [0, 0, 0], "bad": [], "vol": set(), "cut": set(), "pw": set(),
         "ctl": [[], [], []], "words": s.sp["words"], "max": 0, "tease": TEASE[0]}
    for _ in range(frames):
        c0 = s.m.processorCycles
        s.run(1)
        r["max"] = max(r["max"], s.m.processorCycles - c0)
        r["ted"] |= s.raw[0xFF11] & 0x70
        for k in range(3):
            ctl = s.raw[SID + 7 * k + 4]
            r["ctl"][k].append(ctl)
            if ctl & 1:
                r["gate"][k] += 1
            if ctl == 0x81 or (k == 0 and ctl & 1 and r["ctl"][k][-2:-1] == [ctl & 0xFE]):
                f = s.raw[SID + 7 * k] | s.raw[SID + 7 * k + 1] << 8
                if ctl != 0x81 and f not in FREQ and s.v("s_glide", k) == 0 and s.v("s_arp", k) == 0:
                    r["bad"].append((k, f))
        r["vol"].add(s.raw[SID + 0x18] & 15)
        r["cut"].add(s.raw[SID + 0x16])
        r["pw"].add(s.raw[SID + 7 + 3])
    r["words"] = s.sp["words"] - r["words"]
    r["tease"] = TEASE[0] - r["tease"]
    return r


press_m(s)
t0 = TEASE[0]
press_m(s)                              # SID synth
check("now: %r" % name(s), name(s) == "SYNTH (SID)")
r = play(s, 2000)
r["tease"] = TEASE[0] - t0
check("synth: the TED voices silent (bits %02X)" % r["ted"], r["ted"] == 0)
check("synth: all three voices play (gate frames %s)" % r["gate"], min(r["gate"]) > 100)
check("synth: notes start on table frequencies (%d off %s)" % (len(r["bad"]), r["bad"][:3]),
      not r["bad"])
check("synth: volume up to %d, the filter sweeps (%d cutoffs), PWM (%d widths)"
      % (max(r["vol"]), len(r["cut"]), len(r["pw"])),
      max(r["vol"]) >= 12 and len(r["cut"]) > 40 and len(r["pw"]) > 5)
check("synth: teaser markers %d, the robot speaks (%d words)" % (r["tease"], r["words"]),
      r["tease"] >= 2 and r["words"] > 0)
check("synth: a frame takes at most %d cycles" % r["max"], r["max"] < BUDGET)

t0 = TEASE[0]
press_m(s)                              # SID traditional
check("now: %r" % name(s), name(s) == "TRADITIONAL (SID)")
r = play(s, 2000)
r["tease"] = TEASE[0] - t0
v1 = r["ctl"][0]
picks = sum(1 for c in v1 if c == 0x81)
tsak = sum(1 for c in r["ctl"][1] if c == 0x81 and s.v("i_wave", 4) == 0x80)
# tremolo: within the gate of one long note, gate off and on again
retrig = sum(1 for a, b, c in zip(v1, v1[1:], v1[2:]) if a == 0x41 and b == 0x40 and c == 0x81)
check("traditional: the TED voices silent (bits %02X)" % r["ted"], r["ted"] == 0)
check("traditional: all three voices play (gate frames %s)" % r["gate"], min(r["gate"]) > 100)
check("traditional: bouzouki picks (%d noise frames), tremolo (%d re-picks)" % (picks, retrig),
      picks > 60 and retrig > 30)
check("traditional: the tsak on voice 2 (%d noise frames)" % tsak, tsak > 10)
check("traditional: notes start on table frequencies (%d off %s)" % (len(r["bad"]), r["bad"][:3]),
      not r["bad"])
check("traditional: teaser markers %d" % r["tease"], r["tease"] >= 1)
check("traditional: a frame takes at most %d cycles" % r["max"], r["max"] < BUDGET)

s.joy[0] = 0xBF                         # fire: the game
s.run(3)
s.joy[0] = 0xFF
s.run(30)
check("the game: SID volume 0 (game %d)" % s.v("game"), s.raw[SID + 0x18] == 0)
print("all ok" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)

r"""test_nochip.py: VEZERK with and without the speech chip.

A plain Plus/4 (no Magic Voice / V364 speech) reads random values at
$FD20-$FD22 (Sim(chip=False)).  Checks:
- with the chip: the title says "SPEECH CHIP: ON" in row 23 once a word
  was spoken to its end; no failures;
- without it: the title says "NO SPEECH CHIP - SUBTITLES ONLY" soon (2
  failed words), nothing goes to the chip any more;
- in the game the subtitles come as fast as with the chip (words a
  second), none hangs.

usage: python tools\test_nochip.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vzsim import Sim  # noqa: E402

ok = True
HINT = "CURSOR KEYS: CHANGE MUSIC"


def check(what, cond):
    global ok
    print("%-66s %s" % (what, "ok" if cond else "FAILED"))
    ok &= bool(cond)
    return cond


def run(chip):
    s = Sim(chip=chip)
    t_known, title, shown, music = None, "", 0, 0
    for f in range(900):                        # the title, 18 s
        s.run(1)
        if t_known is None and (s.v("sp_ok") or s.v("sp_absent")):
            t_known = f
        r = s.text(23).strip()
        if r == HINT:                           # (then the music hint)
            music += 1
        elif r:
            title = r
            shown += 1
    check("chip=%s: the chip hint %d frames (~4 s), then the music hint (%d frames)"
          % (chip, shown, music), 180 <= shown <= 220 and music > 100)
    for _ in range(2):                          # fire: the briefing, the room
        s.joy[0] = 0xBF
        s.run(3)
        s.joy[0] = 0xFF
        s.run(15)
    words, prev, busy = 0, s.v("sp_qhead"), 0
    for _ in range(1500):                       # the game, 30 s
        s.run(1)
        q = s.v("sp_qhead")
        words += q != prev
        prev = q
        busy += s.v("sp_busy") != 0
    return s, t_known, title, words, busy / max(words, 1)


s, t, title, w_chip, per_chip = run(True)
check("chip: known after %.1f s, row 23 %r" % (t / 50, title),
      title == "SPEECH CHIP: ON" and s.v("sp_absent") == 0)
check("chip: no failed word (fails %d), %d words to the chip" % (s.v("sp_fails"), s.sp["words"]),
      s.v("sp_fails") == 0 and s.sp["words"] > 10)
s, t, title, w_none, per_none = run(False)
check("no chip: known after %.1f s, row 23 %r" % (t / 50, title),
      title == "NO SPEECH CHIP - SUBTITLES ONLY" and t < 12 * 50)
check("no chip: the subtitles as fast as with it (%d / %d queue steps in 30 s)" % (w_none, w_chip),
      w_none >= w_chip * 0.8)
check("no chip: no word hangs (%.0f frames a word, with the chip %.0f)" % (per_none, per_chip),
      per_none <= 30)
print("all ok" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)

r"""test_unpack.py: every compressed robot word, spoken in the running game:
each byte the chip gets has to be the one of words/unpacked.prg, no word
fails, the ring never runs empty before a word's end.

usage: python tools\test_unpack.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vzsim import Sim  # noqa: E402

s = Sim()
if not s.packed:
    print("not the packed build (build.bat packed), skipped")
    sys.exit(0)
s.run(20)
for _ in range(3):                              # fire: the briefing, the room
    s.joy[0] = 0xBF
    s.run(3)
    s.joy[0] = 0xFF
    s.run(15)
n = len(s.words)
heard, low, cost = set(), 999, []
for w in list(range(n)) + list(range(n - 1, -1, -1)):
    s.raw[s.L["sp_qhead"]] = s.raw[s.L["sp_qtail"]] = 0
    while s.v("sp_busy"):
        s.run(1)
    s.raw[s.L["sp_queue"]] = w
    s.raw[s.L["sp_qhead"]], s.raw[s.L["sp_qtail"]] = 0, 1
    g = s.good
    for f in range(100):
        s.run(1)
        s.raw[s.L["sp_qtail"]] = s.v("sp_qhead")    # nothing else speaks
        if s.v("sp_busy") and not s.v("sp_pre") and not s.v("wm_done"):
            low = min(low, (s.v("wm_tail") - s.v("wm_head")) & 255)
        if s.good > g and not s.v("sp_busy"):
            heard.add(s.word)
            break
ok = heard == set(range(n)) and not s.bad and s.v("sp_fails") == 0 and low > 0
print("%d of %d words complete, wrong %s, failed %d, ring at least %d bytes: %s"
      % (len(heard), n, s.bad, s.v("sp_fails"), low, "all ok" if ok else "FAILED"))
sys.exit(0 if ok else 1)

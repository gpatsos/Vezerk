r"""test_voice.py: VEZERK in py65: the announcer reads the briefing.
VZ VOICE found (signature), no robot on the briefing page (queue, subtitle
row; "coins detected in pocket" in the first room instead), the page
dark, each phrase lights its line (white), the line before back in its
colours, the pauses, the whole page back at the last phrase; FIRE stops
the speech at once; mission 2 from "your mission" on (a welcome before
it: mission 1 only), a robot talking in the room before is cut off;
without VZ VOICE the page as before.
Built without the announcer (gen_vezerk.py: ANNOUNCER off, ANN_N 0): the
briefing silent, "coins detected in pocket" in the first room, a robot
talking cut off at the next briefing.

usage: python tools\test_voice.py [outdir]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vzsim import Sim, B, ROOT  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(B, "test")
os.makedirs(OUT, exist_ok=True)
ATR = 0x0800
G_PLAY, G_BRIEF = 1, 6
COL_HL = 0x71
ok = True


def check(what, cond):
    global ok
    print("%-64s %s" % (what, "ok" if cond else "FAILED"))
    ok &= bool(cond)
    return cond


ANN_N = 0                                       # as built (vz_conf.inc)
for ln in open(os.path.join(B, "vz_conf.inc")):
    if ln.startswith("ANN_N ="):
        ANN_N = int(ln.split("=")[1])
names, pauses = [], {}
if ANN_N:
    for ln in open(os.path.join(ROOT, "voice", "words.txt")):
        p = ln.split()
        if len(p) >= 4 and p[0].isdigit() and p[1] == "SAY":
            names.append(p[3].split("_", 1)[-1])
    assert len(names) == ANN_N, (names, ANN_N)
    for ln in open(os.path.join(ROOT, "voice", "units.txt")):
        p = ln.split()
        if len(p) == 2 and not ln.startswith("#"):
            pauses[p[0].split("_", 1)[-1]] = int(p[1])


def fire(s, n=3):
    s.joy[0] = 0xBF
    s.run(n)
    s.joy[0] = 0xFF


def tables(s):
    L, raw = s.L, s.raw
    n_all = L["vw_hi"] - L["vw_lo"]
    vw = [raw[L["vw_lo"] + i] | raw[L["vw_hi"] + i] << 8 for i in range(n_all)]
    base = n_all - ANN_N - 1
    cells = [(raw[L["ann_row"] + k], raw[L["ann_c0"] + k], raw[L["ann_len"] + k])
             for k in range(ANN_N)]
    return vw, base, cells


def word_of(vw, ptr):
    for i in range(len(vw) - 1):
        if vw[i] <= ptr < vw[i + 1]:
            return i
    return None


def attr_rows(s):
    return [s.raw[ATR + 40 + i] for i in range(920)]


def queue(s):
    """the speech queue: (entries, phrase numbers) - SP_PAUSE / SP_MARK
    are followed by a value"""
    q = [s.raw[s.L["sp_queue"] + (s.v("sp_qhead") + i) % 64]
         for i in range((s.v("sp_qtail") - s.v("sp_qhead")) % 64)]
    ph, i = [], 0
    while i < len(q):
        if q[i] in (0xFD, 0xFE):
            i += 2
            continue
        if 31 <= q[i] < 31 + ANN_N:
            ph.append(q[i] - 31)
        i += 1
    return q, ph


def robot_in(q):
    """a robot word or a subtitle mark in the queue"""
    i = 0
    while i < len(q):
        if q[i] == 0xFE or q[i] < 31:
            return True
        i += 2 if q[i] == 0xFD else 1
    return False


def to_briefing(s):
    s.run(70)
    fire(s)
    s.run(2)


def listen(s, frames, stop_when=None):
    """run frame by frame: the words started (word, frame) and a picture of
    the highlight each time it changes"""
    vw, _, _ = tables(s)
    started, last, hl = [], None, []
    for f in range(frames):
        s.run(1)
        ptr = s.raw[0x0A] | s.raw[0x0B] << 8
        if s.v("sp_busy") and ptr != last:
            w = word_of(vw, ptr - 2)
            if w is not None and (not started or started[-1][0] != w or ptr - 2 == vw[w]):
                if not started or started[-1][1] != f:
                    started.append((w, f))
            last = ptr
        hl.append((s.v("hl_row"), s.v("hl_c0"), s.v("hl_n")))
        if stop_when and stop_when(started):
            break
    return started, hl


def next_briefing(s, cmds):
    """a robot talking in the room, then mission 2's briefing (brief_draw):
    (the robot was talking, the first chip command after it, queue(s))"""
    cpu = (s.m.pc, s.m.a, s.m.x, s.m.y, s.m.p)       # (like an interrupt)
    for ln in open(os.path.join(B, "vz_data.inc")):  # (constants: not in the labels)
        if ln.startswith("SET_CHICKEN ="):
            s.m.a = int(ln.split("=")[1])
    s.call("say_set")
    s.m.pc, s.m.a, s.m.x, s.m.y, s.m.p = cpu
    s.run(3)
    talk = s.v("sp_busy") == 1 and s.text(24).strip() != ""
    del cmds[:]
    s.raw[s.L["mission_bcd"]] = 2
    s.call("brief_draw")
    return talk, cmds[:1], queue(s)


if not ANN_N:
    # ---------------------------------------- built without the announcer
    s = Sim()
    cmds = []                                   # the command nibbles (strobed)
    s.m.memory.subscribe_to_write([0xFD20], lambda a, v: cmds.append(v & 15) if v & 0x80 else None)
    to_briefing(s)
    q, _ = queue(s)
    check("announcer off: the briefing (game %d) silent, nothing queued, row empty" % s.v("game"),
          s.v("game") == G_BRIEF and not q and not s.v("sp_busy") and not s.text(24).strip())
    s.render(os.path.join(OUT, "voice_none.png"))
    fire(s, 2)
    subs = set()
    for _ in range(250):   # (a word: ~28 frames, as the chip speaks)
        s.run(1)
        subs.add(s.text(24).strip())
    check("the first room: the robots say 'COINS DETECTED IN POCKET'",
          s.v("game") == G_PLAY and "COINS DETECTED IN POCKET" in subs)
    s.run(200)
    talk, first, (q, _) = next_briefing(s, cmds)
    check("the next briefing: a robot talking cut off (STOP), nothing queued, row empty",
          talk and first == [2] and not s.v("sp_busy") and not q and not s.text(24).strip())
    print("all ok" if ok else "FAILURES")
    sys.exit(0 if ok else 1)

# ------------------------------------------------------------- with the voice
s = Sim()
s.run(3)
check("VZ VOICE at $C800: signature recognised (ann_ok)", s.v("ann_ok") == 1)
vw, base, cells = tables(s)
check("phrase table: %d phrases behind the %d robot words" % (ANN_N, base - 1),
      base == 31 and vw[base] == 0xC800 + vw[base] - 0xC800 and vw[base] >= 0xC800)
to_briefing(s)
check("fire on the title: the briefing", s.v("game") == G_BRIEF and s.v("ann_on") == 1)
q, words_q = queue(s)
ptr = s.raw[0x0A] | s.raw[0x0B] << 8               # no robot before it: the
playing = word_of(vw, ptr - 2) if s.v("sp_busy") else None   # first one plays
now = [playing - base] if playing is not None and playing >= base else []
check("queue: all %d phrases (mission 1; %s playing), %d entries"
      % (len(now + words_q), now, len(q)), now + words_q == list(range(ANN_N)) and len(q) < 64)
check("no robot on the briefing page: none queued, the subtitle row empty",
      not robot_in(q) and not s.text(24).strip())
saved = [s.raw[s.L["save_col"] + i] for i in range(920)]
dim = attr_rows(s)
hr, hc, hn = s.v("hl_row"), s.v("hl_c0"), s.v("hl_n")     # (the first line
lit = set(range((hr - 1) * 40 + hc, (hr - 1) * 40 + hc + hn))   # may be lit)
check("the page dark: luminance 1 in rows 1..23 (%d cells lit)" % len(lit),
      all((d & 0x70) == 0x10 and (d & 0x0F) == (o & 0x0F)
          for i, (d, o) in enumerate(zip(dim, saved)) if i not in lit)
      and all(dim[i] == COL_HL for i in lit))
s.render(os.path.join(OUT, "voice_dark.png"))

started, hl = listen(s, 3000, lambda st: st and st[-1][0] == base + ANN_N - 1)
ann_started = [(w - base, f) for w, f in started if w >= base]
check("each phrase spoken once, in order (%d of %d)" % (len(ann_started), ANN_N),
      [k for k, _ in ann_started] == list(range(ANN_N)))
check("no robot word while the announcer reads",
      all(w >= base for w, _ in started) and not s.text(24).strip())
# the pause after each phrase: the sim ends a word after 12 frames
gaps_ok = True
for (k, f0), (k1, f1) in zip(ann_started, ann_started[1:]):
    if f0 == 0:                             # (it began before the listening)
        continue
    want = 12 + pauses[names[k]]
    if not (want <= f1 - f0 <= want + 3):
        gaps_ok = False
        print("   phrase %d -> %d: %d frames, wanted ~%d" % (k, k1, f1 - f0, want))
check("the pauses between the phrases (voice/units.txt)", gaps_ok)
s.render(os.path.join(OUT, "voice_end.png"))
check("the last phrase: the page in its colours again, nothing lit",
      attr_rows(s) == saved and s.v("hl_n") == 0)

# the lines lit one after the other: replay and look at the screen
s = Sim()
to_briefing(s)
vw, base, cells = tables(s)
saved = [s.raw[s.L["save_col"] + i] for i in range(920)]
lit_ok, back_ok, prev = True, True, None
seen = []
for f in range(2400):
    s.run(1)
    cur = (s.v("hl_row"), s.v("hl_c0"), s.v("hl_n"))
    if cur[2] and cur != prev:
        row, c0, n = cur
        seen.append(cur)
        line = [s.raw[ATR + row * 40 + c0 + i] for i in range(n)]
        if any(a != COL_HL for a in line):
            lit_ok = False
        if prev and prev[2]:
            pr, pc, pn = prev
            back = [s.raw[ATR + pr * 40 + pc + i] for i in range(pn)]
            orig = [saved[(pr - 1) * 40 + pc + i] for i in range(pn)]
            if back != orig:
                back_ok = False
        if len(seen) == 3:
            s.render(os.path.join(OUT, "voice_line.png"))
    if cur[2] or prev is None:
        prev = cur
    if s.v("ann_on") and not s.v("sp_busy") and s.v("sp_qhead") == s.v("sp_qtail") \
            and not s.v("sp_wait") and len(seen) > 5:
        break
want_lines = [c for c in cells if c[0]]
check("lit in order: %d lines (%s ...)" % (len(seen), ", ".join("%d/%d" % (r, c) for r, c, _ in seen[:4])),
      seen == want_lines)
check("the line being read: white (COL_HL)", lit_ok)
check("the line before: back in its own colours", back_ok)
# the lit cells are the text of the line (no text left out, no empty cell lit)
txt_ok = True
for r, c0, n in want_lines:
    t = s.text(r) + " "
    if t[c0] == " " or t[c0 + n - 1] == " " or (c0 and t[c0 - 1] != " ") or t[c0 + n] != " " \
            or (r != 15 and (t[:c0].strip() or t[c0 + n:].strip())):
        txt_ok = False
        print("   row %d: lit %d..%d of '%s'" % (r, c0, c0 + n - 1, t))
check("the lit cells cover the line's text exactly", txt_ok)

# FIRE in the middle: the speech stops at once, the game starts
s = Sim()
cmds = []                                   # the command nibbles (strobed)
s.m.memory.subscribe_to_write([0xFD20], lambda a, v: cmds.append(v & 15) if v & 0x80 else None)
to_briefing(s)
started, _ = listen(s, 900, lambda st: any(w == base + 4 for w, _ in st))
busy = s.v("sp_busy")
n0 = len(cmds)
fire(s, 2)
stopped = s.v("ann_on") == 0 and s.v("hl_n") == 0
check("fire while a phrase plays: first command to the chip STOP (%s)" % cmds[n0:n0 + 1],
      busy == 1 and cmds[n0:n0 + 1] == [2])
check("fire: the announcer off, nothing lit, game on",
      stopped and s.v("game") == G_PLAY)
subs = set()
for _ in range(250):
    s.run(1)
    subs.add(s.text(24).strip())
check("the first room: the robots say 'COINS DETECTED IN POCKET' (%d robots)"
      % s.v("robots_left"), "COINS DETECTED IN POCKET" in subs and s.v("say_coins") == 0)
left, ph = queue(s)
check("fire: no phrase left in the queue (%d entries)" % len(left), not ph)
s.render(os.path.join(OUT, "voice_fire.png"))
room_attr = [s.raw[ATR + 40 + i] for i in range(920)]
s.run(200)
check("the room is not touched by the announcer later",
      not any(base <= w for w, _ in listen(s, 200)[0]))

# mission 2: without "welcome"; a robot talking in the room is cut off
talk, first, (q, words_q) = next_briefing(s, cmds)
first2 = names.index("Yourmission")
check("mission 2: from 'your mission' on (%s ...)" % words_q[:3],
      words_q == list(range(first2, ANN_N)))
check("mission 2: the robot talking before cut off (STOP), none queued, row empty",
      talk and first == [2] and s.v("sp_busy") == 0 and not robot_in(q)
      and not s.text(24).strip())

# ------------------------------------------------------------- without it
s = Sim(voice=False)
s.run(3)
check("no VZ VOICE: ann_ok 0", s.v("ann_ok") == 0)
to_briefing(s)
q, ph = queue(s)
check("no VZ VOICE: the page as drawn, no phrase queued",
      s.v("ann_on") == 0 and not ph
      and all((a & 0x70) != 0x10 for a in [s.raw[ATR + 6 * 40 + 1 + i] for i in range(38)]
              if a & 0x0F))
s.render(os.path.join(OUT, "voice_none.png"))

print("all ok" if ok else "FAILURES")
sys.exit(0 if ok else 1)

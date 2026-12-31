r"""test_title.py: VEZERK 64 in py65: the title and its music (title.s, music64.s).

- the robot kinds come up one after the other, at the end each in its colour;
- both versions: all three voices play, notes start on table frequencies, the
  volume rises, the robot speaks at the markers, the music steps back then;
- synth: the filter sweeps, the pulse width moves; traditional: picks, tremolo;
- cursor keys and joystick change the version, its name; the hint comes and goes;
- the end of a version: the other one follows; NTSC: 5 of 6 frames;
- the message about the speech module, with and without it; F: the thin font;
- fire: the game; the effects have the SID again.
usage: python tools\test_title.py synth|trad|rest [outdir]     (parts, to run side by side)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from c64sim import Sim, B, SCR, ATR  # noqa: E402

PART = sys.argv[1] if len(sys.argv) > 1 else "rest"
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(B, "test")
SID = 0xD400
ok = True


def check(what, cond):
    global ok
    print("%-72s %s" % (what, "ok" if cond else "FAILED"), flush=True)
    ok &= bool(cond)
    return cond


s = Sim()
TEASE = [0]
s.m.memory.subscribe_to_write([s.L["mu_tease"]], lambda a, v: TEASE.__setitem__(0, TEASE[0] + (v != 0)))


def key(lines, n=3):
    for r, m in lines:
        s.rows[r] &= ~m & 0xFF
    s.run(n)
    s.rows[:] = [0xFF] * 8
    s.run(4)


RIGHT, UP = [(0, 4)], [(0, 0x80), (1, 0x80)]


def name():
    return s.text(22).strip()


def play(frames):
    FREQ = {s.v("sf_lo", i) | s.v("sf_hi", i) << 8 for i in range(72)}      # (sid_tune changes them on NTSC)
    r = dict(gate=[0] * 3, bad=[], vol=set(), cut=set(), pw=set(), ctl=[[], [], []], words=s.sp["words"], duck=[], tease=0)
    for _ in range(frames):
        s.run(1)
        for k in range(3):
            c = s.raw[SID + 7 * k + 4]
            r["ctl"][k].append(c)
            r["gate"][k] += c & 1
            f = s.raw[SID + 7 * k] | s.raw[SID + 7 * k + 1] << 8
            if k == 0 and c & 1 and r["ctl"][0][-2:-1] == [c & 0xFE] and f not in FREQ and not s.v("s_glide", 0) and not s.v("s_arp", 0):
                r["bad"].append(f)
        v = s.raw[SID + 0x18] & 15
        r["vol"].add(v)
        if s.sp["busy"]:
            r["duck"].append(v)
        r["cut"].add(s.raw[SID + 0x16])
        r["pw"].add(s.raw[SID + 10])
    r["words"] = s.sp["words"] - r["words"]
    r["tease"] = TEASE[0]
    return r


def common(r):
    check("all three voices play (gate frames %s)" % r["gate"], min(r["gate"]) > 100)
    check("notes start on table frequencies (%d off)" % len(r["bad"]), not r["bad"])
    check("the volume rises to %d" % max(r["vol"]), max(r["vol"]) >= 13)
    check("the robot speaks at the %d markers (%d words), the music quieter then (%s)" % (
        r["tease"], r["words"], sorted(set(r["duck"]))), r["tease"] and r["words"] and sum(v > 5 for v in r["duck"]) <= 3 * r["tease"])


if PART == "synth":
    s.run(4)
    common(play(2300))
    r = play(300)
    check("the filter and the pulse width move (%d, %d values)" % (len(r["cut"]), len(r["pw"])), len(r["cut"]) > 10 and len(r["pw"]) > 3)
elif PART == "trad":
    s.run(20)
    key(RIGHT)
    check("cursor right: %r" % name(), name() == "MANDALENA - TRADITIONAL")
    r = play(2300)
    common(r)
    v = r["ctl"][0]
    picks = v.count(0x81)
    again = sum(1 for a, b, c in zip(v, v[1:], v[2:]) if (a, b, c) == (0x41, 0x40, 0x81))
    check("bouzouki: %d picks, %d in the tremolo" % (picks, again), picks > 60 and again > 30)
else:
    THIN = [s.v("font_thin", i) for i in range(512)]
    s.run(20)
    n = Sim(chip=False)
    n.run(20)
    check("the module: %r, without it: %r" % (s.text(23).strip(), n.text(23).strip()),
          s.text(23).strip() == "MAGIC VOICE: ON" and n.text(23).strip() == "NO MAGIC VOICE - SUBTITLES ONLY")
    n.run(200)
    check("then the hint in its place: %r" % n.text(23).strip(), n.text(23).strip() == "CURSOR KEYS: CHANGE MUSIC")
    s = Sim()
    row, tx, col = 14, [s.v("rk_tx", k) for k in range(4)], [s.v("rk_color", k) for k in range(4)]
    first, seen = {}, [set() for _ in range(4)]
    for f in range(200):
        s.run(1)
        for k in range(4):
            c = s.raw[ATR + row * 40 + tx[k]]
            seen[k].add(c)
            if c and k not in first:
                first[k] = f
    check("the robots one after the other (frames %s)" % list(first.values()), list(first) == [0, 1, 2, 3]
          and first[0] >= 24 and all(b - a == 36 for a, b in zip(list(first.values()), list(first.values())[1:])))
    check("over the greys to their colours", all(x == {0, 11, 12, 1, c} for x, c in zip(seen, col))
          and [s.raw[ATR + row * 40 + x] for x in tx] == col)
    check("the name of the music: %r" % name(), name() == "MANDALENA - SYNTH")
    key(RIGHT)
    a = name()
    key(UP)
    b = name()
    s.joy[0] = 0xFF & ~2
    s.run(40)
    s.joy[0] = 0xFF
    s.run(4)
    check("cursor right, up, joystick down (held: only once): %s" % [x[12:] for x in (a, b, name())],
          [x[12:] for x in (a, b, name())] == ["TRADITIONAL", "SYNTH", "TRADITIONAL"])
    key(RIGHT)
    key(RIGHT)
    def letters():
        return bytes(s.raw[0x4000:0x4200])
    bold = letters()
    key([(2, 0x20)], 30)                        # F, held: only once
    thin = letters()
    s.render(os.path.join(OUT, "title_thin.png"))
    key([(2, 0x20)])
    check("F: the thin font and back", thin != bold and thin == bytes(THIN) and letters() == bold)
    hint = []
    for _ in range(200):
        s.run(5)
        hint.append("CHANGE MUSIC" in s.text(23))
    check("the hint comes and goes (%d of 200)" % sum(hint), 25 <= sum(hint) <= 80)
    s.render(os.path.join(OUT, "title_music.png"))
    t = s.v("mu_tune")
    s.raw[s.L["s_end"]] = 1
    s.run(2)
    check("the end: the other version follows", s.v("mu_tune") == t ^ 1 and "SYNTH" in name())
    s.raw[s.L["sp_ntsc"]] = 1
    n0, calls = s.v("mu_lfo"), 60
    s.run(calls)
    if os.environ.get("NTSC") != "1":           # (else c64sim counts steps, not frames)
        check("NTSC: %d of 60 frames" % ((s.v("mu_lfo") - n0) & 255), (s.v("mu_lfo") - n0) & 255 == 50)
        s.raw[s.L["sp_ntsc"]] = 0
    s.joy[0] = 0xEF
    s.run(3)
    s.joy[0] = 0xFF
    s.run(5)
    check("fire: the briefing, the music off, the volume for the effects",
          s.v("game") == 6 and not s.v("mus_on") and s.raw[SID + 0x18] >= 8 and s.raw[SID + 0x17] == 0)
    s.joy[0] = 0xEF
    s.run(3)
    s.joy[0] = 0xFF
    s.run(30)
    s.joy[0] = 0xEF                             # shoot
    heard = False
    for _ in range(8):
        s.run(1)
        heard |= s.raw[SID + 4] == 0x41
    s.joy[0] = 0xFF
    check("the game: the shot is heard, its envelope (game %d)" % s.v("game"), heard and s.v("game") == 1 and s.raw[SID + 5:SID + 7] == [9, 0])
print("all ok" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)

# ----------------------------------------------------------------------
#  gen_vezerk.py - data for VEZERK (Commodore 364 / Plus/4 + Magic
#  Voice speech).  Writes build/vz_data.inc (ca65) and preview pictures.
#
#  Charset (hires text, 256 chars, ROM off):
#    0..63    our own font (screen codes, font_vezerk.py)
#    64..79   electric walls by neighbour mask (N 1, E 2, S 4, W 8);
#             they glow slowly (glow_tab, wall_glow in vezerk.s)
#    80..95   game chars (player, robot, spark, shots, explosion, laser)
#    96..100  terminal (2 chars), power-ups: bonus, laser, extra life
#    128..143 quarter blocks (title logo; the full block on the map)
#    144..175 robot portrait (title), left and mirrored
#    176..    version and year, cut into the logo
#  Speech: the robot vocabulary (words/vocab.prg) is included
#  in the program; word table, names (subtitles), sentence templates.
#  Music: the Greek traditional "Mandalena" in two versions (synth and
#  traditional), with markers where the robot may speak.
# ----------------------------------------------------------------------
import math
import os
import random
import shutil

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
os.makedirs(BUILD, exist_ok=True)
# VICE: its folder (for the YAPE palette); set the
# environment variable VICE to use another one
VICE = os.environ.get("VICE", r"D:\Emulatoren\GTK3VICE-3.6.1-win64")
# the robot words, encoded for the T6721A (vocab.prg, words.txt)
ROBOT = os.path.join(HERE, "words")

# build.bat packed: the compressed words (packed.bin, unpack.s)
PACKED = os.environ.get("VZ_PACKED", "") == "1"

from font_vezerk import font_bytes, ORDER as FONT_ORDER   # noqa: E402
# screen codes 0..63, our own font in two styles: bold in the charset,
# thin as font_thin (F on the title switches, set_font in vezerk.s)
FONT = font_bytes("bold")
FONT_THIN = font_bytes("thin")

pal = []
for ln in open(os.path.join(VICE, "PLUS4", "yape-pal.vpl")):
    p = ln.split()
    if len(p) >= 3 and not ln.startswith("#"):
        pal.append(tuple(int(v, 16) for v in p[:3]))
assert len(pal) >= 128


def scode(ch):
    o = ord(ch)
    if 65 <= o <= 90:
        return o - 64
    if 32 <= o <= 63:
        return o
    if ch == "@":
        return 0
    if ch in "[]":
        return 27 if ch == "[" else 29
    return 32


def glyph(rows):
    assert len(rows) == 8, rows
    out = []
    for r in rows:
        assert len(r) == 8, r
        b = 0
        for c in r:
            b = b << 1 | (c == "#")
        out.append(b)
    return out


def mirror(g):
    return [int("{:08b}".format(b)[::-1], 2) for b in g]


cs = bytearray(2048)
cs[0:512] = FONT
consts = {}


def put_char(code, data):
    cs[code * 8:code * 8 + 8] = bytes(data)


# ---------------------------------------------------------------------- walls
N, E, S, W = 1, 2, 4, 8


def wall_glyph(mask):
    """a wall char: lines 2 pixels thick from the middle to the neighbours"""
    g = [[0] * 8 for _ in range(8)]
    for y in (3, 4):
        for x in (3, 4):
            g[y][x] = 1
    for i in range(8):
        if mask & N and i < 3 or mask & S and i > 4:
            g[i][3] = g[i][4] = 1
        if mask & W and i < 3 or mask & E and i > 4:
            g[3][i] = g[4][i] = 1
    return [int("".join(str(v) for v in row), 2) for row in g]


CH_WALL = 64
for m in range(16):
    put_char(CH_WALL + m, wall_glyph(m))
# the walls glow (wall_glow in vezerk.s): their colour, light blue, in 16
# steps of 8 frames, the brightness (luminance) 7 down to 3 and up again
GLOW_TAB = [int(round(5 + 2 * math.cos(2 * math.pi * i / 16))) << 4 | 0x0D for i in range(16)]

# ---------------------------------------------------------------------- game chars
P_R0 = glyph([
    "...##...",
    "...##...",
    "..####..",
    ".#.#####",
    "...##...",
    "..#..#..",
    "..#..#..",
    ".##..##.",
])
P_R1 = glyph([
    "...##...",
    "...##...",
    "..####..",
    ".#.#####",
    "...##...",
    "..#.#...",
    ".#...#..",
    "##....#.",
])
P_D0 = glyph([
    "#..##..#",
    "...##...",
    ".######.",
    "#..##..#",
    "...##...",
    "..#..#..",
    ".#....#.",
    "#......#",
])
P_D1 = glyph([
    ".#.##.#.",
    "#.####.#",
    "...##...",
    ".#.##.#.",
    "#..##..#",
    ".#....#.",
    "..#..#..",
    ".#....#.",
])
# the robots: 4 kinds, each its own char (CH_ROBOT + kind), colour, pace,
# aim, wits and points (vezerk.s: place_robots picks the kind by the
# level's mix lv_mix; robot_act, robot_try, kill_robot).  The title shows
# them with their points, one after the other (rk_reveal).  8 frames each
# (8 ticks each): the eye scans the visor slit (row 2; ROB_EYE: its x, a
# stop at each end), the legs step.  One colour per char: the eye has the
# robot's colour.
#   dper   TV frames added to the level's pace per step (lv_period)
#   fire   chance to shoot when in line with you (of 256; 0: never)
#   cool   steps after a shot before the next one
#   smart  chance not to walk into a wall or another robot (of 256)
KINDS = [
    dict(name="DRONE", color=0x54, dper=12, fire=0, cool=4, smart=80, pts=50,
         body=["..####..",             # a ball of a head on a stand
               ".######.",
               "##....##",             # the visor slit with the eye (row 2)
               ".######.",
               "..####..",
               "...##...",
               "..####.."],
         legs=[".#....#.", "..#..#.."]),
    dict(name="GUARD", color=0x77, dper=4, fire=110, cool=5, smart=150, pts=100,
         body=["...##...",             # the cone, flat on top (the title robots)
               "..####..",
               ".#....#.",
               ".######.",
               "...##...",             # the neck in the gap
               "##.##.##",             # shoulder pads, the chest
               "#.####.#"],            # arms, chest
         legs=["..#..#..", ".#....#."]),
    dict(name="HUNTER", color=0x68, dper=-2, fire=180, cool=4, smart=220, pts=200,
         body=["#......#",             # horns
               ".######.",
               ".#....#.",
               ".######.",
               "#..##..#",             # claws up, the neck
               "########",             # wide shoulders
               "#.####.#"],
         legs=["..#..#..", ".#....#."]),
    dict(name="KILLER", color=0x62, dper=-6, fire=240, cool=2, smart=250, pts=500,
         body=[".#.##.#.",             # a spiked crest
               "########",
               "#......#",             # a wide visor
               "########",
               ".#.##.#.",
               "########",             # armour
               "##.##.##"],
         legs=["##....##", ".##..##."]),
]
ROB_EYE = [2, 3, 4, 5, 5, 4, 3, 2]
ROB = []                                # ROB[kind][frame]: 8 bytes
for kd in KINDS:
    ROB.append([])
    for f, ex in enumerate(ROB_EYE):
        assert kd["body"][2][ex] == "."
        rows = kd["body"] + [kd["legs"][f % 2]]
        rows[2] = rows[2][:ex] + "#" + rows[2][ex + 1:]
        ROB[-1].append(glyph(rows))
assert len(KINDS) == 4 and len(ROB_EYE) == 8    # common_frame: 32 bytes a frame
for kd in KINDS:
    assert kd["color"] & 0x0F and kd["color"] < 0x80     # (rk_reveal: a hue, no blinking)
    assert 0 < kd["pts"] < 10000 and -8 <= kd["dper"] <= 20
# the mix of the kinds by level (vezerk.s: level 0..8, lv_period etc.):
# percent of each kind; place_robots: random & 127 against the sums
LV_MIX = [(70, 30, 0, 0), (50, 40, 10, 0), (35, 45, 20, 0), (25, 45, 25, 5),
          (15, 45, 30, 10), (10, 40, 35, 15), (5, 35, 40, 20), (0, 30, 45, 25),
          (0, 25, 45, 30)]
LV_THR = []
for mix in LV_MIX:
    assert len(mix) == 4 and sum(mix) == 100
    LV_THR += [round(128 * sum(mix[:i + 1]) / 100) for i in range(3)]
# the title's robot row (row MENU_Y + 2): each robot at RK_TX, its points 2
# columns on, in its colour; they fade in one after the other (rk_reveal:
# from frame RK_T0 of the title, a luminance step every 4 frames)
RK_TX = [8, 14, 21, 28]
RK_T0 = [24, 60, 96, 132]
_row = [" "] * 40
for kd, x in zip(KINDS, RK_TX):
    assert len(str(kd["pts"])) <= 3
    for i, c in enumerate(str(kd["pts"])):
        _row[x + 2 + i] = c
ROBOT_ROW = "".join(_row)[RK_TX[0] + 2:].rstrip()      # printed from column 10
assert all(RK_TX[i] + 5 < RK_TX[i + 1] for i in range(3)) and RK_TX[-1] + 4 < 35


def spark_frame(seed):
    rng = random.Random(seed)
    g = [[0] * 8 for _ in range(8)]
    for y in (3, 4):
        for x in (3, 4):
            g[y][x] = 1
    dirs = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)]
    rng.shuffle(dirs)
    for dx, dy in dirs[:5]:
        x, y = 3.5 + dx * 0.5, 3.5 + dy * 0.5
        for k in range(rng.randrange(2, 4)):
            x += dx + rng.choice((-1, 0, 0, 1)) * (dy != 0) * 0.5
            y += dy + rng.choice((-1, 0, 0, 1)) * (dx != 0) * 0.5
            xi, yi = int(round(x)), int(round(y))
            if 0 <= xi < 8 and 0 <= yi < 8:
                g[yi][xi] = 1
    return [int("".join(str(v) for v in row), 2) for row in g]


SPARK = [spark_frame(s) for s in (11, 23, 37, 41)]
PBH = glyph(["........", "........", "........", ".######.",
             ".######.", "........", "........", "........"])
PBV = glyph(["........", "...##...", "...##...", "...##...",
             "...##...", "...##...", "...##...", "........"])
RB = [glyph(r) for r in (
    ["........", "...#....", "..###...", ".#####..",
     "..###...", "...#....", "........", "........"],
    ["........", ".#...#..", "..#.#...", "...#....",
     "..#.#...", ".#...#..", "........", "........"],
)]
EXPL = [glyph(r) for r in (
    ["........",
     "..#.#...",
     "...#.#..",
     ".##.##..",
     "..#.#...",
     ".#.#.#..",
     "........",
     "........"],
    ["#..#..#.",
     ".#.#.#..",
     "..#.#...",
     "###.###.",
     "..#.#...",
     ".#.#.#..",
     "#..#..#.",
     "........"],
    ["#.....#.",
     "...#....",
     ".#....#.",
     "........",
     "#..#...#",
     "......#.",
     ".#.#....",
     "#......#"],
)]

# the laser beam (red), the terminal (2 chars), the power-ups
LZH = glyph(["........", "........", "........", "########",
             "########", "........", "........", "........"])
LZV = glyph(["...##..."] * 8)
TERM = ["################",              # a mainframe: screen and lights
        "#......##.#.#.##",
        "#.####.#.#.#.#.#",
        "#.#..#.##.#.#.##",
        "#.####.#.......#",
        "#......#.#####.#",
        "################",
        "##............##"]
IBON = glyph(["...##...",                   # bonus: a gem
              "..#..#..",
              ".#.##.#.",
              "#.####.#",
              ".#.##.#.",
              "..#..#..",
              "...##...",
              "........"])
ILAS = glyph(["........",                   # laser: a ray gun
              "...#....",
              "#######.",
              "########",
              "#######.",
              ".##.....",
              ".##.....",
              "........"])
ILIFE = glyph(["........",                  # extra life: a heart
               ".##.##..",
               "#######.",
               "#######.",
               ".#####..",
               "..###...",
               "...#....",
               "........"])
IMAP = glyph(["#######.",                   # the map: a plan of rooms
              "#..#..#.",
              "#..#..#.",
              "##.####.",
              "#.....#.",
              "#..#..#.",
              "#######.",
              "........"])
IEMP = glyph(["....##..",                   # EMP: a lightning bolt
              "...##...",
              "..##....",
              ".######.",
              "....##..",
              "...##...",
              "..##....",
              "........"])
ISHLD = glyph(["#######.",                  # the shield: a shield with a cross
               "#.....#.",
               "#..#..#.",
               "#.###.#.",
               "#..#..#.",
               ".#...#..",
               "..###...",
               "........"])
ITIME = glyph(["#######.",                  # the time capsule: an hourglass,
               ".#...#..",                  # the sand down
               "..#.#...",
               "...#....",
               "..###...",
               ".#####..",
               "#######.",
               "........"])
IGUN = glyph(["........",                   # the machine gun: barrel, magazine
              "..#.....",
              "########",
              "#######.",
              "##.##...",
              "#...##..",
              "....##..",
              "........"])
# the power-ups CH_IBON..CH_IGUN one after the other (player_step: a
# power-up is taken), then the robots (CH_ROBOT + kind)
CH = dict(CH_PR0=80, CH_PR1=81, CH_PL0=82, CH_PL1=83, CH_PD0=84, CH_PD1=85,
          CH_SPARK=87, CH_PBH=88, CH_PBV=89, CH_RB=90,
          CH_EX0=91, CH_EX1=92, CH_EX2=93, CH_LZH=94, CH_LZV=95,
          CH_TERM0=96, CH_TERM1=97, CH_IBON=98, CH_ILAS=99, CH_ILIFE=100,
          CH_IMAP=101, CH_IEMP=102, CH_ISHLD=103, CH_ITIME=104, CH_IGUN=105,
          CH_ROBOT=108, CH_QB=128, CH_PORT=144, CH_PORTM=160)   # robots 108..111
put_char(CH["CH_LZH"], LZH)
put_char(CH["CH_LZV"], LZV)
put_char(CH["CH_TERM0"], glyph([r[:8] for r in TERM]))
put_char(CH["CH_TERM1"], glyph([r[8:] for r in TERM]))
put_char(CH["CH_IBON"], IBON)
put_char(CH["CH_ILAS"], ILAS)
put_char(CH["CH_ILIFE"], ILIFE)
put_char(CH["CH_IMAP"], IMAP)
put_char(CH["CH_IEMP"], IEMP)
put_char(CH["CH_ISHLD"], ISHLD)
put_char(CH["CH_ITIME"], ITIME)
put_char(CH["CH_IGUN"], IGUN)
put_char(CH["CH_PR0"], P_R0)
put_char(CH["CH_PR1"], P_R1)
put_char(CH["CH_PL0"], mirror(P_R0))
put_char(CH["CH_PL1"], mirror(P_R1))
put_char(CH["CH_PD0"], P_D0)
put_char(CH["CH_PD1"], P_D1)
for _k in range(len(KINDS)):
    put_char(CH["CH_ROBOT"] + _k, ROB[_k][0])
put_char(CH["CH_SPARK"], SPARK[0])
put_char(CH["CH_PBH"], PBH)
put_char(CH["CH_PBV"], PBV)
put_char(CH["CH_RB"], RB[0])
for i, g in enumerate(EXPL):
    put_char(CH["CH_EX0"] + i, g)

# quarter blocks: bit 0 top left, 1 top right, 2 bottom left, 3 bottom right
for q in range(16):
    rows = []
    for y in range(8):
        top = y < 4
        lb = q & (1 if top else 4)
        rb = q & (2 if top else 8)
        rows.append((0xF0 if lb else 0) | (0x0F if rb else 0))
    put_char(CH["CH_QB"] + q, rows)

# ---------------------------------------------------------------------- robot portrait
PORT_HALF = [                           # a cone head (left half, mirrored)
    "................",   # 0
    "................",
    ".............###",   # 2: the head: the cone, flat on top (light grey)
    "............####",
    "...........#####",
    "..........######",
    ".........#######",
    "........##......",   # 7: the visor slit, rows 7..10, in the middle of the head
    "........##......",   # 8: the eye, rows 8..9 (EYE_ROW), drawn by port_eye;
    ".......###......",   #    the red face from row 8 (char row 1: the eye red)
    "......####......",
    "......##########",
    ".....###########",
    ".....###########",
    "....############",   # 14: the rim
    ".....###########",
    ".............###",   # 16: the gap between head and body, the neck
    ".............###",
    "..#####....#####",   # 18: shoulder pad (a rivet), chest (lit from above)
    ".#######..######",
    "###.####.#######",
    "########.#######",
    "########.###....",   # 22: the vent grille
    "########.#######",
    ".######..###....",   # 24: the arms (dark), the chest
    ".######..#######",
    ".######..###....",
    ".######..#######",
    ".........###....",   # 28: the elbows
    ".######..#######",
    ".######..#######",
    ".######..#######",
]
PORT = [h + h[::-1] for h in PORT_HALF]
# the eye: EYE_W x EYE_H pixels from row EYE_ROW, its left pixel at EYE_X
# (inside the slit, a pixel away from its edges); in the middle of the slit
# and of the head (rows HEAD_TOP..15), in the red char row EYE_CROW;
# eye_rows: for each position 16 bytes, the left robot (char 0..3, each
# its EYE_H rows), then the right one (mirrored: both look to the middle
# at the same time); eye_pos: a back and forth in 64 frames
EYE_ROW, EYE_W, EYE_H = 8, 4, 2
EYE_X = range(11, 18)
HEAD_TOP = min(y for y in range(16) if "#" in PORT[y])
assert EYE_ROW // 8 == (EYE_ROW + EYE_H - 1) // 8                 # one char row
assert EYE_ROW - HEAD_TOP == 15 - (EYE_ROW + EYE_H - 1)           # mid-head
assert len(EYE_X) * 8 * EYE_H <= 256
eye_rows = []
for x in EYE_X:
    rows = []
    for y in range(EYE_ROW - 1, EYE_ROW + EYE_H + 1):
        row = list(PORT[y])
        assert all(ch == "." for ch in row[x - 1:x + EYE_W + 1]), (x, y)
        if EYE_ROW <= y < EYE_ROW + EYE_H:
            row[x:x + EYE_W] = "#" * EYE_W
            rows.append("".join(row))
    for side in (rows, [r[::-1] for r in rows]):
        for cx in range(4):
            eye_rows += [int(r[cx * 8:cx * 8 + 8].replace(".", "0").replace("#", "1"), 2) for r in side]
eye_pos = [int(round((len(EYE_X) - 1) * (1 - math.cos(2 * math.pi * t / 64)) / 2)) for t in range(64)]
for cy in range(4):
    for cx in range(4):
        rows = [PORT[cy * 8 + y][cx * 8:cx * 8 + 8] for y in range(8)]
        g = glyph(rows)
        put_char(CH["CH_PORT"] + cy * 4 + cx, g)
        put_char(CH["CH_PORTM"] + cy * 4 + (3 - cx), mirror(g))
# the colour of each of the 16 chars (4 rows of 4): the cone light grey,
# the face red, neck / shoulder pads / chest top lit, arms dark, chest grey;
# PORT_COLM: the same for the right robot (mirrored)
PORT_COL = [0x61, 0x61, 0x61, 0x61,
            0x42, 0x42, 0x42, 0x42,
            0x51, 0x51, 0x51, 0x51,
            0x31, 0x41, 0x41, 0x31]
PORT_COLM = [PORT_COL[r * 4 + 3 - c] for r in range(4) for c in range(4)]
assert {PORT_COL[(EYE_ROW // 8) * 4 + x // 8]                     # the eye: red
        for x in range(EYE_X[0], EYE_X[-1] + EYE_W)} == {0x42}

# ---------------------------------------------------------------------- logo
# 10 x 14 fat pixels (2 x 2 per char), strokes 3 wide, bars 2 high
LETTERS = {
    "V": ["###....###", "###....###", "###....###", "###....###", "###....###",
          ".###..###.", ".###..###.", ".###..###.", "..######..", "..######..",
          "...####...", "...####...", "....##....", "....##...."],
    "E": ["##########", "##########", "###.......", "###.......", "###.......",
          "###.......", "########..", "########..", "###.......", "###.......",
          "###.......", "###.......", "##########", "##########"],
    "Z": ["##########", "##########", ".......###", "......###.", "......###.",
          ".....###..", "....###...", "...###....", "..###.....", ".###......",
          ".###......", "###.......", "##########", "##########"],
    "R": ["#########.", "##########", "###....###", "###....###", "###....###",
          "###....###", "##########", "#########.", "###..###..", "###...###.",
          "###...###.", "###....###", "###....###", "###....###"],
    "K": ["###....###", "###...###.", "###...###.", "###..###..", "###..###..",
          "###.###...", "######....", "######....", "###.###...", "###..###..",
          "###..###..", "###...###.", "###...###.", "###....###"],
}
WORD = "VEZERK"
LW, LH, GAP = 10, 14, 2
assert all(len(g) == LH and all(len(r) == LW for r in g) for g in LETTERS.values())
total_w = len(WORD) * LW + (len(WORD) - 1) * GAP
fat = [[0] * 80 for _ in range(LH)]
x0 = (80 - total_w) // 2
for i, ch in enumerate(WORD):
    for y, row in enumerate(LETTERS[ch]):
        for x, c in enumerate(row):
            if c == "#":
                fat[y][x0 + i * (LW + GAP) + x] = 1
LOGO_ROWS = LH // 2
logo_map = []
for cy in range(LOGO_ROWS):
    for cx in range(40):
        q = (fat[2 * cy][2 * cx] | fat[2 * cy][2 * cx + 1] << 1 |
             fat[2 * cy + 1][2 * cx] << 2 | fat[2 * cy + 1][2 * cx + 1] << 3)
        logo_map.append(CH["CH_QB"] + q if q else 32)

# the version and the year, small, cut out of the bottom bars of the Z and the E
# beside it, at the right (one char row, 40 x 8 pixels each): the chars there become own chars, the
# logo's block with the letters' pixels dark
VERSION, YEAR = "V1.1", "2026"
TINY = {                                # 6 pixels high
    "V": ["#...#", "#...#", "#...#", ".#.#.", ".#.#.", "..#.."],
    ".": [".", ".", ".", ".", ".", "#"],
    "0": [".###.", "#...#", "#...#", "#...#", "#...#", ".###."],
    "1": [".#.", "##.", ".#.", ".#.", ".#.", "###"],
    "2": [".###.", "#...#", "...#.", "..#..", ".#...", "#####"],
    "6": [".###.", "#....", "####.", "#...#", "#...#", ".###."],
}
BAR_Y, BAR_W = 12, 10                    # the bar in the letter (fat pixels)
CH_VER = CH["CH_PORTM"] + 16
ver_chars = 0
for text, i in ((VERSION, 2), (YEAR, 3)):
    assert WORD[i] in "ZE" and BAR_Y % 2 == 0
    rows = [".".join(TINY[c][y] for c in text) for y in range(6)]
    left = (x0 + i * (LW + GAP)) * 4 + BAR_W * 4 - len(rows[0]) - 2
    for cx in range(left // 8, (left + len(rows[0]) - 1) // 8 + 1):
        m = BAR_Y // 2 * 40 + cx
        g = list(cs[logo_map[m] * 8:logo_map[m] * 8 + 8])
        for y in range(6):
            for x, c in enumerate(rows[y]):
                if c == "#" and (left + x) // 8 == cx:
                    bit = 0x80 >> (left + x) % 8
                    assert g[y + 1] & bit, "the text is wider than the bar"
                    g[y + 1] &= ~bit
        put_char(CH_VER + ver_chars, g)
        logo_map[m] = CH_VER + ver_chars
        ver_chars += 1
assert CH_VER + ver_chars <= 256

# ---------------------------------------------------------------------- vocabulary
if PACKED:      # its words are in the order of the alphabet: wm_map (format: unpack.s)
    tab = open(os.path.join(ROBOT, "packed.bin"), "rb").read()
    assert tab[2:6] == bytes([6, 2, 4, 6]), "packed.bin: other settings than unpack.s"
    wm_off = [tab[6 + 2 * i] | tab[7 + 2 * i] << 8 for i in range(7)]
    wm_n = [sum(tab[o + 1:o + 1 + tab[o]]) for o in wm_off[3:6]]  # sounds in the tables
    nwords = ((tab[wm_off[6]] | tab[wm_off[6] + 1] << 8) - wm_off[6]) // 2
    offs = []
else:
    src = open(os.path.join(ROBOT, "vocab.prg"), "rb").read()
    assert src[0] | src[1] << 8 == 0x6000
    tab = src[2:]
    nwords = ((tab[0] << 8 | tab[1]) - 4) // 2
    offs = [tab[4 + 2 * i] << 8 | tab[5 + 2 * i] for i in range(nwords)] + [len(tab)]
    for i in range(nwords):
        assert tab[offs[i]] == 0x0A, "word %d: header %02X" % (i, tab[offs[i]])
open(os.path.join(BUILD, "vocab.bin"), "wb").write(tab)
names = []
for ln in open(os.path.join(ROBOT, "words.txt")):
    p = ln.split()
    if len(p) >= 4 and p[0].isdigit() and p[1] == "SAY":
        names.append(p[3].upper())
assert len(names) == nwords, (len(names), nwords)
WI = {n: i for i, n in enumerate(names)}

# ---------------------------------------------------------------------- sentences
GROUPS = {
    "T": ["HUMANOID", "INTRUDER"],
    "V": ["KILL", "ATTACK", "CHARGE", "SHOOT", "DESTROY", "GET", "FIGHT"],
}
GI = {g: i for i, g in enumerate(GROUPS)}
SETS = {
    "ENTER": ["INTRUDER ALERT", "INTRUDER ALERT INTRUDER ALERT", "HUMANOID DETECTED",
              "INTRUDER DETECTED", "V THE T", "ALERT ALERT", "CHARGE", "ATTACK",
              "V IT", "MUST V THE T", "INTRUDER DETECTED V IT"],
    "TAUNT": ["WHERE IS IT", "THERE IT IS", "NO ESCAPE", "V THE T", "THE T MUST NOT ESCAPE",
              "MUST V THE T", "V IT", "WHERE IS THE T", "THERE IS THE T", "HUMANOID DETECTED"],
    "SPARK": ["THE INTRUDER MUST NOT ESCAPE", "NO ESCAPE", "MUST NOT ESCAPE",
              "THE HUMANOID MUST NOT ESCAPE", "NO ESCAPE NO ESCAPE"],
    "DEATH": ["GOT THE T", "GOT IT", "GOT THE T GOT THE T", "GOT THE HUMANOID"],
    "CHICKEN": ["CHICKEN FIGHT LIKE A ROBOT", "CHICKEN", "FIGHT LIKE A ROBOT",
                "CHICKEN CHICKEN"],
    "HIT": ["HELP", "NO", "HELP HELP", "NO NO"],
    "START": ["COINS DETECTED IN POCKET"],
    "OVER": ["GOT THE INTRUDER", "GOT THE HUMANOID", "NO ESCAPE"],
    # the mission: the alarm at the terminal, the robots on your way out
    "ALERT": ["INTRUDER ALERT INTRUDER ALERT", "ALERT ALERT ALERT",
              "INTRUDER ALERT DESTROY THE INTRUDER"],
    "ESCAPE": ["NO ESCAPE", "THE INTRUDER MUST NOT ESCAPE", "MUST NOT ESCAPE",
               "THE HUMANOID MUST NOT ESCAPE", "NO ESCAPE NO ESCAPE", "V THE T",
               "INTRUDER ALERT"],
    # title tune: short phrase in the one-bar break, longer one in the two-bar break
    "TEASE1": ["INTRUDER ALERT", "NO ESCAPE", "ALERT ALERT", "KILL IT", "WHERE IS IT",
               "CHICKEN", "GOT IT", "HELP", "SHOOT IT", "DESTROY", "ATTACK"],
    "TEASE2": ["COINS DETECTED IN POCKET", "CHICKEN FIGHT LIKE A ROBOT", "HUMANOID DETECTED",
               "THE INTRUDER MUST NOT ESCAPE", "V THE T", "INTRUDER ALERT INTRUDER ALERT",
               "THERE IT IS", "MUST V THE T", "GOT THE T GOT THE T"],
}
used = set()
templates = {}
for s, lst in SETS.items():
    out = []
    for t in lst:
        b = []
        for w in t.split():
            if w in GROUPS:
                b.append(0x80 | GI[w])
                used.update(GROUPS[w])
            else:
                assert w in WI, (s, t, w)
                b.append(WI[w])
                used.add(w)
        out.append(b + [0xFF])
    templates[s] = out
print("words never used:", sorted(set(names) - used))

# ---------------------------------------------------------------------- title music
# "Mandalena" / "Mantalio" (Άιντε Μανταλιώ και Μανταλένα), a Greek
# traditional zeibekiko: composer unknown, on record since 1906 (the
# rebetiko archive of the University of the Aegean, vmrebetiko.aegean.gr,
# item 4048: Marika Papagika, New York 1926).  The melody below is in ABC
# notation.  The two arrangements (synth and traditional) are our own.
MANDALENA_ABC = r"""
X: 8
T: Aide Mandalyo
T: Zeimbekiko
O: Greece
N: The rhythm can be thought of as 4/4+5/4.   Transcribed in a manner
N: that emphasizes the 3-3-2 3-3-2-2 beat that is typically used.
M: 18/8
L: 1/8
P: (ABA)x3
K: D
|: "D"FF/G/F "D"ED2 "D"F2 "A"FE/F/E "D"DDE "D"FG "A"A2 |
   "D"FF/G/F "D"ED2 "D"F2 "A"FE/F/E "D"DD2 "D"D2 "D"D2 :|
"G"G3 "G"G3 "G"G2 "G"GG/A/G "D"FA2 "D"^GA "D"F2 |
"D"zAB "D"=cdc "D"BA "D"^GAB "D"GA2 "D"A2 "D"F2 |
"G"G3 "G"G3 "G"G2 "G"GG/A/G "D"FA2 "D"^GA "D"F2 |
"A"zA2 "A"A3 "A"ED "A"CDE   "D"CD2 "D"D2 "D"D2 ||
"""
STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def parse_abc(text, sharps="FC"):
    """the bars of an ABC tune (key with these sharps): each bar a list of
    (midi or None for a rest, eighths) and a list of (eighth, chord)"""
    music = " ".join(ln for ln in text.strip().splitlines()
                     if not (len(ln) > 1 and ln[1] == ":" and ln[0].isalpha()))
    bars, notes, chords, acc, pos, i = [], [], [], {}, 0.0, 0
    while i < len(music):
        c = music[i]
        if c == '"':
            j = music.index('"', i + 1)
            chords.append((pos, music[i + 1:j]))
            i = j + 1
        elif c in "|:":
            while i < len(music) and music[i] in "|:":
                i += 1
            if notes:
                bars.append((notes, chords))
            notes, chords, acc, pos = [], [], {}, 0.0
        elif c.isspace():
            i += 1
        else:
            alter = None
            if c in "^_=":
                alter = {"^": 1, "_": -1, "=": 0}[c]
                i += 1
                c = music[i]
            i += 1
            if c == "z":
                midi = None
            else:
                octave = 4 if c.isupper() else 5
                while i < len(music) and music[i] in "',":
                    octave += 1 if music[i] == "'" else -1
                    i += 1
                key = (c.upper(), octave)       # an accidental holds in the bar
                if alter is not None:
                    acc[key] = alter
                alter = acc.get(key, 1 if c.upper() in sharps else 0)
                midi = 12 * (octave + 1) + STEPS[c.upper()] + alter
            num = ""
            while i < len(music) and music[i].isdigit():
                num += music[i]
                i += 1
            length = float(num or 1)
            while i < len(music) and music[i] == "/":
                length /= 2
                i += 1
            notes.append((midi, length))
            pos += length
    return bars


MELODY = parse_abc(MANDALENA_ABC)       # A1 A2 B1 B2 B3 B4
assert len(MELODY) == 6 and all(sum(l for _, l in n) == 18 for n, _ in MELODY)
PART_A = [0, 1, 0, 1]                   # |: A1 A2 :|
PART_B = [2, 3, 4, 5]
GROUPS9 = [3, 3, 2, 3, 3, 2, 2]         # the zeibekiko beat, in eighths
NAMES12 = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def midi_of(name):
    """"F#4" -> 66"""
    return 12 * (int(name[-1]) + 1) + NAMES12.index(name[:-1])


def note_reg(midi):
    f = 440.0 * 2 ** ((midi - 69) / 12)
    v = int(round(1024 - 111860.78 / f))
    assert 0 <= v < 1024, midi
    return v


# note numbers of the player: A2 (110 Hz, TED's lowest) = 0, in semitones
MU_BASE = 45
MU_NOTES = 48
note_tab = [note_reg(MU_BASE + n) for n in range(MU_NOTES)]
vib_tab = [max(1, int(round((1024 - v) * 0.0046))) for v in note_tab]    # ~8 cents


def nn(x):
    m = midi_of(x) if isinstance(x, str) else x
    assert 0 <= m - MU_BASE < MU_NOTES, x
    return m - MU_BASE


class Chan:
    """the byte stream of one voice (see the music player in vezerk.s)"""

    def __init__(self):
        self.b = []
        self.t = 0                      # frames so far

    def put(self, *bs):
        self.b += [x & 255 for x in bs]

    def _timed(self, first, d, then=0xE0):
        while d > 0:
            k = min(d, 255)
            self.put(*(first + [k]))
            first = [then]
            self.t += k
            d -= k

    def note(self, x, d):
        self._timed([nn(x)], d)

    def rest(self, d):
        self._timed([0x60], d, 0x60)

    def hold(self, d):
        self._timed([0xE0], d)

    def strum(self, d):
        self._timed([0xF0], d)

    def tick(self, x, d):
        assert d <= 255
        self.put(0xF1, nn(x), d)
        self.t += d

    def vib(self, delay, depth):
        self.put(0xE1, delay, 0xE2, depth)

    def glide(self, x):
        self.put(0xE3, x)

    def gate(self, x):
        self.put(0xE4, x)

    def gap(self, x):
        self.put(0xE5, x)

    def volume(self, v, rate):
        self.put(0xE6, v, rate)

    def mode(self, m):
        self.put(0xE7, m)

    def chord(self, notes):
        self.put(0xE8, *[nn(x) for x in notes])

    def arp(self, rate):
        self.put(0xE9, rate)

    def echo(self, d):
        self.put(0xEA, d)

    def tease(self, n):
        self.put(0xEB, n)

    def end(self):
        self.put(0xFF)


def sync(*chans):
    assert len({c.t for c in chans}) == 1, [c.t for c in chans]


def chord_at(chords, pos):
    name = chords[0][1]
    for p, c in chords:
        if p <= pos:
            name = c
    return name


# --- the traditional version: bouzouki-like lead with tremolo on long
# notes, bass and chord strums in the 3-3-2 3-3-2-2 beat, a noise tick
T8_TRAD = 12                            # frames per eighth (1/4 = 125 bpm)
TRAD_BASS = {"D": ("D3", "A2"), "G": ("G3", "D3"), "A": ("A2", "E3")}
TRAD_CHORD = {"D": ["D3", "F#3", "A3", "D4"], "G": ["G3", "B3", "D4", "G4"],
              "A": ["A2", "C#3", "E3", "A3"]}


def trad_lead(ch, bars):
    for b in bars:
        for midi, l in MELODY[b][0]:
            d = int(l * T8_TRAD)
            if midi is None:
                ch.rest(d)
                continue
            g = 4 if l >= 3 else 0
            if g != ch.trem:
                ch.gate(g)
                ch.trem = g
            ch.note(midi, d)


def trad_beat(ch, chords, last=False):
    pos = 0
    for gi, gl in enumerate(GROUPS9):
        c = chord_at(chords, pos)
        d = gl * T8_TRAD
        if gi in (0, 3):                # bass: root, then the fifth
            ch.note(TRAD_BASS[c][0 if gi == 0 else 1], d - 6)
            ch.rest(6)
        elif gi == 6:                   # "tsak" into the next bar
            ch.tick("C#6", d)
        else:                           # strum: the chord in 6 frames
            if c != ch.ch_now:
                ch.chord(TRAD_CHORD[c])
                ch.ch_now = c
            ch.strum(6)
            ch.rest(d - 6)
        pos += gl
        if last and gi == 1:
            ch.rest(sum(GROUPS9[2:]) * T8_TRAD)
            return


def trad_tune():
    c1, c2 = Chan(), Chan()
    c1.trem, c2.ch_now = 0, None
    c1.volume(6, 0)
    c1.gap(2)
    c2.arp(1)
    c1.tease(1)                         # intro: the beat alone
    c1.rest(18 * T8_TRAD)
    trad_beat(c2, [(0, "D")])
    sync(c1, c2)
    for rnd in range(2):
        for part in (PART_A, PART_B, PART_A):
            trad_lead(c1, part)
            for b in part:
                trad_beat(c2, MELODY[b][1])
            sync(c1, c2)
        if rnd == 0:                    # a bar of the beat: the robot talks
            c1.tease(2)
            c1.rest(18 * T8_TRAD)
            trad_beat(c2, [(0, "D")])
            sync(c1, c2)
    c1.tease(1)                         # the end: a long D with tremolo
    c1.gate(4)
    c1.note("D4", 9 * T8_TRAD)
    c1.rest(9 * T8_TRAD)
    trad_beat(c2, [(0, "D")], last=True)
    sync(c1, c2)
    c1.end()
    c2.end()
    return c1, c2, c1.t


# --- the synth version, slow: thunder, a deep drone, a gliding lead with
# late vibrato, a sequenced pad in part B, an echo when A comes back
T8_SYN = 20                             # frames per eighth (1/4 = 75 bpm)
SYN_BASS = {0: [("D3", 8), ("B2", 10)],                 # A1: Dmaj7 | Bm7
            1: [("B2", 8), ("A2", 6), ("D3", 4)]}       # A2: G/B | A7sus4 D
SYN_PAD = {2: [("Gmaj7", 8), ("D", 10)], 3: [("D7", 8), ("E7/D", 10)],
           4: [("Gmaj7", 8), ("D", 10)], 5: [("A7sus4", 8), ("A7", 6), ("D", 4)]}
PAD = {"Dmaj7": ["D3", "A3", "C#4", "F#4"], "Gmaj7": ["G3", "B3", "D4", "F#4"],
       "D": ["D3", "A3", "D4", "F#4"], "D7": ["D3", "A3", "C4", "F#4"],
       "E7/D": ["D3", "G#3", "B3", "E4"], "A7sus4": ["A2", "D3", "E3", "G3"],
       "A7": ["A2", "E3", "G3", "C#4"]}


def legato(bars):
    """the notes of these bars, a repeated pitch tied into one long note"""
    out = []
    for b in bars:
        for midi, l in MELODY[b][0]:
            if out and midi is not None and out[-1][0] == midi:
                out[-1] = (midi, out[-1][1] + l)
            else:
                out.append((midi, l))
    return out


def syn_lead(ch, bars):
    for midi, l in legato(bars):
        d = int(l * T8_SYN)
        if midi is None:
            ch.rest(d)
            continue
        depth = 2 if d >= 60 else 1 if d >= 30 else 0
        if depth != ch.depth:
            ch.vib(12, depth)
            ch.depth = depth
        ch.note(midi, d)


def syn_pad(ch, chords):
    for name, l in chords:
        ch.chord(PAD[name])
        ch.strum(l * T8_SYN)


def syn_tune():
    c1, c2 = Chan(), Chan()
    c1.depth = None
    bar = 18 * T8_SYN
    # intro: thunder rolls in and away, the drone comes up, the robot talks
    c1.volume(0, 0)
    c1.volume(5, 8)
    c1.rest(110)
    c1.volume(1, 16)
    c1.rest(80)
    c1.tease(1)
    c1.volume(6, 10)
    c1.rest(bar - 190)
    c2.mode(1)
    c2.glide(3)
    c2.note("A3", 30)                   # noise falling: the crack, the rumble
    c2.note("A2", 160)
    c2.mode(0)
    c2.note("D3", bar - 190)
    sync(c1, c2)
    # A: the lead over the drone
    c1.gap(0)
    c1.glide(2)
    syn_lead(c1, PART_A)
    for b in PART_A:
        for x, l in SYN_BASS[b]:
            c2.note(x, l * T8_SYN)
    sync(c1, c2)
    # a bar of the pad: the robot talks
    c1.tease(2)
    c1.rest(bar)
    c2.arp(5)
    syn_pad(c2, [("Dmaj7", 18)])
    sync(c1, c2)
    # B: the lead over the sequenced pad
    syn_lead(c1, PART_B)
    for b in PART_B:
        syn_pad(c2, SYN_PAD[b])
    sync(c1, c2)
    c1.tease(1)                         # the pad turns to A: the robot again
    c1.rest(bar)
    syn_pad(c2, [("A7sus4", 9), ("A7", 9)])
    sync(c1, c2)
    # A again: voice 2 is an echo of the lead
    syn_lead(c1, PART_A)
    c2.mode(3)
    c2.echo(12)
    c2.hold(c1.t - c2.t)
    sync(c1, c2)
    # the end: the last D, wide vibrato, a slow dive and fade, thunder
    c1.vib(12, 3)
    c1.note("D4", bar)
    c1.glide(4)
    c1.volume(0, 30)
    c1.note("D3", 240)
    c1.volume(4, 10)
    c1.rest(120)
    c1.volume(0, 40)
    c1.rest(180)
    c2.mode(0)
    c2.glide(3)
    c2.note("D3", bar + 240)
    c2.mode(1)
    c2.note("A3", 20)
    c2.note("A2", 280)
    sync(c1, c2)
    c1.end()
    c2.end()
    return c1, c2, c1.t


syn1, syn2, syn_len = syn_tune()
trad1, trad2, trad_len = trad_tune()


# ---------------------------------------------------------------------- SID versions
# Three voices on a SID card (sid.s).  Notes: A1 = 0, in semitones; the
# frequencies for a SID clock of 985248 Hz.
SID_BASE = 33
SID_NOTES = 72
SID_CLOCK = 985248
sid_freq = [int(round(440.0 * 2 ** ((SID_BASE + n - 69) / 12) * 16777216 / SID_CLOCK))
            for n in range(SID_NOTES)]


def sn(x):
    m = midi_of(x) if isinstance(x, str) else x
    assert 0 <= m - SID_BASE < SID_NOTES, x
    return m - SID_BASE


class SChan(Chan):
    """the byte stream of one SID voice (see sid.s)"""

    def _timed(self, first, d, then=0x61):
        Chan._timed(self, first, d, then)

    def note(self, x, d):
        self._timed([sn(x)], d)

    def rest(self, d):
        self._timed([0x60], d, 0x60)

    def hold(self, d):
        self._timed([0x61], d)

    def ins(self, i):
        self.put(0x62, i)

    def chord(self, notes):
        self.put(0x63, *[sn(x) for x in notes])

    def strum(self, d):
        self._timed([0x64], d)

    def volume(self, v, rate):
        self.put(0x65, v, rate)

    def cut(self, c, rate):
        self.put(0x66, c, rate)

    def res(self, x):
        self.put(0x67, x)

    def fmode(self, m):
        self.put(0x68, m)

    def tease(self, n):
        self.put(0x69, n)

    def glide(self, x):
        self.put(0x6A, x)


# the instruments: waveform, pick (first frame), AD, SR, pulse width (high
# byte), its sweep a frame (signed) and top, vibrato delay and size
# (frequency >> vsh, 0 none), flags (2 legato), tremolo, arpeggio speed
SID_INS = [      # (waveforms without the gate bit: the player sets it)
    # name     wave  pick  AD    SR    pw  pwm  pwh  vib vsh flag trem arp
    ("BZK",    0x40, 0x80, 0x09, 0x69, 3,  24,  6,   14, 8,  0,   0,   1),  # bouzouki
    ("BZT",    0x40, 0x80, 0x07, 0x89, 3,  24,  6,   0,  0,  0,   2,   1),  # tremolo
    ("GTR",    0x40, 0x80, 0x06, 0x36, 8,  0,   8,   0,  0,  0,   0,   1),  # baglamas
    ("BASS",   0x40, 0x80, 0x09, 0xB8, 8,  0,   8,   0,  0,  0,   0,   1),  # bass: square,
    ("TSAK",   0x80, 0,    0x05, 0x03, 0,  0,   0,   0,  0,  0,   0,   1),  # a thump; the tick
    ("LEAD",   0x20, 0,    0x40, 0xF9, 0,  0,   0,   18, 7,  2,   0,   1),  # synth lead
    ("LEADV",  0x20, 0,    0x40, 0xF9, 0,  0,   0,   20, 6,  2,   0,   1),  # wide vibrato
    ("PAD",    0x40, 0,    0xA0, 0xFA, 8,  20,  13,  0,  0,  2,   0,   5),  # PWM pad
    ("DRONE",  0x20, 0,    0xA0, 0xFA, 0,  0,   0,   30, 8,  2,   0,   1),  # drone, bass
    ("THUNDER", 0x80, 0,   0x9B, 0x0B, 0,  0,   0,   0,  0,  2,   0,   1),  # noise
    ("ECHO",   0x20, 0,    0x40, 0xA9, 0,  0,   0,   18, 7,  2,   0,   1),  # the echo
]
SI = {ins[0]: k for k, ins in enumerate(SID_INS)}


def sid_beat(v2, v3, chords, last=False):
    """the zeibekiko beat: bass (voice 3) on the root and the fifth,
    baglamas strums and the "tsak" (voice 2)"""
    bass = {"D": ("D2", "A1"), "G": ("G2", "D2"), "A": ("A1", "E2")}
    pos = 0
    for gi, gl in enumerate(GROUPS9):
        c = chord_at(chords, pos)
        d = gl * T8_TRAD
        if gi in (0, 3):
            v3.note(bass[c][0 if gi == 0 else 1], d)
            v2.rest(d)
        elif gi == 6:
            v2.ins(SI["TSAK"])
            v2.note("C#7", 3)
            v2.rest(d - 3)
            v2.ins(SI["GTR"])
            v3.rest(d)
        else:
            if c != v2.ch_now:
                v2.chord(TRAD_CHORD[c])
                v2.ch_now = c
            v2.strum(d - 2)
            v2.rest(2)
            v3.hold(d)
        pos += gl
        if last and gi == 1:
            r = sum(GROUPS9[2:]) * T8_TRAD
            v2.rest(r)
            v3.rest(r)
            return


def sid_bzk(v1, bars):
    """the bouzouki: plucked, long notes with tremolo, a quick slide into
    the long notes from a whole tone below"""
    for b in bars:
        for midi, l in MELODY[b][0]:
            d = int(l * T8_TRAD)
            if midi is None:
                v1.rest(d)
                continue
            if l >= 3:
                v1.ins(SI["BZT"])
                v1.glide(1)
                v1.note(midi - 2, 2)
                v1.note(midi, d - 2)
                v1.glide(0)
            else:
                v1.ins(SI["BZK"])
                v1.note(midi, d)


def sid_trad():
    v1, v2, v3 = SChan(), SChan(), SChan()
    v2.ch_now = None
    bar = 18 * T8_TRAD
    v1.volume(7, 0)
    v1.res(0x00)                        # no filter: the same on 6581 and 8580
    v2.ins(SI["GTR"])
    v3.ins(SI["BASS"])
    v1.tease(1)                         # intro: the beat alone
    v1.rest(bar)
    sid_beat(v2, v3, [(0, "D")])
    sync(v1, v2, v3)
    for rnd in range(2):
        for part in (PART_A, PART_B, PART_A):
            sid_bzk(v1, part)
            for b in part:
                sid_beat(v2, v3, MELODY[b][1])
            sync(v1, v2, v3)
        if rnd == 0:
            v1.tease(2)
            v1.rest(bar)
            sid_beat(v2, v3, [(0, "D")])
            sync(v1, v2, v3)
    v1.tease(1)                         # the end: a long D with tremolo
    v1.ins(SI["BZT"])
    v1.note("D4", 9 * T8_TRAD)
    v1.rest(9 * T8_TRAD)
    sid_beat(v2, v3, [(0, "D")], last=True)
    sync(v1, v2, v3)
    for v in (v1, v2, v3):
        v.end()
    return v1, v2, v3


SID_PAD_A = {0: [("Dmaj7", 8), ("Bm7", 10)], 1: [("G", 8), ("A7sus4", 6), ("D", 4)]}
PAD.update({"Bm7": ["B2", "D3", "F#3", "A3"], "G": ["G2", "B2", "D3", "G3"]})


def sid_lead(v1, notes):
    for midi, l in notes:
        d = int(l * T8_SYN)
        if midi is None:
            v1.rest(d)
            continue
        ins = SI["LEADV"] if d >= 60 else SI["LEAD"]
        if ins != v1.now:
            v1.ins(ins)
            v1.now = ins
        v1.note(midi, d)


def low(x):
    """the note an octave lower, if the SID notes go that low"""
    m = midi_of(x) - 12
    return m if m >= SID_BASE else m + 12


def sid_pad(v2, v3, chords):
    for name, l in chords:
        v2.chord(PAD[name])
        v2.strum(l * T8_SYN)
        v3.note(low(PAD[name][0]), l * T8_SYN)


def sid_syn():
    v1, v2, v3 = SChan(), SChan(), SChan()
    v1.now = None
    bar = 18 * T8_SYN
    # intro: thunder through a closing filter, the drone comes up
    v1.res(0x75)                        # resonance 7, voices 1 and 3
    v1.fmode(0x10)
    v1.volume(0, 0)
    v1.volume(6, 8)
    v1.rest(110)
    v1.volume(2, 16)
    v1.rest(80)
    v1.tease(1)
    v1.volume(7, 10)
    v1.rest(bar - 190)
    v2.rest(bar)
    v3.ins(SI["THUNDER"])
    v3.cut(0xC0, 0)
    v3.glide(3)
    v3.note("A5", 8)                    # the crack, falling into the rumble
    v3.cut(0x18, 1)
    v3.note("A1", 182)
    v3.ins(SI["DRONE"])
    v3.cut(0x48, 2)
    v3.note("D2", bar - 190)
    sync(v1, v2, v3)
    # A: the lead over pad and bass, the filter opening slowly
    v1.glide(2)
    v3.cut(0x80, 8)
    v2.ins(SI["PAD"])
    sid_lead(v1, legato(PART_A))
    for b in PART_A:
        sid_pad(v2, v3, SID_PAD_A[b])
    sync(v1, v2, v3)
    # a bar of the pad: the robot talks
    v1.tease(2)
    v1.rest(bar)
    sid_pad(v2, v3, [("Dmaj7", 18)])
    sync(v1, v2, v3)
    # B: the lead over the sequenced pad
    v3.cut(0xA8, 6)
    sid_lead(v1, legato(PART_B))
    for b in PART_B:
        sid_pad(v2, v3, SYN_PAD[b])
    sync(v1, v2, v3)
    v1.tease(1)                         # the pad turns to A: the robot again
    v1.rest(bar)
    sid_pad(v2, v3, [("A7sus4", 9), ("A7", 9)])
    sync(v1, v2, v3)
    # A again: voice 2 an echo of the lead, 12 frames later
    notes = legato(PART_A)
    sid_lead(v1, notes)
    v2.ins(SI["ECHO"])
    v2.glide(2)
    v2.rest(12)
    for midi, l in notes:
        d = min(int(l * T8_SYN), v1.t - v2.t)
        if d <= 0:
            break
        if midi is None:
            v2.rest(d)
        else:
            v2.note(midi, d)
    for b in PART_A:
        for x, l in SYN_BASS[b]:
            v3.note(low(x), l * T8_SYN)
    sync(v1, v2, v3)
    # the end: the last D, wide vibrato, a slow dive and fade, thunder
    v1.ins(SI["LEADV"])
    v1.note("D4", bar)
    v1.glide(4)
    v1.volume(0, 30)
    v1.note("D3", 240)
    v1.volume(5, 10)
    v1.rest(120)
    v1.volume(0, 40)
    v1.rest(180)
    v2.ins(SI["PAD"])
    v2.chord(PAD["D"])
    v2.strum(bar + 240)
    v2.rest(300)
    v3.ins(SI["DRONE"])
    v3.cut(0x30, 4)
    v3.note("D2", bar + 240)
    v3.ins(SI["THUNDER"])
    v3.cut(0xC0, 0)
    v3.note("A5", 8)
    v3.cut(0x10, 1)
    v3.note("A1", 292)
    sync(v1, v2, v3)
    for v in (v1, v2, v3):
        v.end()
    return v1, v2, v3


sid_s = sid_syn()
sid_t = sid_trad()
assert sid_s[0].t == syn_len and sid_t[0].t == trad_len, (sid_s[0].t, syn_len, sid_t[0].t, trad_len)

# ---------------------------------------------------------------------- texts
TEXTS = {
    "t_tag": "FOR THE COMMODORE V364",
    "t_robot": ROBOT_ROW,               # the points of the 4 robots (KINDS)
    "t_spark": "SPARK ........... RUN!",
    "t_wall": "WALLS ...... HIGH VOLTAGE",
    "t_hi": "HIGH SCORE",
    "t_press": "PRESS FIRE",
    "t_nopress": "          ",
    "t_mus0": "   MANDALENA - SYNTH (TED)   ",   # 29 wide, at column 5
    "t_mus1": "MANDALENA - TRADITIONAL (TED)",
    "t_mus2": "   MANDALENA - SYNTH (SID)   ",
    "t_mus3": "MANDALENA - TRADITIONAL (SID)",
    "t_hint": "  CURSOR KEYS: CHANGE MUSIC   ",   # now and then (title_hint)
    "t_chip": "        SPEECH CHIP: ON        ",   # the title: chip or not
    "t_nochip": "NO SPEECH CHIP - SUBTITLES ONLY",
    "t_score": "SCORE",
    "t_hi2": "HI",
    "t_over": " GAME  OVER ",
    "t_bonus": " ROOM CLEAR  BONUS ",
    # the mission briefing
    "t_mission": "YOUR MISSION",
    "t_b1": "FIND THE TERMINAL AND STEAL THE DATA.",
    "t_b2": "THAT STARTS THE SELF DESTRUCT:",
    "t_b3": "GET BACK TO THE EXIT IN TIME!",
    "t_b4": "POWER-UPS ON THE WAY:",
    "t_bbon": "BONUS",
    "t_blas": "LASER",
    "t_blife": "LIFE",
    "t_bmap": "MAP",
    "t_bemp": "EMP",
    "t_bshld": "SHIELD",
    "t_btime": "TIME",
    "t_bgun": "GUN",
    "t_b5": "THE LASER BURNS HOLES IN WALLS",
    "t_b7": "THE MAP POWER-UP SHOWS ALL ROOMS",
    "t_b8": "EMP FREEZES THE ROBOTS OF A ROOM",
    "t_b9": "THE SHIELD TAKES ONE HIT FOR YOU",
    "t_b10": "TIME: 20 SECONDS MORE TO ESCAPE",
    "t_b11": "MACHINE GUN: 100 SHOTS, HOLD FIRE",
    "t_b6": "[M] THE MAP OF THE BASE",
    # the map
    "t_mfind": "BASE MAP - FIND THE TERMINAL",
    "t_mesc": "BASE MAP - ESCAPE TO THE EXIT",
    "t_mlet": "A  B  C  D  E  F  G  H  I  J",
    "t_mexit": "EXIT",
    "t_mback": "M OR FIRE: BACK TO THE GAME",
    # events
    "t_data": " DATA STOLEN - SELF DESTRUCT ON ",
    "t_boom": " THE BASE EXPLODED ",
    "t_win": " MISSION COMPLETE ",
    "t_tbon": "TIME BONUS",
    "t_ibon": " BONUS 500 ",
    "t_ilas": " LASER: 50 SHOTS ",
    "t_ilife": " EXTRA LIFE ",
    "t_imap": " MAP: THE WHOLE BASE ",
    "t_iemp": " EMP: THE ROBOTS ARE FROZEN ",
    "t_ishld": " SHIELD: IT TAKES ONE HIT ",
    "t_itime": " TIME CAPSULE: +20 SECONDS ",
    "t_igun": " MACHINE GUN: 100 SHOTS ",
    "t_shlost": " THE SHIELD TOOK THE HIT ",
}

# ---------------------------------------------------------------------- announcer
#  (switched off; its files are not part of this repository)
#  voice/vz voice.prg: the briefing read by an announcer, one phrase per
#  word, load address VOICE.  Its own file on
#  the disk: VZ LOGO loads it before the game (above the packer's area:
#  pack.py --top).  Here: the phrases' addresses behind the robot words,
#  the pause after each one (voice/units.txt, TV frames) and the cells of
#  the line it reads on the briefing page (rows / columns as brief_draw in
#  vezerk.s).  No voice/ (or ANNOUNCER off): the game without the
#  announcer (no VZ VOICE on the disk, its code not assembled).
ANNOUNCER = False       # off (2026-12-24): too hard to understand on the chip
VOICE = 0xC800
VDIR = os.path.join(HERE, "voice")
ann, voffs, vtab = [], [], b""
if ANNOUNCER and os.path.exists(os.path.join(VDIR, "vz voice.prg")):
    v = open(os.path.join(VDIR, "vz voice.prg"), "rb").read()
    assert v[0] | v[1] << 8 == VOICE, "vz voice.prg: load address"
    vtab = v[2:]
    assert VOICE + len(vtab) <= 0xFD00, "vz voice.prg: too long"
    vn = ((vtab[0] << 8 | vtab[1]) - 4) // 2
    voffs = [vtab[4 + 2 * i] << 8 | vtab[5 + 2 * i] for i in range(vn)] + [len(vtab)]
    for i in range(vn):
        assert vtab[voffs[i]] == 0x0A, "phrase %d: header %02X" % (i, vtab[voffs[i]])
    vnames = []
    for ln in open(os.path.join(VDIR, "words.txt")):
        p = ln.split()
        if len(p) >= 4 and p[0].isdigit() and p[1] == "SAY":
            vnames.append(p[3].split("_", 1)[-1])             # A02_Find -> Find
    assert len(vnames) == vn, (len(vnames), vn)
    pause = {}
    for ln in open(os.path.join(VDIR, "units.txt")):
        p = ln.split()
        if len(p) == 2 and not ln.startswith("#"):
            pause[p[0].split("_", 1)[-1]] = int(p[1])
    ann = [(n, pause.get(n, 0)) for n in vnames]
    shutil.copy(os.path.join(VDIR, "vz voice.prg"), os.path.join(BUILD, "vz_voice.prg"))
elif os.path.exists(os.path.join(BUILD, "vz_voice.prg")):
    os.remove(os.path.join(BUILD, "vz_voice.prg"))
BRIEF_ROWS = {"t_mission": 3, "t_b1": 5, "t_b2": 6, "t_b3": 7, "t_b4": 9, "t_b5": 15,
              "t_b7": 16, "t_b8": 17, "t_b9": 18, "t_b10": 19, "t_b6": 21, "t_press": 23}
BRIEF_ICON_ROW = 11                     # (the first row of icons, as brief_draw)
BRIEF_ICONS = [(3, 5, "t_bbon"), (13, 15, "t_blas"), (23, 25, "t_blife"), (32, 34, "t_bmap")]
ANN_LINE = {"Yourmission": "t_mission", "Find": "t_b1", "Starts": "t_b2", "Getback": "t_b3",
            "Powerups": "t_b4", "Bonus": 0, "Laser": 1, "Life": 2, "Map": 3,
            "Laserburns": "t_b5", "Mapshows": "t_b7", "PressM": "t_b6", "Pressfire": "t_press"}


def ann_cells(name):
    """(row, first column, cells) of the line a phrase reads; row 0: none"""
    t = ANN_LINE.get(name)
    if t is None:
        return 0, 0, 0
    if isinstance(t, int):                                  # icon and name
        ic, nc, key = BRIEF_ICONS[t]
        return BRIEF_ICON_ROW, ic, nc + len(TEXTS[key]) - ic
    return BRIEF_ROWS[t], (40 - len(TEXTS[t])) // 2, len(TEXTS[t])


# ---------------------------------------------------------------------- output
L = ["; generated by gen_vezerk.py - do not edit"]


def emit(name, data):
    L.append("%s:" % name)
    for i in range(0, len(data), 16):
        L.append("        .byte " + ", ".join("$%02X" % (b & 255) for b in data[i:i + 16]))


for k, v in CH.items():
    L.append("%s = %d" % (k, v))
L.append("CH_WALL = %d" % CH_WALL)
emit("charset", cs[:512])               # the bold font; the rest: loaded to its place
L.append('.segment "CHARHI"')
emit("charset_hi", cs[512:])
L.append('.segment "CODE"')
emit("font_thin", FONT_THIN)            # the thin font (chars 0..63)
emit("glow_tab", GLOW_TAB)
# the robots: 32 bytes a frame (the 4 kinds, CH_ROBOT..), 8 frames
emit("robot_anim", [b for f in range(len(ROB_EYE)) for k in range(len(KINDS)) for b in ROB[k][f]])
emit("spark_anim", sum(SPARK, []))
emit("rb_anim", (RB[0] + RB[1]) * (len(ROB_EYE) // 2))     # the same 8 steps


def bcd(n):
    return n // 10 * 16 + n % 10


L.append("NKIND = %d" % len(KINDS))
L.append("RK_TX0 = %d" % RK_TX[0])
emit("rk_color", [k["color"] for k in KINDS])
emit("rk_lum", [k["color"] & 0x70 for k in KINDS])
emit("rk_hue", [k["color"] & 0x0F for k in KINDS])
emit("rk_dper", [k["dper"] for k in KINDS])
emit("rk_fire", [k["fire"] for k in KINDS])
emit("rk_cool", [k["cool"] for k in KINDS])
emit("rk_smart", [k["smart"] for k in KINDS])
emit("rk_p1", [bcd(k["pts"] % 100) for k in KINDS])         # points (BCD)
emit("rk_p100", [bcd(k["pts"] // 100) for k in KINDS])     # hundreds (BCD)
emit("rk_tx", RK_TX)
emit("rk_t0", RK_T0)
emit("lv_mix", LV_THR)
L.append("LOGO_ROWS = %d" % LOGO_ROWS)
emit("logo_map", logo_map)
emit("port_col", PORT_COL)
emit("port_colm", PORT_COLM)
L.append("EYE_CROW = %d" % (EYE_ROW // 8))
L.append("EYE_LINE = %d" % (EYE_ROW % 8))
L.append("EYE_H = %d" % EYE_H)
emit("eye_rows", eye_rows)
emit("eye_pos", eye_pos)

L.append("VOCAB_N = %d" % nwords)
L.append("VOICE = $%04X" % VOICE)
L.append("ANN_BASE = VOCAB_N + 1")      # the first phrase's word number
# from the second mission on: from "your mission" (phrases before it, e.g.
# a welcome, in the first mission only)
first2 = next((i for i, (n, _) in enumerate(ann) if n == "Yourmission"), 0)
open(os.path.join(BUILD, "vz_conf.inc"), "w").write(   # (needed early: .if ANN_N)
    "; generated by gen_vezerk.py - do not edit\nANN_N = %d\nANN_FIRST2 = %d\nPACKED = %d\n"
    % (len(ann), first2, PACKED))
vw = ["VOCAB+$%04X" % o for o in offs] + ["VOICE+$%04X" % o for o in voffs]
if PACKED:
    assert not ann, "the announcer needs the build with raw words"
    for i, v in enumerate(wm_n):
        L.append("WM_N%d = %d" % (3 + i, v))
    abc = sorted(names, key=str.lower)
    assert len(set(abc)) == nwords <= 127
    emit("wm_map", [abc.index(w) for w in names])
    emit("wm_energy", [min(127, max(2, round(127 * 10 ** ((i - 42) / 20)))) for i in range(43)])
    emit("wm_expand", [round((i - 31.5) * 248 / 63) & 255 for i in range(64)])
else:
    L.append("vw_lo:")                  # robot words, their end, the phrases, their end
    L.append("        .lobytes " + ", ".join(vw))
    L.append("vw_hi:")
    L.append("        .hibytes " + ", ".join(vw))
if ann:
    hdr = vtab[0] << 8 | vtab[1]        # the file's table: its signature
    assert hdr <= 128
    L.append("ANN_SIGLEN = %d" % hdr)
    emit("ann_sig", vtab[:hdr])
    cells = [ann_cells(n) for n, _ in ann]
    emit("ann_row", [c[0] for c in cells])
    emit("ann_c0", [c[1] for c in cells])
    emit("ann_len", [c[2] for c in cells])
    emit("ann_pause", [p for _, p in ann])
for i, n in enumerate(names):
    emit("wn_%d" % i, [len(n)] + [scode(c) for c in n])
L.append("wn_lo:")
L.append("        .lobytes " + ", ".join("wn_%d" % i for i in range(nwords)))
L.append("wn_hi:")
L.append("        .hibytes " + ", ".join("wn_%d" % i for i in range(nwords)))
for g, lst in GROUPS.items():
    emit("grp_%s" % g, [len(lst)] + [WI[w] for w in lst])
L.append("grp_lo:")
L.append("        .lobytes " + ", ".join("grp_%s" % g for g in GROUPS))
L.append("grp_hi:")
L.append("        .hibytes " + ", ".join("grp_%s" % g for g in GROUPS))
for si, (s, lst) in enumerate(templates.items()):
    L.append("SET_%s = %d" % (s, si))
    for k, b in enumerate(lst):
        emit("st_%s_%d" % (s, k), b)
    L.append("set_%s:" % s)
    L.append("        .byte %d" % len(lst))
    L.append("        .word " + ", ".join("st_%s_%d" % (s, k) for k in range(len(lst))))
L.append("set_lo:")
L.append("        .lobytes " + ", ".join("set_%s" % s for s in templates))
L.append("set_hi:")
L.append("        .hibytes " + ", ".join("set_%s" % s for s in templates))

L.append("MU_NOTES = %d" % MU_NOTES)
emit("note_lo", [v & 255 for v in note_tab])
emit("note_hi", [v >> 8 for v in note_tab])
emit("vib_u", vib_tab)
for name, ch in (("mus_s1", syn1), ("mus_s2", syn2), ("mus_t1", trad1), ("mus_t2", trad2)):
    emit(name, ch.b)
L.append("tune_c1_lo:\n        .lobytes mus_s1, mus_t1")
L.append("tune_c1_hi:\n        .hibytes mus_s1, mus_t1")
L.append("tune_c2_lo:\n        .lobytes mus_s2, mus_t2")
L.append("tune_c2_hi:\n        .hibytes mus_s2, mus_t2")
for k, s in TEXTS.items():
    emit(k, [scode(c) for c in s] + [0xFF])
    L.append("%s_X = %d" % (k, (40 - len(s)) // 2))     # the column to centre it
open(os.path.join(BUILD, "vz_data.inc"), "w").write("\n".join(L) + "\n")

# the SID versions (sid.s, at $A000): build/vz_sid.inc
L = []
emit("sf_lo", [v & 255 for v in sid_freq])
emit("sf_hi", [v >> 8 for v in sid_freq])
for col, field in enumerate(["i_wave", "i_pick", "i_ad", "i_sr", "i_pw", "i_pwm", "i_pwh",
                             "i_vib", "i_vsh", "i_flag", "i_trem", "i_arp"]):
    emit(field, [ins[col + 1] & 255 for ins in SID_INS])
for name, vs in (("sid_s", sid_s), ("sid_t", sid_t)):
    for k, v in enumerate(vs):
        emit("%s%d" % (name, k + 1), v.b)
L.append("sid_tlo:\n        .lobytes sid_s1, sid_s2, sid_s3, sid_t1, sid_t2, sid_t3")
L.append("sid_thi:\n        .hibytes sid_s1, sid_s2, sid_s3, sid_t1, sid_t2, sid_t3")
open(os.path.join(BUILD, "vz_sid.inc"), "w").write("\n".join(L) + "\n")


# ---------------------------------------------------------------------- previews
def sheet():
    im = Image.new("RGB", (16 * 9 * 3, 16 * 9 * 3), (40, 40, 60))
    for c in range(256):
        g = cs[c * 8:c * 8 + 8]
        ox, oy = (c % 16) * 9, (c // 16) * 9
        for y in range(8):
            for x in range(8):
                if g[y] & (0x80 >> x):
                    for a in range(3):
                        for b in range(3):
                            im.putpixel(((ox + x) * 3 + a, (oy + y) * 3 + b), (230, 230, 230))
    im.save(os.path.join(BUILD, "charset.png"))


sheet()
print("vocabulary: %d words, %d bytes; logo %d x %d chars" % (nwords, len(tab), 40, LOGO_ROWS))
print("announcer: %s" % ("%d phrases, %d bytes ($%04X..$%04X)" % (len(ann), len(vtab), VOICE,
                                                                  VOICE + len(vtab) - 1)
                         if ann else "off (ANNOUNCER = False)" if not ANNOUNCER
                         else "none (no voice/vz voice.prg)"))
print("music: synth %.1f s (%d + %d bytes), traditional %.1f s (%d + %d bytes)"
      % (syn_len / 50.0, len(syn1.b), len(syn2.b), trad_len / 50.0, len(trad1.b), len(trad2.b)))

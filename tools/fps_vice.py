r"""fps_vice.py [folder]: pictures a second of the new graphics, in VICE (xplus4, PAL, or NTSC with NTSC=1:
the TED takes its cycles from the CPU there, vzsim.py does not know that).
folder: a build with -D FPS (fps_n counts the pictures).  VICE runs on an
invisible desktop; memory is read and written through its monitor.
For each number of robots: the robots are put into the first room, 5 s."""
import ctypes as C, ctypes.wintypes as W, os, re, socket, subprocess, sys, time
D = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
VICE = os.environ.get("VICE311", r"D:\Emulatoren\GTK3VICE-3.11-win64")
B = os.path.join(D, "build")
PORT = 6521
L = {p[2].lstrip("."): int(p[1], 16) for p in map(str.split, open(os.path.join(B, "vezerk.lbl"))) if len(p) == 3}
u = C.WinDLL("user32", use_last_error=True)
u.CreateDesktopW.restype = C.c_void_p
u.CreateDesktopW.argtypes = [W.LPCWSTR, C.c_void_p, C.c_void_p, W.DWORD, W.DWORD, C.c_void_p]
desk = u.CreateDesktopW("vz2_hidden", None, None, 0, 0x10000000, None)
assert desk


class SI(C.Structure):
    _fields_ = [("cb", W.DWORD), ("r", W.LPWSTR), ("desk", W.LPWSTR), ("title", W.LPWSTR),
                ("n", W.DWORD * 8), ("sw", W.WORD), ("cr", W.WORD), ("rr", C.c_void_p),
                ("h", W.HANDLE * 3)]


class PI(C.Structure):
    _fields_ = [("hp", W.HANDLE), ("ht", W.HANDLE), ("pid", W.DWORD), ("tid", W.DWORD)]


cmd = [os.path.join(VICE, "bin", "xplus4.exe"), "-default", "+saveres", "+sound", "-warp", "-ntsc" if os.environ.get("NTSC") == "1" else "-pal",
       "-remotemonitor", "-remotemonitoraddress", "ip4://127.0.0.1:%d" % PORT,
       "-autostartprgmode", "1", "-autostart", os.path.join(B, "vz_game.prg")]
k = C.WinDLL("kernel32", use_last_error=True)
s, p = SI(), PI()
s.cb = C.sizeof(SI)
s.desk = "vz2_hidden"
assert k.CreateProcessW(None, C.create_unicode_buffer(subprocess.list2cmdline(cmd)), None, None,
                        False, 0, None, B, C.byref(s), C.byref(p)), C.get_last_error()
sock = None
runs = 1


def cmd_(t):
    """a monitor command (the machine stops), its answer"""
    global runs
    sock.sendall((t + "\n").encode())
    r = b""                                         # (it was running: a prompt more)
    while len(re.findall(rb"\(C:\$[0-9a-f]{4}\) ", r)) < 1 + runs:
        r += sock.recv(65536)
    runs = 0
    return r.decode("latin-1")


def go(sec):
    global runs
    sock.sendall(b"x\n")
    runs = 1
    time.sleep(sec)


def rd(a, n=1):
    t = cmd_("m %04x %04x" % (a, a + n - 1))
    b = []
    for ln in re.findall(r">C:[0-9a-f]{4}((?:\s+[0-9a-f]{2}(?= )){1,16})", t):
        b += [int(x, 16) for x in ln.split()]
    return b[:n]


def wr(a, *b):
    for i in range(0, len(b), 8):
        cmd_("> %04x %s" % (a + i, " ".join("%02x" % x for x in b[i:i + 8])))


try:
    for _ in range(60):
        try:
            sock = socket.create_connection(("127.0.0.1", PORT), 1); break
        except OSError:
            time.sleep(0.25)
    sock.settimeout(40)
    cmd_("bank ram")

    def until(f, what):
        for _ in range(80):
            if f(): return
            go(0.1)
        raise SystemExit("not reached: " + what + " game=%d pc: %s" % (rd(L["game"])[0], cmd_("r")))
    until(lambda: rd(L["ticks"] if "ticks" in L else 0x14)[0] and rd(0xFFFE, 2) == [L["irq"] & 255, L["irq"] >> 8], "the title")
    go(0.3)
    wr(L["fire_new"], 1); go(0.1)
    until(lambda: rd(L["game"])[0] == 6, "the briefing")
    go(0.1)
    wr(L["fire_new"], 1); go(0.1)
    until(lambda: rd(L["game"])[0] == 1, "the room")
    cmd_("break exec %04x" % L["play_frame"])          # stop once a TV frame from here on

    def frame():
        """one more frame of the game"""
        cmd_("x")
    for n in map(int, os.environ.get("ROBOTS", "0 3 6 9 12").split()):
        room = rd(0x0C00, 1000)
        for i in range(12):                             # the old robots away
            if rd(L["r_on"] + i)[0]:
                x, y = rd(L["r_x"] + i)[0], rd(L["r_y"] + i)[0]
                wr(0x0C00 + y * 40 + x, 32); room[y * 40 + x] = 32
        free = [(x, y) for y in range(3, 21, 3) for x in range(3, 37, 5)
                if all(room[(y + b) * 40 + x + a] == 32 for a in (-1, 0, 1) for b in (-1, 0, 1))]
        assert len(free) >= n, len(free)
        for i in range(12):
            wr(L["r_on"] + i, int(i < n))
            if i < n:
                x, y = free[i * len(free) // max(n, 1)]
                wr(L["r_x"] + i, x); wr(L["r_y"] + i, y); wr(L["r_k"] + i, i % 4)
                wr(L["r_t"] + i, 5 + i)
                wr(0x0C00 + y * 40 + x, 108 + i % 4); wr(0x0800 + y * 40 + x, [0x54, 0x77, 0x68, 0x62][i % 4])
        wr(L["robots_left"], max(n, 1))
        frame()
        t0, f0, late = None, None, 0
        rows = []
        for j in range(100):
            wr(L["inv_t"], 0x50); wr(L["room_t"], 0x50)
            wr(L["shield"], int("RING" in os.environ))
            if "MG" in os.environ:                      # fire held, the machine gun
                wr(L["mg_h"], 9); wr(L["weapon"], 1); wr(L["inp"], 0x10)
            frame()
            t, f = rd(0x14)[0], rd(L.get("fps_n", 0x6F))[0]
            if t0 is not None:
                rows.append(((t - t0) & 255, (f - f0) & 255))
            t0, f0 = t, f
            if j == 60 and "PIC" in os.environ:         # a picture of the screen (PNG)
                print(cmd_('screenshot "%s_%d.png" 2' % (os.environ["PIC"], n)).strip())
        if "MG" in os.environ:
            print("machine gun counter now %02x, shots in the air %d" % (rd(L["mg"])[0], sum(rd(L["pb_on"] + i)[0] for i in range(8))))
        tv, pics = sum(a for a, b in rows), sum(b for a, b in rows)
        print("%2d robots: %4.1f pictures a second; the game: %5.1f %% of its pace, longest step %d TV frames"
              % (n, 50 * pics / tv, 100 * len(rows) / tv, max(a for a, b in rows)), flush=True)
finally:
    k.TerminateProcess(W.HANDLE(p.hp), 0)

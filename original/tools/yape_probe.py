"""Start YAPE with a D64, record audio, hold keys and take screenshots.
usage: python yape_probe.py image.d64 outprefix wait_s key1 key2 ...
key: a VK code name (UP DOWN LEFT RIGHT SPACE RETURN CTRL NUMPAD8 ...) or a character,
     several keys at once with '+', e.g. UP+SPACE. 'shot' alone = screenshot only.
     'sleep:N' = wait N seconds, 'tap:KEY' = short press."""
import ctypes
import os
import subprocess
import sys
import threading
import time
from ctypes import wintypes

import numpy as np
import soundcard as sc
from PIL import ImageGrab
from scipy.io import wavfile

YAPE = r"D:\Arbeit\yape1.2.1\YapeWin64.exe"
d64, prefix, wait_s, keys = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4:]
user32 = ctypes.windll.user32
VK = dict(UP=0x26, DOWN=0x28, LEFT=0x25, RIGHT=0x27, SPACE=0x20, RETURN=0x0D, CTRL=0x11,
          SHIFT=0x10, ALT=0x12, ESC=0x1B, F1=0x70, F2=0x71, F3=0x72, F4=0x73, F5=0x74,
          NUMPAD8=0x68, NUMPAD2=0x62, NUMPAD4=0x64, NUMPAD6=0x66, NUMPAD0=0x60,
          INSERT=0x2D, HOME=0x24, END=0x23, TAB=0x09)

SR = 48000
devs = [m for m in sc.all_microphones(include_loopback=True) if m.isloopback]
data = {i: [] for i in range(len(devs))}
stop = False


def rec(i):
    try:
        with devs[i].recorder(samplerate=SR, channels=1) as r:
            while not stop:
                data[i].append(r.record(numframes=SR // 4))
    except Exception:
        pass


ths = [threading.Thread(target=rec, args=(i,)) for i in range(len(devs))]
for t in ths:
    t.start()
time.sleep(0.5)
proc = subprocess.Popen([YAPE, os.path.abspath(d64)], cwd=os.path.dirname(YAPE))


def window():
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, lp):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == proc.pid and user32.IsWindowVisible(hwnd):
            r = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            if r.right - r.left > 200:
                found.append((hwnd, (r.left, r.top, r.right, r.bottom)))
        return True
    user32.EnumWindows(cb, 0)
    return found[0] if found else (None, None)


def vk_of(k):
    if k.upper() in VK:
        return VK[k.upper()]
    return ord(k.upper())


def down(vk):
    user32.keybd_event(vk, user32.MapVirtualKeyW(vk, 0), 0, 0)


def up(vk):
    user32.keybd_event(vk, user32.MapVirtualKeyW(vk, 0), 2, 0)


def shot(n):
    hwnd, rect = window()
    if hwnd:
        ImageGrab.grab(bbox=rect).save(f"{prefix}_{n:02d}.png")


t0 = time.time()
time.sleep(wait_s)
hwnd, _ = window()
if hwnd:
    user32.SetForegroundWindow(hwnd)
time.sleep(0.3)
n = 0
log = []
for k in keys:
    if k.startswith("sleep:"):
        time.sleep(float(k[6:]))
        continue
    if k.startswith("tap:"):
        vks = [vk_of(x) for x in k[4:].split("+")]
        for v in vks:
            down(v)
        time.sleep(0.12)
        for v in vks:
            up(v)
        log.append(f"{time.time() - t0:6.1f}s tap {k[4:]}")
        continue
    if k == "shot":
        shot(n)
        log.append(f"{time.time() - t0:6.1f}s shot {n}")
        n += 1
        continue
    vks = [vk_of(x) for x in k.split("+")]
    for v in vks:
        down(v)
    time.sleep(0.5)
    shot(n)
    log.append(f"{time.time() - t0:6.1f}s {k} -> {prefix}_{n:02d}.png")
    n += 1
    for v in vks:
        up(v)
    time.sleep(0.3)
time.sleep(1.0)
shot(n)
proc.terminate()
try:
    proc.wait(5)
except Exception:
    proc.kill()
stop = True
for t in ths:
    t.join()
xs = [np.concatenate(c)[:, 0] for c in data.values() if c]
x = max(xs, key=lambda v: np.max(np.abs(v)))
wavfile.write(prefix + ".wav", SR, (np.clip(x, -1, 1) * 32767).astype(np.int16))
h = SR // 20
r = np.array([np.sqrt(np.mean(x[i:i + h] ** 2)) for i in range(0, len(x) - h, h)])
act = r > max(r.max() * 0.05, 1e-4)
segs, s0 = [], None
for i, a in enumerate(np.append(act, False)):
    if a and s0 is None:
        s0 = i
    if not a and s0 is not None:
        if i - s0 > 2:
            segs.append((round(s0 * 0.05 - 0.5, 2), round(i * 0.05 - 0.5, 2)))
        s0 = None
print("\n".join(log))
print("sound (s since YAPE start):", segs)

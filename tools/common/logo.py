#!/usr/bin/env python3
r"""Loading screen: a PNG -> Plus/4 hires bitmap (320 x 200, one colour on
black) -> PackBits compressed -> build/logo_data.inc for logo.s.

usage (in the project folder): python tools\common\logo.py [picture.png]
(default common/GeorgesChannel.png; output in the project's build/)

The picture has two parts, split at the widest dark gap between its rows:
the pixel-art owl on top and the text below.  The owl is redrawn from its
block grid (found from the edges) with exact BLOCK x BLOCK pixel blocks, so
every block has the same size and clean edges.  The text is drawn again in
FONT (hinted monochrome) at the width of the scaled original.  The whole is centred.
Bitmap layout as the TED / VIC: per 8 x 8 cell 8 bytes, cells left to
right, rows of 40 cells.

PackBits: n = 0..127: n + 1 literal bytes follow; n = 129..255: the next
byte 257 - n times; n = 128: end.  A preview build/logo_preview.png shows
the result at 2x.
"""
import os, sys
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))     # common/: pictures
ROOT = os.getcwd()                                    # the project: build/
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "GeorgesChannel.png")
BLOCK = 4                       # owl block size in screen pixels
FONT = r"C:\Windows\Fonts\NotoSans-Italic.ttf"   # (the picture's font: Open Sans Italic)
TEXT = "George's Channel"
LIT = 60
grey = Image.open(src).convert("L")
W, H = grey.size
gp = grey.load()
lit_row = [any(gp[x, y] > LIT for x in range(W)) for y in range(H)]
rows = [y for y in range(H) if lit_row[y]]
# the widest dark gap between lit rows splits owl / text
gap, split = 0, None
for a, b in zip(rows, rows[1:]):
    if b - a > gap:
        gap, split = b - a, (a, b)
owl = grey.crop((0, rows[0], W, split[0] + 1))
txt = grey.crop((0, split[1], W, rows[-1] + 1))
ox0, oy0, ox1, oy1 = owl.point(lambda v: 255 if v > LIT else 0).getbbox()
op = owl.load()
# block pitch: the shortest lit / dark run along the owl's rows
runs = []
for y in range(oy0, oy1):
    x, last = ox0, ox0
    for x in range(ox0 + 1, ox1):
        if (op[x, y] > LIT) != (op[x - 1, y] > LIT):
            runs.append(x - last)
            last = x
runs = [r for r in runs if r >= 4]          # (antialiasing slivers out)
small = min(runs)
pitch = sum(r for r in runs if r < small * 1.5) / len([r for r in runs if r < small * 1.5])
nbx = round((ox1 - ox0) / pitch)
nby = round((oy1 - oy0) / pitch)
px_w = (ox1 - ox0) / nbx
px_h = (oy1 - oy0) / nby
grid = [[op[int(ox0 + (i + .5) * px_w), int(oy0 + (j + .5) * px_h)] > LIT
         for i in range(nbx)] for j in range(nby)]
s = BLOCK / px_w                # the same scale for the text
tx0, ty0, tx1, ty1 = txt.point(lambda v: 255 if v > LIT else 0).getbbox()
txt = txt.crop((tx0, ty0, tx1, ty1))
tw, th = max(1, round(txt.width * s)), max(1, round(txt.height * s))
# the text, one colour: drawn again with FONT (hinted, monochrome: the
# cleanest 1-bit letters at this size), the size whose width fits the
# scaled original best; without the font the picture's text is box-
# filtered and thresholded
tbits = None
if os.path.exists(FONT):
    best = None
    for sz in range(8, 40):
        f = ImageFont.truetype(FONT, sz)
        im = Image.new("L", (320, 64), 0)
        d = ImageDraw.Draw(im)
        d.fontmode = "1"
        d.text((8, 8), TEXT, font=f, fill=255)
        b = im.getbbox()
        if best is None or abs(b[2] - b[0] - tw) < abs(best[0] - tw):
            best = (b[2] - b[0], im.crop(b))
    timg = best[1]
    tw, th = timg.size
    tbits = timg.load()
else:
    timg = txt.resize((tw, th), Image.BOX)
    tp = timg.load()
    tbits = {(x, y): 255 if tp[x, y] > 85 else 0 for x in range(tw) for y in range(th)}
# layout: owl, the gap (scaled), text; centred, owl centred over the
# text as in the picture
gap_px = round((split[1] + ty0 - (rows[0] + oy1)) * s)
total_h = nby * BLOCK + gap_px + th
top = (200 - total_h) // 2
owl_cx = (ox0 + ox1) / 2
left = min(owl_cx - (ox1 - ox0) / 2, tx0) * s
right = max((owl_cx + (ox1 - ox0) / 2) * s, tx0 * s + tw)
shift = (320 - (right - left)) / 2 - left
owl_x = round(ox0 * s + shift)
txt_x = round(tx0 * s + shift)
bits = [[0] * 320 for _ in range(200)]
for j in range(nby):
    for i in range(nbx):
        if grid[j][i]:
            for y in range(BLOCK):
                for x in range(BLOCK):
                    bits[top + j * BLOCK + y][owl_x + i * BLOCK + x] = 1
ty = top + nby * BLOCK + gap_px
for y in range(th):
    for x in range(tw):
        if tbits[x, y]:
            bits[ty + y][txt_x + x] = 1
nw, nh = right - left, total_h

# the generated picture for the editor (tools/GfxEditor: "vom Generator");
# an edited picture gfx/loading.png (320 x 200, lit = set) is used instead
def save_bits(bits, path):
    im = Image.new("L", (len(bits[0]), len(bits)), 0)
    im.putdata([255 if v else 0 for row in bits for v in row])
    im.save(path)
save_bits(bits, os.path.join(ROOT, "build", "logo_bits.png"))
EDIT = os.path.join(HERE, "gfx", "loading.png")
if os.path.exists(EDIT):
    ei = Image.open(EDIT).convert("L")
    k = ei.size[0] // 320            # 1x, or enlarged k x k (as the preview)
    assert ei.size == (320 * k, 200 * k), "gfx/loading.png must be 320 x %d (or k times)" % 200
    ep = ei.load()
    bits = [[1 if 2 * sum(ep[x * k + i, y * k + j] > 127 for i in range(k) for j in range(k)) >= k * k else 0
             for x in range(320)] for y in range(200)]
    print("logo: edited picture gfx/loading.png")

bmp = bytearray(8000)
for cy in range(25):
    for cx in range(40):
        for ln in range(8):
            v = 0
            for b in range(8):
                v = v << 1 | bits[cy * 8 + ln][cx * 8 + b]
            bmp[(cy * 40 + cx) * 8 + ln] = v
def packbits(data):
    out, i, n = bytearray(), 0, len(data)
    while i < n:
        r = 1
        while i + r < n and r < 128 and data[i + r] == data[i]:
            r += 1
        if r >= 2:
            out += bytes([257 - r, data[i]])
            i += r
            continue
        j = i
        while j < n and j - i < 128:
            if j + 1 < n and data[j + 1] == data[j]:
                break
            j += 1
        out += bytes([j - i - 1]) + data[i:j]
        i = j
    out.append(128)
    return out

def unpack(p):
    out, i = bytearray(), 0
    while p[i] != 128:
        c = p[i]; i += 1
        if c < 128:
            out += p[i:i + c + 1]; i += c + 1
        else:
            out += bytes([p[i]]) * (257 - c); i += 1
    return out

pk = packbits(bmp)
assert unpack(pk) == bmp
with open(os.path.join(ROOT, "build", "logo_data.inc"), "w") as f:
    f.write("; loading screen bitmap, PackBits (tools/logo.py from %s)\n" % os.path.basename(src))
    for i in range(0, len(pk), 16):
        f.write("        .byte " + ",".join("$%02X" % v for v in pk[i:i + 16]) + "\n")
prev = Image.new("RGB", (320, 200))
pp = prev.load()
for y in range(200):
    for x in range(320):
        pp[x, y] = (80, 200, 80) if bits[y][x] else (0, 0, 0)
prev.resize((640, 400), Image.NEAREST).save(os.path.join(ROOT, "build", "logo_preview.png"))
print("logo: %d x %d px, bitmap 8000 -> %d bytes packed" % (nw, nh, len(pk)))

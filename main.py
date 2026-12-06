#!/usr/bin/env python3
"""Sum up 6 December 2026's world news in one image.

Writes /output/entry.png (1024x1024, PNG, deterministic).

Pure standard library: no network, no randomness, no clock, no external
fonts or files.  The bitmap font below is hand-drawn in this file (5x7
cells, authored glyph by glyph), and the PNG encoder is hand-written on
top of zlib with a fixed compression level and no ancillary chunks, so
every run on any machine produces byte-identical output.
"""

import os
import struct
import zlib

# ---------------------------------------------------------------- font data
# FONT maps a character to 7 rows of 5 cells ('#' = ink, '.' = blank).
# Every glyph is the same height, so text is baseline-aligned by
# construction.  All copy in the image is set in capitals, in the manner
# of a newspaper front page.
FONT = {
    ' ': (".....", ".....", ".....", ".....", ".....", ".....", "....."),
    '!': ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    '"': (".#.#.", ".#.#.", ".....", ".....", ".....", ".....", "....."),
    "'": ("..#..", "..#..", ".....", ".....", ".....", ".....", "....."),
    '(': ("...##", "..#..", ".#...", ".#...", ".#...", "..#..", "...##"),
    ')': ("##...", "..#..", "...#.", "...#.", "...#.", "..#..", "##..."),
    '&': (".###.", "#...#", "#...#", ".#...", "#.#.#", "#..#.", ".##.#"),
    '%': ("##..#", "##.#.", "...#.", "..#..", ".#...", "#.##.", "#..##"),
    '+': (".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."),
    ',': (".....", ".....", ".....", ".....", ".....", "..#..", ".#..."),
    '-': (".....", ".....", ".....", "#####", ".....", ".....", "....."),
    '.': (".....", ".....", ".....", ".....", ".....", ".....", "..#.."),
    '/': ("....#", "...#.", "...#.", "..#..", ".#...", ".#...", "#...."),
    '0': (".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."),
    '1': ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    '2': (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    '3': ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    '4': ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    '5': ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    '6': (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    '7': ("#####", "....#", "...#.", "...#.", "..#..", "..#..", "..#.."),
    '8': (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    '9': (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    ':': (".....", "..#..", "..#..", ".....", "..#..", "..#..", "....."),
    ';': (".....", "..#..", "..#..", ".....", "..#..", "..#..", ".#..."),
    '=': (".....", ".....", "#####", ".....", "#####", ".....", "....."),
    '?': (".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."),
    'A': (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    'B': ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    'C': (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    'D': ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    'E': ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    'F': ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    'G': (".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."),
    'H': ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    'I': (".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    'J': ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    'K': ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    'L': ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    'M': ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    'N': ("#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"),
    'O': (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    'P': ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    'Q': (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    'R': ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    'S': (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    'T': ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    'U': ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    'V': ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    'W': ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    'X': ("#...#", ".#.#.", "..#..", "..#..", "..#..", ".#.#.", "#...#"),
    'Y': ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    'Z': ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    '•': (".....", ".....", "..#..", ".###.", "..#..", ".....", "....."),
}

CELL_W = 5
CELL_H = 7


def _spacing(scale):
    return scale // 2 if scale >= 4 else 1


def text_width(text, scale):
    """Pixel width of text at the given scale (no trailing spacing)."""
    adv = CELL_W * scale + _spacing(scale)
    return len(text) * adv - _spacing(scale)


def text_height(scale):
    return CELL_H * scale


# ------------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(bg * (w * h))

    def _set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = color

    def fill_rect(self, x, y, w, h, color):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                self.px[base + (xx - x0) * 3: base + (xx - x0) * 3 + 3] = color

    def rect(self, x, y, w, h, color, t=1):
        self.fill_rect(x, y, w, t, color)
        self.fill_rect(x, y + h - t, w, t, color)
        self.fill_rect(x, y, t, h, color)
        self.fill_rect(x + w - t, y, t, h, color)

    def hline(self, x, y, w, color, t=1):
        self.fill_rect(x, y, w, t, color)

    def vline(self, x, y, h, color, t=1):
        self.fill_rect(x, y, t, h, color)

    def line(self, x0, y0, x1, y1, color, t=1):
        """Bresenham line with a square brush of side t."""
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        x, y = x0, y0
        while True:
            self.fill_rect(x - t // 2, y - t // 2, t, t, color)
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def circle(self, cx, cy, r, color):
        for yy in range(cy - r, cy + r + 1):
            half = int((r * r - (yy - cy) * (yy - cy)) ** 0.5)
            self.fill_rect(cx - half, yy, 2 * half + 1, 1, color)

    def ring(self, cx, cy, r, color, t=2):
        for a in range(0, 360):
            import math
            rad = math.radians(a)
            self.fill_rect(int(cx + r * math.cos(rad)) - t // 2,
                           int(cy + r * math.sin(rad)) - t // 2, t, t, color)

    def polygon(self, pts, color):
        """Scanline fill of a simple polygon (list of (x, y))."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        for y in range(min(ys), max(ys) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.fill_rect(int(xs[i]), y, max(1, int(xs[i + 1]) - int(xs[i])), 1, color)

    def triangle(self, x0, y0, x1, y1, x2, y2, color):
        self.polygon([(x0, y0), (x1, y1), (x2, y2)], color)


# --------------------------------------------------------------------- text
def draw_text(cv, x, y, text, scale, color, bold=False, align="l"):
    """Draw text; y is the top.  align 'l'/'c'/'r' anchors on x."""
    if align == "c":
        x -= text_width(text, scale) // 2
    elif align == "r":
        x -= text_width(text, scale)
    adv = CELL_W * scale + _spacing(scale)
    for ch in text:
        glyph = FONT.get(ch, FONT[' '])
        for row in range(CELL_H):
            bits = glyph[row]
            for col in range(CELL_W):
                if bits[col] == '#':
                    cv.fill_rect(x + col * scale, y + row * scale,
                                 scale, scale, color)
                    if bold:
                        cv.fill_rect(x + col * scale + 1, y + row * scale,
                                     scale, scale, color)
        x += adv
    return x


def wrap(text, max_w, scale):
    """Greedy word wrap to a pixel width; returns a list of lines."""
    words = text.split(' ')
    lines = []
    cur = ''
    for w in words:
        trial = w if not cur else cur + ' ' + w
        if text_width(trial, scale) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_block(cv, x, y, lines, scale, color, leading=None, bold=False):
    """Draw wrapped lines; returns the y just below the block."""
    if leading is None:
        leading = text_height(scale) + 2
    for ln in lines:
        draw_text(cv, x, y, ln, scale, color, bold=bold)
        y += leading
    return y


# ---------------------------------------------------------------------- PNG
def _chunk(kind, data):
    out = struct.pack('>I', len(data)) + kind + data
    out += struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)
    return out


def encode_png(cv):
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)  # filter: none
        raw += cv.px[y * stride:(y + 1) * stride]
    ihdr = struct.pack('>IIBBBBB', cv.w, cv.h, 8, 2, 0, 0, 0)
    png = b'\x89PNG\r\n\x1a\n'
    png += _chunk(b'IHDR', ihdr)
    png += _chunk(b'IDAT', zlib.compress(bytes(raw), 9))
    png += _chunk(b'IEND', b'')
    return png

# ------------------------------------------------------------------ palette
PAPER = bytes((246, 241, 231))
INK = bytes((20, 20, 20))
RED = bytes((168, 30, 38))
NAVY = bytes((22, 50, 79))
GOLD = bytes((200, 155, 60))
GREY = bytes((110, 108, 100))
SKY = bytes((168, 200, 224))
SEA = bytes((47, 111, 158))
JET = bytes((58, 62, 68))
ORANGE = bytes((232, 116, 30))
FLAME = bytes((244, 178, 38))
DARK = bytes((24, 24, 28))
WHITE = bytes((255, 255, 255))
STONE = bytes((214, 203, 178))
BROWN = bytes((122, 84, 52))
GREEN = bytes((46, 110, 70))

W = 1024
H = 1024


# ------------------------------------------------------- pictogram scenes
def scene_jet(cv, x, y, w, h):
    """F-16 over the Strait of Hormuz, drone boat below."""
    cv.fill_rect(x, y, w, h, SKY)
    cv.circle(x + w - 52, y + 34, 22, FLAME)          # low sun
    cv.fill_rect(x, y + int(h * 0.62), w, h - int(h * 0.62), SEA)
    for wy in (int(h * 0.70), int(h * 0.82), int(h * 0.93)):
        for wx in range(0, w, 46):
            cv.hline(x + wx, y + wy, 26, WHITE, 3)
    # jet, flying right: fuselage + delta wing + tail
    jx, jy = x + 34, y + int(h * 0.30)
    cv.polygon([(jx, jy + 6), (jx + 150, jy), (jx + 168, jy + 6),
                (jx + 150, jy + 12), (jx, jy + 12)], JET)
    cv.polygon([(jx + 70, jy + 6), (jx + 118, jy + 44),
                (jx + 96, jy + 44), (jx + 60, jy + 12)], JET)
    cv.polygon([(jx + 96, jy + 6), (jx + 128, jy - 16),
                (jx + 138, jy - 16), (jx + 112, jy + 6)], JET)
    cv.fill_rect(jx + 168, jy + 3, 16, 7, ORANGE)    # afterburner glow
    # drone boat with a mast, riding the waves
    bx, by = x + w - 96, y + h - 42
    cv.polygon([(bx, by), (bx + 72, by), (bx + 60, by + 16),
                (bx + 12, by + 16)], WHITE)
    cv.vline(bx + 36, by - 22, 22, INK, 3)
    cv.circle(bx + 36, by - 26, 4, RED)


def scene_missile(cv, x, y, w, h):
    """Night sky over Riyadh: skyline, missile arc, intercept burst."""
    cv.fill_rect(x, y, w, h, NAVY)
    for sx, sy in ((12, 18), (44, 40), (92, 14), (118, 52), (30, 76),
                   (76, 92), (108, 84)):
        cv.fill_rect(x + sx, y + sy, 3, 3, WHITE)
    base = y + h
    for bx, bw, bh in ((0, 26, 70), (28, 20, 96), (50, 30, 58),
                       (82, 18, 110), (102, 26, 66)):
        cv.fill_rect(x + bx, base - bh, bw, bh, DARK)
        for wy in range(base - bh + 8, base - 8, 14):
            for wx in range(x + bx + 5, x + bx + bw - 4, 9):
                cv.fill_rect(wx, wy, 3, 4, FLAME)
    # incoming missile arc, top left to the burst
    cv.line(x + 8, y + 8, x + 64, y + 66, ORANGE, 3)
    cv.line(x + 64, y + 66, x + 78, y + 96, ORANGE, 3)
    cv.circle(x + 78, y + 100, 16, ORANGE)
    cv.circle(x + 78, y + 100, 9, FLAME)
    cv.circle(x + 78, y + 100, 4, WHITE)


def scene_tunnel(cv, x, y, w, h):
    """A truck fire inside a highway tunnel."""
    cv.fill_rect(x, y, w, h, DARK)
    # tunnel mouth: pale arch opening on black
    cv.fill_rect(x + 14, y + 26, w - 28, h - 60, bytes((64, 60, 56)))
    cv.polygon([(x + 14, y + 26), (x + w - 14, y + 26),
                (x + w - 34, y + 62), (x + 34, y + 62)], bytes((96, 90, 82)))
    # flames licking up inside the tunnel
    fx = x + w // 2
    cv.triangle(fx - 34, y + h - 46, fx - 6, y + 66, fx + 10, y + h - 46,
                ORANGE)
    cv.triangle(fx - 16, y + h - 46, fx + 4, y + 96, fx + 30, y + h - 46,
                FLAME)
    cv.triangle(fx - 8, y + h - 46, fx + 2, y + 118, fx + 16, y + h - 46,
                WHITE)
    # road with a centre line, and the trapped bus silhouette
    cv.fill_rect(x, y + h - 46, w, 46, bytes((52, 52, 54)))
    cv.hline(x + 8, y + h - 24, w - 16, WHITE, 3)
    cv.fill_rect(x + 16, y + h - 84, 52, 30, bytes((30, 90, 140)))
    for wx in range(x + 22, x + 62, 10):
        cv.fill_rect(wx, y + h - 78, 6, 8, SKY)


def scene_mine(cv, x, y, w, h):
    """A gold-mine headframe against desert mountains."""
    cv.fill_rect(x, y, w, h, bytes((232, 214, 178)))
    cv.triangle(x, y + h - 60, x + 44, y + 40, x + 88, y + h - 60, BROWN)
    cv.triangle(x + 56, y + h - 60, x + 104, y + 74, x + w, y + h - 60,
                bytes((150, 108, 66)))
    cv.fill_rect(x, y + h - 60, w, 60, bytes((196, 158, 104)))
    # headframe tower
    tx = x + w // 2 - 14
    cv.line(tx, y + h - 60, tx + 12, y + 44, INK, 4)
    cv.line(tx + 28, y + h - 60, tx + 16, y + 44, INK, 4)
    cv.line(tx + 2, y + 96, tx + 26, y + 96, INK, 4)
    cv.line(tx + 6, y + 130, tx + 22, y + 130, INK, 4)
    cv.fill_rect(tx + 2, y + 40, 24, 12, INK)
    cv.circle(tx + 14, y + 58, 8, GOLD)
    cv.circle(tx + 14, y + 58, 3, INK)
    # red alert triangle
    ax = x + w - 34
    cv.triangle(ax, y + 22, ax + 26, y + 22, ax + 13, y + 48, RED)
    draw_text(cv, ax + 10, y + 28, "!", 2, WHITE, bold=True)


def scene_court(cv, x, y, w, h):
    """A courthouse front: pediment, columns, steps."""
    cv.fill_rect(x, y, w, h, STONE)
    cv.triangle(x + 10, y + 78, x + w - 10, y + 78, x + w // 2, y + 30,
                bytes((176, 162, 128)))
    cv.fill_rect(x + 10, y + 78, w - 20, 8, INK)
    for cx in (x + 22, x + w // 2 - 6, x + w - 34):
        cv.fill_rect(cx, y + 86, 12, h - 86 - 34, WHITE)
        cv.fill_rect(cx - 3, y + 86, 18, 6, INK)
        cv.fill_rect(cx - 3, y + h - 40, 18, 6, INK)
    cv.fill_rect(x, y + h - 34, w, 8, bytes((150, 136, 104)))
    cv.fill_rect(x, y + h - 22, w, 8, bytes((132, 118, 88)))
    cv.fill_rect(x, y + h - 10, w, 10, bytes((112, 100, 74)))
    # small scales of justice on the pediment
    sx = x + w // 2
    cv.vline(sx, y + 40, 26, GOLD, 3)
    cv.hline(sx - 14, y + 44, 28, GOLD, 3)
    cv.triangle(sx - 18, y + 52, sx - 8, y + 52, sx - 13, y + 62, GOLD)
    cv.triangle(sx + 8, y + 52, sx + 18, y + 52, sx + 13, y + 62, GOLD)


def scene_globe(cv, x, y, r):
    """Small globe for the masthead."""
    cv.circle(x, y, r, NAVY)
    cv.circle(x, y, r - 3, SKY)
    cv.ring(x, y, r - 3, NAVY, 2)
    cv.line(x - r + 3, y, x + r - 3, y, NAVY, 2)
    cv.line(x, y - r + 3, x, y + r - 3, NAVY, 2)
    for dy in (-r // 2, r // 2):
        cv.line(x - r + 6, y + dy, x + r - 6, y + dy, NAVY, 2)


# -------------------------------------------------------------------- layout
def build():
    cv = Canvas(W, H, PAPER)
    cv.rect(14, 14, W - 28, H - 28, INK, 3)

    # --- masthead ------------------------------------------------------
    scene_globe(cv, 84, 74, 34)
    draw_text(cv, W // 2 + 20, 34, "THE WORLD IN ONE DAY", 7, INK,
              bold=True, align="c")
    cv.hline(48, 108, W - 96, INK, 3)
    draw_text(cv, W // 2, 122, "SUNDAY, 6 DECEMBER 2026", 5, RED,
              bold=True, align="c")
    draw_text(cv, W // 2, 166, "FIVE STORIES FROM AROUND THE WORLD", 3,
              GREY, align="c")
    cv.hline(48, 196, W - 96, INK, 2)
    cv.hline(48, 202, W - 96, INK, 5)

    # --- lead story ----------------------------------------------------
    lx, ly, lw, lh = 48, 222, 300, 252
    cv.rect(lx, ly, lw, lh, INK, 2)
    scene_jet(cv, lx + 2, ly + 2, lw - 4, lh - 4)
    tx = lx + lw + 20
    tw = W - 48 - tx
    y = ly + 6
    draw_text(cv, tx, y, "MIDDLE EAST - WAR IN THE GULF", 3, RED, bold=True)
    y += 30
    y = draw_block(cv, tx, y, ["F-16 DOWN OVER", "HORMUZ"], 6, INK,
                   leading=48, bold=True)
    y += 12
    body = wrap("PILOT RESCUED BY DRONE BOAT AFTER EJECTING. "
                "US PROBES WHETHER FRIENDLY FIRE BROUGHT THE JET DOWN.",
                tw, 4)
    y = draw_block(cv, tx, y, body, 4, INK, leading=31)
    cv.hline(48, 496, W - 96, INK, 2)

    # --- grid of four stories ------------------------------------------
    stories = [
        ("MIDDLE EAST - GULF", ["RIYADH MISSILE", "SHOT DOWN"],
         "COALITION DOWNS MISSILE.", scene_missile),
        ("CHINA - DISASTER", ["TUNNEL FIRE", "KILLS 26"],
         "BUS TRAPPED IN TUNNEL FIRE.", scene_tunnel),
        ("PAKISTAN - ATTACK", ["8 DEAD AT", "GOLD MINE"],
         "EIGHT HOSTAGES DIE IN RAID.", scene_mine),
        ("UNITED STATES", ["FORT HOOD", "GUNMAN", "EXECUTED"],
         "HASAN DIES BY FIRING SQUAD.", scene_court),
    ]
    gx, gy = 48, 514
    cw, ch, gap = 464, 210, 12
    pw = 128
    for i, (kicker, head, body_text, scene) in enumerate(stories):
        cx = gx + (i % 2) * (cw + gap)
        cy = gy + (i // 2) * (ch + gap)
        cv.rect(cx, cy, cw, ch, INK, 2)
        cv.rect(cx + 2, cy + 2, pw, ch - 4, INK, 1)
        scene(cv, cx + 3, cy + 3, pw - 2, ch - 6)
        tx = cx + pw + 14
        tw = cw - pw - 26
        y = cy + 12
        draw_text(cv, tx, y, kicker, 3, RED, bold=True)
        y += 26
        y = draw_block(cv, tx, y, head, 4, INK, leading=30, bold=True)
        y += 8
        draw_block(cv, tx, y, wrap(body_text, tw, 4), 4, INK, leading=29)

    # --- in brief -------------------------------------------------------
    by = gy + 2 * ch + gap + 12
    cv.hline(48, by - 6, W - 96, INK, 2)
    draw_text(cv, 48, by, "ALSO TODAY:", 3, RED, bold=True)
    brief = wrap("MI6: 600,000 RUSSIAN TROOPS KILLED. EISENKOT FACES "
                 "SUNDAY DEADLINE IN ISRAEL.", W - 48 - 233, 3)
    draw_block(cv, 48 + 185, by, brief, 3, INK, leading=21)
    return cv


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    png = encode_png(build())
    with open(os.path.join(out_dir, "entry.png"), "wb") as f:
        f.write(png)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M. — pure-stdlib PNG renderer.

Concept (one frame, one joke, readable in 2 seconds at thumbnail size):
the leftovers are holding a secret midnight meeting on the middle shelf.
An egg stands at a tiny flip chart presenting a pie chart, a pickle jar,
a carrot and a tomato listen around a plate-table lit by a jam-jar
candle, while a milk carton stands guard at the shelf's edge, arms
crossed. Up top, a cake with a slice already missing pretends it was
never touched. The fridge bulb glows warm against the dark; a little
clock on the back wall reads 3:00. No words carry the joke — the food
tells the story itself.
"""
import math
import os
import struct
import zlib

W = H = 1024


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 3)

    def px(self, x, y, rgb, a=1.0):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            if a >= 1.0:
                self.buf[i], self.buf[i + 1], self.buf[i + 2] = rgb
            else:
                b = self.buf
                b[i] = int(b[i] * (1 - a) + rgb[0] * a)
                b[i + 1] = int(b[i + 1] * (1 - a) + rgb[1] * a)
                b[i + 2] = int(b[i + 2] * (1 - a) + rgb[2] * a)

    def rect(self, x0, y0, x1, y1, rgb, a=1.0):
        x0, y0 = max(0, int(x0)), max(0, int(y0))
        x1, y1 = min(self.w, int(x1)), min(self.h, int(y1))
        for y in range(y0, y1):
            base = y * self.w * 3
            for x in range(x0, x1):
                i = base + x * 3
                if a >= 1.0:
                    self.buf[i], self.buf[i + 1], self.buf[i + 2] = rgb
                else:
                    b = self.buf
                    b[i] = int(b[i] * (1 - a) + rgb[0] * a)
                    b[i + 1] = int(b[i + 1] * (1 - a) + rgb[1] * a)
                    b[i + 2] = int(b[i + 2] * (1 - a) + rgb[2] * a)

    def vgrad(self, x0, y0, x1, y1, top, bot):
        for y in range(max(0, int(y0)), min(self.h, int(y1))):
            t = (y - y0) / max(1, (y1 - y0))
            c = tuple(int(top[k] + (bot[k] - top[k]) * t) for k in range(3))
            self.rect(x0, y, x1, y + 1, c)

    def circle(self, cx, cy, r, rgb, a=1.0):
        r = int(r)
        for y in range(int(cy) - r, int(cy) + r + 1):
            dy = y - cy
            dx = int(math.sqrt(max(0, r * r - dy * dy)))
            for x in range(int(cx) - dx, int(cx) + dx + 1):
                self.px(x, y, rgb, a)

    def ellipse(self, cx, cy, rx, ry, rgb, a=1.0):
        for y in range(int(cy) - int(ry), int(cy) + int(ry) + 1):
            t = (y - cy) / max(1, ry)
            dx = int(rx * math.sqrt(max(0.0, 1 - t * t)))
            for x in range(int(cx) - dx, int(cx) + dx + 1):
                self.px(x, y, rgb, a)

    def rrect(self, x0, y0, x1, y1, r, rgb, a=1.0):
        self.rect(x0 + r, y0, x1 - r, y1, rgb, a)
        self.rect(x0, y0 + r, x1, y1 - r, rgb, a)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, rgb, a)

    def line(self, x0, y0, x1, y1, rgb, wdt=1, a=1.0):
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(n + 1):
            t = i / max(1, n)
            x = int(x0 + (x1 - x0) * t)
            y = int(y0 + (y1 - y0) * t)
            self.circle(x, y, max(1, wdt // 2), rgb, a)

    def arc(self, cx, cy, r, a0, a1, rgb, wdt=2, a=1.0):
        steps = max(8, int(abs(a1 - a0) * r / 3))
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            self.circle(int(cx + r * math.cos(t)), int(cy + r * math.sin(t)),
                        max(1, wdt // 2), rgb, a)

    def wedge(self, cx, cy, r, a0, a1, rgb, a=1.0):
        steps = max(8, int(abs(a1 - a0) * r / 2))
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            self.line(cx, cy, int(cx + r * math.cos(t)),
                      int(cy + r * math.sin(t)), rgb, 1, a)


# 3x5 pixel font for the little wall clock only ("3:00" + "AM").
FONT = {
    "3": ("111", "001", "111", "001", "111"),
    "0": ("111", "101", "101", "101", "111"),
    ":": ("0", "1", "0", "1", "0"),
    "A": ("010", "101", "111", "101", "101"),
    "M": ("101", "111", "111", "101", "101"),
}


def draw_text(c, x, y, s, rgb, scale=4):
    cx = x
    for ch in s:
        g = FONT[ch]
        for row in range(5):
            for col, bit in enumerate(g[row]):
                if bit == "1":
                    c.rect(cx + col * scale, y + row * scale,
                           cx + (col + 1) * scale, y + (row + 1) * scale, rgb)
        cx += (len(g[0]) + 1) * scale
    return cx


def eyes(c, x, y, dx, r=9, look=(0, 0)):
    """Two friendly eyes with pupils; dx = half distance between eyes."""
    for s in (-1, 1):
        ex = x + s * dx
        c.ellipse(ex, y, r, int(r * 1.25), (255, 255, 255))
        c.circle(ex + look[0], y + look[1], max(3, r // 2), (20, 20, 28))


def smile(c, x, y, r=12, flip=False):
    if flip:
        c.arc(x, y - 4, r, math.pi * 1.15, math.pi * 1.85, (30, 20, 20), 3)
    else:
        c.arc(x, y - 6, r, math.pi * 0.15, math.pi * 0.85, (30, 20, 20), 3)


def draw_background(c):
    # Night outside the fridge: near-black blue gradient.
    c.vgrad(0, 0, W, H, (13, 20, 38), (3, 5, 11))
    # Fridge interior cavity.
    c.vgrad(48, 36, 976, 988, (26, 38, 66), (11, 18, 36))
    c.rrect(48, 36, 976, 988, 26, (26, 38, 66))
    # Side walls catch a little light.
    c.vgrad(48, 36, 92, 988, (52, 72, 110), (20, 30, 54))
    c.vgrad(932, 36, 976, 988, (44, 62, 96), (18, 27, 48))
    # Warm bulb glow, top centre.
    for r, a in ((260, 0.05), (200, 0.07), (150, 0.10),
                 (110, 0.14), (75, 0.20), (48, 0.30)):
        c.circle(512, 74, r, (255, 205, 130), a)
    # Light cone falling onto the meeting shelf.
    for i in range(60):
        t = i / 60
        y = 90 + int(t * 470)
        half = int(60 + t * 330)
        c.rect(512 - half, y, 512 + half, y + 8, (255, 210, 140), 0.045)
    # The bulb itself.
    c.rrect(478, 44, 546, 78, 12, (255, 240, 200))
    c.circle(512, 84, 22, (255, 246, 214))
    c.rrect(492, 36, 532, 48, 6, (180, 180, 190))
    # Little wall clock reading 3:00.
    c.rrect(798, 58, 934, 116, 10, (8, 12, 24))
    c.rrect(798, 58, 934, 116, 10, (70, 95, 140), a=0.0)  # edge keep
    draw_text(c, 818, 70, "3:00", (110, 255, 150), scale=4)
    draw_text(c, 862, 96, "AM", (110, 255, 150), scale=3)


def draw_shelf(c, y):
    c.rect(70, y, 954, y + 26, (46, 64, 104))
    c.rect(70, y, 954, y + 5, (86, 113, 160))
    c.rect(70, y + 22, 954, y + 26, (20, 28, 48))
    c.ellipse(512, y + 30, 430, 10, (0, 0, 0), 0.35)


def draw_cake(c):
    """Top shelf, left: a whole cake with a slice already missing,
    pretending it was never touched."""
    # Plate and the evidence: the missing slice, sitting beside it.
    c.ellipse(300, 326, 105, 14, (220, 225, 235))
    c.ellipse(430, 328, 42, 9, (220, 225, 235))
    c.wedge(430, 322, 26, math.pi, math.pi * 2, (242, 160, 181))
    c.wedge(430, 322, 26, math.pi, math.pi * 2, (255, 240, 214), a=0.0)
    c.ellipse(430, 306, 7, 7, (200, 40, 50))
    # Cake body.
    c.rrect(225, 252, 375, 326, 14, (255, 240, 214))
    c.rrect(225, 252, 375, 282, 14, (242, 160, 181))
    c.circle(252, 282, 12, (242, 160, 181))
    c.circle(300, 282, 12, (242, 160, 181))
    c.circle(348, 282, 12, (242, 160, 181))
    # The missing wedge, cut out of the front-right corner.
    c.wedge(375, 326, 52, math.pi * 1.0, math.pi * 1.5, (22, 32, 56))
    c.line(375, 326, 330, 278, (190, 120, 130), 3)
    # Cherries on top.
    for cx in (250, 300, 350):
        c.circle(cx, 244, 11, (200, 40, 50))
        c.circle(cx - 3, 241, 4, (255, 120, 130))
    # Nervous face: it knows.
    eyes(c, 300, 296, 22, r=8, look=(4, 0))
    c.arc(300, 306, 8, math.pi * 0.15, math.pi * 0.85, (60, 25, 25), 3)


def draw_pickle_jar_prop(c):
    """Top shelf, right: a jar of pickles watching the meeting below."""
    c.ellipse(730, 326, 62, 10, (220, 225, 235))
    c.rrect(688, 232, 772, 322, 12, (190, 225, 150))
    c.rrect(684, 216, 776, 238, 8, (120, 130, 145))
    for cx, top in ((706, 252), (730, 244), (754, 254)):
        c.ellipse(cx, top + 28, 13, 32, (110, 160, 60))
        c.circle(cx - 3, top + 12, 3, (150, 200, 90))
        c.circle(cx + 4, top + 26, 3, (150, 200, 90))
    c.rrect(688, 232, 772, 322, 12, (255, 255, 255), a=0.12)


def draw_flip_chart(c):
    """The egg's presentation aid: a pie chart of tonight's snacks."""
    c.line(700, 520, 680, 640, (120, 110, 90), 6)
    c.line(770, 520, 790, 640, (120, 110, 90), 6)
    c.rrect(664, 398, 806, 522, 8, (245, 244, 235))
    c.rrect(664, 398, 806, 522, 8, (180, 175, 160), a=0.0)
    c.wedge(735, 460, 38, -math.pi / 2, math.pi * 0.1, (217, 79, 61))
    c.wedge(735, 460, 38, math.pi * 0.1, math.pi * 0.9, (77, 160, 74))
    c.wedge(735, 460, 38, math.pi * 0.9, math.pi * 1.5, (59, 111, 212))
    c.circle(735, 460, 38, (245, 244, 235), a=0.0)
    c.circle(735, 460, 38, (60, 55, 45), a=0.0)


def draw_milk_guard(c):
    """Middle shelf, right edge: the milk carton on guard, arms crossed."""
    c.ellipse(860, 644, 52, 9, (0, 0, 0), 0.4)
    c.rrect(822, 478, 898, 640, 10, (242, 245, 250))
    c.rrect(822, 478, 898, 520, 10, (59, 111, 212))
    c.rrect(838, 458, 882, 480, 6, (59, 111, 212))
    c.rrect(822, 560, 898, 600, 0, (200, 220, 245))
    # Stern eyes + brows.
    eyes(c, 860, 540, 16, r=8, look=(0, 1))
    c.line(832, 524, 852, 530, (25, 25, 35), 4)
    c.line(888, 524, 868, 530, (25, 25, 35), 4)
    c.line(852, 566, 868, 566, (25, 25, 35), 3)
    # Crossed arms.
    c.line(826, 580, 894, 612, (210, 215, 225), 9)
    c.line(894, 580, 826, 612, (210, 215, 225), 9)
    # Gold star badge.
    c.circle(888, 500, 9, (255, 200, 60))
    c.circle(888, 500, 4, (180, 120, 0))


def draw_pickle_character(c):
    """Middle shelf, left: a pickle jar leaning in, one arm raised."""
    c.ellipse(300, 644, 52, 9, (0, 0, 0), 0.4)
    c.rrect(254, 500, 346, 640, 14, (190, 225, 150))
    c.rrect(250, 482, 350, 504, 8, (120, 130, 145))
    for cx in (272, 300, 328):
        c.ellipse(cx, 572, 12, 46, (110, 160, 60))
    c.rrect(254, 500, 346, 640, 14, (255, 255, 255), a=0.10)
    eyes(c, 300, 552, 20, r=9, look=(6, 0))
    smile(c, 300, 566, 13)
    # Raised arm, waving a tiny pickle like a gavel.
    c.line(346, 580, 384, 540, (110, 160, 60), 8)
    c.ellipse(390, 532, 9, 18, (110, 160, 60))


def draw_carrot(c):
    """Middle shelf, left-centre: a carrot taking notes."""
    c.ellipse(420, 644, 46, 9, (0, 0, 0), 0.4)
    for i, (cy, r) in enumerate(((520, 30), (556, 26), (590, 20), (620, 13))):
        c.circle(420, cy, r, (232, 130, 46))
    c.ellipse(404, 496, 12, 26, (77, 163, 77))
    c.ellipse(420, 488, 12, 30, (90, 180, 90))
    c.ellipse(436, 496, 12, 26, (77, 163, 77))
    eyes(c, 420, 540, 15, r=8, look=(5, 2))
    smile(c, 420, 552, 11)


def draw_egg_presenter(c):
    """Centre back: the egg presenting the pie chart, pointer in hand."""
    c.ellipse(512, 644, 50, 9, (0, 0, 0), 0.4)
    c.ellipse(512, 520, 52, 78, (253, 246, 227))
    c.ellipse(512, 462, 30, 34, (253, 246, 227))
    eyes(c, 512, 500, 17, r=9, look=(8, 0))
    smile(c, 512, 514, 12)
    # Pointer stick aimed at the flip chart.
    c.line(556, 560, 668, 470, (200, 170, 110), 5)
    c.circle(668, 470, 6, (200, 170, 110))
    # Other arm gesturing at the table.
    c.line(468, 560, 440, 590, (240, 232, 210), 8)


def draw_tomato(c):
    """Middle shelf, right-centre: a tomato listening, chin on the table."""
    c.ellipse(640, 644, 46, 9, (0, 0, 0), 0.4)
    c.circle(640, 576, 52, (217, 79, 61))
    c.ellipse(640, 524, 14, 8, (77, 163, 77))
    c.line(640, 524, 640, 508, (77, 163, 77), 5)
    eyes(c, 640, 566, 17, r=9, look=(-5, 2))
    smile(c, 640, 580, 12)


def draw_table(c):
    """The meeting table: a plate, with a jam-jar candle in the middle."""
    c.ellipse(512, 606, 235, 42, (225, 228, 235))
    c.ellipse(512, 600, 235, 42, (245, 247, 250))
    c.ellipse(512, 600, 200, 32, (200, 204, 214))
    # Candle glow and flame, on the plate between egg and tomato.
    for r, a in ((70, 0.08), (48, 0.14), (30, 0.22)):
        c.circle(588, 566, r, (255, 190, 90), a)
    c.rrect(574, 562, 602, 600, 6, (200, 60, 70))
    c.ellipse(588, 550, 10, 16, (255, 190, 60))
    c.ellipse(588, 554, 5, 9, (255, 240, 160))
    # Crumbs / meeting snacks on the plate.
    c.circle(400, 596, 6, (180, 130, 70))
    c.circle(620, 592, 6, (180, 130, 70))
    c.circle(650, 602, 5, (150, 90, 50))


def draw_bottom_shelf(c):
    """Bottom of the fridge, dim: bottles and a fruit bowl in shadow."""
    c.ellipse(512, 972, 420, 14, (0, 0, 0), 0.45)
    # Bottles.
    for x, col in ((190, (40, 90, 60)), (800, (50, 70, 120))):
        c.rrect(x - 34, 830, x + 34, 966, 12, col)
        c.rrect(x - 14, 800, x + 14, 832, 6, col)
        c.ellipse(x, 856, 20, 10, (255, 255, 255), 0.15)
    # Fruit bowl.
    c.ellipse(512, 946, 110, 34, (90, 90, 110))
    c.ellipse(512, 938, 110, 30, (130, 130, 150))
    for cx, col in ((462, (220, 60, 50)), (512, (240, 160, 40)),
                    (562, (140, 200, 80))):
        c.circle(cx, 922, 22, col)
        c.circle(cx - 6, 916, 6, (255, 255, 255), 0.35)


def draw_vignette(c):
    for x in range(0, 60):
        a = 0.28 * (1 - x / 60)
        c.rect(x, 0, x + 1, H, (0, 0, 0), a)
        c.rect(W - 1 - x, 0, W - x, H, (0, 0, 0), a)
    for y in range(0, 50):
        a = 0.22 * (1 - y / 50)
        c.rect(0, H - 1 - y, W, H - y, (0, 0, 0), a)


def save_png(c, path):
    raw = b"".join(b"\x00" + bytes(c.buf[y * W * 3:(y + 1) * W * 3])
                   for y in range(H))

    def chunk(kind, data):
        out = struct.pack(">I", len(data)) + kind + data
        return out + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    c = Canvas(W, H)
    draw_background(c)
    draw_shelf(c, 330)
    draw_cake(c)
    draw_pickle_jar_prop(c)
    draw_shelf(c, 640)
    draw_table(c)
    draw_flip_chart(c)
    draw_pickle_character(c)
    draw_carrot(c)
    draw_egg_presenter(c)
    draw_tomato(c)
    draw_milk_guard(c)
    draw_bottom_shelf(c)
    draw_vignette(c)
    n = save_png(c, "/output/entry.png")
    print(f"wrote /output/entry.png {W}x{H} {n} bytes")


if __name__ == "__main__":
    main()


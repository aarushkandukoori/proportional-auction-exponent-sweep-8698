"""Tiny PNG line-chart renderer using only the Python standard library.

Provides a pixel canvas with lines (solid or dashed), markers, a built-in
5x7 bitmap font (lowercase letters, digits, a few symbols) and a PNG writer
based on zlib. Used by run_demo.py to draw results/figure.png.
"""
import math
import struct
import zlib

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GRID = (222, 222, 222)

# 5x7 glyphs, one int per row, bit 0x10 is the leftmost column.
FONT = {
    " ": (0, 0, 0, 0, 0, 0, 0),
    ".": (0, 0, 0, 0, 0, 0x0C, 0x0C),
    ",": (0, 0, 0, 0, 0x0C, 0x04, 0x08),
    ";": (0, 0x0C, 0x0C, 0, 0x0C, 0x04, 0x08),
    ":": (0, 0x0C, 0x0C, 0, 0x0C, 0x0C, 0),
    "-": (0, 0, 0, 0x1F, 0, 0, 0),
    "/": (0x01, 0x01, 0x02, 0x04, 0x08, 0x10, 0x10),
    "=": (0, 0, 0x1F, 0, 0x1F, 0, 0),
    "(": (0x02, 0x04, 0x08, 0x08, 0x08, 0x04, 0x02),
    ")": (0x08, 0x04, 0x02, 0x02, 0x02, 0x04, 0x08),
    "0": (0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E),
    "1": (0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "2": (0x0E, 0x11, 0x01, 0x02, 0x04, 0x08, 0x1F),
    "3": (0x1F, 0x02, 0x04, 0x02, 0x01, 0x11, 0x0E),
    "4": (0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02),
    "5": (0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E),
    "6": (0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E),
    "7": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08),
    "8": (0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E),
    "9": (0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C),
    "a": (0, 0, 0x0E, 0x01, 0x0F, 0x11, 0x0F),
    "b": (0x10, 0x10, 0x16, 0x19, 0x11, 0x11, 0x1E),
    "c": (0, 0, 0x0E, 0x10, 0x10, 0x11, 0x0E),
    "d": (0x01, 0x01, 0x0D, 0x13, 0x11, 0x11, 0x0F),
    "e": (0, 0, 0x0E, 0x11, 0x1F, 0x10, 0x0E),
    "f": (0x06, 0x09, 0x08, 0x1C, 0x08, 0x08, 0x08),
    "g": (0, 0x0F, 0x11, 0x11, 0x0F, 0x01, 0x0E),
    "h": (0x10, 0x10, 0x16, 0x19, 0x11, 0x11, 0x11),
    "i": (0x04, 0, 0x0C, 0x04, 0x04, 0x04, 0x0E),
    "j": (0x02, 0, 0x06, 0x02, 0x02, 0x12, 0x0C),
    "k": (0x10, 0x10, 0x12, 0x14, 0x18, 0x14, 0x12),
    "l": (0x0C, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "m": (0, 0, 0x1A, 0x15, 0x15, 0x11, 0x11),
    "n": (0, 0, 0x16, 0x19, 0x11, 0x11, 0x11),
    "o": (0, 0, 0x0E, 0x11, 0x11, 0x11, 0x0E),
    "p": (0, 0, 0x1E, 0x11, 0x1E, 0x10, 0x10),
    "q": (0, 0, 0x0D, 0x13, 0x0F, 0x01, 0x01),
    "r": (0, 0, 0x16, 0x19, 0x10, 0x10, 0x10),
    "s": (0, 0, 0x0E, 0x10, 0x0E, 0x01, 0x1E),
    "t": (0x08, 0x08, 0x1C, 0x08, 0x08, 0x09, 0x06),
    "u": (0, 0, 0x11, 0x11, 0x11, 0x13, 0x0D),
    "v": (0, 0, 0x11, 0x11, 0x11, 0x0A, 0x04),
    "w": (0, 0, 0x11, 0x11, 0x15, 0x15, 0x0A),
    "x": (0, 0, 0x11, 0x0A, 0x04, 0x0A, 0x11),
    "y": (0, 0, 0x11, 0x11, 0x0F, 0x01, 0x0E),
    "z": (0, 0, 0x1F, 0x02, 0x04, 0x08, 0x1F),
}


def _round(value):
    """Round half up to an int (deterministic pixel placement)."""
    return int(math.floor(value + 0.5))


def _inside(kind, dx, dy, s):
    """Whether offset (dx, dy) lies inside a marker of half-size s."""
    if s <= 0:
        return False
    if kind == "s":
        return max(abs(dx), abs(dy)) <= s - 1
    if kind == "^":
        return -s <= dy <= s and 2 * abs(dx) <= dy + s
    return dx * dx + dy * dy <= s * s + 0.5 * s


class Canvas:
    """RGB pixel canvas with a white background."""

    def __init__(self, width, height):
        self.w = width
        self.h = height
        self.px = bytearray(b"\xff" * (3 * width * height))

    def put(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            o = 3 * (y * self.w + x)
            self.px[o] = color[0]
            self.px[o + 1] = color[1]
            self.px[o + 2] = color[2]

    def fill(self, x0, y0, x1, y1, color):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.put(x, y, color)

    def segment(self, xa, ya, xb, yb, color, width=1, dash=None, phase=0.0):
        """Draw a segment; returns the dash phase at its end."""
        length = math.hypot(xb - xa, yb - ya)
        steps = max(1, int(math.ceil(length * 2.0)))
        off = (width - 1) // 2
        for s in range(steps + 1):
            t = s / steps
            if dash is not None:
                if (phase + t * length) % (dash[0] + dash[1]) >= dash[0]:
                    continue
            x = _round(xa + t * (xb - xa)) - off
            y = _round(ya + t * (yb - ya)) - off
            self.fill(x, y, x + width - 1, y + width - 1, color)
        return phase + length

    def polyline(self, pts, color, width=1, dash=None):
        phase = 0.0
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            phase = self.segment(xa, ya, xb, yb, color, width, dash, phase)

    def marker(self, x, y, kind, color, size=5, hollow=False):
        cx, cy = _round(x), _round(y)
        for dy in range(-size, size + 1):
            for dx in range(-size, size + 1):
                if not _inside(kind, dx, dy, size):
                    continue
                inner = hollow and _inside(kind, dx, dy, size - 2)
                self.put(cx + dx, cy + dy, WHITE if inner else color)

    def text(self, x, y, s, color=BLACK, scale=2, anchor="left",
             vertical=False):
        """Draw text. Horizontal: (x, y) is the top edge at the anchor.

        Vertical text reads bottom to top; x is its left edge and the anchor
        refers to positions along y.
        """
        s = s.lower()
        adv = 6 * scale
        width = len(s) * adv - scale
        start = {"left": 0, "center": -(width // 2), "right": -width}[anchor]
        for idx, ch in enumerate(s):
            glyph = FONT.get(ch, FONT[" "])
            for row, bits in enumerate(glyph):
                for col in range(5):
                    if not bits & (0x10 >> col):
                        continue
                    gx = start + idx * adv + col * scale
                    gy = row * scale
                    for sy in range(scale):
                        for sx in range(scale):
                            if vertical:
                                self.put(x + gy + sy, y - (gx + sx), color)
                            else:
                                self.put(x + gx + sx, y + gy + sy, color)

    def save_png(self, path):
        stride = 3 * self.w
        raw = bytearray()
        for y in range(self.h):
            raw.append(0)
            raw += self.px[y * stride:(y + 1) * stride]

        def chunk(tag, data):
            crc = zlib.crc32(tag + data) & 0xFFFFFFFF
            return (struct.pack(">I", len(data)) + tag + data
                    + struct.pack(">I", crc))

        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
               + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
               + chunk(b"IEND", b""))
        with open(path, "wb") as f:
            f.write(png)


def nice_ticks(lo, hi, target=5):
    """Round tick positions covering [lo, hi]."""
    raw = (hi - lo) / target
    mag = 10.0 ** math.floor(math.log10(raw))
    step = 10.0 * mag
    for mult in (1.0, 2.0, 2.5, 5.0, 10.0):
        if mult * mag >= raw * (1.0 - 1e-12):
            step = mult * mag
            break
    k = math.ceil(lo / step - 1e-9)
    ticks = []
    while k * step <= hi + 1e-9 * step:
        t = k * step
        ticks.append(0.0 if abs(t) < 1e-12 * step else t)
        k += 1
    return ticks, step


def tick_labels(ticks, step):
    """Format ticks with the fewest decimals that represent them."""
    dec = 6
    for d in range(0, 7):
        if all(abs(round(t, d) - t) < 1e-6 * step for t in ticks):
            dec = d
            break
    return [f"{t:.{dec}f}" for t in ticks]


def draw_panel(cv, box, xs, xlabels, series, title, xlabel, ylabel):
    """One panel with log2 x axis. box = (left, top, right, bottom).

    Each series is a dict with keys y, color, marker and optional dash,
    hollow.
    """
    left, top, right, bottom = box
    all_y = [y for s in series for y in s["y"]]
    lo, hi = min(all_y), max(all_y)
    pad = 0.08 * (hi - lo) if hi > lo else 0.05 * max(abs(hi), 1.0)
    ylo, yhi = lo - pad, hi + pad
    xlo = math.log2(xs[0]) - 0.35
    xhi = math.log2(xs[-1]) + 0.35

    def px(x):
        return left + (math.log2(x) - xlo) / (xhi - xlo) * (right - left)

    def py(y):
        return bottom - (y - ylo) / (yhi - ylo) * (bottom - top)

    ticks, step = nice_ticks(ylo, yhi)
    for t, lab in zip(ticks, tick_labels(ticks, step)):
        yy = _round(py(t))
        cv.segment(left, yy, right, yy, GRID)
        cv.segment(left - 5, yy, left - 1, yy, BLACK)
        cv.text(left - 9, yy - 7, lab, anchor="right")
    for x, lab in zip(xs, xlabels):
        xx = _round(px(x))
        cv.segment(xx, top, xx, bottom, GRID)
        cv.segment(xx, bottom + 1, xx, bottom + 5, BLACK)
        cv.text(xx, bottom + 10, lab, anchor="center")
    for s in series:
        pts = [(px(x), py(y)) for x, y in zip(xs, s["y"])]
        cv.polyline(pts, s["color"], width=2, dash=s.get("dash"))
        for x, y in pts:
            cv.marker(x, y, s["marker"], s["color"],
                      hollow=s.get("hollow", False))
    cv.polyline([(left, top), (right, top), (right, bottom),
                 (left, bottom), (left, top)], BLACK)
    cv.text((left + right) // 2, top - 28, title, anchor="center")
    cv.text((left + right) // 2, bottom + 34, xlabel, anchor="center")
    cv.text(left - 95, (top + bottom) // 2, ylabel, anchor="center",
            vertical=True)


def draw_legend(cv, x, y, entries):
    """One row of legend entries starting at (x, y)."""
    for e in entries:
        cv.polyline([(x, y + 7), (x + 34, y + 7)], e["color"], width=2,
                    dash=e.get("dash"))
        cv.marker(x + 17, y + 7, e["marker"], e["color"],
                  hollow=e.get("hollow", False))
        cv.text(x + 42, y, e["label"])
        x += 42 + len(e["label"]) * 12 + 26

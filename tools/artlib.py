"""Soft vector painting for the cut-scene art (original). Everything is drawn on a
640x480 canvas at 2x supersampling, then shrunk; the converter (a8img.py) does the rest."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

CW, CH = 640, 480
SS = 2


def hexrgb(s):
    s = s.lstrip('#')
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


class Canvas:
    def __init__(self, top, bottom):
        self.img = Image.new('RGB', (CW * SS, CH * SS))
        a = np.zeros((CH * SS, CW * SS, 3), dtype=float)
        t, b = np.array(hexrgb(top), float), np.array(hexrgb(bottom), float)
        for y in range(CH * SS):
            a[y, :, :] = t + (b - t) * (y / (CH * SS - 1))
        self.img = Image.fromarray(a.astype(np.uint8))

    # -- geometry helpers (all coordinates are in the 640x480 space)
    @staticmethod
    def sm(pts, steps=12, closed=True):
        """Catmull-Rom smoothing through pts."""
        P = list(pts)
        n = len(P)
        out = []
        rng = range(n) if closed else range(n - 1)
        for i in rng:
            if closed:
                p0, p1, p2, p3 = P[(i - 1) % n], P[i], P[(i + 1) % n], P[(i + 2) % n]
            else:
                p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, n - 1)]
            for s in range(steps):
                t = s / steps
                t2, t3 = t * t, t * t * t
                out.append(tuple(0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                                        + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3) for k in (0, 1)))
        if not closed:
            out.append(P[-1])
        return out

    def _mask(self, draw_fn, blur):
        m = Image.new('L', self.img.size, 0)
        draw_fn(ImageDraw.Draw(m))
        if blur:
            m = m.filter(ImageFilter.GaussianBlur(blur * SS))
        return m

    def _paint(self, mask, colour, alpha):
        if alpha < 1:
            mask = mask.point(lambda v: int(v * alpha))
        self.img.paste(Image.new('RGB', self.img.size, hexrgb(colour) if isinstance(colour, str) else colour), (0, 0), mask)

    def shape(self, pts, colour, alpha=1.0, blur=0, smooth=True, steps=12):
        pp = self.sm(pts, steps) if smooth else pts
        pp = [(x * SS, y * SS) for x, y in pp]
        self._paint(self._mask(lambda d: d.polygon(pp, fill=255), blur), colour, alpha)

    def ellipse(self, cx, cy, rx, ry, colour, alpha=1.0, blur=0):
        self._paint(self._mask(lambda d: d.ellipse([(cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS], fill=255), blur), colour, alpha)

    def stroke(self, pts, colour, width, alpha=1.0, blur=0, smooth=True, steps=12):
        pp = self.sm(pts, steps, closed=False) if smooth else pts
        pp = [(x * SS, y * SS) for x, y in pp]

        def f(d):
            d.line(pp, fill=255, width=int(width * SS), joint='curve')
            r = width * SS / 2
            for x, y in (pp[0], pp[-1]):
                d.ellipse([x - r, y - r, x + r, y + r], fill=255)
        self._paint(self._mask(f, blur), colour, alpha)

    def glow(self, cx, cy, r, colour, alpha=0.8):
        """Soft radial light."""
        self.ellipse(cx, cy, r, r, colour, alpha, blur=r * 0.45)

    def bokeh(self, rng, n, colours, rmin, rmax, box, alpha=(0.25, 0.6)):
        for _ in range(n):
            r = rng.uniform(rmin, rmax)
            x, y = rng.uniform(box[0], box[2]), rng.uniform(box[1], box[3])
            self.ellipse(x, y, r, r, rng.choice(colours), rng.uniform(*alpha), blur=r * 0.12)

    def gradient_fill(self, pts, c0, c1, vertical=True, smooth=True, steps=12, alpha=1.0):
        """Fill a shape with a linear gradient (top->bottom or left->right of its bounds)."""
        pp = self.sm(pts, steps) if smooth else pts
        xs, ys = [p[0] for p in pp], [p[1] for p in pp]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        mask = self._mask(lambda d: d.polygon([(x * SS, y * SS) for x, y in pp], fill=255), 0)
        g = np.zeros((CH * SS, CW * SS, 3), dtype=float)
        a, b = np.array(hexrgb(c0), float), np.array(hexrgb(c1), float)
        if vertical:
            t = np.clip((np.arange(CH * SS) / SS - y0) / max(y1 - y0, 1), 0, 1)[:, None, None]
        else:
            t = np.clip((np.arange(CW * SS) / SS - x0) / max(x1 - x0, 1), 0, 1)[None, :, None]
        g = a + (b - a) * t
        g = np.broadcast_to(g, (CH * SS, CW * SS, 3))
        layer = Image.fromarray(g.astype(np.uint8))
        if alpha < 1:
            mask = mask.point(lambda v: int(v * alpha))
        self.img.paste(layer, (0, 0), mask)

    def result(self):
        return self.img.resize((CW, CH), Image.LANCZOS)

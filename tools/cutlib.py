"""Tiny raster toolkit for the cut-scene art: 160x96 images of palette indices 0-3."""
import struct
import zlib

W, H = 160, 96


class Img:
    def __init__(self, bg=0):
        self.p = [[bg] * W for _ in range(H)]

    def set(self, x, y, c):
        if 0 <= x < W and 0 <= y < H:
            self.p[y][x] = c

    def get(self, x, y):
        return self.p[y][x] if 0 <= x < W and 0 <= y < H else 0

    def poly(self, pts, c):
        """Even-odd polygon fill; pts are (x, y) floats."""
        n = len(pts)
        ys = [p[1] for p in pts]
        for y in range(max(0, int(min(ys))), min(H, int(max(ys)) + 1)):
            yy = y + 0.5
            xs = []
            for i in range(n):
                (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
                if (y0 <= yy < y1) or (y1 <= yy < y0):
                    xs.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for a, b in zip(xs[0::2], xs[1::2]):
                for x in range(int(a + 0.5), int(b + 0.5)):
                    self.set(x, y, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
            for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
                if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1:
                    self.set(x, y, c)

    def line(self, x0, y0, x1, y1, c, w=1):
        n = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            y = y0 + (y1 - y0) * i / n
            if w <= 1:
                self.set(int(x), int(y), c)
            else:
                r = w / 2
                for yy in range(int(y - r), int(y + r) + 1):
                    for xx in range(int(x - r), int(x + r) + 1):
                        if (xx + 0.5 - x) ** 2 + (yy + 0.5 - y) ** 2 <= r * r:
                            self.set(xx, yy, c)

    def curve(self, pts, c, w=1, steps=40):
        """Smooth (Catmull-Rom) open curve through pts."""
        P = [pts[0]] + list(pts) + [pts[-1]]
        out = []
        for i in range(1, len(P) - 2):
            p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
            for s in range(steps):
                t = s / steps
                t2, t3 = t * t, t * t * t
                out.append(tuple(0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                                        + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3) for k in (0, 1)))
        out.append(pts[-1])
        for a, b in zip(out, out[1:]):
            self.line(a[0], a[1], b[0], b[1], c, w)
        return out

    def shape(self, pts, c, steps=24):
        """Closed smooth shape through pts, filled."""
        P = list(pts)
        n = len(P)
        out = []
        for i in range(n):
            p0, p1, p2, p3 = P[(i - 1) % n], P[i], P[(i + 1) % n], P[(i + 2) % n]
            for s in range(steps):
                t = s / steps
                t2, t3 = t * t, t * t * t
                out.append(tuple(0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                                        + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3) for k in (0, 1)))
        self.poly(out, c)

    def dither(self, x0, y0, x1, y1, a, b, only=None):
        """Checkerboard of a/b over a box; if only is given, change only pixels of that colour."""
        for y in range(y0, y1):
            for x in range(x0, x1):
                if only is None or self.get(x, y) == only:
                    self.set(x, y, a if (x + y) % 2 == 0 else b)

    def bytes(self):
        """ANTIC mode D data: 40 bytes per row, 4 pixels per byte, leftmost in bits 7-6."""
        out = bytearray()
        for row in self.p:
            for x in range(0, W, 4):
                out.append(row[x] << 6 | row[x + 1] << 4 | row[x + 2] << 2 | row[x + 3])
        return bytes(out)


def write_png(path, imgs, pal, scale=4, gap=8):
    """Side-by-side preview. pal: per image, 4 (r,g,b) tuples. Pixels are drawn square."""
    ow = sum(W * scale for _ in imgs) + gap * (len(imgs) - 1)
    oh = H * scale
    rows = []
    for y in range(oh):
        row = bytearray()
        for k, im in enumerate(imgs):
            for x in range(W * scale):
                row += bytes(pal[k][im.p[y // scale][x // scale]])
            if k < len(imgs) - 1:
                row += bytes([40, 40, 40]) * gap
        rows.append(b'\x00' + bytes(row))
    raw = b''.join(rows)

    def chunk(t, d):
        c = struct.pack('>I', len(d)) + t + d
        return c + struct.pack('>I', zlib.crc32(t + d) & 0xFFFFFFFF)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', ow, oh, 8, 2, 0, 0, 0)) \
        + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b'')
    open(path, 'wb').write(png)

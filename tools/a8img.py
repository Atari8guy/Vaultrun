#!/usr/bin/env python3
"""Convert a picture to an Atari 160x192 four-colour bitmap with a palette per scanline.

ANTIC mode E: 160x192 pixels, 2 bits each (40 bytes per line). A raster routine
rewrites COLPF0-2 for every scanline, so each line may use its own three colours from the
128-colour Atari palette; the background colour (pixel value 0) is fixed for the whole
picture. Output: pixel indices 0-3 (0 = background, 1-3 = COLPF0-2), the three colour
tables, and a preview PNG that shows exactly what the Atari will draw (with the palette
approximated in RGB, as a TV would).
"""
import numpy as np
from PIL import Image

W, H = 160, 192
HUES = 16
LUMS = 8                         # the colour registers ignore luminance bit 0


def atari_rgb(c):
    """Approximate NTSC colour for Atari colour value c (hue << 4 | luminance)."""
    hue, lum = c >> 4, c & 15
    y = 0.03 + 0.95 * (lum / 15.0)
    if hue == 0:
        i = q = 0.0
    else:
        ang = np.radians(335 + 24 * (hue - 1))
        sat = 0.26
        i, q = sat * np.cos(ang), sat * np.sin(ang)
    r = y + 0.956 * i + 0.621 * q
    g = y - 0.272 * i - 0.647 * q
    b = y - 1.106 * i + 1.703 * q
    return tuple(float(np.clip(v, 0, 1)) for v in (r, g, b))


COLOURS = [c for c in range(0, 256, 2)]
PAL_RGB = np.array([atari_rgb(c) for c in COLOURS])          # 0..1, gamma-encoded (what a TV shows)


def to_lab(rgb):
    """sRGB (0..1) -> CIE Lab."""
    rgb = np.asarray(rgb, dtype=float)
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = lin @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], axis=-1)


PAL_LAB = to_lab(PAL_RGB)


def nearest_cols(lab_px, cand):
    """Distance of every pixel to every candidate colour index: (n_px, n_cand)."""
    d = lab_px[:, None, :] - PAL_LAB[cand][None, :, :]
    return (d * d).sum(-1)


def choose_line(px, bg_idx, prev, hysteresis, wts=None):
    """Pick three palette indices for one line (px: (160,3) Lab). Lower total error wins."""
    # start: k-means with 3 centres on the pixels the background does not already serve
    d_bg = nearest_cols(px, [bg_idx])[:, 0]
    far = px[d_bg > 60]
    sel = []
    if len(far) >= 1:
        pts = far
        cen = [pts[np.argmax(((pts - np.median(pts, axis=0)) ** 2).sum(1))]]
        for _ in range(2):
            dd = np.min([((pts - c) ** 2).sum(1) for c in cen], axis=0)
            cen.append(pts[np.argmax(dd)])
        cen = np.array(cen)
        for _ in range(6):
            a = np.argmin(((pts[:, None, :] - cen[None]) ** 2).sum(-1), axis=1)
            for k in range(3):
                if (a == k).any():
                    cen[k] = pts[a == k].mean(0)
        for k in range(3):
            sel.append(int(np.argmin(((PAL_LAB - cen[k]) ** 2).sum(1))))
    while len(sel) < 3:
        sel.append(bg_idx)
    allc = list(range(len(COLOURS)))
    dist = nearest_cols(px, allc)                          # (n, 128)
    w = np.ones(len(px)) if wts is None else wts

    def cost(cols):
        base = np.minimum.reduce([dist[:, c] for c in cols + [bg_idx]])
        pen = hysteresis * sum(1 for c in cols if prev is None or c not in prev)
        return (base * w).sum() + pen
    starts = [sel] + ([list(prev)] if prev is not None else [])
    results = []
    for st in starts:
        sel_, best = list(st), cost(st)
        for _ in range(3):
            improved = False
            for s in range(3):
                for cand in allc:
                    if cand in sel_:
                        continue
                    trial = sel_[:s] + [cand] + sel_[s + 1:]
                    v = cost(trial)
                    if v < best - 1e-9:
                        best, sel_, improved = v, trial, True
            if not improved:
                break
        results.append((best, sel_))
    return min(results, key=lambda r: r[0])[1]


def auto_bg(img):
    """The Atari colour that most pixels of the picture are closest to."""
    rgb = np.asarray(img.convert('RGB').resize((W, H), Image.BOX), dtype=float) / 255.0
    lab = to_lab(rgb).reshape(-1, 3)
    d = ((lab[:, None, :] - PAL_LAB[None]) ** 2).sum(-1)
    return COLOURS[int(np.bincount(np.argmin(d, axis=1), minlength=len(COLOURS)).argmax())]


def convert(img, bg, strength=0.5, hysteresis=7000.0, window=3):
    """img: PIL RGB image (any size, resized to 160x192). bg: Atari colour value for pixel 0.
    Returns (indices (192,160), tables list of three 192-long lists of colour values, preview PIL image)."""
    if bg is None:
        bg = auto_bg(img)
    img = img.convert('RGB').resize((W, H), Image.BOX)
    rgb = np.asarray(img, dtype=float) / 255.0
    lab = to_lab(rgb)
    bg_idx = COLOURS.index(bg)
    out = np.zeros((H, W), dtype=np.uint8)
    tabs = [[0] * H for _ in range(3)]
    prev = None
    err = np.zeros((H + 1, W + 2, 3))
    shown = np.zeros((H, W, 3))
    for y in range(H):
        row = lab[y] + err[y, 1:W + 1]
        ys = [yy for yy in range(y - window, y + window + 1) if 0 <= yy < H]       # palette from a few lines around
        pxs = np.concatenate([lab[yy] for yy in ys])
        wts = np.concatenate([np.full(W, 1.0 if yy == y else 0.5) for yy in ys])
        sel = choose_line(pxs, bg_idx, prev, hysteresis, wts)
        prev = sel
        cols = [bg_idx] + sel                              # pixel values 0..3
        for k in range(3):
            tabs[k][y] = COLOURS[sel[k]]
        cl = PAL_LAB[cols]
        xs = range(W) if y % 2 == 0 else range(W - 1, -1, -1)
        d = 1 if y % 2 == 0 else -1
        e_row = err[y + 1]
        line_err = np.zeros((W + 2, 3))
        line_err[1:W + 1] = err[y, 1:W + 1]
        nxt = np.zeros((W + 2, 3))
        for x in xs:
            p = lab[y, x] + line_err[x + 1]
            k = int(np.argmin(((cl - p) ** 2).sum(1)))
            out[y, x] = k
            shown[y, x] = PAL_RGB[cols[k]]
            e = np.clip((p - cl[k]) * strength, -10, 10)
            line_err[x + 1 + d] += e * 7 / 16
            nxt[x + 1 - d] += e * 3 / 16
            nxt[x + 1] += e * 5 / 16
            nxt[x + 1 + d] += e * 1 / 16
        err[y + 1] += nxt
    prev_img = Image.fromarray((shown * 255 + 0.5).astype(np.uint8))
    return out, tabs, prev_img


def pack(idx):
    """ANTIC mode E bytes: 40 per line, four pixels per byte, leftmost in bits 7-6."""
    a = idx.reshape(-1, W // 4, 4).astype(np.uint16)
    b = (a[..., 0] << 6) | (a[..., 1] << 4) | (a[..., 2] << 2) | a[..., 3]
    return bytes(b.astype(np.uint8).reshape(-1))


def preview_of(idx, tabs, bg):
    """Preview image of pixel values idx (lines, 160) with the colour tables and background."""
    n = idx.shape[0]
    shown = np.zeros((n, W, 3))
    for y in range(n):
        cols = [bg, tabs[0][y], tabs[1][y], tabs[2][y]]
        for x in range(W):
            shown[y, x] = PAL_RGB[COLOURS.index(cols[idx[y, x]])]
    return Image.fromarray((shown * 255 + 0.5).astype(np.uint8))


def tv_view(prev_img, scale_x=4, scale_y=2.5):
    """The 160x(lines) result stretched to a 4:3 TV shape."""
    return prev_img.resize((int(W * scale_x), int(prev_img.height * scale_y)), Image.NEAREST)

#!/usr/bin/env python3
"""The win screen (scene 7): the user's painting of the hero running from the exploding vault (art/user_win.png),
144 mode E lines, with the message lettered below in the 3x5 font. 192 lines in all."""
import os
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter
import a8img
import briefing2

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(HERE, '..', 'art')
PIC = 144
LINES = 192
BG = 0x00
BIGSCALE = 2
HEAD = 'MISSION COMPLETE'
TEXT = ['THE VAULT AND ITS SECRETS ARE ASH.', 'YOU WALK OUT WITH THE DATA.', 'PRESS FIRE.']
GOLD, WHITE = 0x1E, 0x0E


def picture(gamma=0.7, sat=1.3, contrast=1.15):
    im = Image.open(os.path.join(ART, 'user_win.png')).convert('RGB')
    im = im.resize((640, int(PIC * 2.5)), Image.LANCZOS)
    a = np.asarray(im, dtype=float)
    # keep the hero's face distinct: pull the bright orange blast behind the
    # head down to a dark tone so the per-line palette picks skin/dark/grey
    x0, y0, x1, y1 = 290, 45, 500, 140
    reg = a[y0:y1, x0:x1]
    m = ((reg[..., 0] > 120) & (reg[..., 0] - reg[..., 2] > 60)).astype(np.uint8) * 255
    m = np.asarray(Image.fromarray(m).filter(ImageFilter.GaussianBlur(1.5)), dtype=float) / 255 * 0.9
    reg[:] = reg * (1 - m[..., None]) + np.array([60, 48, 56.]) * m[..., None]
    a = (a / 255) ** gamma
    im = Image.fromarray((a * 255).astype('uint8'))
    return ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(sat)).enhance(contrast)


def build():
    pic = picture()
    r, g, b = a8img.atari_rgb(BG)
    canvas = Image.new('RGB', (640, 480), (int(r * 255), int(g * 255), int(b * 255)))
    canvas.paste(pic, (0, 0))
    idx, tabs, _ = a8img.convert(canvas, BG)
    tabs = [list(t[:LINES]) for t in tabs]
    idx = idx[:LINES].copy()
    idx[PIC:] = 0
    idx[0:2, :] = 0          # the top two lines are plain background (no stray colour at the top left)
    for k in range(3):
        for y in range(PIC, LINES):
            tabs[k][y] = BG
        for y in (0, 1):
            tabs[k][y] = BG
    # lettering: heading in pixel value 1 (gold), body in value 3 (white)
    y = PIC + 5
    m = briefing2.text_rows(HEAD)
    x0 = (160 - m.shape[1] * BIGSCALE + BIGSCALE) // 2
    for r_ in range(5):
        for c in range(m.shape[1]):
            if m[r_][c]:
                idx[y + r_ * BIGSCALE:y + (r_ + 1) * BIGSCALE, x0 + c * BIGSCALE:x0 + (c + 1) * BIGSCALE] = 1
        for yy in range(y + r_ * BIGSCALE, y + (r_ + 1) * BIGSCALE):
            tabs[0][yy] = GOLD
    y += 5 * BIGSCALE + 6
    for text in TEXT:
        m = briefing2.text_rows(text)
        x = (160 - m.shape[1] + 1) // 2
        for r_ in range(5):
            idx[y + r_, x:x + m.shape[1]][m[r_]] = 3
            tabs[2][y + r_] = WHITE
        y += 8
    # (tables for COLPF2 over the picture lines come from the conversion; the lettering lines are white)
    prev = a8img.preview_of(idx, tabs, BG)
    return idx, tabs, BG, prev


if __name__ == '__main__':
    import gengameover as gz
    idx, tabs, bg, prev = build()
    a8img.tv_view(prev).save(os.path.join(ART, 'win.png'))
    bm = bytes(16) + a8img.pack(idx)
    print('raw', len(bm), 'packed', len(gz.pack_lz(bm)))

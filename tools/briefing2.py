#!/usr/bin/env python3
"""The keypad briefing scene shown before the memory keypad (tone lock) mini game: the user's keypad painting (art/user_keypad.jpg)
fitted into 128x107 mode E lines, with the instructions lettered below it in a hand-made 3x5 pixel
font. 150 lines in all (centred in the 192-line screen: 40 blank lines above)."""
import os
import numpy as np
from PIL import Image, ImageEnhance
import a8img

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(HERE, '..', 'art')
PIC_W, PIC = 128, 107             # picture: pixels wide, lines high
BAND = 43
LINES = PIC + BAND                # 150
WHITE, GREEN = 0x0E, 0xC8

TEXT = [
    ('MEMORY KEYPAD', 'head'),
    None,
    ('WATCH THE PADS LIGHT AND LISTEN.', 't'),
    ('REPEAT THE PATTERN WITH THE STICK.', 't'),
    ('FIVE ROUNDS, EACH ONE PAD LONGER.', 't'),
    ('A WRONG PAD STARTS IT ALL OVER.', 't'),
    ('PRESS OPTION TO GIVE UP.', 't'),
]

FONT = {'A': ['.#.', '#.#', '###', '#.#', '#.#'], 'B': ['##.', '#.#', '##.', '#.#', '##.'], 'C': ['.##', '#..', '#..', '#..', '.##'], 'D': ['##.', '#.#', '#.#', '#.#', '##.'], 'E': ['###', '#..', '##.', '#..', '###'], 'F': ['###', '#..', '##.', '#..', '#..'], 'G': ['.##', '#..', '#.#', '#.#', '.##'], 'H': ['#.#', '#.#', '###', '#.#', '#.#'], 'I': ['###', '.#.', '.#.', '.#.', '###'], 'J': ['..#', '..#', '..#', '#.#', '.#.'], 'K': ['#.#', '#.#', '##.', '#.#', '#.#'], 'L': ['#..', '#..', '#..', '#..', '###'], 'M': ['#.#', '###', '###', '#.#', '#.#'], 'N': ['##.', '#.#', '#.#', '#.#', '#.#'], 'O': ['.#.', '#.#', '#.#', '#.#', '.#.'], 'P': ['##.', '#.#', '##.', '#..', '#..'], 'Q': ['.#.', '#.#', '#.#', '###', '.##'], 'R': ['##.', '#.#', '##.', '#.#', '#.#'], 'S': ['.##', '#..', '.#.', '..#', '##.'], 'T': ['###', '.#.', '.#.', '.#.', '.#.'], 'U': ['#.#', '#.#', '#.#', '#.#', '###'], 'V': ['#.#', '#.#', '#.#', '#.#', '.#.'], 'W': ['#.#', '#.#', '###', '###', '#.#'], 'X': ['#.#', '#.#', '.#.', '#.#', '#.#'], 'Y': ['#.#', '#.#', '.#.', '.#.', '.#.'], 'Z': ['###', '..#', '.#.', '#..', '###'], ' ': ['...', '...', '...', '...', '...'], '.': ['...', '...', '...', '...', '.#.'], ',': ['...', '...', '...', '.#.', '#..'], ':': ['...', '.#.', '...', '.#.', '...'], '!': ['.#.', '.#.', '.#.', '...', '.#.']}


def text_rows(text):
    """(5, 4*len) bool array: the text in the 3x5 font with one blank column after each letter."""
    cols = []
    for ch in text:
        g = FONT[ch]
        for x in range(3):
            cols.append([g[y][x] == '#' for y in range(5)])
        cols.append([False] * 5)
    return np.array(cols, dtype=bool).T


def band():
    """(idx (43,160), line colours for COLPF0, COLPF2): heading in green (pixel 1), body in white (pixel 3)."""
    idx = np.zeros((BAND, 160), dtype=np.uint8)
    c0 = [0] * BAND
    c2 = [WHITE] * BAND
    y = 1
    for item in TEXT:
        if item is None:
            y += 2
            continue
        text, kind = item
        m = text_rows(text)
        x0 = (160 - m.shape[1] + 1) // 2
        val = 1 if kind == 'head' else 3
        for r in range(5):
            idx[y + r, x0:x0 + m.shape[1]][m[r]] = val
            if kind == 'head':
                c0[y + r] = GREEN
        y += 7 if kind != 'head' else 6
    return idx, c0, c2


def picture(gamma=0.95, sat=1.3, contrast=1.25):
    im = Image.open(os.path.join(ART, 'user_keypad.jpg')).convert('RGB').crop((0, 17, 1408, 751))
    im = im.resize((PIC_W * 4, int(PIC * 2.5)), Image.LANCZOS)
    a = (np.asarray(im, dtype=float) / 255) ** gamma
    im = Image.fromarray((a * 255).astype('uint8'))
    return ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(sat)).enhance(contrast)


def build():
    """(indices (150,160), tables [3][150], bg, preview)."""
    pic = picture()
    bg = 0x02                       # dark steel-grey: the backdrop of the painting
    r, g, b = a8img.atari_rgb(bg)
    canvas = Image.new('RGB', (640, 480), (int(r * 255), int(g * 255), int(b * 255)))
    canvas.paste(pic, ((640 - PIC_W * 4) // 2, 0))
    idx, tabs, _ = a8img.convert(canvas, bg)
    bidx, c0, c2 = band()
    idx = np.concatenate([idx[:PIC], bidx])
    tabs = [list(t[:PIC]) for t in tabs]
    tabs[0] += c0
    tabs[1] += [bg] * BAND
    tabs[2] += c2
    prev = a8img.preview_of(idx, tabs, bg)
    return idx, tabs, bg, prev


if __name__ == '__main__':
    import sys
    idx, tabs, bg, prev = build()
    a8img.tv_view(prev).save(os.path.join(sys.argv[1] if len(sys.argv) > 1 else ART, 'briefing2.png'))
    print(hex(bg))

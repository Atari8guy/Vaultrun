#!/usr/bin/env python3
"""The circuit patch briefing (scene 5): the user's broken-circuit-board painting (art/user_circuit.jpg), 128x107 mode E lines
plus the instructions in the 3x5 font (same layout as briefing2.py, whose helpers it reuses)."""
import os
from PIL import Image
import numpy as np
import briefing2
import a8img

LINES = briefing2.LINES
TEXT = [
    ('CIRCUIT PATCH', 'head'),
    None,
    ('POWER ENTERS AT THE LEFT EDGE.', 't'),
    ('TURN EACH PIECE TO LAY A PATH', 't'),
    ('TO THE LAMP ON THE RIGHT.', 't'),
    ('STICK MOVES, FIRE TURNS A PIECE.', 't'),
    ('PRESS OPTION TO GIVE UP.', 't'),
]


CROP_TOP, CROP_END = 12, 95          # the painting's lines 12-94 of its 107 are kept (the packed data has to fit in 7 K)


def crop(idx, tabs, bg):
    idx[:CROP_TOP] = 0
    idx[CROP_END:briefing2.PIC] = 0
    for k in range(3):
        for y in list(range(CROP_TOP)) + list(range(CROP_END, briefing2.PIC)):
            tabs[k][y] = bg
    prev = a8img.preview_of(idx, tabs, bg)
    return idx, tabs, bg, prev


def build():
    briefing2.TEXT = TEXT
    briefing2.picture.__defaults__ = (0.55, 1.5, 1.35)
    src = os.path.join(briefing2.ART, 'user_circuit.jpg')
    orig = Image.open
    # the same pipeline as the keypad scene, with the circuit picture and its own crop
    def opener(path, *a, **k):
        return orig(src if str(path).endswith('user_keypad.jpg') else path, *a, **k)
    Image.open = opener
    try:

        idx, tabs, bg, prev = briefing2.build()
        return crop(idx, tabs, bg)
    finally:
        Image.open = orig


if __name__ == '__main__':
    import sys
    idx, tabs, bg, prev = build()
    a8img.tv_view(prev).save(os.path.join(briefing2.ART, 'briefing3.png'))
    print(hex(bg))

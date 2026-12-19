#!/usr/bin/env python3
"""The title picture: art/user_title.png (3:2) fitted to 160x171 mode E lines (the picture's 4:3 screen
shape is 640x480 canvas pixels, 2.5 per line, so 171 lines = 427 canvas lines), lettered with the game's
name and a press-fire line, centred in the 192-line screen between bars of the background colour."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageFilter
import a8img

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(HERE, '..', 'art')
PIC = 167                         # lines of painting (crop: 4 lines off the top of the wall)
BAND = 11                         # lines of lettering band below it ("PRESS FIRE", flashed by the game)
LINES = PIC + BAND                # 178 bitmap lines
TOP = 192 - LINES                 # 14 blank lines above, in the wall colour
FONT = '/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf'
WHITE = 0x0E


def lettering(img, variant):
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT, 66)
    title = 'VAULTRUN'
    # wide tracking, outlined, set into the bottom band under the light bar
    widths = [d.textlength(ch, font=f) for ch in title]
    track = 10
    total = sum(widths) + track * (len(title) - 1)
    x = (640 - total) / 2 if variant == 'bottom' else 640 - total - 24
    y = 340 if variant == 'bottom' else 18
    glow = Image.new('RGBA', img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    xx = x
    for ch, w in zip(title, widths):
        gd.text((xx, y), ch, font=f, fill=(0, 0, 0, 255), stroke_width=7, stroke_fill=(0, 0, 0, 255))
        xx += w + track
    glow = glow.filter(ImageFilter.GaussianBlur(3))
    img.paste(glow, (0, 0), glow)
    xx = x
    for ch, w in zip(title, widths):
        d.text((xx, y), ch, font=f, fill=(120, 235, 110), stroke_width=3, stroke_fill=(0, 0, 0))
        xx += w + track
    return img


def picture(variant='bottom', gamma=0.65, sat=1.7, contrast=1.15):
    """The lettered painting, 640 x 417 canvas pixels (167 lines)."""
    im = Image.open(os.path.join(ART, 'user_title.png')).convert('RGB').resize((640, 427), Image.LANCZOS)
    a = (np.asarray(im, dtype=float) / 255) ** gamma
    im = Image.fromarray((a * 255).astype('uint8'))
    im = ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(sat)).enhance(contrast)
    im = lettering(im, variant)
    return im.crop((0, 10, 640, 427))


def band_text(text='PRESS FIRE'):
    """The lettering band as pixel values: (11, 160) array of 0 and 3."""
    f = ImageFont.truetype(FONT, 23)
    tr = 14
    d0 = ImageDraw.Draw(Image.new('L', (1, 1)))
    ws = [d0.textlength(c, font=f) for c in text]
    total = sum(ws) + tr * (len(text) - 1)
    im = Image.new('L', (640, int(BAND * 2.5) + 1), 0)
    d = ImageDraw.Draw(im)
    x = (640 - total) / 2
    for c, w in zip(text, ws):
        d.text((x, 14), c, font=f, fill=255, anchor='lm')
        x += w + tr
    small = np.asarray(im.resize((160, BAND), Image.BOX), dtype=float)
    return np.where(small > 90, 3, 0).astype(np.uint8)


def build(variant='bottom'):
    """(indices (178,160), tables [3][178], bg, preview): the painting converted, the band hand made
    (text = pixel value 3, whose colour the game flashes)."""
    pic = picture(variant)
    bg = a8img.auto_bg(pic)
    r, g, b = a8img.atari_rgb(bg)
    canvas = Image.new('RGB', (640, 480), (int(r), int(g), int(b)))
    canvas.paste(pic, (0, int(TOP * 2.5)))
    idx, tabs, prev = a8img.convert(canvas, bg)
    idx = np.concatenate([idx[TOP:TOP + PIC], band_text()])
    tabs = [list(t[TOP:TOP + PIC]) + [bg] * BAND for t in tabs]
    tabs[2][PIC:] = [WHITE] * BAND
    prev = a8img.preview_of(idx, tabs, bg)
    return idx, tabs, bg, prev


if __name__ == '__main__':
    import sys
    idx, tabs, bg, prev = build()
    a8img.tv_view(prev).save(os.path.join(sys.argv[1] if len(sys.argv) > 1 else ART, 'title_bottom.png'))
    print(hex(bg))

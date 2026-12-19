#!/usr/bin/env python3
"""Cut-scene art for the spy's kiss: two paintings (tools/scenes.py) converted by tools/a8img.py to
ANTIC mode E bitmaps (160x192, 4 colours) with a palette for every scanline.

A raster routine in the game (src/spy.s, cs_kernel) rewrites COLPF0-2 on every scanline from
three 192-entry tables; the background colour (COLBK, pixel value 0) is fixed for each frame.
Frame 1 (the kiss) goes to extended bank 1, frame 2 (the embrace) to bank 3. In a bank:

    $4010-$5E0F  the 7680 bitmap bytes (40 per line; the display list reloads its address at $5000)
    $6000 / $6100 / $6200   colour tables for COLPF0 / COLPF1 / COLPF2 (192 used each)
    $6300        the background colour

The game copies the bitmap to the same address in main RAM and the tables to $8800-$8AFF
(background byte to $8B00). Preview PNGs show exactly what those bytes draw.
"""
import os
import sys

import a8img
import title
import briefing
import genlock
import winscreen
import gengameover as gz
import numpy as np
from PIL import Image, ImageEnhance

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(HERE, '..', 'art')


def painting(name, gamma=0.6, sat=1.3, contrast=1.1):
    """art/<name>.png (any size, square works best): shadows lifted (the Atari palette crushes dark pictures),
    scaled to the full 192 lines and centred between black bars (the screen is 4:3, the picture square)."""
    im = Image.open(os.path.join(ART, name + '.png')).convert('RGB')
    w = int(480 * im.width / im.height)
    im = im.resize((w, 480), Image.LANCZOS)
    im = Image.fromarray((((np.asarray(im, dtype=float) / 255) ** gamma) * 255).astype('uint8'))
    im = ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(sat)).enhance(contrast)
    canvas = Image.new('RGB', (640, 480), (0, 0, 0))
    canvas.paste(im, ((640 - w) // 2, 0))
    return canvas


FRAMES = [(1, lambda: painting('user_kiss')), (3, lambda: painting('user_embrace'))]   # (extended bank, picture)


def build():
    """[(bank, indices, tables, bg, preview image)] for both frames."""
    out = []
    for bank, paint in FRAMES:
        src = paint()
        bg = 0x00                      # black: the bars, and the darks of both paintings
        idx, tabs, prev = a8img.convert(src, bg)
        out.append((bank, idx, tabs, bg, prev))
    return out


TITLE_BM = 0x2410       # in bank 3: the title's 178 lines of bitmap (page aligned copy source $6400)
TITLE_TAB = 0x2400      # in bank 1: its colour tables (pages $6400, $6500, $6600) and background ($6700)
BRIEF_BM = 0x2800       # in bank 1: the lock briefing's 150 lines (16 pad bytes first, like the frames; copy source $6800)
LOCK_CHARS = 0x3900     # in bank 2: the lock charset (152 bytes), copied to $6000 when the mini game starts
BRIEF_TAB = 0x3500      # in bank 2 (after the pristine rooms): its colour tables, pages $7500-$7700, background $7800


def bank_image(idx, tabs, bg, extra=None):
    """The bank's bytes from $4000: the frame to $6300 and, if extra = (offset, bytes), more after it."""
    data = bytearray(0x2301)
    bm = a8img.pack(idx)
    assert len(bm) == 7680
    data[0x10:0x10 + 7680] = bm
    for k in range(3):
        data[0x2000 + 0x100 * k:0x2000 + 0x100 * k + 192] = bytes(tabs[k])
    data[0x2300] = bg
    for off, blob in extra or []:
        data += bytes(off - len(data)) + blob
    return bytes(data)


def title_parts():
    """(bitmap bytes for bank 3, table bytes for bank 1, background colour, preview)."""
    idx, tabs, bg, prev = title.build()
    bm = a8img.pack(idx)
    assert len(bm) == title.LINES * 40 and TITLE_BM + len(bm) <= 0x4000, len(bm)
    tb = bytearray(0x301)
    for k in range(3):
        tb[0x100 * k:0x100 * k + title.LINES] = bytes(tabs[k])
    tb[0x300] = bg
    return bm, bytes(tb), bg, prev


def brief_parts():
    """(bank 1 bytes at BRIEF_BM: pad + bitmap, bank 2 table bytes, background, preview)."""
    idx, tabs, bg, prev = briefing.build()
    bm = bytes(16) + a8img.pack(idx)
    assert len(bm) == 16 + briefing.LINES * 40 and BRIEF_BM + len(bm) <= 0x4000, len(bm)
    tb = bytearray(0x301)
    for k in range(3):
        tb[0x100 * k:0x100 * k + briefing.LINES] = bytes(tabs[k])
    tb[0x300] = bg
    tb += bytes(LOCK_CHARS - BRIEF_TAB - len(tb)) + genlock.charset_bytes()
    return bm, bytes(tb), bg, prev


STAGED = ['emb', 'ttl', 'win']      # scenes 1, 2, 7: packed streams in bank 3 (staged to $6000, unpacked by unlz)
SCENE_OF = {'emb': 1, 'ttl': 2, 'win': 7}


def tables_blob(tabs, bg):
    tb = bytearray(0x301)
    for k in range(3):
        t = bytes(tabs[k])
        tb[0x100 * k:0x100 * k + len(t)] = t
    tb[0x300] = bg
    return bytes(tb)


def staged_parts(frames):
    """{name: (bitmap stream, tables stream, bg, preview)}; each stream unpacks to the bytes cs_load copies raw
    for the other scenes (16 pad bytes + bitmap to $4000; three table pages + the background byte to $8800)."""
    out = {}
    src = {'emb': (frames[1][1], frames[1][2], frames[1][3], frames[1][4])}
    src['ttl'] = title.build()
    src['win'] = winscreen.build()
    for name in STAGED:
        idx, tabs, bg, prev = src[name]
        bm = bytes(16) + a8img.pack(idx)
        tb = tables_blob(tabs, bg)
        s1, s2 = gz.pack_lz(bm), gz.pack_lz(tb)
        assert gz.unpack_lz(s1) == bm and gz.unpack_lz(s2) == tb
        out[name] = (s1, s2, bg, prev)
    return out


def bank3_layout(staged):
    """(bank 3 bytes, {name: (bitmap page, bitmap pages, tables page, tables pages)}); pages in the window ($40-$7F)."""
    data = bytearray()
    pages = {}
    for name in STAGED:
        s1, s2 = staged[name][0], staged[name][1]
        b1 = 0x40 + len(data) // 256
        data += s1 + bytes(-len(s1) % 256)
        b2 = 0x40 + len(data) // 256
        data += s2 + bytes(-len(s2) % 256)
        pages[name] = (b1, b2 - b1, b2, 0x40 + len(data) // 256 - b2)
    assert len(data) <= 0x4000, len(data)
    return bytes(data), pages


def main(out_inc, preview_dir=None):
    frames = build()
    bbm, btab, bbg, bprev = brief_parts()
    staged = staged_parts(frames)
    b3, pages = bank3_layout(staged)
    b1 = bank_image(frames[0][1], frames[0][2], frames[0][3], [(BRIEF_BM, bbm)])
    lines = ['; GENERATED by tools/gencut.py - do not edit by hand',
             '; The kiss (bank 1, raw) and, in bank 3, three packed pictures (embrace, title, win): see tools/gencut.py.',
             'CUT_PORT1 = $E7                 ; PORTB value that opens bank 1',
             'CUT_PORT3 = $EF                 ; ... and bank 3']
    for name in STAGED:
        n = SCENE_OF[name]
        lines += [f'ST{n}_BH = ${pages[name][0]:02X}', f'ST{n}_NP = {pages[name][1]}',
                  f'ST{n}_TH = ${pages[name][2]:02X}', f'ST{n}_TN = {pages[name][3]}']
    for bank, data, lbl in ((1, b1, 'cut_data1'), (3, b3, 'cut_data3')):
        lines += ['', f'.segment "BIN{bank}"', f'    .word $02E2, $02E3, bank{bank}sel',
                  f'.segment "BHD{bank}"', f'    .word $4000, ${0x4000 + len(data) - 1:04X}',
                  f'.segment "BANK{bank}"', lbl + ':']
        for i in range(0, len(data), 32):
            lines.append('    .byte ' + ','.join(f'${v:02X}' for v in data[i:i + 32]))
    if preview_dir:
        a8img.tv_view(frames[0][4]).save(os.path.join(preview_dir, 'cut1.png'))
        a8img.tv_view(staged['emb'][3]).save(os.path.join(preview_dir, 'cut2.png'))
        a8img.tv_view(staged['ttl'][3]).save(os.path.join(preview_dir, 'title.png'))
        a8img.tv_view(staged['win'][3]).save(os.path.join(preview_dir, 'win.png'))
        a8img.tv_view(bprev).save(os.path.join(preview_dir, 'briefing.png'))
    # the briefing's colour tables sit in bank 2, behind the pristine rooms (its own block at $7500)
    lines += ['', '.segment "BIN4"', '    .word $02E2, $02E3, bank2xsel',
              '.segment "BHD4"', f'    .word ${0x4000 + BRIEF_TAB:04X}, ${0x4000 + BRIEF_TAB + len(btab) - 1:04X}',
              '.segment "BANK4"', 'brief_tabs:']
    for i in range(0, len(btab), 32):
        lines.append('    .byte ' + ','.join(f'${v:02X}' for v in btab[i:i + 32]))
    # the lock code follows in its own block at $7A00 (bank 2 offset $3A00); its end address is the linker's
    lines += ['', '.segment "BIN5"', '    .word $02E2, $02E3, bank2xsel',
              '.segment "BHD5"', '    .word $7A00, __LOCKC_LOAD__ + __LOCKC_SIZE__ - 1',
              '', '.segment "RODATA"', 'bank2xsel: lda #$EB', '    sta $D301', '    rts']
    for bank in (1, 3):
        lines += [f'bank{bank}sel: lda #${0xE3 | (bank << 2):02X}', '    sta $D301', '    rts']
    with open(out_inc, 'w') as f:
        f.write('\n'.join(lines) + '\n')
    print(f'wrote {out_inc}: bank 3 holds {len(b3)} of 16384 bytes', pages)
    return frames


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'src/cut.inc',
         os.path.join(HERE, '..', 'art') if '--preview' in sys.argv else None)

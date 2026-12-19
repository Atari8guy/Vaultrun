"""The two cut-scene paintings (original art), drawn with artlib on a 640x480 canvas."""
import random
from artlib import Canvas

SKIN, SKIN_SH, SKIN_HI = '#f2b48e', '#c47a60', '#ffd8b8'


def mirror(pts, cx=320):
    return [(2 * cx - x, y) for x, y in pts]


def kiss():
    cv = Canvas('#1c0c30', '#1c0c30')
    rng = random.Random(7)
    cv.ellipse(320, 230, 300, 255, '#40185e')
    cv.bokeh(rng, 7, ['#40185e', '#b0407e'], 10, 26, (0, 0, 640, 140), (1.0, 1.0))

    # ---- bodies --------------------------------------------------------------------------
    man_suit = [(0, 480), (0, 420), (60, 392), (150, 376), (236, 392), (296, 430), (318, 480)]
    cv.shape(man_suit, '#1c0c30', smooth=False)
    cv.shape([(236, 392), (270, 384), (292, 440), (308, 480), (254, 480)], '#f2e8f2', smooth=False)      # shirt
    cv.shape([(236, 392), (252, 480), (200, 480), (206, 410)], '#1c0c30', smooth=False)                # lapel
    cv.stroke([(236, 392), (254, 480)], '#b0407e', 3, smooth=False)
    cv.shape(mirror([(0, 480), (0, 424), (60, 396), (150, 380), (236, 396), (296, 432), (318, 480)]), '#c8203c', smooth=False)   # her coat
    cv.shape(mirror([(236, 396), (270, 388), (296, 440), (310, 480), (254, 480)]), '#1c0c30', smooth=False)                    # her collar
    # necks
    cv.shape([(236, 340), (292, 352), (300, 424), (240, 436)], SKIN_SH)
    cv.shape(mirror([(236, 340), (292, 352), (300, 424), (240, 436)]), SKIN_SH)

    # her long hair, behind both heads
    cv.shape([(372, 120), (420, 84), (484, 100), (526, 190), (548, 330), (532, 480), (390, 480), (446, 390), (456, 300), (430, 210)], '#1c0c30')
    cv.shape([(312, 290), (328, 290), (338, 400), (302, 400)], SKIN_SH, smooth=False)       # shadow between the chins
    # ---- his head ------------------------------------------------------------------------
    face = [(262, 100), (296, 120), (309, 152), (312, 184), (305, 200), (312, 224), (324, 252), (313, 263),
            (317, 276), (320, 286), (316, 300), (313, 318), (314, 346), (296, 378), (240, 372), (200, 334),
            (184, 262), (188, 190), (214, 124)]
    cv.shape(face, '#f2b48e')
    cv.shape([(200, 250), (222, 300), (260, 352), (284, 378), (240, 372), (200, 334), (184, 262)], SKIN_SH)   # jaw shade
    cv.shape([(188, 236), (176, 160), (198, 92), (250, 56), (306, 74), (324, 112), (296, 122), (264, 150), (246, 196), (236, 232), (226, 250)],
             '#1c0c30')
    cv.stroke([(214, 98), (250, 80), (292, 90)], '#b0407e', 5)
    cv.stroke([(206, 140), (240, 108)], '#b0407e', 4)
    cv.ellipse(226, 262, 14, 22, '#f2b48e')                                                                  # ear
    cv.stroke([(220, 248), (230, 244), (236, 262), (228, 280)], '#c47a60', 3)
    cv.ellipse(262, 262, 24, 14, '#e8947a')                                                              # blush
    # closed eye, lashes, brow, nose shadow
    cv.stroke([(262, 214), (278, 224), (298, 214)], '#1c0c30', 5)
    cv.stroke([(262, 214), (252, 226)], '#1c0c30', 3)
    cv.stroke([(272, 222), (266, 236)], '#1c0c30', 3)
    cv.stroke([(254, 190), (276, 180), (302, 182)], '#1c0c30', 7)
    cv.stroke([(304, 224), (316, 252), (305, 263)], '#c47a60', 4)
    cv.ellipse(318, 284, 12, 8, '#c4605a')                                                              # his lips
    cv.stroke([(306, 285), (332, 286)], '#6a2030', 3)

    # ---- her head ------------------------------------------------------------------------
    face_w = mirror(face, 320)
    face_w = [(x, y) if y < 330 else (x, y - 6) for x, y in face_w]
    cv.shape(face_w, '#f4b892')
    cv.shape(mirror([(200, 250), (222, 300), (260, 352), (284, 378), (240, 372), (200, 334), (184, 262)]), SKIN_SH)
    cv.stroke(mirror([(206, 120), (190, 200), (186, 300)]), '#1c0c30', 14, 0.9)                         # hair framing the face
    cv.stroke([(430, 140), (470, 260), (480, 400)], '#b0407e', 4)
    cv.stroke([(470, 170), (500, 300), (505, 430)], '#b0407e', 3)
    cv.ellipse(414, 262, 12, 18, SKIN)                                                                  # ear
    cv.ellipse(414, 286, 5, 7, '#e8d060')                                                               # earring
    cv.ellipse(378, 262, 24, 14, '#e8947a')
    cv.stroke(mirror([(262, 214), (278, 226), (298, 212)]), '#1c0c30', 6)                              # closed eye
    cv.stroke(mirror([(298, 212), (312, 202)]), '#1c0c30', 4)                                           # liner flick
    cv.stroke(mirror([(262, 214), (250, 232)]), '#1c0c30', 3)
    cv.stroke(mirror([(272, 224), (262, 244)]), '#1c0c30', 3)
    cv.stroke(mirror([(284, 226), (278, 246)]), '#1c0c30', 3)
    cv.stroke(mirror([(254, 188), (278, 172), (304, 178)]), '#1c0c30', 5)
    cv.stroke(mirror([(304, 224), (316, 252), (305, 263)]), '#c47a60', 4)
    cv.ellipse(326, 284, 17, 10, '#c8203c')                                                             # her lips
    cv.ellipse(330, 280, 7, 3, '#ff8f9c', 0.9)
    cv.stroke([(310, 286), (342, 285)], '#6a1020', 3)

    # fedora, tipped over the eyes
    cv.shape([(332, 178), (362, 148), (420, 128), (482, 126), (526, 142), (470, 154), (420, 162), (372, 190)], '#c8203c')
    cv.shape([(368, 140), (372, 98), (402, 70), (444, 62), (480, 78), (490, 122), (484, 140), (430, 132), (392, 144)], '#c8203c')
    cv.shape([(368, 140), (369, 114), (488, 116), (486, 140), (430, 132), (392, 144)], '#1c0c30')
    cv.stroke([(392, 84), (436, 70), (472, 84)], '#ff8a98', 4)
    
    # the kiss
    # hearts
    for hx, hy, s in ((330, 40, 1.0), (380, 62, 0.7), (270, 58, 0.8), (230, 30, 0.6)):
        cv.shape([(hx, hy + 8 * s), (hx - 12 * s, hy - 4 * s), (hx - 6 * s, hy - 12 * s), (hx, hy - 6 * s),
                  (hx + 6 * s, hy - 12 * s), (hx + 12 * s, hy - 4 * s)], '#ff5f8f', 0.9)
    return cv.result()


def embrace():
    DK, PERI, BLADE, RED, SK = '#180a22', '#434d9e', '#aebcff', '#d01c3c', '#f2c0a0'
    cv = Canvas(DK, DK)
    cv.ellipse(330, 175, 250, 200, PERI)                                               # cold light behind them
    # her hair and head, behind his shoulder
    cv.shape([(380, 120), (430, 70), (520, 80), (580, 150), (600, 280), (610, 480), (420, 480), (440, 360), (400, 250)], DK)
    cv.ellipse(478, 215, 64, 82, SK)                                                    # face
    cv.shape([(412, 250), (440, 290), (470, 312), (500, 300), (535, 262), (540, 300), (500, 340), (450, 330)], '#d89a80')      # jaw / neck shade
    cv.stroke([(430, 150), (418, 220), (424, 280)], DK, 16)                             # hair framing the face
    cv.stroke([(536, 150), (548, 240), (544, 300)], DK, 14)
    # fedora
    cv.shape([(376, 150), (420, 122), (480, 112), (545, 122), (592, 150), (540, 152), (480, 160), (420, 172)], RED)
    cv.shape([(420, 124), (424, 70), (460, 40), (510, 44), (542, 76), (546, 126), (490, 118), (452, 126)], RED)
    cv.shape([(420, 124), (421, 100), (544, 100), (546, 126), (490, 118), (452, 126)], DK)
    cv.stroke([(436, 62), (480, 46), (522, 64)], '#ff8a98', 4)
    # closed eyes, brows, small smile
    cv.stroke([(436, 208), (452, 220), (470, 208)], DK, 5)
    cv.stroke([(494, 208), (510, 220), (528, 208)], DK, 5)
    cv.stroke([(436, 208), (426, 222)], DK, 3)
    cv.stroke([(528, 208), (538, 222)], DK, 3)
    cv.stroke([(430, 186), (454, 178), (472, 184)], DK, 5)
    cv.stroke([(492, 184), (512, 178), (536, 186)], DK, 5)
    cv.stroke([(484, 218), (480, 246)], '#c07858', 3)
    cv.ellipse(482, 270, 20, 9, RED)                                                    # lips, smirking
    cv.stroke([(462, 268), (482, 274), (504, 264)], DK, 3)
    cv.ellipse(448, 250, 20, 11, '#e8947a')
    cv.ellipse(516, 250, 20, 11, '#e8947a')
    # his back: head, ear, neck, shoulders (dark against the light)
    cv.shape([(36, 480), (40, 400), (90, 330), (170, 292), (230, 288), (320, 310), (392, 370), (410, 480)], DK, smooth=False)
    cv.ellipse(252, 180, 76, 92, DK)
    cv.stroke([(190, 140), (210, 100), (250, 86)], '#6a78c8', 3)
    cv.stroke([(298, 120), (322, 170)], '#6a78c8', 3)
    cv.ellipse(190, 200, 11, 20, SK)                                                    # ear
    cv.shape([(222, 262), (284, 262), (290, 308), (216, 308)], SK)                      # neck
    cv.shape([(206, 300), (300, 300), (330, 340), (200, 340)], DK)
    cv.stroke([(222, 300), (252, 330), (284, 300)], PERI, 3)                            # collar edge
    # her left arm over his shoulder, and hand
    cv.shape([(20, 420), (50, 350), (130, 312), (176, 336), (150, 388), (96, 424), (40, 460)], RED)
    cv.ellipse(168, 330, 22, 17, SK)
    # her right arm across his back, holding the dagger
    cv.shape([(600, 400), (500, 376), (400, 390), (344, 402), (344, 444), (430, 452), (600, 450)], RED)
    cv.ellipse(332, 420, 25, 21, SK)
    # the dagger: long tapering blade pointing up into his back, guard, grip in her fist
    cv.shape([(326, 300), (338, 388), (332, 396), (316, 396), (312, 388)], BLADE, smooth=False)       # blade
    cv.stroke([(325, 316), (325, 390)], PERI, 4, smooth=False)                                        # fuller / shade
    cv.shape([(290, 396), (356, 396), (356, 408), (290, 408)], RED, smooth=False)                      # guard
    cv.ellipse(322, 424, 24, 20, SK)                                                                  # her fist on the grip
    cv.ellipse(327, 300, 17, 9, RED)                                                                  # blood where it goes in
    cv.stroke([(322, 302), (320, 340), (326, 356)], RED, 6)
    cv.ellipse(306, 352, 3, 6, RED)
    cv.ellipse(346, 340, 3, 6, RED)
    cv.stroke([(330, 306), (334, 330)], RED, 4)
    return cv.result()


if __name__ == '__main__':
    kiss().save('../art/kiss_src.png')
    embrace().save('../art/embrace_src.png')

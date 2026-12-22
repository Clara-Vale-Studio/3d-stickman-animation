"""Bean-head character cards (PNG with alpha) for the trench short.

Design canvas 600x1000, soles at y=975; drawn at SS x supersampling then downsampled.
Every card also gets a *_blink.png twin.
Run: python3 chars/draw_chars.py chars/out
"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

SS = 3
W, H = 600, 1000
INK = (36, 23, 38, 255)
SKIN = (246, 243, 236, 255)
SOOT = (92, 88, 84, 255)
HEAD_TOP, FACE_Y = 200, 340
SH_L, SH_R = (212, 500), (388, 500)   # shoulders


def S(v):
    return v * SS


class Pen:
    def __init__(self):
        self.im = Image.new("RGBA", (S(W), S(H)), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def poly(self, pts, fill, ink=7):
        p = [(S(x), S(y)) for x, y in pts]
        self.d.polygon(p, fill=fill)
        if ink:
            self.d.line(p + [p[0]], fill=INK, width=S(ink), joint="curve")

    def ell(self, cx, cy, rx, ry, fill, ink=7):
        box = [S(cx - rx), S(cy - ry), S(cx + rx), S(cy + ry)]
        if ink:
            self.d.ellipse([box[0] - S(ink) / 2, box[1] - S(ink) / 2, box[2] + S(ink) / 2, box[3] + S(ink) / 2],
                           fill=INK)
        self.d.ellipse(box, fill=fill)

    def line(self, pts, w=7, col=INK):
        p = [(S(x), S(y)) for x, y in pts]
        self.d.line(p, fill=col, width=S(w), joint="curve")
        for x, y in (p[0], p[-1]):
            r = S(w) / 2
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=col)

    def arc(self, cx, cy, rx, ry, a0, a1, w=6):
        pts = [(cx + rx * math.cos(math.radians(a)), cy + ry * math.sin(math.radians(a)))
               for a in range(int(a0), int(a1) + 1, 4)]
        self.line(pts, w)

    def rect(self, x0, y0, x1, y1, fill, ink=6):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fill, ink)

    def done(self):
        return self.im.resize((W, H), Image.LANCZOS)


def bean(cx, top, w, h, n=64):
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x, y = math.sin(t), -math.cos(t)
        pts.append((cx + w / 2 * x * (1 - 0.10 * max(0, y)), top + h / 2 + h / 2 * y * (1 + 0.04 * max(0, -y))))
    return pts


# ------------------------------------------------------------------ faces
def face(p, cx, cy, expr, blink, look=0.0, glasses=False, moustache=False):
    ex = 34
    if blink:
        for sx in (-ex, ex):
            p.line([(cx + sx - 10, cy), (cx + sx + 10, cy)], 6)
    elif expr in ("wide", "soot", "shout"):
        for sx in (-ex, ex):
            p.ell(cx + sx, cy, 14, 16, (255, 255, 255, 255), ink=5)
            p.ell(cx + sx + look * 5, cy + 1, 5, 6, INK, ink=0)
    elif expr == "smile":
        for sx in (-ex, ex):
            p.arc(cx + sx, cy + 6, 11, 9, 200, 340, 6)
    else:
        for sx in (-ex, ex):
            p.ell(cx + sx + look * 6, cy, 7, 9, INK, ink=0)
    if not blink and expr in ("deadpan", "sly"):
        for sx in (-ex, ex):
            p.line([(cx + sx - 14, cy - 7), (cx + sx + 14, cy - 7)], 6)
    if expr == "angry":
        p.line([(cx - ex - 16, cy - 30), (cx - ex + 14, cy - 18)], 7)
        p.line([(cx + ex + 16, cy - 30), (cx + ex - 14, cy - 18)], 7)
    if expr == "worried":
        p.line([(cx - ex - 14, cy - 22), (cx - ex + 12, cy - 30)], 5)
        p.line([(cx + ex + 14, cy - 22), (cx + ex - 12, cy - 30)], 5)
    if glasses:
        for sx in (-ex, ex):
            p.d.ellipse([S(cx + sx - 22), S(cy - 20), S(cx + sx + 22), S(cy + 20)], outline=INK, width=S(5))
        p.line([(cx - 12, cy - 4), (cx + 12, cy - 4)], 5)
    my = cy + 54
    if moustache:
        p.poly([(cx - 46, my - 14), (cx - 8, my - 24), (cx, my - 18), (cx + 8, my - 24), (cx + 46, my - 14),
                (cx + 30, my - 4), (cx, my - 10), (cx - 30, my - 4)], (70, 55, 45, 255), ink=4)
        my += 6
    if expr == "smile":
        p.arc(cx, my - 14, 26, 16, 20, 160, 6)
    elif expr == "sly":
        p.arc(cx + 8, my - 10, 22, 10, 10, 120, 6)
    elif expr in ("wide", "soot"):
        p.ell(cx, my, 9, 11, INK, ink=0)
    elif expr == "shout":
        p.ell(cx, my, 20, 22, (120, 40, 50, 255), ink=6)
    elif expr == "angry":
        p.arc(cx, my + 12, 22, 12, 200, 340, 7)
    elif expr == "worried":
        p.arc(cx, my + 10, 20, 10, 200, 340, 6)
    elif expr == "eat":
        p.ell(cx, my, 14, 10, INK, ink=0)
    else:
        p.line([(cx - 18, my), (cx + 16, my - 2)], 6)


# ------------------------------------------------------------------ outfits
OUTFITS = {
    "tommy": dict(coat=(150, 128, 82), shade=(112, 94, 58), belt=(92, 66, 44), btn=True, hat="brodie"),
    "fritz": dict(coat=(118, 124, 104), shade=(84, 90, 74), belt=(50, 44, 36), btn=True, hat="pickel"),
    "officer": dict(coat=(140, 118, 76), shade=(104, 86, 54), belt=(110, 70, 40), btn=True, hat="cap",
                    capband=(140, 118, 76), sam=True, moustache=True),
    "general": dict(coat=(120, 100, 64), shade=(90, 74, 46), belt=(110, 70, 40), btn=True, hat="cap",
                    capband=(178, 40, 40), tabs=True, medals=True, moustache=True),
    "roomA": dict(coat=(70, 110, 170), shade=(50, 82, 130), belt=None, btn=False, hat="hairA", hood=True),
    "roomB": dict(coat=(214, 120, 60), shade=(170, 90, 44), belt=None, btn=False, hat="hairB"),
    "prof": dict(coat=(120, 92, 62), shade=(92, 70, 46), belt=None, btn=False, hat="bald", glasses=True,
                 tie=True),
}


def c4(c):
    return (*c, 255)


def body(p, cx, o):
    pts = []
    for i in range(48):
        t = 2 * math.pi * i / 48
        x, y = math.sin(t), -math.cos(t)
        pts.append((cx + (92 + 34 * max(0, y)) * x, 600 + 165 * y))
    p.poly(pts, c4(o["coat"]))
    mask = Image.new("L", p.im.size, 0)
    ImageDraw.Draw(mask).polygon([(S(x), S(y)) for x, y in pts], fill=255)
    layer = Image.new("RGBA", p.im.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.polygon([(S(x), S(y)) for x, y in [(cx + 30, 430), (cx + 140, 430), (cx + 140, 780), (cx + 40, 780),
                                           (cx + 62, 640)]], fill=c4(o["shade"]))
    if o.get("belt"):
        ld.rectangle([S(cx - 140), S(682), S(cx + 140), S(698)], fill=c4(o["belt"]))
    if o.get("sam"):
        ld.line([(S(cx - 70), S(455)), (S(cx + 90), S(690))], fill=c4(o["belt"]), width=S(12))
    if o.get("tie"):
        ld.polygon([(S(cx - 10), S(450)), (S(cx + 10), S(450)), (S(cx + 14), S(600)), (S(cx), S(620)),
                    (S(cx - 14), S(600))], fill=(150, 40, 40, 255))
        ld.polygon([(S(cx - 50), S(440)), (S(cx), S(520)), (S(cx - 30), S(620)), (S(cx - 90), S(470))],
                   fill=(235, 230, 215, 255))  # shirt gap left
        ld.polygon([(S(cx + 50), S(440)), (S(cx), S(520)), (S(cx + 30), S(620)), (S(cx + 90), S(470))],
                   fill=(235, 230, 215, 255))
        ld.polygon([(S(cx - 10), S(450)), (S(cx + 10), S(450)), (S(cx + 14), S(600)), (S(cx), S(620)),
                    (S(cx - 14), S(600))], fill=(150, 40, 40, 255))
    if o.get("hood"):
        ld.ellipse([S(cx - 30), S(560), S(cx + 30), S(600)], fill=c4(o["shade"]))   # pocket
        ld.line([(S(cx - 14), S(450)), (S(cx - 18), S(520))], fill=(240, 240, 240, 255), width=S(5))
        ld.line([(S(cx + 14), S(450)), (S(cx + 18), S(520))], fill=(240, 240, 240, 255), width=S(5))
    clipped = Image.new("RGBA", p.im.size, (0, 0, 0, 0))
    clipped.paste(layer, (0, 0), Image.composite(layer.getchannel("A"), Image.new("L", p.im.size, 0), mask))
    p.im.alpha_composite(clipped)
    p.d = ImageDraw.Draw(p.im)
    if o.get("belt"):
        p.ell(cx, 690, 14, 12, (170, 150, 90, 255), ink=4)
    if o.get("btn"):
        for y in (500, 560, 625):
            p.ell(cx, y, 5, 5, (190, 170, 110, 255), ink=3)
        p.poly([(cx - 40, 445), (cx, 478), (cx + 40, 445), (cx + 34, 436), (cx - 34, 436)], c4(o["shade"]), ink=5)
    if o.get("tabs"):
        p.poly([(cx - 40, 445), (cx - 18, 466), (cx - 30, 474), (cx - 50, 452)], (178, 40, 40, 255), ink=4)
        p.poly([(cx + 40, 445), (cx + 18, 466), (cx + 30, 474), (cx + 50, 452)], (178, 40, 40, 255), ink=4)
    if o.get("medals"):
        for k, col in enumerate(((200, 60, 60), (60, 90, 170), (210, 170, 60))):
            p.rect(cx - 70 + k * 20, 520, cx - 54 + k * 20, 534, c4(col), ink=3)
            p.ell(cx - 62 + k * 20, 548, 8, 8, (210, 180, 80, 255), ink=3)
    p.line(pts + [pts[0]], 7)


def legs(p, cx, boots=(55, 40, 30)):
    p.line([(cx - 38, 755), (cx - 42, 960)], 9)
    p.line([(cx + 38, 755), (cx + 42, 960)], 9)
    p.ell(cx - 52, 966, 30, 13, c4(boots), ink=5)
    p.ell(cx + 52, 966, 30, 13, c4(boots), ink=5)


def headwear(p, cx, o, soot=False):
    top = HEAD_TOP - 78
    h = o["hat"]
    if h == "brodie":
        p.poly([(cx - 150, top + 120), (cx + 150, top + 120), (cx + 130, top + 134), (cx - 130, top + 134)],
               (96, 104, 92, 255), ink=6)
        pts = [(cx + 105 * math.cos(math.radians(a)), top + 122 - 78 * math.sin(math.radians(a)))
               for a in range(0, 181, 6)]
        p.poly(pts, (110, 118, 104, 255), ink=6)
    elif h == "pickel":
        col = (128, 122, 96, 255)
        pts = [(cx + 112 * math.cos(math.radians(a)), top + 116 - 92 * math.sin(math.radians(a)))
               for a in range(0, 181, 6)]
        p.poly(pts, col, ink=6)
        p.poly([(cx - 10, top + 26), (cx + 10, top + 26), (cx + 4, top - 30), (cx - 4, top - 30)], col, ink=5)
        p.ell(cx, top - 32, 9, 9, col, ink=5)
        p.poly([(cx - 118, top + 110), (cx + 118, top + 110), (cx + 96, top + 134), (cx - 96, top + 134)],
               (40, 34, 30, 255), ink=5)
    elif h == "cap":
        p.poly([(cx - 130, top + 70), (cx + 130, top + 70), (cx + 112, top + 104), (cx - 112, top + 104)],
               c4(o["coat"]), ink=6)
        p.rect(cx - 112, top + 100, cx + 112, top + 128, c4(o["capband"]), ink=6)
        p.poly([(cx - 100, top + 128), (cx + 100, top + 128), (cx + 70, top + 150), (cx - 70, top + 150)],
               (40, 32, 26, 255), ink=5)
        p.ell(cx, top + 112, 14, 12, (210, 180, 80, 255), ink=4)
    elif h == "hairA":
        pts = [(cx + 122 * math.cos(math.radians(a)), HEAD_TOP + 70 - 82 * math.sin(math.radians(a)))
               for a in range(-10, 191, 6)]
        pts += [(cx - 80, HEAD_TOP + 60), (cx - 40, HEAD_TOP + 40), (cx, HEAD_TOP + 64), (cx + 40, HEAD_TOP + 40),
                (cx + 80, HEAD_TOP + 60)][::-1]
        p.poly(pts, (70, 48, 30, 255), ink=6)
    elif h == "hairB":
        pts = [(cx + 120 * math.cos(math.radians(a)), HEAD_TOP + 64 - 76 * math.sin(math.radians(a)))
               for a in range(-5, 186, 6)]
        pts += [(cx - 100, HEAD_TOP + 56), (cx + 60, HEAD_TOP + 30)]
        p.poly(pts, (30, 24, 22, 255), ink=6)
    elif h == "bald":
        for sx in (-1, 1):
            p.poly([(cx + sx * 112, HEAD_TOP + 70), (cx + sx * 124, HEAD_TOP + 110), (cx + sx * 118, HEAD_TOP + 170),
                    (cx + sx * 100, HEAD_TOP + 150), (cx + sx * 98, HEAD_TOP + 90)], (150, 140, 130, 255), ink=5)
        # beard
        p.poly([(cx - 100, FACE_Y + 30), (cx - 60, FACE_Y + 100), (cx, FACE_Y + 118), (cx + 60, FACE_Y + 100),
                (cx + 100, FACE_Y + 30), (cx + 60, FACE_Y + 70), (cx, FACE_Y + 82), (cx - 60, FACE_Y + 70)],
               (150, 140, 130, 255), ink=5)


# ------------------------------------------------------------------ arms
def hand(p, x, y, skin):
    p.ell(x, y, 14, 14, skin, ink=5)


def arms(p, cx, pose, skin):
    L, R = SH_L, SH_R
    if pose == "idle":
        p.line([L, (cx - 122, 640)], 9); hand(p, cx - 122, 650, skin)
        p.line([R, (cx + 122, 640)], 9); hand(p, cx + 122, 650, skin)
    elif pose == "mess":
        p.line([L, (cx - 120, 600), (cx - 70, 640)], 9)
        p.line([R, (cx + 120, 600), (cx + 70, 640)], 9)
        p.poly([(cx - 78, 612), (cx + 78, 612), (cx + 66, 668), (cx - 66, 668)], (150, 156, 150, 255), ink=6)
        p.ell(cx, 612, 78, 12, (90, 70, 45, 255), ink=5)
        hand(p, cx - 70, 640, skin); hand(p, cx + 70, 640, skin)
    elif pose == "pot":
        p.line([L, (cx - 128, 590), (cx - 100, 620)], 9)
        p.line([R, (cx + 128, 590), (cx + 100, 620)], 9)
        p.poly([(cx - 96, 580), (cx + 96, 580), (cx + 86, 700), (cx - 86, 700)], (70, 72, 70, 255), ink=6)
        p.ell(cx, 580, 96, 16, (110, 80, 50, 255), ink=5)
        hand(p, cx - 100, 620, skin); hand(p, cx + 100, 620, skin)
    elif pose == "watch":
        p.line([L, (cx - 118, 640)], 9); hand(p, cx - 118, 648, skin)
        p.line([R, (cx + 120, 560), (cx + 40, 560)], 9)
        p.ell(cx + 30, 560, 30, 30, (210, 190, 120, 255), ink=6)
        p.ell(cx + 30, 560, 22, 22, (250, 246, 230, 255), ink=0)
        p.line([(cx + 30, 560), (cx + 30, 544)], 4); p.line([(cx + 30, 560), (cx + 42, 566)], 4)
    elif pose == "rifle":
        p.line([(cx - 150, 760), (cx + 150, 330)], 14, col=(90, 62, 38, 255))   # stock+barrel
        p.line([(cx + 60, 460), (cx + 150, 330)], 7, col=(50, 50, 50, 255))
        p.line([L, (cx - 90, 640), (cx - 70, 680)], 9); hand(p, cx - 70, 680, skin)
        p.line([R, (cx + 80, 540), (cx + 40, 560)], 9); hand(p, cx + 40, 560, skin)
    elif pose == "wave":
        p.line([L, (cx - 122, 640)], 9); hand(p, cx - 122, 650, skin)
        p.line([R, (cx + 170, 420), (cx + 190, 300)], 9); hand(p, cx + 192, 290, skin)
        for k in range(3):
            p.arc(cx + 192, 290, 40 + k * 16, 40 + k * 16, -60, -20, 4)
    elif pose == "point":
        p.line([L, (cx - 122, 640)], 9); hand(p, cx - 122, 650, skin)
        p.line([R, (cx + 180, 470), (cx + 260, 440)], 9); hand(p, cx + 262, 440, skin)
        p.line([(cx + 262, 440), (cx + 292, 430)], 6)
    elif pose == "pointback":
        p.line([R, (cx + 122, 640)], 9); hand(p, cx + 122, 650, skin)
        p.line([L, (cx - 170, 430), (cx - 240, 380)], 9); hand(p, cx - 242, 378, skin)
        p.line([(cx - 242, 378), (cx - 270, 360)], 6)
    elif pose == "cup":
        p.line([L, (cx - 150, 470), (cx - 50, 392)], 9)
        p.line([R, (cx + 150, 470), (cx + 50, 392)], 9)
        hand(p, cx - 44, 392, skin); hand(p, cx + 44, 392, skin)
    elif pose == "mug":
        p.line([L, (cx - 122, 640)], 9); hand(p, cx - 122, 650, skin)
        p.line([R, (cx + 160, 420), (cx + 170, 300)], 9)
        p.rect(cx + 140, 250, cx + 200, 310, (236, 232, 220, 255), ink=6)
        p.arc(cx + 205, 280, 16, 18, -90, 90, 6)
        hand(p, cx + 170, 305, skin)
    elif pose == "crossed":
        p.line([L, (cx - 60, 600), (cx + 70, 560)], 10)
        p.line([R, (cx + 60, 610), (cx - 70, 570)], 10)
        hand(p, cx + 74, 556, skin); hand(p, cx - 74, 566, skin)
    elif pose == "paper":
        p.poly([(cx - 70, 470), (cx + 80, 480), (cx + 70, 720), (cx - 80, 700)], (246, 244, 232, 255), ink=6)
        for k in range(6):
            p.line([(cx - 52, 510 + k * 30), (cx + 52, 516 + k * 30)], 4, col=(120, 120, 120, 255))
        p.line([L, (cx - 120, 580), (cx - 74, 600)], 9); hand(p, cx - 74, 600, skin)
        p.line([R, (cx + 120, 580), (cx + 74, 610)], 9); hand(p, cx + 74, 610, skin)
    elif pose == "yogurt":
        p.line([L, (cx - 122, 640)], 9); hand(p, cx - 122, 650, skin)
        p.line([R, (cx + 160, 460), (cx + 150, 380)], 9)
        p.poly([(cx + 120, 330), (cx + 184, 330), (cx + 176, 390), (cx + 128, 390)], (250, 250, 248, 255), ink=6)
        p.rect(cx + 116, 320, cx + 188, 334, (230, 80, 120, 255), ink=5)
        hand(p, cx + 150, 384, skin)
    elif pose == "spoon":
        p.line([L, (cx - 120, 600), (cx - 50, 610)], 9)
        p.poly([(cx - 80, 560), (cx - 20, 560), (cx - 26, 616), (cx - 74, 616)], (250, 250, 248, 255), ink=6)
        hand(p, cx - 50, 612, skin)
        p.line([R, (cx + 120, 520), (cx + 40, 440)], 9); hand(p, cx + 40, 440, skin)
        p.line([(cx + 40, 440), (cx + 10, 404)], 5, col=(180, 180, 185, 255))
    elif pose == "fists":
        p.line([L, (cx - 160, 520), (cx - 130, 430)], 9); hand(p, cx - 130, 424, skin)
        p.line([R, (cx + 160, 520), (cx + 130, 430)], 9); hand(p, cx + 130, 424, skin)
    elif pose == "peek":
        p.line([L, (cx - 130, 560), (cx - 60, 590)], 9)
        p.line([R, (cx + 130, 560), (cx + 60, 590)], 9)
        hand(p, cx - 52, 590, skin); hand(p, cx + 52, 590, skin)
    elif pose == "shake":
        p.line([L, (cx - 122, 640)], 9); hand(p, cx - 122, 650, skin)
        p.line([R, (cx + 180, 580), (cx + 270, 600)], 9); hand(p, cx + 272, 600, skin)


def character(kind, expr="neutral", pose="idle", blink=False, look=0.0):
    o = OUTFITS[kind]
    p = Pen()
    cx = 300
    soot = expr == "soot"
    skin = SOOT if soot else SKIN
    legs(p, cx)
    body(p, cx, o)
    p.poly(bean(cx, HEAD_TOP, 236, 252), skin)
    if soot:  # white soot-clean patches around eyes
        pass
    face(p, cx, FACE_Y, expr, blink, look, glasses=o.get("glasses", False), moustache=o.get("moustache", False))
    headwear(p, cx, o, soot)
    arms(p, cx, pose, skin)
    if soot:
        for k, (dx, dy) in enumerate(((-60, -40), (50, -60), (0, 80))):
            p.ell(cx + dx, HEAD_TOP + 60 + dy + 100, 6, 6, (60, 58, 56, 255), ink=0)
    return p.done()


CARDS = {
    # name: (kind, expr, pose, look)
    "tommy_idle": ("tommy", "deadpan", "idle", 0),
    "tommy_mess": ("tommy", "deadpan", "mess", 0),
    "tommy_watch": ("tommy", "neutral", "watch", 0),
    "tommy_rifle": ("tommy", "neutral", "rifle", 0),
    "tommy_rifle_angry": ("tommy", "angry", "rifle", 0),
    "tommy_wide": ("tommy", "wide", "idle", 0.8),
    "tommy_soot": ("tommy", "soot", "idle", 0),
    "tommy_wave": ("tommy", "smile", "wave", 0),
    "tommy_fists": ("tommy", "angry", "fists", 0),
    "tommy_mug": ("tommy", "smile", "mug", 0),
    "tommy_sly": ("tommy", "sly", "idle", 0),
    "tommy_shake": ("tommy", "smile", "shake", 0),
    "fritz_peek": ("fritz", "neutral", "peek", -0.6),
    "fritz_pot": ("fritz", "deadpan", "pot", 0),
    "fritz_cup": ("fritz", "shout", "cup", 0),
    "fritz_pointback": ("fritz", "worried", "pointback", 0),
    "fritz_rifle_angry": ("fritz", "angry", "rifle", 0),
    "fritz_idle": ("fritz", "neutral", "idle", 0),
    "fritz_sly": ("fritz", "sly", "idle", 0),
    "fritz_wide": ("fritz", "wide", "idle", -0.8),
    "fritz_mug": ("fritz", "smile", "mug", 0),
    "fritz_smile": ("fritz", "smile", "idle", 0),
    "officer_point": ("officer", "angry", "point", 0),
    "general_angry": ("general", "angry", "fists", 0),
    "general_read": ("general", "wide", "paper", 0),
    "general_sly": ("general", "sly", "paper", 0),
    "roomA_yogurt": ("roomA", "sly", "yogurt", 0),
    "roomA_spoon": ("roomA", "eat", "spoon", 0),
    "roomA_sad": ("roomA", "worried", "spoon", 0),
    "roomB_crossed": ("roomB", "angry", "crossed", 0),
    "prof_paper": ("prof", "neutral", "paper", 0),
    "prof_smile": ("prof", "smile", "paper", 0),
}


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name, (kind, expr, pose, look) in CARDS.items():
        character(kind, expr, pose, False, look).save(out / f"{name}.png")
        character(kind, expr, pose, True, look).save(out / f"{name}_blink.png")
    names = list(CARDS)
    cols = 8
    rows = (len(names) + cols - 1) // cols
    sheet = Image.new("RGBA", (W * cols, H * rows), (120, 110, 95, 255))
    for i, n in enumerate(names):
        sheet.alpha_composite(Image.open(out / f"{n}.png"), (W * (i % cols), H * (i // cols)))
    sheet.convert("RGB").resize((W * cols // 4, H * rows // 4)).save(out / "_sheet.jpg")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "chars/out")

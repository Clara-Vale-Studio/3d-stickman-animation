"""2D effect sprite sequences + prop textures (PNG, alpha) in the same inked cartoon style.

fx/out/boom_0001..0016.png  dirt explosion (square 800x800, ground at bottom centre)
fx/out/puff_0001..0012.png  dust / bullet-impact puff
fx/out/steam_0001..0024.png looping steam wisps (400x800)
fx/out/flash_0001..0004.png muzzle flash
fx/out/smoke_0001..0024.png slow rising smoke column (looping)
textures: sign_1915.png, map.png, printout.png, crt.png, poster.png
"""
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

INK = (36, 23, 38, 255)
SS = 2
def find_font(*names):
    """first font file that exists: macOS Supplemental fonts, then common Linux/Windows fallbacks."""
    import os
    dirs = ["/System/Library/Fonts/Supplemental", "/Library/Fonts", os.path.expanduser("~/Library/Fonts"),
            "/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/TTF", "C:/Windows/Fonts"]
    for n in list(names) + ["DejaVuSans-Bold.ttf", "arialbd.ttf"]:
        for d in dirs:
            p = os.path.join(d, n)
            if os.path.exists(p): return p
    raise SystemExit(f"no font found for {names}: install one or edit find_font()")


FONT_BOLD = find_font("Arial Black.ttf")
FONT_TYPE = find_font("Courier New Bold.ttf", "DejaVuSansMono-Bold.ttf", "courbd.ttf")
FONT_HAND = find_font("Bradley Hand Bold.ttf", "DejaVuSans-Bold.ttf")


def blob(d, cx, cy, r, fill, ink=6, n=14, seed=0, wob=0.18):
    rnd = random.Random(seed)
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        rr = r * (1 + rnd.uniform(-wob, wob))
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    if ink:
        d.polygon(pts, fill=INK)
        d.line(pts + [pts[0]], fill=INK, width=ink * SS, joint="curve")
    d.polygon(pts, fill=fill)


def ease_out(t):
    return 1 - (1 - t) ** 3


def boom(out):
    N, S = 16, 800 * SS
    rnd = random.Random(3)
    chunks = [(rnd.uniform(-1, 1), rnd.uniform(0.6, 1.5), rnd.uniform(10, 22)) for _ in range(18)]
    # plume blobs: (x offset, height fraction, radius) -> column that mushrooms at the top
    plume = []
    for i in range(18):
        u = i / 17
        spread = 0.08 + 0.22 * u ** 1.5
        plume.append((rnd.uniform(-spread, spread), u, 0.09 + 0.07 * u + rnd.uniform(-0.02, 0.02)))
    for f in range(N):
        t = f / (N - 1)
        im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        gx, gy = S / 2, S * 0.96
        k = ease_out(min(1, t * 1.5))
        fade = 1 - max(0, (t - 0.55) / 0.45)
        a = int(255 * min(1, fade * 1.3))
        dust = 1 - fade
        base = (int(92 + 70 * dust), int(70 + 72 * dust), int(50 + 74 * dust))
        lite = (int(140 + 40 * dust), int(112 + 44 * dust), int(84 + 50 * dust))
        pos = [(gx + dx * S * (0.6 + 0.4 * k), gy - (0.05 + 0.78 * hu) * S * k, r * S * (0.45 + 0.7 * k))
               for dx, hu, r in plume]
        pos.append((gx, gy - 0.03 * S, 0.24 * S * (0.4 + 0.8 * k)))      # wide base skirt
        if a > 20:
            for x, y, r in pos:      # ink silhouette pass
                blob(d, x, y, r + 7 * SS, (*INK[:3], a), ink=0, n=30, seed=int(x) % 97, wob=0.1)
        for x, y, r in pos:          # fill pass
            blob(d, x, y, r, (*base, a), ink=0, n=30, seed=int(x) % 97, wob=0.1)
        for x, y, r in pos:          # top-left light
            blob(d, x - r * 0.25, y - r * 0.3, r * 0.6, (*lite, a), ink=0, n=24, seed=int(y) % 89, wob=0.15)
        if t < 0.3:
            fa = int(255 * (1 - t / 0.3))
            blob(d, gx, gy - 0.2 * S * k, 0.2 * S * (0.5 + k), (*INK[:3], fa), ink=0, n=30, seed=5)
            blob(d, gx, gy - 0.2 * S * k, 0.2 * S * (0.5 + k) - 7 * SS, (255, 190, 80, fa), ink=0, n=30, seed=5)
            blob(d, gx, gy - 0.2 * S * k, 0.12 * S * (0.5 + k), (255, 246, 205, fa), ink=0, n=24, seed=6)
        for vx, vy, r in chunks:
            x = gx + vx * S * 0.45 * t
            y = gy - vy * S * 0.95 * t + 0.5 * 2.2 * S * t * t
            if y < gy and fade > 0.05:
                blob(d, x, y, r * SS, (70, 52, 36, int(255 * fade)), ink=4, n=8, seed=int(r))
        im.resize((800, 800), Image.LANCZOS).save(out / f"boom_{f + 1:04d}.png")


def puff(out):
    N, S = 12, 400 * SS
    for f in range(N):
        t = f / (N - 1)
        im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        k = ease_out(t)
        a = int(255 * (1 - t) ** 1.2)
        for i in range(7):
            ang = 2 * math.pi * i / 7
            cx = S / 2 + math.cos(ang) * S * 0.28 * k
            cy = S / 2 + math.sin(ang) * S * 0.2 * k - S * 0.08 * k
            blob(d, cx, cy, S * (0.07 + 0.08 * k), (176, 156, 128, a), ink=4 if t < 0.6 else 0, seed=i)
        if t < 0.25:
            for i in range(8):
                ang = 2 * math.pi * i / 8 + 0.3
                r0, r1 = S * 0.05, S * (0.12 + 0.3 * t * 4)
                d.line([(S / 2 + math.cos(ang) * r0, S / 2 + math.sin(ang) * r0),
                        (S / 2 + math.cos(ang) * r1, S / 2 + math.sin(ang) * r1)], fill=(255, 220, 140, 255),
                       width=5 * SS)
        im.resize((400, 400), Image.LANCZOS).save(out / f"puff_{f + 1:04d}.png")


def wisps(out, name, N, w, h, n_w, col, rise, alpha, width, seed):
    rnd = random.Random(seed)
    starts = [rnd.uniform(0, 1) for _ in range(n_w)]
    for f in range(N):
        im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for i, s0 in enumerate(starts):
            ph = (f / N + s0) % 1.0          # loops perfectly
            y = h * SS * (1 - ph * rise)
            x = w * SS / 2 + math.sin(ph * 6 + i * 1.7) * w * SS * 0.18
            r = width * SS * (0.5 + ph * 1.4)
            a = int(alpha * math.sin(math.pi * ph))
            d.ellipse([x - r, y - r, x + r, y + r], fill=(*col, a))
        im = im.filter(ImageFilter.GaussianBlur(6 * SS))
        im.resize((w, h), Image.LANCZOS).save(out / f"{name}_{f + 1:04d}.png")


def flash(out):
    S = 400 * SS
    for f in range(4):
        im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        if f < 3:
            r = S * (0.42 - f * 0.1)
            pts = []
            for i in range(16):
                a = 2 * math.pi * i / 16
                rr = r if i % 2 == 0 else r * 0.45
                pts.append((S / 2 + rr * math.cos(a), S / 2 + rr * math.sin(a)))
            d.polygon(pts, fill=(255, 210, 90, 255))
            d.line(pts + [pts[0]], fill=INK, width=6 * SS)
            d.ellipse([S / 2 - r * 0.35, S / 2 - r * 0.35, S / 2 + r * 0.35, S / 2 + r * 0.35],
                      fill=(255, 250, 220, 255))
        im.resize((400, 400), Image.LANCZOS).save(out / f"flash_{f + 1:04d}.png")


def textures(out):
    # wooden sign with painted 1915
    im = Image.new("RGBA", (1000, 500), (118, 86, 54, 255))
    d = ImageDraw.Draw(im)
    rnd = random.Random(1)
    for y in range(0, 500, 6):
        d.line([(0, y), (1000, y + rnd.randint(-3, 3))], fill=(96 + rnd.randint(-10, 10), 70, 44, 255), width=2)
    d.line([(0, 250), (1000, 252)], fill=(60, 42, 28, 255), width=6)
    f = ImageFont.truetype(FONT_BOLD, 300)
    d.text((500, 255), "1915", font=f, fill=(238, 228, 205, 255), anchor="mm")
    im.save(out / "sign_1915.png")

    # HQ map with trench lines and arrows
    im = Image.new("RGBA", (1600, 1000), (226, 212, 176, 255))
    d = ImageDraw.Draw(im)
    for i in range(0, 1600, 100):
        d.line([(i, 0), (i, 1000)], fill=(200, 186, 150, 255), width=2)
    for j in range(0, 1000, 100):
        d.line([(0, j), (1600, j)], fill=(200, 186, 150, 255), width=2)
    for k, (col, y0) in enumerate((((180, 40, 40, 255), 380), ((40, 60, 150, 255), 620))):
        pts = [(x, y0 + 40 * math.sin(x / 120 + k)) for x in range(0, 1601, 20)]
        d.line(pts, fill=col, width=12)
        for x in range(40, 1600, 80):
            y = y0 + 40 * math.sin(x / 120 + k)
            d.line([(x, y), (x + 20, y + (18 if k else -18))], fill=col, width=8)
    for x in (400, 800, 1200):
        d.line([(x, 600), (x, 430)], fill=(30, 30, 30, 255), width=14)
        d.polygon([(x - 34, 440), (x + 34, 440), (x, 390)], fill=(30, 30, 30, 255))
    fh = ImageFont.truetype(FONT_HAND, 64)
    d.text((80, 80), "SECTOR 7", font=fh, fill=(60, 40, 30, 255))
    im.save(out / "map.png")

    # computer printout (fanfold, green bars) with TIT FOR TAT
    im = Image.new("RGBA", (900, 1300), (246, 246, 236, 255))
    d = ImageDraw.Draw(im)
    for j in range(0, 1300, 120):
        d.rectangle([60, j, 840, j + 60], fill=(214, 236, 214, 255))
    for j in range(30, 1300, 60):
        d.ellipse([16, j, 40, j + 24], fill=(200, 200, 190, 255))
        d.ellipse([860, j, 884, j + 24], fill=(200, 200, 190, 255))
    ft = ImageFont.truetype(FONT_TYPE, 46)
    lines = ["COMPUTER TOURNAMENT  1980", "PRISONER'S DILEMMA", "", "RANK  STRATEGY      SCORE",
             "----  ------------  -----"]
    y = 90
    for ln in lines:
        d.text((90, y), ln, font=ft, fill=(40, 40, 40, 255)); y += 64
    fb = ImageFont.truetype(FONT_TYPE, 62)
    d.text((90, y + 10), "1   TIT FOR TAT  504", font=fb, fill=(20, 20, 20, 255))
    d.rectangle([76, y + 2, 830, y + 88], outline=(200, 40, 40, 255), width=8)
    y += 120
    for r, (nm, sc) in enumerate((("TIDEMAN", 500), ("NYDEGGER", 486), ("GROFMAN", 482), ("SHUBIK", 481),
                                  ("STEIN", 478), ("FRIEDMAN", 473), ("DAVIS", 472), ("GRAASKAMP", 401)),
                                 start=2):
        d.text((90, y), f"{r:<4}  {nm:<12}  {sc}", font=ft, fill=(60, 60, 60, 255)); y += 64
    im.save(out / "printout.png")

    # CRT screen
    im = Image.new("RGBA", (800, 600), (8, 30, 12, 255))
    d = ImageDraw.Draw(im)
    fc = ImageFont.truetype(FONT_TYPE, 40)
    for k, ln in enumerate(["> RUN TOURNAMENT", "ROUND 200 OF 200", "COOPERATE / DEFECT", "", "TIT FOR TAT ...",
                            "> _"]):
        d.text((40, 40 + k * 80), ln, font=fc, fill=(90, 255, 120, 255))
    for y in range(0, 600, 4):
        d.line([(0, y), (800, y)], fill=(0, 0, 0, 70))
    im.save(out / "crt.png")

    # fridge note / poster
    im = Image.new("RGBA", (600, 600), (255, 236, 120, 255))
    d = ImageDraw.Draw(im)
    fh = ImageFont.truetype(FONT_HAND, 92)
    d.text((300, 230), "DON'T", font=fh, fill=(40, 40, 120, 255), anchor="mm")
    d.text((300, 370), "TOUCH!", font=fh, fill=(40, 40, 120, 255), anchor="mm")
    im.save(out / "note.png")


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    boom(out)
    puff(out)
    wisps(out, "steam", 24, 400, 800, 6, (245, 245, 240), 0.9, 170, 34, 5)
    wisps(out, "smoke", 24, 600, 1200, 8, (120, 112, 104), 0.95, 200, 70, 9)
    flash(out)
    textures(out)
    sheet = Image.new("RGBA", (800 * 4, 800), (120, 110, 95, 255))
    for i, n in enumerate(("boom_0003", "boom_0007", "boom_0012", "puff_0003")):
        im = Image.open(out / f"{n}.png").resize((800, 800))
        sheet.alpha_composite(im, (800 * i, 0))
    sheet.convert("RGB").resize((1600, 400)).save(out / "_sheet.jpg")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "fx/out")

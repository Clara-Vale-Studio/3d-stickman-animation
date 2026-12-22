"""Burn word-by-word captions onto rendered frames and mux with the mix -> final mp4.

python3 audio/finish.py <root> <out.mp4> [--max-frame N]
"""
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(sys.argv[1])
OUT = sys.argv[2]
MAXF = int(sys.argv[sys.argv.index("--max-frame") + 1]) if "--max-frame" in sys.argv else None
FPS = 30
W, H = 1080, 1920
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


FONT = ImageFont.truetype(find_font("Arial Black.ttf"), 86)
SMALL = {"a", "an", "the", "to", "at", "of", "in", "on", "by", "and", "up", "be", "was", "it", "is", "his",
         "their", "your", "for", "this", "who", "had", "has", "were"}
REPLACE = {("Nineteen", "fifteen"): "1915"}

words = []
for seg in json.load(open(ROOT / "voice" / "words.json"))["segments"]:
    ws = seg["words"]
    i = 0
    while i < len(ws):
        pair = (ws[i]["w"], ws[i + 1]["w"]) if i + 1 < len(ws) else None
        if pair in REPLACE:
            words.append({"w": REPLACE[pair], "s": ws[i]["s"], "e": ws[i + 1]["e"]})
            i += 2
            continue
        words.append(dict(ws[i]))
        i += 1
# chunk: a short function word sticks to the next word (max 2 words per caption)
chunks = []
i = 0
while i < len(words):
    w = words[i]
    if w["w"].lower() in SMALL and i + 1 < len(words) and words[i + 1]["s"] - w["e"] < 0.25:
        chunks.append({"text": w["w"] + " " + words[i + 1]["w"], "s": w["s"], "e": words[i + 1]["e"]})
        i += 2
    else:
        chunks.append({"text": w["w"], "s": w["s"], "e": w["e"]})
        i += 1
for a, b in zip(chunks, chunks[1:]):
    a["end"] = min(b["s"], a["e"] + 0.6)
chunks[-1]["end"] = chunks[-1]["e"] + 0.8


def caption_layer(text, scale):
    im = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = FONT if scale == 1.0 else ImageFont.truetype(FONT.path, int(86 * scale))
    if f.getlength(text) > W - 90:
        f = f.font_variant(size=max(1, int(f.size * (W - 90) / f.getlength(text))))
    d.text((W / 2 + 4, 156), text, font=f, fill=(0, 0, 0, 120), anchor="mm", stroke_width=12,
           stroke_fill=(0, 0, 0, 120))
    d.text((W / 2, 150), text, font=f, fill=(255, 255, 255, 255), anchor="mm", stroke_width=11,
           stroke_fill=(10, 8, 10, 255))
    return im


cache = {}
frames = sorted((ROOT / "renders" / "film").glob("f_*.png"))
if MAXF:
    frames = frames[:MAXF]
n = len(frames)
ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                       "-r", str(FPS), "-i", "-", "-i", str(ROOT / "audio" / "mix.wav"),
                       "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p",
                       "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", OUT],
                      stdin=subprocess.PIPE)
ci = 0
for k, p in enumerate(frames):
    t = k / FPS
    im = Image.open(p).convert("RGB")
    while ci < len(chunks) and t >= chunks[ci]["end"]:
        ci += 1
    if ci < len(chunks) and chunks[ci]["s"] - 0.03 <= t < chunks[ci]["end"]:
        c = chunks[ci]
        age = int((t - c["s"]) * FPS)
        sc = {0: 1.14, 1: 1.08, 2: 1.03}.get(age, 1.0)
        key = (c["text"], sc)
        if key not in cache:
            cache[key] = caption_layer(c["text"], sc)
        im.paste(cache[key], (0, int(H * 0.64) - 150), cache[key])
    ff.stdin.write(im.tobytes())
ff.stdin.close()
if ff.wait():
    raise SystemExit("FFmpeg failed to encode the video")
print("frames", n, "->", OUT)

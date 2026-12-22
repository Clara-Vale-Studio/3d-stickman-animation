"""Generate the score from shot cues and word timings at 48 kHz."""
import json
import subprocess
import sys

import numpy as np

ROOT = sys.argv[1]
SR = 48000
rng = np.random.default_rng(3)
cues = json.load(open(f"{ROOT}/renders/cues.json"))
words = json.load(open(f"{ROOT}/voice/words.json"))
C = cues["cuts"]
TOTAL = words["total"] + 1.0
N = int(TOTAL * SR)
out = np.zeros(N)


def word_t(seg, w):
    for s in words["segments"]:
        if s["id"] == seg:
            return [x for x in s["words"] if x["w"].strip(".,'").lower() == w.lower()][0]["s"]


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def add(t, x, vol=1.0):
    i = int(t * SR)
    if i >= N or i + len(x) <= 0:
        return
    j = min(N, i + len(x))
    out[max(0, i):j] += x[max(0, -i):j - i] * vol


def tt(d):
    return np.arange(int(d * SR)) / SR


# ---------------------------------------------------------------- instruments
def pluck(m, d=0.6, bright=8):
    t = tt(d)
    f = hz(m)
    x = sum(np.sin(2 * np.pi * f * k * t) * k ** -1.4 * np.exp(-t * (6 + 5 * k)) for k in range(1, bright + 1))
    x *= np.minimum(1, t / 0.003)
    return x


def pad(m, d, att=0.6):
    t = tt(d)
    f = hz(m)
    x = np.zeros(len(t))
    for det in (-0.12, 0.0, 0.13):
        ff = f * 2 ** (det / 12)
        x += sum(np.sin(2 * np.pi * ff * k * t + k) * k ** -2.0 for k in range(1, 7))
    e = np.minimum(1, t / att) * np.minimum(1, (d - t) / min(0.8, d / 2))
    return x * e / 3


def piano(m, d=1.6):
    t = tt(d)
    f = hz(m)
    x = sum(np.sin(2 * np.pi * f * k * 1.0008 ** k * t) * k ** -1.6 * np.exp(-t * (1.2 + 1.3 * k)) for k in range(1, 9))
    return x * np.minimum(1, t / 0.004)


def celesta(m, d=1.2):
    t = tt(d)
    f = hz(m)
    x = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 4.0 * t) * np.exp(-t * 6)
    return x * np.exp(-t * 2.5) * np.minimum(1, t / 0.002)


def bass(m, d=0.5):
    t = tt(d)
    f = hz(m)
    x = np.sin(2 * np.pi * f * t) + 0.4 * np.sin(4 * np.pi * f * t) + 0.15 * np.sin(6 * np.pi * f * t)
    return x * np.exp(-t * 3.0) * np.minimum(1, t / 0.006)


def snare(d=0.18, vol=1.0):
    n = rng.standard_normal(int(d * SR))
    n = n - np.convolve(n, np.ones(6) / 6, mode="same")     # crude high-pass
    t = tt(d)
    body = np.sin(2 * np.pi * 190 * t) * np.exp(-t * 40)
    return (n * 0.7 + body * 0.5) * np.exp(-t * 22) * vol


def timpani(m=38, d=1.6):
    t = tt(d)
    f = hz(m) * (1 + 0.06 * np.exp(-t * 20))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) + 0.5 * np.sin(1.5 * ph) * np.exp(-t * 4)
    n = rng.standard_normal(len(t))
    n = np.convolve(n, np.ones(40) / 40, mode="same") * np.exp(-t * 30) * 2
    return (x * np.exp(-t * 2.2) + n) * np.minimum(1, t / 0.003)


# ---------------------------------------------------------------- helpers
D, F, G, A, BB, Cn, E = 50, 53, 55, 57, 58, 48, 52     # D3 etc.
CH = {  # chord tones (midi) around octave 3/4
    "Dm": [50, 53, 57], "Gm": [55, 58, 62], "A": [57, 61, 64], "A7": [57, 61, 64, 67], "Bb": [58, 62, 65],
    "F": [53, 57, 60], "C": [48, 52, 55], "C7": [48, 52, 55, 58], "Bbm": [58, 61, 65],
    "D": [50, 54, 57], "G": [55, 59, 62], "Em": [52, 55, 59], "Bm": [47, 50, 54],
}


def arp(t0, t1, bpm, chords, pattern, inst, vol, octave=12, sub=2, dur=0.5):
    """pattern: indices into chord tones per subdivision (None = rest); one chord per bar of 4 beats."""
    step = 60.0 / bpm / sub
    k = 0
    t = t0
    while t < t1 - 0.05:
        bar = int(k // (4 * sub))
        ch = CH[chords[bar % len(chords)]]
        p = pattern[k % len(pattern)]
        if p is not None:
            m = ch[p % len(ch)] + octave + 12 * (p // len(ch))
            add(t, inst(m, dur), vol)
        k += 1
        t += step


def bassline(t0, t1, bpm, chords, beats=(0, 2), vol=0.5, octave=-12):
    beat = 60.0 / bpm
    k = 0
    t = t0
    while t < t1 - 0.05:
        b = k % 4
        ch = CH[chords[(k // 4) % len(chords)]]
        if b in beats:
            m = ch[0] + octave if b == 0 else (ch[2] if len(ch) > 2 else ch[0]) + octave - 12 + 12 * 0
            add(t, bass(m, beat * 1.6), vol)
        k += 1
        t += beat


def pads(t0, t1, chords, vol=0.18, octave=0):
    n = len(chords)
    seg = (t1 - t0) / n
    for i, c in enumerate(chords):
        for m in CH[c]:
            add(t0 + i * seg, pad(m + octave, seg + 0.6), vol)


def snare_roll(t0, t1, vol=0.12, rate=14):
    t = t0
    while t < t1:
        u = (t - t0) / max(0.01, t1 - t0)
        add(t, snare(0.08), vol * (0.3 + 0.7 * u))
        t += 1.0 / rate


def march(t0, t1, bpm, vol=0.25):
    beat = 60.0 / bpm
    pat = [1.0, 0, 0.5, 0.35, 0.8, 0, 0.5, 0.5]     # 8ths: rat-ta-tat
    k = 0
    t = t0
    while t < t1 - 0.05:
        v = pat[k % 8]
        if v:
            add(t, snare(), vol * v)
        k += 1
        t += beat / 2


# ---------------------------------------------------------------- the score
S = cues["shots"]
E = TOTAL
# hook: suspense (D minor)
pads(0, S["s04_orders"], ["Dm", "Dm", "Bb", "A"], 0.16, -12)
arp(0.1, S["s04_orders"], 100, ["Dm", "Dm", "Bb", "A"], [0, 2, 1, 2], pluck, 0.22, 12)
snare_roll(S["s04_orders"] - 1.3, S["s04_orders"], 0.12)
add(0.45, timpani(38), 0.35)
# orders: military snare + bass
march(S["s04_orders"], S["s05_food"], 112, 0.28)
bassline(S["s04_orders"], S["s05_food"], 112, ["Dm", "A"], (0, 2), 0.5)
add(S["s04_orders"], timpani(38), 0.4)
# comedy: food, guns on schedule, snipers -- bouncy staccato march in F, stops dead on the shell
cm = ["F", "C7", "F", "Bb", "F", "C7", "F", "F"]
t_land = word_t("shell", "landed")
arp(S["s05_food"], t_land - 0.15, 116, cm, [0, None, 2, None, 1, None, 2, 3], pluck, 0.26, 12, 2, 0.35)
bassline(S["s05_food"], t_land - 0.15, 116, cm, (0, 1, 2, 3), 0.42)
march(S["s05_food"], S["s07_guns"], 116, 0.12)
for k in range(6):
    add(S["s08_watch"] + k * 0.26, pluck(84, 0.12, 2), 0.18)
# the apology: sheepish descending line
for i, m in enumerate([72, 71, 69, 67, 65, 64, 62, 60]):
    add(S["s12_sorry"] + 0.2 + i * 0.6, pluck(m, 0.6), 0.25)
pads(S["s12_sorry"], S["s15_dilemma"], ["Gm", "A"], 0.12, 0)
# the dilemma: thoughtful pad + piano, through the time-lapse and the exchange of fire
dl = ["Dm", "Bb", "F", "C", "Dm", "Bb", "Gm", "A"]
a0, a1 = S["s15_dilemma"], S["s21_rules"]
pads(a0, a1, dl, 0.15, 0)
seg = (a1 - a0) / len(dl)
for i, c in enumerate(dl):
    for j, p in enumerate([0, 2, 1, 2]):
        add(a0 + i * seg + j * seg / 4, piano(CH[c][p] + 12, 1.8), 0.17)
# the rule: warm, hopeful build with celesta
ax = ["F", "Dm", "Bb", "C", "F", "Bb", "C", "F"]
arp(S["s21_rules"], S["s13_hq"], 108, ax, [0, 1, 2, 3], celesta, 0.16, 24, 2, 1.0)
pads(S["s21_rules"], S["s13_hq"], ax, 0.14, 0)
bassline(S["s21_rules"], S["s13_hq"], 108, ax, (0, 2), 0.3)
# generals: everything drops to a low drone + timpani hit
t_found = word_t("generals", "found")
pads(S["s13_hq"], S["s14a_raid"] + 0.6, ["Dm"], 0.22, -24)
add(t_found, timpani(38, 2.2), 0.6)
# raids: driving ostinato + timpani pulse
rd = ["Dm", "Dm", "Bb", "A"]
arp(S["s14a_raid"], S["s22_end"], 128, rd, [0, 0, 1, 0, 2, 0, 1, 0], pluck, 0.2, 0, 4, 0.22)
bassline(S["s14a_raid"], S["s22_end"], 128, rd, (0, 2), 0.5)
beat = 60 / 128
t = S["s14a_raid"]
while t < S["s22_end"] - 0.1:
    add(t, timpani(38, 0.9), 0.25)
    t += beat * 2
# ending: bittersweet -- warm chords over the mugs, darkening on the general, last chord rings out
pads(S["s22_end"], S["s23_hq_end"], ["F", "Bb"], 0.16, 0)
for k, m in enumerate([77, 76, 74, 72, 74, 72]):
    add(S["s22_end"] + 0.3 + k * 0.6, celesta(m, 1.4), 0.13)
pads(S["s23_hq_end"], E - 2.0, ["Gm", "A"], 0.17, 0)
for k, m in enumerate([62, 61, 58, 57]):
    add(S["s23_hq_end"] + 0.2 + k * 1.1, piano(m, 2.0), 0.18)
end = E - 2.3
for m in (38, 50, 53, 57, 62):
    add(end, pad(m, 2.3, 0.05), 0.2)
add(end, timpani(38, 2.2), 0.35)

# master: soft limiter, then reverb via ffmpeg
out /= np.max(np.abs(out)) + 1e-9
out *= 0.8
raw = f"{ROOT}/audio/music_dry.wav"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-i", "-", raw],
               input=out.astype(np.float32).tobytes(), check=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-af",
                "aecho=0.8:0.6:53|89|131|197|263:0.3|0.25|0.2|0.14|0.1,lowpass=f=9000,alimiter=limit=0.9",
                f"{ROOT}/audio/music.wav"], check=True)
print("music", round(TOTAL, 2), "s")

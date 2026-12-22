"""Voice FX + synthesized SFX from renders/cues.json -> audio/mix.wav (48 kHz stereo, -14 LUFS).

Run: python3 audio/mix.py <episode folder>
"""
import json
import subprocess
import sys

import numpy as np

ROOT = sys.argv[1]
SR = 48000
rng = np.random.default_rng(11)


def run(*a):
    subprocess.run(list(a), check=True)


def read_wav(p):
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", p, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"])
    return np.frombuffer(raw, dtype=np.float32).copy()


def write_wav(p, x):
    x = np.asarray(x, dtype=np.float32)
    ch = 1 if x.ndim == 1 else x.shape[1]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ac", str(ch), "-ar", str(SR), "-i", "-", p],
                   input=x.tobytes(), check=True)


def t(d):
    return np.arange(int(d * SR)) / SR


def lp(x, fc):
    a = np.exp(-2 * np.pi * fc / SR)
    y = np.empty_like(x)
    s = 0.0
    for i, v in enumerate(x):
        s = (1 - a) * v + a * s
        y[i] = s
    return y


def hp(x, fc):
    return x - lp(x, fc)


def env(n, a, d):
    e = np.ones(n)
    na = max(1, int(a * SR))
    e[:na] = np.linspace(0, 1, na)
    e[na:] = np.exp(-np.arange(n - na) / (d * SR))
    return e


def noise(d):
    return rng.standard_normal(int(d * SR))


# ------------------------------------------------------------------ sfx bank
def sfx_boom(far=False):
    d = 2.2
    tt = t(d)
    f = 70 * np.exp(-tt * 2.0) + 28
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(tt), 0.005, 0.45)
    rumble = lp(noise(d), 300) * env(len(tt), 0.01, 0.6) * 3.0
    crack = hp(noise(d), 1500) * env(len(tt), 0.001, 0.04) * 0.6
    debris = lp(hp(noise(d), 2000), 6000) * env(len(tt), 0.15, 0.5) * 0.12
    x = body * 0.9 + rumble + crack + debris
    if far:
        x = lp(x, 500) * 0.5
    return x / np.max(np.abs(x))


def sfx_shot():
    d = 0.7
    tt = t(d)
    x = hp(noise(d), 800) * env(len(tt), 0.0005, 0.03) + lp(noise(d), 400) * env(len(tt), 0.002, 0.18) * 1.5
    return x / np.max(np.abs(x))


def sfx_ricochet():
    d = 0.6
    tt = t(d)
    f = 2600 * np.exp(-tt * 1.6) + 900
    whine = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(tt), 0.01, 0.2) * 0.35
    thud = lp(noise(d), 1200) * env(len(tt), 0.0005, 0.03)
    x = whine + thud + sfx_shot()[: len(tt)] * 0.5
    return x / np.max(np.abs(x))


def sfx_whoosh():
    d = 0.45
    tt = t(d)
    e = np.sin(np.pi * tt / d) ** 2
    x = lp(hp(noise(d), 500), 3500) * e
    return x / np.max(np.abs(x))


def sfx_tick():
    out = np.zeros(int(1.6 * SR))
    for k in range(4):
        i = int(k * 0.42 * SR)
        c = hp(noise(0.02), 3000) * env(int(0.02 * SR), 0.0002, 0.003)
        c += np.sin(2 * np.pi * 4200 * t(0.02)) * env(int(0.02 * SR), 0.0002, 0.004) * 0.5
        out[i:i + len(c)] += c * (1.0 if k % 2 == 0 else 0.7)
    return out / np.max(np.abs(out))


def sfx_sting():
    d = 1.6
    tt = t(d)
    x = np.zeros(len(tt))
    for f in (55, 65.4, 82.4, 110):
        ph = 2 * np.pi * f * tt
        x += (2 * ((ph / (2 * np.pi)) % 1) - 1)          # saw
    x = lp(x, 700) * env(len(tt), 0.01, 0.6)
    x += sfx_boom(True)[: len(tt)] * 0.4
    return x / np.max(np.abs(x))


def sfx_flare():
    d = 1.4
    tt = t(d)
    pop = lp(noise(0.08), 900) * env(int(0.08 * SR), 0.001, 0.02)
    fizz = hp(noise(d), 2500) * env(len(tt), 0.15, 0.6) * 0.5
    x = fizz
    x[: len(pop)] += pop * 2
    return x / np.max(np.abs(x))


def sfx_fridge():
    d = 1.0
    tt = t(d)
    suck = lp(noise(d), 250) * env(len(tt), 0.002, 0.05)
    hum = np.sin(2 * np.pi * 120 * tt) * 0.15 * np.minimum(1, tt * 4) * np.exp(-tt * 1.5)
    rattle = hp(noise(d), 3000) * env(len(tt), 0.05, 0.08) * 0.2
    x = suck + hum + rattle
    return x / np.max(np.abs(x))


def sfx_printer():
    d = 1.5
    out = np.zeros(int(d * SR))
    i = 0
    while i < len(out) - 2000:
        n = int(rng.uniform(0.02, 0.05) * SR)
        burst = hp(rng.standard_normal(n), 1800) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 180 * np.arange(n) / SR)))
        out[i:i + n] += burst * env(n, 0.001, 0.02)
        i += n + int(rng.uniform(0.01, 0.04) * SR)
    return out / np.max(np.abs(out))


def sfx_clink():
    d = 1.2
    tt = t(d)
    x = sum(np.sin(2 * np.pi * f * tt) * a for f, a in ((2100, 1), (3350, .6), (5200, .3)))
    x = x * env(len(tt), 0.001, 0.25)
    return x / np.max(np.abs(x))


def sfx_shout():
    return np.zeros(10)


BANK = {"boom": sfx_boom(), "boom_far": sfx_boom(True), "shot": sfx_shot(), "ricochet": sfx_ricochet(),
        "whoosh": sfx_whoosh(), "tick": sfx_tick(), "sting": sfx_sting(), "flare": sfx_flare(),
        "fridge": sfx_fridge(), "printer": sfx_printer(), "clink": sfx_clink(), "shout": sfx_shout()}
LEVEL = {"boom": 0.55, "boom_far": 0.35, "shot": 0.35, "ricochet": 0.3, "whoosh": 0.18, "tick": 0.25,
         "sting": 0.35, "flare": 0.2, "fridge": 0.3, "printer": 0.18, "clink": 0.25, "shout": 0.0}


def main():
    cues = json.load(open(f"{ROOT}/renders/cues.json"))
    total = json.load(open(f"{ROOT}/voice/words.json"))["total"]
    n = int(total * SR) + SR
    # voice chain: low cut, warmth, presence, compression, small room
    run("ffmpeg", "-v", "error", "-y", "-i", f"{ROOT}/voice/voice_raw.wav", "-af",
        "highpass=f=75,equalizer=f=170:t=q:w=1:g=2.5,equalizer=f=3200:t=q:w=1.4:g=3,"
        "equalizer=f=7500:t=q:w=1:g=-2,"
        "acompressor=threshold=-21dB:ratio=3.2:attack=4:release=90:makeup=3,"
        "aecho=0.85:0.5:23|41:0.09|0.05,alimiter=limit=0.9",
        "-ar", str(SR), "-ac", "1", f"{ROOT}/audio/voice_fx.wav")
    voice = read_wav(f"{ROOT}/audio/voice_fx.wav")[:n]
    sfx = np.zeros(n)
    for c in cues["cues"]:
        if c["kind"] == "whoosh":      # no swish on every cut -- the score carries the transitions
            continue
        s = BANK[c["kind"]] * LEVEL[c["kind"]] * c["gain"]
        i = int(c["t"] * SR)
        if i >= n:
            continue
        m = min(len(s), n - i)
        sfx[i:i + m] += s[:m]
    # duck sfx a little under the voice
    venv = np.abs(np.pad(voice, (0, n - len(voice))))
    k = int(0.08 * SR)
    venv = np.convolve(venv, np.ones(k) / k, mode="same")
    peak = max(float(venv.max()), 1e-9)
    duck = 1 - 0.45 * np.clip(venv / (peak * 0.25), 0, 1)
    v = np.pad(voice, (0, n - len(voice)))
    music = read_wav(f"{ROOT}/audio/music.wav")[:n]
    music = np.pad(music, (0, n - len(music)))
    mduck = 1 - 0.4 * np.clip(venv / (peak * 0.2), 0, 1)
    mix = v + sfx * duck + music * 0.62 * mduck
    stereo = np.stack([mix, mix], axis=1)
    write_wav(f"{ROOT}/audio/mix_raw.wav", stereo)
    run("ffmpeg", "-v", "error", "-y", "-i", f"{ROOT}/audio/mix_raw.wav", "-af",
        "loudnorm=I=-14:TP=-1.5:LRA=9", "-ar", str(SR), f"{ROOT}/audio/mix.wav")
    print("ok", round(n / SR, 2), "s")


main()

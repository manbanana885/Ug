"""
Ug - sound effect synthesiser. Writes assets/sfx/*.wav.

    python tools/build_sfx.py

Names ending in _1, _2 ... are variations; the game picks one at random.
"""
import os
import wave

import numpy as np

from voice import say, word, SR

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "sfx")
RNG = np.random.default_rng(5)


def t_(dur):
    return np.arange(int(dur * SR)) / SR


def noise(dur):
    return RNG.standard_normal(int(dur * SR))


def lowpass(x, cutoff):
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.zeros_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def highpass(x, cutoff):
    return x - lowpass(x, cutoff)


def sweep(f0, f1, dur, wave_=np.sin):
    fr = np.geomspace(f0, f1, int(dur * SR))
    return wave_(np.cumsum(2 * np.pi * fr / SR))


def decay(x, tau):
    return x * np.exp(-np.arange(len(x)) / (tau * SR))


def mix(*parts):
    n = max(len(p) for p, _ in parts)
    out = np.zeros(n)
    for p, at in parts:
        i = int(at * SR)
        out[i:i + len(p)] += p[:max(0, n - i)]
    return out


def norm(x, peak=0.9):
    return x / max(1e-6, np.abs(x).max()) * peak


def write(name, x, peak=0.9):
    os.makedirs(OUT, exist_ok=True)
    x = norm(x, peak)
    fade = min(len(x), int(0.005 * SR))
    x[-fade:] *= np.linspace(1, 0, fade)
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


# ---------------------------------------------------------------- effects
def whoosh(dur=0.22, f0=400, f1=1600):
    n = noise(dur)
    env = np.sin(np.pi * np.linspace(0, 1, len(n))) ** 2
    out = np.zeros_like(n)
    a = lowpass(n, f0)
    b = lowpass(n, f1)
    k = np.linspace(0, 1, len(n))
    return (a * (1 - k) + b * k) * env


def thud(pitch=90, dur=0.25):
    body = decay(sweep(pitch * 2.2, pitch, dur), 0.06)
    return body + decay(lowpass(noise(dur), 900), 0.02) * 0.8


def wood_thock(pitch=420):
    return decay(sweep(pitch * 1.3, pitch, 0.18), 0.035) + decay(highpass(noise(0.18), 1200), 0.01) * 0.6 + \
        decay(np.sin(2 * np.pi * pitch * 2.7 * t_(0.18)), 0.02) * 0.4


def stone_clack(pitch=1900):
    x = decay(np.sin(2 * np.pi * pitch * t_(0.15)) + 0.6 * np.sin(2 * np.pi * pitch * 1.57 * t_(0.15)), 0.018)
    return x + decay(highpass(noise(0.15), 2500), 0.006)


def rustle(dur=0.35):
    n = highpass(noise(dur), 1500)
    am = (0.4 + 0.6 * np.abs(np.sin(2 * np.pi * 13 * t_(dur)) * RNG.uniform(0.5, 1, len(n))))
    return n * am * np.sin(np.pi * np.linspace(0, 1, len(n)))


def pop():
    return decay(sweep(500, 1500, 0.09), 0.025)


def screech(f0=1100, f1=1500, dur=0.45, rough=0.5):
    tt = t_(dur)
    fr = np.geomspace(f0, f1, len(tt)) * (1 + 0.05 * np.sin(2 * np.pi * 34 * tt))
    ph = np.cumsum(2 * np.pi * fr / SR)
    s = np.sin(ph + 2.5 * np.sin(ph * 0.5))               # FM grit
    s = s * (1 + rough * highpass(noise(dur), 2000))
    return np.tanh(2 * s) * np.sin(np.pi * np.linspace(0, 1, len(tt))) ** 0.5


def crackle_loop(dur=3.0):
    base = lowpass(noise(dur), 500) * 0.5
    out = base.copy()
    for _ in range(int(dur * 22)):
        i = RNG.integers(0, len(out) - 800)
        out[i:i + 800] += decay(highpass(noise(800 / SR), 1800), 0.004) * RNG.uniform(0.3, 1.2)
    k = int(0.2 * SR)                                        # cross-fade the ends so it loops cleanly
    out[:k] = out[:k] * np.linspace(0, 1, k) + out[-k:] * np.linspace(1, 0, k)
    return out[:-k]


def build():
    for i, (f0, f1) in enumerate(((350, 1500), (300, 1300), (420, 1800)), 1):
        write("swing_%d" % i, whoosh(0.2, f0, f1), 0.6)
    for i, (f0, f1) in enumerate(((250, 2200), (300, 2600)), 1):
        write("throw_%d" % i, whoosh(0.3, f0, f1), 0.7)
    for i, p in enumerate((85, 70, 100), 1):
        write("hit_%d" % i, thud(p), 0.95)
    for i, p in enumerate((380, 440, 340), 1):
        write("chop_%d" % i, wood_thock(p))
    for i, p in enumerate((1800, 2200, 1600), 1):
        write("mine_%d" % i, stone_clack(p))
    write("rock_break", mix((stone_clack(1500), 0), (stone_clack(1900), 0.05), (stone_clack(1300), 0.11),
                            (decay(lowpass(noise(0.5), 700), 0.12), 0)))
    write("tree_fall", mix((decay(sweep(220, 160, 0.9), 0.5) * 0.3 * (1 + 0.5 * np.sin(2 * np.pi * 18 * t_(0.9))), 0),
                           (thud(55, 0.6) * 1.2, 0.85), (rustle(0.8), 0.8)))
    for i in (1, 2):
        write("rustle_%d" % i, rustle(0.3 + 0.1 * i), 0.6)
    write("pickup", pop(), 0.6)
    write("craft", mix((wood_thock(300), 0), (wood_thock(360), 0.13),
                       (decay(np.sin(2 * np.pi * 1320 * t_(0.5)) + 0.4 * np.sin(2 * np.pi * 1980 * t_(0.5)), 0.15) * 0.5, 0.28)))
    munch = lambda: decay(lowpass(noise(0.12), 2500), 0.03)
    write("eat", mix((munch(), 0), (munch(), 0.16), (munch(), 0.32)), 0.7)
    write("sizzle", highpass(noise(0.9), 3000) * np.sin(np.pi * np.linspace(0, 1, int(0.9 * SR))) * 0.6, 0.5)
    write("land", thud(120, 0.15), 0.6)
    write("clatter", mix((stone_clack(2100), 0), (stone_clack(2500) * 0.6, 0.07)), 0.7)
    write("splash", mix((lowpass(noise(0.5), 2500) * np.exp(-t_(0.5) / 0.12), 0), (pop() * 0.4, 0)), 0.7)
    for i, p in enumerate((180, 150, 210, 165), 1):
        write("step_%d" % i, decay(lowpass(noise(0.08), p * 8), 0.015) + decay(np.sin(2 * np.pi * p * t_(0.08)), 0.02) * 0.4, 0.5)
    write("raptor_screech_1", screech(1000, 1600, 0.5))
    write("raptor_screech_2", screech(1300, 900, 0.4))
    write("raptor_hurt", screech(1500, 1100, 0.22, 0.8))
    write("raptor_die", mix((screech(1400, 500, 0.8, 0.6), 0), (thud(60, 0.4), 0.7)))
    write("bite", mix((stone_clack(900) * 0.7, 0), (decay(lowpass(noise(0.2), 1200), 0.04), 0.0),
                      (screech(700, 500, 0.18, 1.0) * 0.5, 0.02)))
    write("fire_loop", crackle_loop(), 0.5)
    write("torch_light", mix((whoosh(0.4, 200, 900), 0), (crackle_loop(0.8)[:int(0.5 * SR)] * 0.6, 0.15)), 0.7)
    write("torch_out", highpass(noise(0.6), 2500) * np.exp(-t_(0.6) / 0.15), 0.5)
    snore = lowpass(noise(1.2), 300) * (0.5 + 0.5 * np.sin(2 * np.pi * 28 * t_(1.2))) * \
        np.sin(np.pi * np.linspace(0, 1, int(1.2 * SR)))
    write("snore", snore, 0.6)
    write("ui_move", decay(np.sin(2 * np.pi * 900 * t_(0.05)), 0.012), 0.35)
    write("ui_select", mix((wood_thock(500), 0), (wood_thock(650), 0.06)), 0.5)
    # the caveman
    for i, (w, p) in enumerate((("hah", 1.0), ("hup", 1.0), ("hah", 0.9), ("ugh", 1.1)), 1):
        write("grunt_attack_%d" % i, say(w, p), 0.8)
    for i, p in enumerate((1.0, 0.9, 1.1), 1):
        write("grunt_hurt_%d" % i, say("oof" if i != 2 else "argh", p), 0.85)
    write("grunt_death", say("death"), 0.9)
    write("grunt_pickup_1", say("ooh"), 0.6)
    write("grunt_pickup_2", say("hmph", 1.1), 0.6)
    write("grunt_craft_1", say("ugh"), 0.75)
    write("grunt_craft_2", say("ooga"), 0.75)
    write("grunt_eat", say("mmm"), 0.7)
    write("grunt_no", say("hmph"), 0.6)
    write("grunt_win", mix((say("ooga"), 0), (say("ooga", 1.15), 0.5), (say("yay", 1.1), 1.0)), 0.85)
    # animals
    for i, (p0, p1, g) in enumerate(((95, 60, 0.9), (80, 55, 1.0)), 1):        # big beasts: T. rex, bear, Spinosaurus
        write("roar_%d" % i, mix((word([("a", 1.0, p0, p1), ("h", 0.3)], gravel=g), 0),
                                 (lowpass(noise(1.3), 400) * np.exp(-t_(1.3) / 0.6) * 0.6, 0)))
    write("growl_1", word([("uh", 0.7, 70, 62)], gravel=1.2) * (0.6 + 0.4 * np.sin(2 * np.pi * 9 * t_(0.7))[:int(0.7 * SR)]))
    write("growl_2", word([("o", 0.5, 85, 70)], gravel=1.1))
    tt = t_(1.6)
    howl = np.sin(np.cumsum(2 * np.pi * np.interp(tt, [0, 0.4, 1.2, 1.6], [320, 560, 520, 380]) * (1 + 0.012 * np.sin(2 * np.pi * 5 * tt)) / SR))
    write("howl", howl * np.sin(np.pi * np.linspace(0, 1, len(tt))) ** 0.6, 0.7)
    for i, p in enumerate((260, 300), 1):                                      # duck-billed honk / dodo
        write("honk_%d" % i, word([("u", 0.12, p, p * 1.05), ("o", 0.22, p * 1.05, p * 0.9)], gravel=0.1), 0.75)
    tt = t_(1.1)
    fr = np.interp(tt, [0, 0.15, 0.8, 1.1], [380, 720, 680, 520]) * (1 + 0.02 * np.sin(2 * np.pi * 7 * tt))
    ph = np.cumsum(2 * np.pi * fr / SR)
    write("trumpet", np.tanh(3 * (2 * ((ph / (2 * np.pi)) % 1) - 1)) * np.sin(np.pi * np.linspace(0, 1, len(tt))) ** 0.4, 0.6)
    tt = t_(0.5)
    fr = np.interp(tt, [0, 0.1, 0.5], [900, 1400, 1000]) * (1 + 0.04 * np.sin(2 * np.pi * 23 * tt))
    ph = np.cumsum(2 * np.pi * fr / SR)
    write("squeal", np.tanh(2.5 * (2 * ((ph / (2 * np.pi)) % 1) - 1)) * np.sin(np.pi * np.linspace(0, 1, len(tt))), 0.6)
    for i, (p0, p1) in enumerate(((75, 58), (110, 85), (55, 45)), 1):        # herbivore bellows / moans
        write("bellow_%d" % i, word([("o", 0.6, p0, p1), ("u", 0.3, p1, p1 * 0.9)], gravel=0.5), 0.85)
    for i, (f0, f1) in enumerate(((2200, 3200), (2600, 1900)), 1):
        c = decay(sweep(f0, f1, 0.09), 0.03)
        write("chirp_%d" % i, mix((c, 0), (c * 0.8, 0.12)), 0.6)
    write("hiss", highpass(noise(0.7), 2500) * np.sin(np.pi * np.linspace(0, 1, int(0.7 * SR))) ** 0.5, 0.6)
    write("spit", mix((pop() * 0.6, 0), (highpass(noise(0.25), 1500) * np.exp(-t_(0.25) / 0.06), 0.02)), 0.7)
    write("thump", mix((thud(50, 0.5) * 1.3, 0), (decay(lowpass(noise(0.4), 300), 0.1), 0)), 0.95)   # charges / stomps
    print("sfx written to", OUT, "-", len(os.listdir(OUT)), "files")


def build_extra():
    """Later additions (python tools/build_sfx.py extra): writing only these leaves the older sounds untouched."""
    rng = np.random.default_rng(11)
    n = lambda d: rng.standard_normal(int(d * SR))
    # thunder: a sharp crack, then a long rolling rumble
    crack = highpass(n(0.25), 1800) * np.exp(-t_(0.25) / 0.04)
    rumble = lowpass(lowpass(n(3.2), 160), 120) * (np.exp(-t_(3.2) / 1.2) * (0.7 + 0.3 * np.sin(2 * np.pi * 1.3 * t_(3.2))))
    write("thunder", mix((crack * 0.8, 0), (rumble * 6, 0.05)), 0.95)
    for i, (f0, f1) in enumerate(((5200, 6800), (6000, 4800)), 1):          # bat squeaks
        c = decay(sweep(f0, f1, 0.05), 0.02)
        write("squeak_%d" % i, mix((c, 0), (c * 0.7, 0.07), (c * 0.5, 0.13)), 0.45)
    write("plop", mix((decay(sweep(500, 1400, 0.12), 0.05), 0), (decay(highpass(n(0.2), 2000), 0.03) * 0.3, 0.02)), 0.6)
    # conch horn: a breathy low note that swells and fades, with a little wobble
    th = t_(1.6)
    env = np.minimum(1.0, th / 0.25) * np.exp(-np.maximum(0, th - 0.9) / 0.35)
    f = 196 * (1 + 0.006 * np.sin(2 * np.pi * 5 * th))
    ph = 2 * np.pi * np.cumsum(f) / SR
    tone = np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph) + 0.12 * np.sin(4 * ph)
    breath = lowpass(n(1.6), 900) * 0.15
    write("horn", (tone + breath) * env, 0.8)
    for i, pitch in enumerate((3200, 2600), 1):                         # hermit crab clicks
        c = decay(highpass(n(0.03), pitch), 0.004)
        write("click_%d" % i, mix((c, 0), (c * 0.8, 0.05), (c * 0.6, 0.09)), 0.5)
    print("extra sfx written")


if __name__ == "__main__":
    import sys
    if "extra" in sys.argv[1:]:
        build_extra()
    else:
        build()
        build_extra()

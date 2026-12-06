"""
A tiny formant voice synthesiser for caveman grunts ("Ugh!", "Ooga!", "Hah!").

A buzzy glottal pulse train (or breath noise) is run through three resonant filters tuned to the
formants of a vowel. Words are lists of segments:
    (sound, seconds, start_pitch_hz, end_pitch_hz[, loudness])
sound is a vowel (a, o, u, uh, ee, m, n) or a consonant: h (breath), f (hiss), g / b / p (bursts).
"""
import math
import numpy as np

SR = 22050
RNG = np.random.default_rng(11)

# formant frequencies and bandwidths for a deep male voice
VOWELS = {
    "a": ((700, 90), (1100, 110), (2450, 170)),
    "o": ((520, 80), (830, 100), (2400, 170)),
    "u": ((310, 70), (800, 100), (2250, 160)),
    "uh": ((560, 90), (1180, 110), (2400, 170)),
    "ee": ((280, 70), (2200, 140), (2950, 200)),
    "m": ((250, 60), (1050, 300), (2300, 400)),
    "n": ((260, 60), (1400, 300), (2500, 400)),
}


def _resonate(x, freqs, bws):
    """Time-varying two-pole resonator (freqs, bws are per-sample arrays)."""
    y = np.zeros_like(x)
    r = np.exp(-np.pi * bws / SR)
    c1 = 2 * r * np.cos(2 * np.pi * freqs / SR)
    c2 = -r * r
    g = 1 - r
    y1 = y2 = 0.0
    for i in range(len(x)):
        v = g[i] * x[i] + c1[i] * y1 + c2[i] * y2
        y[i] = v
        y2, y1 = y1, v
    return y


def word(segments, gravel=0.35):
    """Render a list of segments into a mono float array."""
    srcs, f1, f2, f3, b1, b2, b3, amps = [], [], [], [], [], [], [], []
    last_vowel = "uh"
    phase = 0.0
    for seg in segments:
        snd, dur = seg[0], seg[1]
        p0 = seg[2] if len(seg) > 2 else 110
        p1 = seg[3] if len(seg) > 3 else p0
        loud = seg[4] if len(seg) > 4 else 1.0
        n = max(1, int(dur * SR))
        t = np.linspace(0, 1, n)
        if snd in VOWELS:
            last_vowel = snd
            pitch = p0 + (p1 - p0) * t
            pitch *= 1 + 0.015 * RNG.standard_normal(n).cumsum() / np.sqrt(np.arange(1, n + 1))   # jitter
            ph = phase + np.cumsum(2 * np.pi * pitch / SR)
            phase = ph[-1]
            pulse = (ph / (2 * np.pi)) % 1.0
            src = np.where(pulse < 0.4, np.sin(np.pi * pulse / 0.4) ** 2, 0) - 0.25          # glottal pulses
            src += gravel * RNG.standard_normal(n) * (pulse < 0.3)                             # vocal fry
            src += 0.05 * RNG.standard_normal(n)
            env = np.minimum(1, t * dur / 0.025) * np.minimum(1, (1 - t) * dur / 0.04)
            if snd in ("m", "n"):
                src *= 0.6
        elif snd == "h":
            src = RNG.standard_normal(n) * 0.5
            env = np.sin(np.pi * t) ** 0.7
        elif snd == "f":
            src = np.diff(RNG.standard_normal(n + 1)) * 0.25
            env = np.sin(np.pi * t)
        else:   # g / b / p / k: short closure then a burst
            src = np.zeros(n)
            k = n // 2
            src[k:] = RNG.standard_normal(n - k) * np.exp(-np.arange(n - k) / (0.006 * SR)) * 1.4
            env = np.ones(n)
        formants = VOWELS[last_vowel]
        srcs.append(src * env * loud)
        amps.append(np.full(n, 1.0))
        for arr, (fq, bw) in zip((f1, f2, f3), formants):
            arr.append(np.full(n, float(fq)))
        for arr, (fq, bw) in zip((b1, b2, b3), formants):
            arr.append(np.full(n, float(bw)))
    x = np.concatenate(srcs)

    def smooth(parts):                     # glide between vowels instead of jumping
        a = np.concatenate(parts)
        k = int(0.03 * SR)
        return np.convolve(np.pad(a, (k, k), mode="edge"), np.ones(k) / k, mode="same")[k:-k]
    F = [smooth(f) for f in (f1, f2, f3)]
    B = [smooth(b) for b in (b1, b2, b3)]
    y = _resonate(x, F[0], B[0]) * 1.0 + _resonate(x, F[1], B[1]) * 0.55 + _resonate(x, F[2], B[2]) * 0.25
    y = np.tanh(y * 3.0)
    return y / max(1e-6, np.abs(y).max())


# the caveman vocabulary (pitch in Hz; ~100 Hz is a deep chesty voice)
WORDS = {
    "ugh": [("uh", 0.2, 118, 92), ("h", 0.09)],
    "hah": [("h", 0.05), ("a", 0.15, 150, 118)],
    "hup": [("h", 0.04), ("uh", 0.1, 145, 138), ("p", 0.04)],
    "hmph": [("m", 0.14, 105, 96), ("f", 0.12)],
    "oof": [("o", 0.15, 135, 88), ("f", 0.1)],
    "argh": [("a", 0.28, 150, 105), ("h", 0.08)],
    "mmm": [("m", 0.42, 105, 135)],
    "ooh": [("u", 0.32, 108, 150)],
    "ooga": [("u", 0.17, 122, 126), ("g", 0.035), ("uh", 0.2, 132, 108)],
    "unga": [("uh", 0.14, 120, 122), ("n", 0.07, 122, 120), ("g", 0.03), ("a", 0.2, 128, 100)],
    "bunga": [("b", 0.03), ("uh", 0.13, 118, 120), ("n", 0.07, 120, 118), ("g", 0.03), ("a", 0.22, 125, 95)],
    "death": [("a", 0.75, 150, 62), ("h", 0.35)],
    "yay": [("ee", 0.12, 150, 175), ("a", 0.25, 180, 140)],
}


def say(name, pitch=1.0):
    segs = []
    for s in WORDS[name]:
        s = list(s)
        if len(s) > 2:
            s[2] *= pitch
        if len(s) > 3:
            s[3] *= pitch
        segs.append(tuple(s))
    return word(segs)

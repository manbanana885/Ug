"""
Ug - music synthesiser. Writes assets/music/*.wav.

    python tools/build_music.py

Original compositions in a goofy 16-bit caveman style: wooden marimba, oom-pah tuba, a buzzy
kazoo lead, log drums, bongos, shaker, slide whistle, the occasional "boing", and caveman chants
("Ooga! Ooga!", "Hup! Hup!", "Unga bunga!") from the little voice synth in tools/voice.py.
Everything is synthesised from scratch with numpy, so the tunes are easy to tweak: each song is
a list of pattern strings below (one token per eighth note: a note like C5, "-" holds, "." rests).
"""
import math
import os
import wave

import numpy as np

from voice import say          # caveman chants

SR = 22050
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "music")
RNG = np.random.default_rng(7)

NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def freq(name):
    """'C#5' -> Hz."""
    n = NOTE[name[0]]
    i = 1
    if name[i] == "#":
        n += 1
        i += 1
    elif name[i] == "b":
        n -= 1
        i += 1
    octave = int(name[i:])
    return 440.0 * 2 ** ((n + 12 * (octave + 1) - 69) / 12)


def env(n, attack, decay, sustain=0.0, release=0.02):
    """Simple ADSR-ish envelope over n samples."""
    t = np.arange(n) / SR
    e = np.minimum(1.0, t / max(attack, 1e-4))
    e *= sustain + (1 - sustain) * np.exp(-np.maximum(0, t - attack) / max(decay, 1e-4))
    r = int(release * SR)
    if r and n > r:
        e[-r:] *= np.linspace(1, 0, r)
    return e


# ---------------------------------------------------------------- instruments
def marimba(f, dur):
    n = int(SR * min(dur, 0.9) + SR * 0.25)
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.28)
    s += 0.35 * np.sin(2 * np.pi * f * 4.0 * t) * np.exp(-t / 0.05)      # bar's 4th partial: the wooden 'tok'
    s += 0.12 * np.sin(2 * np.pi * f * 9.9 * t) * np.exp(-t / 0.015)
    return s * env(n, 0.002, 10, 1)


def tuba(f, dur):
    n = int(SR * dur * 0.9)
    t = np.arange(n) / SR
    ph = 2 * np.pi * f * t * (1 + 0.04 * np.exp(-t / 0.03))               # little 'bwop' scoop at the start
    s = np.sin(ph) + 0.45 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph)
    return np.tanh(1.6 * s) * env(n, 0.012, 0.25, 0.55, 0.04) * 0.8


def kazoo(f, dur):
    n = int(SR * dur * 0.95)
    t = np.arange(n) / SR
    vib = 1 + 0.012 * np.sin(2 * np.pi * 6.2 * t) * np.minimum(1, t / 0.15)
    ph = np.cumsum(2 * np.pi * f * vib / SR)
    saw = 2 * ((ph / (2 * np.pi)) % 1) - 1
    buzz = np.tanh(3.5 * (saw + 0.3 * np.sin(ph * 2)))                     # nasal buzz
    return buzz * env(n, 0.02, 0.3, 0.7, 0.05) * 0.32


def pluck(f, dur):
    """Pizzicato / plucked string for the night theme."""
    n = int(SR * 0.5)
    t = np.arange(n) / SR
    s = (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)) * np.exp(-t / 0.12)
    return s * env(n, 0.003, 10, 1) * 0.8


def whistle(f0, f1, dur):
    """Slide whistle glide."""
    n = int(SR * dur)
    fr = np.geomspace(f0, f1, n)
    s = np.sin(np.cumsum(2 * np.pi * fr / SR))
    return s * env(n, 0.03, 10, 1, 0.06) * 0.35


def boing(dur=0.45):
    n = int(SR * dur)
    t = np.arange(n) / SR
    fr = 180 * (1 + 0.6 * np.exp(-t / 0.08) * np.sin(2 * np.pi * 14 * t)) + 120 * t
    s = np.sin(np.cumsum(2 * np.pi * fr / SR))
    return s * np.exp(-t / 0.18) * 0.5


def log_drum(pitch=110, dur=0.35):
    n = int(SR * dur)
    t = np.arange(n) / SR
    fr = pitch * (1 + 1.2 * np.exp(-t / 0.02))
    return np.sin(np.cumsum(2 * np.pi * fr / SR)) * np.exp(-t / 0.09)


def bongo(pitch=320):
    n = int(SR * 0.18)
    t = np.arange(n) / SR
    fr = pitch * (1 + 0.5 * np.exp(-t / 0.01))
    s = np.sin(np.cumsum(2 * np.pi * fr / SR)) * np.exp(-t / 0.05)
    return s + RNG.normal(0, 0.15, n) * np.exp(-t / 0.008)


def shaker():
    n = int(SR * 0.06)
    t = np.arange(n) / SR
    s = RNG.normal(0, 1, n)
    s = np.diff(s, prepend=0)                                              # crude high-pass
    return s * np.exp(-t / 0.015) * 0.12


def cricket():
    n = int(SR * 0.25)
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * 4300 * t) * (np.sin(2 * np.pi * 32 * t) > 0.3)
    return s * np.exp(-t / 0.12) * 0.05


def trombone(f, dur, slide=0.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    fr = f * 2 ** (slide * t / dur / 12) * (1 + 0.025 * np.sin(2 * np.pi * 5 * t) * np.minimum(1, t / 0.3))
    ph = np.cumsum(2 * np.pi * fr / SR)
    s = np.tanh(2.2 * (np.sin(ph) + 0.6 * np.sin(2 * ph) + 0.3 * np.sin(3 * ph)))
    return s * env(n, 0.04, 0.6, 0.6, 0.1) * 0.5


# ---------------------------------------------------------------- sequencing
class Song:
    def __init__(self, bpm, bars, steps_per_bar=8):
        self.step = 60.0 / bpm / 2                     # eighth notes
        self.n = int(SR * self.step * steps_per_bar * bars) + SR
        self.buf = np.zeros(self.n)
        self.spb = steps_per_bar

    def add(self, sig, at, gain=1.0):
        i = int(at * SR)
        if i >= self.n:
            return
        j = min(self.n, i + len(sig))
        self.buf[i:j] += sig[:j - i] * gain

    def line(self, pattern, inst, start_bar=0, gain=1.0, octave_shift=0, swing=0.08):
        """Play a pattern string. Tokens: note (C5), '-' hold previous, '.' rest."""
        toks = pattern.split()
        i = 0
        while i < len(toks):
            tok = toks[i]
            hold = 1
            while i + hold < len(toks) and toks[i + hold] == "-":
                hold += 1
            if tok not in ("-", "."):
                f = freq(tok) * 2 ** octave_shift
                k = start_bar * self.spb + i
                at = k * self.step + (swing * self.step if k % 2 else 0)     # a little shuffle = bouncy
                self.add(inst(f, hold * self.step), at, gain)
            i += hold

    def hits(self, pattern, sounds, start_bar=0, bars=1, gain=1.0, swing=0.08):
        """Drum pattern, one char per eighth note, repeated for `bars` bars."""
        for b in range(bars):
            for i, ch in enumerate(pattern.replace(" ", "")):
                if ch in sounds:
                    k = (start_bar + b) * self.spb + i
                    at = k * self.step + (swing * self.step if k % 2 else 0)
                    self.add(sounds[ch](), at, gain)

    def render(self, length_bars=None, tail=0.0):
        n = int(SR * (self.step * self.spb * length_bars + tail)) if length_bars else self.n
        out = self.buf[:n].copy()
        out = np.tanh(out * 0.9)                         # soft limiter
        return out / max(1e-6, np.abs(out).max()) * 0.85


def write(name, data):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + ".wav")
    pcm = (np.clip(data, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("wrote", path, "%.1fs" % (len(data) / SR))


def bass_oompah(song, chords, start_bar):
    """Tuba on beats 1 and 3 (root, then fifth), marimba chord stabs on the off-beats."""
    for b, (root, third, fifth) in enumerate(chords):
        bar = start_bar + b
        song.line("%s . . . %s . . ." % (root, fifth), tuba, bar, 0.9, -1, swing=0)
        song.line(". . %s . . . %s ." % (third, third), marimba, bar, 0.22, 0)
        song.line(". . %s . . . %s ." % (fifth, fifth), marimba, bar, 0.18, 0)


# ---------------------------------------------------------------- the songs
C, F, G, Am, Dm, E = ("C3", "E4", "G3"), ("F3", "A4", "C3"), ("G3", "B4", "D3"), ("A3", "C5", "E3"), \
    ("D3", "F4", "A3"), ("E3", "G#4", "B3")


def day_theme():
    """Bouncy island stroll in C major. 32 bars, loops seamlessly."""
    s = Song(bpm=132, bars=33)
    A = ["G4 . E4 G4 C5 - . .", "A4 . F4 A4 C5 - A4 .", "B4 . G4 B4 D5 - B4 G4", "C5 - E5 - C5 . . .",
         "E5 D5 C5 . G4 . E4 .", "F4 G4 A4 . C5 . A4 .", "G4 . B4 . D5 C5 B4 A4", "C5 . G4 . C5 - . ."]
    B = ["A4 . C5 . E5 - D5 C5", "A4 . F4 . A4 C5 - .", "B4 . D5 . G5 - F5 D5", "E5 - C5 - G4 - . .",
         "A4 C5 A4 C5 E5 . D5 .", "C5 A4 F4 . A4 . C5 .", "D5 . B4 . G4 . A4 B4", "C5 - - - . . . ."]
    chords_A = [C, F, G, C, C, F, G, C]
    chords_B = [Am, F, G, C, Am, F, G, C]
    plan = [(A, chords_A, marimba, 0.55, 0), (A, chords_A, kazoo, 1.0, 0), (B, chords_B, marimba, 0.6, 0),
            (A, chords_A, kazoo, 1.0, 0)]
    for sec, (mel, chords, inst, gain, octv) in enumerate(plan):
        bar0 = sec * 8
        bass_oompah(s, chords, bar0)
        for b, m in enumerate(mel):
            s.line(m, inst, bar0 + b, gain, octv)
            if inst is kazoo:                                 # marimba doubles the kazoo an octave up, quietly
                s.line(m, marimba, bar0 + b, 0.18, 1)
        s.hits("x..x.x..", {"x": lambda: log_drum(95)}, bar0, 8, 0.7)
        s.hits("..b...bb", {"b": lambda: bongo(330)}, bar0, 8, 0.35)
        s.hits("ssssssss", {"s": shaker}, bar0, 8, 0.8)
        s.add(boing(), (bar0 + 3) * 8 * s.step + 4 * s.step, 0.5)              # goofy punctuation
        if mel is A:                                                            # "Ooga! Ooga!" closing each verse
            s.add(say("ooga", 1.09), (bar0 + 7) * 8 * s.step + 4 * s.step, 0.75)
            s.add(say("ooga", 1.22), (bar0 + 7) * 8 * s.step + 6 * s.step, 0.75)
        else:                                                                   # "Hup! Hup!" on the bridge off-beats
            for b in (0, 2, 4, 6):
                s.add(say("hup", 1.0), ((bar0 + b) * 8 + 2) * s.step, 0.45)
                s.add(say("hup", 1.12), ((bar0 + b) * 8 + 6) * s.step, 0.45)
    s.add(whistle(500, 1400, s.step * 3), (16 * 8 - 3) * s.step, 0.8)           # slide whistle into the bridge
    s.add(whistle(1400, 450, s.step * 3), (32 * 8 - 3) * s.step, 0.8)           # and back down to the loop
    s.add(say("unga", 1.09), (31 * 8 + 1) * s.step, 0.8)                        # "Unga bunga!" into the loop
    s.add(say("bunga", 1.0), (31 * 8 + 3) * s.step, 0.8)
    return s.render(length_bars=32)


def night_theme():
    """Tiptoeing night music in A minor: plucks, soft marimba, crickets. 16 bars, loops."""
    s = Song(bpm=100, bars=17)
    mel = ["A4 . C5 . E5 . . .", "D5 . F5 . A4 . . .", "G#4 . B4 . E5 . D5 .", "C5 . B4 . A4 . . .",
           "E5 . . D5 C5 . . .", "F5 . E5 . D5 . . .", "B4 . C5 . D5 . E5 .", "A4 . . . . . . .",
           "A4 . C5 . E5 . . .", "D5 . F5 . A4 . . .", "G#4 . B4 . E5 . D5 .", "C5 . B4 . A4 . . .",
           "C5 . . B4 A4 . . .", "D5 . C5 . B4 . . .", "G#4 . A4 . B4 . G#4 .", "A4 . . . . . . ."]
    chords = [Am, Dm, E, Am, Am, Dm, E, Am] * 2
    for b, (m, (root, third, fifth)) in enumerate(zip(mel, chords)):
        s.line(m, pluck, b, 0.75, swing=0.04)
        s.line("%s . . %s %s . . ." % (root, fifth, root), pluck, b, 0.6, -1, swing=0.04)
        s.line(". . %s . . . %s ." % (third, third), marimba, b, 0.14, -1, swing=0.04)
        s.hits("x...x.x.", {"x": lambda: log_drum(70, 0.3)}, b, 1, 0.45, swing=0.04)
        s.hits("c.......", {"c": cricket}, b, 1, 1.0)
        if b % 4 == 3:
            s.hits("....c.c.", {"c": cricket}, b, 1, 1.0)
        if b in (7, 15):                                                        # a sneaky low "Ooh..."
            s.add(say("ooh", 0.82), (b * 8 + 4) * s.step, 0.35)
    return s.render(length_bars=16)


def death_jingle():
    """Wah... wah... wah... waaaah."""
    s = Song(bpm=90, bars=4)
    for i, (n, d, slide) in enumerate((("G4", 0.45, 0), ("F#4", 0.45, 0), ("F4", 0.45, 0), ("E4", 1.6, -1.5))):
        s.add(trombone(freq(n) / 2, d, slide), i * 0.55)
    s.add(log_drum(60, 0.6), 1.65 + 0.2, 0.8)
    return s.render(tail=3.4)[:int(SR * 3.6)]


def victory_jingle():
    """Ta-da! Up the scale, drum roll, big chord."""
    s = Song(bpm=150, bars=6)
    for i, n in enumerate(("C5", "E5", "G5", "C6")):
        s.add(marimba(freq(n), 0.2), i * 0.13, 0.7)
        s.add(kazoo(freq(n), 0.18), i * 0.13, 0.7)
    for i in range(10):
        s.add(bongo(300 + 15 * i), 0.55 + i * 0.045, 0.4)
    for n in ("C4", "E5", "G5", "C6"):
        s.add(kazoo(freq(n), 1.3), 1.0, 0.6)
        s.add(marimba(freq(n), 1.3), 1.0, 0.4)
    s.add(tuba(freq("C2"), 1.3), 1.0, 1.0)
    s.add(log_drum(80, 0.5), 1.0, 0.9)
    s.add(whistle(600, 1800, 0.5), 2.0, 0.6)
    s.add(boing(), 2.55, 0.6)
    return s.render(tail=3.2)[:int(SR * 3.3)]



# ---------------------------------------------------------------- more instruments (title, extra day/night, battle)
def panflute(f, dur):
    """Breathy bamboo pan pipe: sine + a puff of noise at the start."""
    n = int(SR * dur * 0.95)
    t = np.arange(n) / SR
    vib = 1 + 0.008 * np.sin(2 * np.pi * 5.0 * t) * np.minimum(1, t / 0.25)
    ph = np.cumsum(2 * np.pi * f * vib / SR)
    s = np.sin(ph) + 0.18 * np.sin(2 * ph) + 0.06 * np.sin(3 * ph)
    breath = RNG.normal(0, 1, n)
    breath = np.convolve(breath, np.ones(6) / 6, "same") * (0.5 * np.exp(-t / 0.05) + 0.08)
    return (s + breath) * env(n, 0.035, 0.5, 0.75, 0.06) * 0.42


def ocarina(f, dur):
    """Round clay-whistle tone for the second night theme."""
    n = int(SR * dur * 0.95)
    t = np.arange(n) / SR
    vib = 1 + 0.01 * np.sin(2 * np.pi * 4.5 * t) * np.minimum(1, t / 0.4)
    ph = np.cumsum(2 * np.pi * f * vib / SR)
    s = np.sin(ph) + 0.08 * np.sin(3 * ph)
    return s * env(n, 0.06, 0.8, 0.8, 0.12) * 0.45


def steeldrum(f, dur):
    """Hollow, bell-ish pan drum (inharmonic partials)."""
    n = int(SR * 0.7)
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.35)
    s += 0.5 * np.sin(2 * np.pi * f * 2.0 * t) * np.exp(-t / 0.2)
    s += 0.3 * np.sin(2 * np.pi * f * 2.98 * t) * np.exp(-t / 0.08)
    s += 0.15 * np.sin(2 * np.pi * f * 4.1 * t) * np.exp(-t / 0.03)
    return s * env(n, 0.003, 10, 1) * 0.5


def didgeridoo(f, dur):
    """Droning, growly hollow-log horn."""
    n = int(SR * dur)
    t = np.arange(n) / SR
    wob = 1 + 0.5 * np.sin(2 * np.pi * 1.7 * t) ** 2                     # the 'wah-wah' formant sweep
    ph = 2 * np.pi * f * t
    s = np.tanh(2.5 * (np.sin(ph) + 0.5 * np.sin(2 * ph) * wob + 0.35 * np.sin(3 * ph) * (2 - wob)))
    return s * env(n, 0.15, 10, 1, 0.25) * 0.35


def taiko(pitch=58, dur=0.7):
    """Big boomy war drum."""
    n = int(SR * dur)
    t = np.arange(n) / SR
    fr = pitch * (1 + 1.8 * np.exp(-t / 0.03))
    s = np.sin(np.cumsum(2 * np.pi * fr / SR)) * np.exp(-t / 0.22)
    s += RNG.normal(0, 0.3, n) * np.exp(-t / 0.012)
    return np.tanh(1.5 * s)


def clack():
    """Two sticks knocked together."""
    n = int(SR * 0.07)
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 1900 * t) + 0.6 * np.sin(2 * np.pi * 2700 * t)) * np.exp(-t / 0.012) * 0.4


def chords_under(song, chords, start_bar, inst, gain, octave=-1, pattern=". . X . . . X ."):
    for b, ch in enumerate(chords):
        for note in ch:
            song.line(pattern.replace("X", note), inst, start_bar + b, gain, octave)


Bb, D, Em, Gm, Fm = ("Bb3", "D4", "F3"), ("D3", "F#4", "A3"), ("E3", "G4", "B3"), ("G3", "Bb4", "D3"), \
    ("F3", "Ab4", "C3")


def title_theme():
    """Big tribal opener in D minor -> F major: war drums, didgeridoo, chants, a heroic kazoo tune. Loops."""
    s = Song(bpm=112, bars=25)
    intro = ["D4 - - - - - - -"] * 4                                       # drone + drums + chant build-up
    verse = ["D5 . . A4 D5 . E5 F5", "E5 . D5 . C5 . A4 .", "Bb4 . . F4 Bb4 . C5 D5", "C5 - A4 - . . . .",
             "D5 . . A4 D5 . E5 F5", "G5 . F5 . E5 . D5 .", "C5 . E5 . G5 . E5 C5", "D5 - - - . . . ."]
    hero = ["F5 . . C5 F5 . G5 A5", "G5 . F5 . E5 . C5 .", "Bb4 . D5 . F5 . D5 Bb4", "C5 - E5 - G5 - . .",
            "A5 . G5 . F5 . D5 .", "Bb4 . C5 . D5 . F5 .", "E5 . C5 . G4 . A4 Bb4", "A4 - - - . . . ."]
    vchords = [Dm, C, Bb, F, Dm, C, C, Dm]
    hchords = [F, C, Bb, C, F, Bb, C, ("A3", "C#5", "E3")]
    for b in range(24):                                                    # didgeridoo drone the whole way
        s.add(didgeridoo(freq("D2"), s.step * 8), b * 8 * s.step, 0.55 if b >= 4 else 0.3 + 0.08 * b)
    for b in range(4):
        s.hits("t...t...", {"t": taiko}, b, 1, 0.5 + 0.12 * b, swing=0)
        if b >= 2:
            s.hits("..k...kk", {"k": clack}, b, 1, 0.8, swing=0)
    s.add(say("ooga", 0.95), (2 * 8 + 4) * s.step, 0.8)
    s.add(say("ooga", 1.05), (2 * 8 + 6) * s.step, 0.8)
    s.add(say("unga", 1.0), (3 * 8 + 2) * s.step, 0.85)
    s.add(say("bunga", 0.92), (3 * 8 + 4) * s.step, 0.85)
    s.add(whistle(400, 1500, s.step * 2), (4 * 8 - 2) * s.step, 0.6)
    for sec, (mel, ch, lead) in enumerate(((verse, vchords, kazoo), (hero, hchords, trombone))):
        bar0 = 4 + sec * 8
        for b, m in enumerate(mel):
            if lead is trombone:
                s.line(m, lambda f, d: trombone(f, d), bar0 + b, 0.55, -1, swing=0.03)
                s.line(m, kazoo, bar0 + b, 0.6, 0, swing=0.03)
            else:
                s.line(m, kazoo, bar0 + b, 0.95, 0, swing=0.03)
            s.line(m, marimba, bar0 + b, 0.22, 1, swing=0.03)
        for b, (root, third, fifth) in enumerate(ch):
            s.line("%s . . %s %s . %s ." % (root, root, fifth, root), tuba, bar0 + b, 0.85, -1, swing=0.03)
        chords_under(s, ch, bar0, marimba, 0.12, 0)
        s.hits("t..t..t.", {"t": taiko}, bar0, 8, 0.75, swing=0.03)
        s.hits("..k...k.", {"k": clack}, bar0, 8, 0.6, swing=0.03)
        s.hits("bb.b.bb.", {"b": lambda: bongo(300)}, bar0, 8, 0.3, swing=0.03)
        for b in (1, 3, 5):
            s.add(say("hup", 1.0), ((bar0 + b) * 8 + 7) * s.step, 0.45)
    for b in range(20, 24):                                                # drums settle back for the loop
        s.hits("t...t.t.", {"t": taiko}, b, 1, 0.8, swing=0)
        s.hits("..k...kk", {"k": clack}, b, 1, 0.7, swing=0)
    s.line("D5 - - - A4 - - -", panflute, 20, 0.7)
    s.line("F5 - - - E5 - - -", panflute, 21, 0.7)
    s.line("D5 - - - C5 - A4 -", panflute, 22, 0.7)
    s.line("D5 - - - - - - -", panflute, 23, 0.7)
    s.add(say("ooga", 0.95), (23 * 8 + 4) * s.step, 0.75)
    s.add(say("ooga", 1.08), (23 * 8 + 6) * s.step, 0.75)
    return s.render(length_bars=24)


def day_theme_beach():
    """Lazy beach tune in F major: pan pipes, steel drum, off-beat chops. Loops."""
    s = Song(bpm=116, bars=25)
    A = ["A4 . C5 . F5 - E5 .", "D5 . C5 . A4 - . .", "G4 . A4 . Bb4 . D5 .", "C5 - - - . . . .",
         "A4 . C5 . F5 - G5 .", "A5 . G5 . F5 . D5 .", "C5 . A4 . Bb4 . G4 .", "F4 - - - . . . ."]
    B = ["D5 . . D5 C5 . A4 .", "Bb4 . . Bb4 A4 . F4 .", "G4 . A4 . Bb4 . C5 .", "A4 - - - . . . .",
         "D5 . . F5 E5 . D5 .", "C5 . . E5 D5 . C5 .", "Bb4 . A4 . G4 . A4 .", "C5 - - - . . . ."]
    ca, cb = [F, Dm, Bb, C, F, Dm, C, F], [Dm, Bb, C, F, Dm, ("A3", "C#5", "E3"), Bb, C]
    for sec, (mel, ch, lead) in enumerate(((A, ca, panflute), (B, cb, steeldrum), (A, ca, steeldrum))):
        bar0 = sec * 8
        for b, m in enumerate(mel):
            s.line(m, lead, bar0 + b, 1.0 if lead is panflute else 0.9)
            if lead is steeldrum:
                s.line(m, panflute, bar0 + b, 0.3, -1)
        for b, (root, third, fifth) in enumerate(ch):
            s.line("%s - . %s %s - . ." % (root, root, fifth), tuba, bar0 + b, 0.7, -1)
        chords_under(s, ch, bar0, steeldrum, 0.13, 0, ". X . X . X . X")    # island 'chop' on the off-beats
        s.hits("x...x...", {"x": lambda: log_drum(85)}, bar0, 8, 0.55)
        s.hits("..b..b.b", {"b": lambda: bongo(360)}, bar0, 8, 0.3)
        s.hits(".s.s.s.s", {"s": shaker}, bar0, 8, 0.9)
        s.add(say("mmm", 1.0), ((bar0 + 3) * 8 + 4) * s.step, 0.35)
    s.add(boing(), (15 * 8 + 6) * s.step, 0.45)
    s.add(say("hah", 1.0), (23 * 8 + 5) * s.step, 0.6)
    s.add(say("hah", 1.15), (23 * 8 + 6) * s.step, 0.6)
    return s.render(length_bars=24)


def day_theme_march():
    """Plodding mammoth march in G major: tuba tune, clacking sticks, a kazoo answer. Loops."""
    s = Song(bpm=104, bars=17)
    mel = ["G3 . . D3 G3 . B3 .", "C4 . . A3 F#3 . D3 .", "G3 . B3 . D4 . B3 .", "A3 - - - D3 . . .",
           "G3 . . D3 G3 . B3 .", "E4 . D4 . C4 . A3 .", "B3 . G3 . A3 . F#3 .", "G3 - - - . . . ."]
    answer = [". . . . . . . .", ". . . . D5 E5 F#5 .", ". . . . . . . .", ". . . . A5 G5 F#5 E5",
              ". . . . . . . .", ". . . . G5 F#5 E5 .", ". . . . . . . .", ". . . . D5 . G5 ."]
    ch = [G, C, G, D, G, Am, D, G]
    for rep in range(2):
        bar0 = rep * 8
        for b, (m, a) in enumerate(zip(mel, answer)):
            s.line(m, tuba, bar0 + b, 1.0, 0, swing=0.02)
            s.line(a, kazoo if rep else marimba, bar0 + b, 0.8 if rep else 0.55, 0, swing=0.02)
        chords_under(s, ch, bar0, marimba, 0.14, 0, ". X . X . X . X")
        s.hits("x.x.x.x.", {"x": lambda: log_drum(75, 0.4)}, bar0, 8, 0.6, swing=0.02)
        s.hits(".k.k.k.k", {"k": clack}, bar0, 8, 0.45, swing=0.02)
        for b in (3, 7):
            s.add(say("ugh", 0.9), ((bar0 + b) * 8 + 2) * s.step, 0.5)
            s.add(say("ugh", 0.82), ((bar0 + b) * 8 + 3) * s.step, 0.5)
    s.add(trombone(freq("G2"), s.step * 3, -2), (7 * 8 + 5) * s.step, 0.6)    # mammoth trumpet
    s.add(boing(), (15 * 8 + 6) * s.step, 0.5)
    return s.render(length_bars=16)


def night_theme_ocarina():
    """Slow D minor lullaby: ocarina over a hushed didgeridoo drone, owls and crickets. Loops."""
    s = Song(bpm=80, bars=17)
    mel = ["D5 - - - F5 - E5 -", "D5 - C5 - A4 - - -", "Bb4 - - - D5 - C5 -", "A4 - - - - - - -",
           "D5 - - - F5 - A5 -", "G5 - F5 - E5 - - -", "F5 - E5 - D5 - C#5 -", "D5 - - - - - - -"]
    ch = [Dm, F, Bb, F, Dm, C, ("A3", "C#5", "E3"), Dm]
    for rep in range(2):
        bar0 = rep * 8
        for b, m in enumerate(mel):
            s.line(m, ocarina, bar0 + b, 0.9 if rep == 0 else 0.75, 0 if rep == 0 else 0, swing=0)
            if rep:
                s.line(m, pluck, bar0 + b, 0.25, -1, swing=0)
        for b, (root, third, fifth) in enumerate(ch):
            s.add(didgeridoo(freq(root) / 2, s.step * 8), (bar0 + b) * 8 * s.step, 0.22)
            s.line("%s . %s . %s . %s ." % (root, fifth, third, fifth), pluck, bar0 + b, 0.35, 0, swing=0)
        s.hits("x.......", {"x": lambda: log_drum(60, 0.4)}, bar0, 8, 0.35, swing=0)
        s.hits("....c.c.", {"c": cricket}, bar0, 8, 0.9, swing=0)
        s.add(say("ooh", 0.7), ((bar0 + 3) * 8 + 2) * s.step, 0.25)          # owl-ish hoot
        s.add(say("ooh", 0.62), ((bar0 + 3) * 8 + 4) * s.step, 0.22)
    return s.render(length_bars=16)


def battle_theme():
    """Fast and frantic E minor: pounding drums, stabbing kazoo, war cries. Plays while something hunts you."""
    s = Song(bpm=164, bars=17)
    riff = ["E4 E4 . G4 . E4 A4 G4", "E4 E4 . B4 . A4 G4 F#4", "E4 E4 . G4 . E4 A4 B4", "C5 . B4 . A4 . F#4 .",
            "E5 . D5 . B4 . G4 .", "C5 . B4 . A4 . G4 .", "F#4 . G4 . A4 . B4 .", "E4 - . . B3 . E4 ."]
    ch = [Em, Em, Em, ("C3", "E4", "G3"), Em, ("C3", "E4", "G3"), D, Em]
    for rep in range(2):
        bar0 = rep * 8
        for b, m in enumerate(riff):
            s.line(m, kazoo, bar0 + b, 0.9, 0, swing=0)
            s.line(m, marimba, bar0 + b, 0.25, 1, swing=0)
            if rep:
                s.line(m, lambda f, d: trombone(f, d), bar0 + b, 0.35, -1, swing=0)
        for b, (root, third, fifth) in enumerate(ch):
            s.line("%s %s %s %s %s %s %s %s" % ((root,) * 4 + (fifth,) * 2 + (root,) * 2), tuba, bar0 + b, 0.7, -1, swing=0)
        s.hits("t..t..t.", {"t": taiko}, bar0, 8, 0.85, swing=0)
        s.hits("bbbbbbbb", {"b": lambda: bongo(340)}, bar0, 8, 0.22, swing=0)
        s.hits("..k...k.", {"k": clack}, bar0, 8, 0.7, swing=0)
        s.add(say("argh", 1.0), ((bar0 + 3) * 8 + 4) * s.step, 0.55)
        s.add(say("hup", 1.05), ((bar0 + 7) * 8 + 4) * s.step, 0.5)
        s.add(say("hup", 1.15), ((bar0 + 7) * 8 + 6) * s.step, 0.5)
    return s.render(length_bars=16)


TRACKS = {"day": day_theme, "night": night_theme, "death": death_jingle, "victory": victory_jingle,
          "title": title_theme, "day_beach": day_theme_beach, "day_march": day_theme_march,
          "night_ocarina": night_theme_ocarina, "battle": battle_theme}



# ---------------------------------------------------------------- Winter Wonderland: public-domain carols, caveman style
def sleighbell():
    """A shake of jingle bells: a cluster of short, bright, slightly detuned pings."""
    n = int(SR * 0.16)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for k in range(5):
        f = RNG.uniform(3800, 6200)
        d = int(RNG.uniform(0, 0.03) * SR)
        s[d:] += np.sin(2 * np.pi * f * t[:n - d]) * np.exp(-t[:n - d] / 0.035)
    s += RNG.normal(0, 0.25, n) * np.exp(-t / 0.02)
    return s * 0.09


def glock(f, dur):
    """Glockenspiel / music box: a clear bell tone with a quick shimmer."""
    n = int(SR * 1.1)
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.5)
    s += 0.4 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t / 0.12)
    s += 0.2 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t / 0.04)
    return s * env(n, 0.002, 10, 1) * 0.45


def winter_theme():
    """Winter Wonderland days: 'Jingle Bells' then 'Deck the Halls' (both traditional / public domain) on kazoo,
    glockenspiel and marimba, with sleigh bells, oom-pah tuba and the odd "Hup!". Loops."""
    s = Song(bpm=128, bars=33)
    A7 = ("A3", "C#5", "E3")
    jingle = ["B4 . B4 . B4 - - -", "B4 . B4 . B4 - - -", "B4 . D5 . G4 - - A4", "B4 - - - - - - .",
              "C5 . C5 . C5 - - C5", "C5 . B4 . B4 . B4 B4", "B4 . A4 . A4 . B4 .", "A4 - - - D5 - - -",
              "B4 . B4 . B4 - - -", "B4 . B4 . B4 - - -", "B4 . D5 . G4 - - A4", "B4 - - - - - - .",
              "C5 . C5 . C5 - - C5", "C5 . B4 . B4 . B4 B4", "D5 . D5 . C5 . A4 .", "G4 - - - - - - ."]
    jchords = [G, G, G, G, C, G, A7, D, G, G, G, G, C, G, D, G]
    deck = ["D5 - - C5 B4 . A4 .", "G4 . A4 . B4 . G4 .", "A4 B4 C5 A4 B4 - - A4", "G4 . F#4 . G4 - - .",
            "D5 - - C5 B4 . A4 .", "G4 . A4 . B4 . G4 .", "A4 B4 C5 A4 B4 - - A4", "G4 . F#4 . G4 - - .",
            "A4 - - B4 C5 . A4 .", "B4 - - C5 D5 . A4 .", "B4 C#5 D5 . E5 F#5 G5 .", "F#5 . E5 . D5 - - .",
            "D5 - - C5 B4 . A4 .", "G4 . A4 . B4 . G4 .", "E5 E5 E5 E5 D5 - - C5", "B4 . A4 . G4 - - ."]
    dchords = [G, G, D, G, G, G, D, G, D, D, A7, D, G, G, C, G]
    for sec, (mel, ch, lead) in enumerate(((jingle, jchords, kazoo), (deck, dchords, glock))):
        bar0 = sec * 16
        for b, m in enumerate(mel):
            s.line(m, lead, bar0 + b, 0.95 if lead is kazoo else 1.1, 0, swing=0.05)
            s.line(m, glock if lead is kazoo else marimba, bar0 + b, 0.35, 1 if lead is kazoo else 0, swing=0.05)
        bass_oompah(s, ch, bar0)
        s.hits("bbbbbbbb", {"b": sleighbell}, bar0, 16, 1.0, swing=0.05)
        s.hits("x...x...", {"x": lambda: log_drum(90)}, bar0, 16, 0.5, swing=0.05)
        s.hits("..k...k.", {"k": clack}, bar0, 16, 0.35, swing=0.05)
    s.add(say("hup", 1.1), (7 * 8 + 6) * s.step, 0.6)                     # "...open sleigh - HUP!"
    s.add(say("hah", 1.2), (15 * 8 + 4) * s.step, 0.6)
    s.add(say("hah", 1.3), (15 * 8 + 5) * s.step, 0.6)
    s.add(whistle(700, 1700, s.step * 3), (16 * 8 - 3) * s.step, 0.5)
    s.add(say("ooga", 1.1), (31 * 8 + 4) * s.step, 0.7)
    s.add(say("ooga", 1.22), (31 * 8 + 6) * s.step, 0.7)
    return s.render(length_bars=32)


def winter_night_theme():
    """Winter nights: 'O Christmas Tree' (traditional / public domain) on a slow music box over soft plucks. Loops."""
    s = Song(bpm=84, bars=17, steps_per_bar=6)                             # 3/4 time
    tree = [". . . . D4 -", "G4 . G4 G4 - A4", "B4 . B4 B4 - B4", "A4 - B4 - C5 -", "F#4 - A4 - G4 -",
            "G4 - - - D5 -", "D5 . B4 E5 - D5", "D5 . C5 C5 - C5", "C5 . A4 D5 - C5", "C5 . B4 B4 - D4",
            "G4 . G4 G4 - A4", "B4 . B4 B4 - B4", "A4 - B4 - C5 -", "F#4 - A4 - G4 -", "G4 - - - - -", ". . . . . ."]
    ch = [G, G, G, ("D3", "F#4", "A3"), D, G, G, ("D3", "F#4", "A3"), D, G, G, G, C, D, G, G]
    for b, (m, (root, third, fifth)) in enumerate(zip(tree, ch)):
        s.line(m, glock, b, 1.0, 0, swing=0)
        s.line(m, ocarina, b, 0.35, 0, swing=0)
        s.line("%s . %s . %s ." % (root, third, fifth), pluck, b, 0.4, 0, swing=0)
        if b % 2 == 0:
            s.hits("b.....", {"b": sleighbell}, b, 1, 0.6, swing=0)
    s.add(say("ooh", 0.8), (15 * 6 + 1) * s.step, 0.3)
    return s.render(length_bars=16)


TRACKS.update({"winter": winter_theme, "winter_night": winter_night_theme})

if __name__ == "__main__":
    import sys
    for name in (sys.argv[1:] or TRACKS):
        write(name, TRACKS[name]())

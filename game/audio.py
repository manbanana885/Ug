"""Background music: title theme, several day / night loops, battle music, death and victory jingles
(made by tools/build_music.py)."""
import os
import pygame
from .config import ROOT

MUSIC = os.path.join(ROOT, "assets", "music")
VOLUME = 0.55
NOW = {"track": None}      # what pygame's one music stream was last told to play (by any Music)
TRACK_GAIN = {"night": 1.15, "night_ocarina": 0.62, "battle": 0.72, "winter_night": 0.8}   # evens out loudness between tracks


class Music:
    def __init__(self, enabled=True):
        self.ok = pygame.mixer.get_init() is not None
        if not self.ok:
            try:
                pygame.mixer.init()
                self.ok = True
            except pygame.error as e:
                print("!! no audio device, music off:", e)
        self.enabled = enabled
        self.current = None       # track that is playing / fading in
        self.pending = None       # (track, loop) to start once the current one has faded out
        self.gain = 1.0

    def want(self, track, loop=True):
        """Ask for a track; switching fades the old one out first."""
        if track == self.current or not self.ok:
            return
        self.current = track
        self.pending = (track, loop)
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.fadeout(900 if loop else 300)

    def update(self):
        if not self.ok or not self.pending or pygame.mixer.music.get_busy():
            return
        track, loop = self.pending
        self.pending = None
        path = os.path.join(MUSIC, track + ".wav")
        if not os.path.exists(path):
            return
        try:
            pygame.mixer.music.load(path)
            self.gain = TRACK_GAIN.get(track, 1.0)
            pygame.mixer.music.set_volume(VOLUME * self.gain if self.enabled else 0.0)
            pygame.mixer.music.play(-1 if loop else 0, fade_ms=700 if loop else 0)
            NOW["track"] = track
        except pygame.error as e:
            print("!! couldn't play", track, e)

    def set_enabled(self, on):
        self.enabled = on
        if self.ok:
            pygame.mixer.music.set_volume(VOLUME * self.gain if on else 0.0)


SFX = os.path.join(ROOT, "assets", "sfx")


class Sfx:
    """Sound effects (made by tools/build_sfx.py). `name` picks a random variation name_1, name_2 ..."""
    HEARING = 26.0           # metres: sounds fade out completely at this distance

    def __init__(self, music):
        self.ok = music.ok
        self.enabled = True
        self.sounds = {}
        self.last = {}
        self.fire_ch = None
        self.router = None        # game hook: (name, volume, pos) -> play here? (net games route guests' sounds)
        if not self.ok:
            return
        pygame.mixer.set_num_channels(32)
        pygame.mixer.set_reserved(1)                 # channel 0 is kept for the campfire crackle loop
        if os.path.isdir(SFX):
            for fn in sorted(os.listdir(SFX)):
                if fn.endswith(".wav"):
                    base = fn[:-4]
                    key = base.rsplit("_", 1)[0] if base.rsplit("_", 1)[-1].isdigit() else base
                    try:
                        self.sounds.setdefault(key, []).append(pygame.mixer.Sound(os.path.join(SFX, fn)))
                    except pygame.error as e:
                        print("!! bad sound", fn, e)
        else:
            print("!! No sound effects found. Run: python tools/build_sfx.py")
        if "fire_loop" in self.sounds:
            self.fire_ch = pygame.mixer.Channel(0)
            self.fire_ch.play(self.sounds["fire_loop"][0], loops=-1)
            self.fire_ch.set_volume(0)

    def play(self, name, volume=1.0, pos=None, game=None, chance=1.0):
        """pos = (x, y) in the world: quieter with distance, panned by screen position."""
        import random
        if not self.ok or not self.enabled or name not in self.sounds or random.random() > chance:
            return
        now = pygame.time.get_ticks()
        if now - self.last.get(name, -999) < 45:     # the same sound twice in one frame just gets louder
            return
        self.last[name] = now
        if self.router is not None and not self.router(name, volume, pos):
            return
        left = right = volume
        if pos is not None and game is not None:
            p = game.player
            dx, dy = pos[0] - p.x, pos[1] - p.y
            d = (dx * dx + dy * dy) ** 0.5
            if d > self.HEARING:
                return
            v = volume * (1 - d / self.HEARING) ** 1.5
            rx, _ = game.cam.rot(dx, dy)
            pan = max(-1.0, min(1.0, rx / 14))
            left, right = v * min(1, 1 - pan), v * min(1, 1 + pan)
        ch = random.choice(self.sounds[name]).play()
        if ch:
            ch.set_volume(left, right)

    def fire_volume(self, v):
        if self.fire_ch:
            self.fire_ch.set_volume(v if self.enabled else 0)

    def set_enabled(self, on):
        self.enabled = on
        if not on:
            self.fire_volume(0)

"""Loads the pre-rendered sprites written by blender/build_assets.py."""
import json
import os
import time
import pygame
from .config import SPRITES, DEFAULT_PPU


class Frame:
    __slots__ = ("img", "ax", "ay", "_ghost", "_flash", "zoom")

    def __init__(self, img, ax, ay, zoom=1.0):
        self.img = img
        self.ax = ax          # anchor = where the model's ground origin is, in image pixels
        self.ay = ay
        self.zoom = zoom      # >1: stored at low res to save memory, enlarged when drawn
        self._ghost = None
        self._flash = None

    def ghost(self):
        """Semi-transparent copy (used when the player walks behind something big)."""
        if self._ghost is None:
            self._ghost = self.img.copy()
            self._ghost.set_alpha(105)
        return self._ghost

    def flash(self):
        """White-hot copy for hit feedback."""
        if self._flash is None:
            self._flash = self.img.copy()
            self._flash.fill((150, 150, 150, 0), special_flags=pygame.BLEND_RGBA_ADD)
        return self._flash


SNOWY = ("tree_", "pine_", "palm_", "coconut_palm", "banana_tree", "bush", "berry_bush", "grass", "dead_tree_", "boulder_", "basalt_", "stump", "lean_to",
         "grass_hut", "desert_shrub", "wall", "gate", "drying_rack", "mammoth_skull", "ribcage", "bone_pile")


def snow_cover(img):
    """Winter Wonderland: dust a sprite with snow - white caps on the top edges and the lit (upward) faces,
    and a frosty tint on everything else."""
    import numpy as np
    try:
        rgb = pygame.surfarray.pixels3d(img)
        alpha = pygame.surfarray.pixels_alpha(img)
    except (ValueError, pygame.error):
        return img
    col = rgb.astype(np.float32)
    solid = alpha > 40
    lum = col[..., 0] * 0.3 + col[..., 1] * 0.59 + col[..., 2] * 0.11
    # snow settles on the top of each column of the silhouette, a few pixels deep
    depth = np.cumsum(solid, axis=1)
    cap = np.clip(1.0 - (depth - 1) / max(4.0, img.get_height() * 0.07), 0, 1) * solid
    # brightness relative to the sprite's own range: its sunlit (upward-facing) faces are the brightest
    lo, hi = np.percentile(lum[solid], (20, 90)) if solid.any() else (60, 180)
    rel = np.clip((lum - lo) / max(1.0, hi - lo), 0, 1)
    lit = np.clip((rel - 0.35) / 0.5, 0, 1) * 0.95
    k = np.clip(np.maximum(cap, lit), 0, 0.95)[..., None]
    grey = lum[..., None] * np.array([0.92, 0.97, 1.08])          # what isn't snowed on goes cold and grey-blue
    frost = col * 0.45 + grey * 0.4 + np.array([200, 214, 232]) * 0.15
    out = frost * (1 - k) + np.array([240, 245, 252]) * k
    rgb[...] = np.clip(out, 0, 255).astype(np.uint8)
    del rgb, alpha
    return img


class SpriteBank:
    def __init__(self):
        self.snow = False         # Winter Wonderland: plants and rocks load snow-covered
        self.manifest = {}
        path = os.path.join(SPRITES, "manifest.json")
        if os.path.exists(path):
            with open(path) as fh:
                self.manifest = json.load(fh)
        else:
            print("!! No sprites found. Run build_assets.bat to render them with Blender.")
        self.ppu = self.manifest.get("_meta", {}).get("ppu", DEFAULT_PPU)
        self.cache = {}
        self.icons = {}
        self.queue = []           # (asset, anim, d, f, scale) frames waiting to be loaded in the background
        self.queued = set()
        self.used = {}            # asset -> last time (ms) it was drawn, for freeing animals nobody sees
        self.view_scale = 1.0     # the world's render scale (Performance > Render resolution): every frame is
                                  # loaded this much smaller, to match the smaller world surface

    def set_view_scale(self, k):
        """Change the render scale: drops every cached frame (the caller reloads them behind a loading screen)."""
        if k == self.view_scale:
            return False
        self.view_scale = k
        self.cache.clear()
        self.queue.clear()
        self.queued.clear()
        return True

    def _key(self, asset, anim, d, f, scale):
        # callers count frames upwards for ever (a walk is step 0, 1, 2 ... 5000): bring that back to the few there
        # are, or every step looks like a new picture and is read from disk again
        if f:
            f %= self.frames(asset, anim)
        return asset, anim, d, f, round(scale * self.view_scale, 4)

    def set_snow(self, on):
        """Switch snow-covered scenery on or off (drops the cached frames that change)."""
        if bool(on) == self.snow:
            return
        self.snow = bool(on)
        for key in [k for k in self.cache if k[0].startswith(SNOWY)]:
            self.cache[key] = self._load(*key)     # redo them now (on the loading screen), not mid-game

    def preload(self, scales=None):
        """Load every frame up front so turning the camera never stalls on disk reads."""
        scales = scales or {}
        for asset, meta in self.manifest.items():
            if asset.startswith("_") or asset.startswith("animal_"):
                continue          # animals stream in as they come near (see warm / pump)
            for sc in scales.get(asset, (1.0,)):
                for anim, n in meta["anims"].items():
                    for d in range(meta.get("dirs", 8)):
                        for f in range(n):
                            self.get(asset, anim, d, f, sc)

    def has(self, asset):
        return asset in self.manifest

    def frames(self, asset, anim):
        meta = self.manifest.get(asset)
        if not meta:
            return 1
        return meta["anims"].get(anim, 1) or 1

    def get(self, asset, anim="idle", d=0, f=0, scale=1.0):
        key = self._key(asset, anim, d, f, scale)
        fr = self.cache.get(key)
        if fr is None:
            fr = self._load(*key)
            self.cache[key] = fr
        self.used[asset] = pygame.time.get_ticks()
        return fr

    def warm(self, asset, scale=1.0):
        """Queue every frame of an asset for background loading (call when an animal comes near)."""
        if (asset, scale) in self.queued or asset not in self.manifest:
            return
        self.queued.add((asset, scale))
        self.used[asset] = pygame.time.get_ticks()
        meta = self.manifest[asset]
        for anim, n in meta["anims"].items():
            for d in range(meta.get("dirs", 8)):
                for f in range(n):
                    self.queue.append((asset, anim, d, f, scale))

    def pump(self, budget=6, ms=3.0):
        """Load queued frames in the background: up to `budget` frames, and stop once `ms` milliseconds have gone
        (at least one per call), so a slow machine (a Pi reading PNGs off an SD card) never stalls a frame."""
        t0 = time.perf_counter()
        limit = ms / 1000.0
        n = 0
        while self.queue and n < budget:
            asset, anim, d, f, scale = self.queue.pop(0)
            key = self._key(asset, anim, d, f, scale)
            if key not in self.cache:
                self.cache[key] = self._load(*key)
                n += 1
                if time.perf_counter() - t0 > limit:
                    break

    def load_now(self, asset, scale=1.0):
        """Load every frame of an asset right away (behind a loading screen)."""
        meta = self.manifest.get(asset)
        if not meta:
            return
        self.queued.add((asset, scale))
        self.used[asset] = pygame.time.get_ticks()
        for anim, n in meta["anims"].items():
            for d in range(meta.get("dirs", 8)):
                for f in range(n):
                    key = self._key(asset, anim, d, f, scale)
                    if key not in self.cache:
                        self.cache[key] = self._load(*key)

    def evict(self, older_than_ms=90000, keep=()):
        """Free animal sprites that haven't been drawn for a while (except `keep`: species still on the island)."""
        now = pygame.time.get_ticks()
        stale = {a for a, t in self.used.items() if a.startswith("animal_") and now - t > older_than_ms and a not in keep}
        if not stale:
            return
        for key in [k for k in self.cache if k[0] in stale]:
            del self.cache[key]
        self.queued = {q for q in self.queued if q[0] not in stale}
        for a in stale:
            del self.used[a]

    def _load(self, asset, anim, d, f, scale):
        meta = self.manifest.get(asset)
        if meta is None:
            return self._placeholder(asset)
        if anim not in meta["anims"]:
            anim = next(iter(meta["anims"]))
        f = f % meta["anims"][anim]
        d = d % meta.get("dirs", 8)
        path = os.path.join(SPRITES, asset, "%s_%02d_%02d.png" % (anim, d, f))
        if not os.path.exists(path):      # quick renders only have a few directions
            path = os.path.join(SPRITES, asset, "%s_%02d_%02d.png" % (anim, 0, 0))
            if not os.path.exists(path):
                return self._placeholder(asset)
        img = pygame.image.load(path).convert_alpha()
        ax, ay = meta["anchor"]
        density = meta.get("density", 1)
        zoom = 1.0
        if density < 1:                    # big animals: keep the low-res render, enlarge at draw time
            k, zoom = scale, 1.0 / density
        else:
            k = scale / density
        if k != 1.0:
            img = pygame.transform.smoothscale(img, (max(1, round(img.get_width() * k)),
                                                     max(1, round(img.get_height() * k))))
            ax, ay = ax * k, ay * k
        r = img.get_bounding_rect()
        if r.w == 0:
            return Frame(pygame.Surface((1, 1), pygame.SRCALPHA), 0, 0)
        img = img.subsurface(r).copy()
        if self.snow and asset.startswith(SNOWY):
            img = snow_cover(img)
        return Frame(img, ax - r.x, ay - r.y, zoom)

    def _placeholder(self, asset):
        s = pygame.Surface((24, 32), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (255, 0, 255), s.get_rect())
        return Frame(s, 12, 30)

    def icon(self, asset, size=40):
        key = (asset, size)
        ic = self.icons.get(key)
        if ic is None:
            meta = self.manifest.get(asset)
            fr = self._load(asset, "idle" if not meta or "idle" in meta["anims"] else next(iter(meta["anims"])),
                            1, 0, meta.get("density", 1) if meta else 1)
            img = fr.img
            k = min(size / img.get_width(), size / img.get_height())
            ic = pygame.transform.smoothscale(img, (max(1, int(img.get_width() * k)), max(1, int(img.get_height() * k))))
            self.icons[key] = ic
        return ic

"""Random island generation and the terrain renderer.

The terrain is a heightmap drawn as flat-shaded low-poly triangles (to match the low-poly
pre-rendered sprites). Because the camera only yaws in 45 degree steps, each terrain chunk is
drawn once per camera angle and cached.
"""
import math
from collections import OrderedDict

import numpy as np
import pygame

from .config import MAP, CHUNK, SIN_E, COS_E, LIGHT, OCEAN_DEEP, WIDTH, HEIGHT, YAW_STEPS

SAND, GRASS, JUNGLE, ROCK, WATER, DESERT, OASIS, VOLCANO, LAVA, TARPIT, TAR, GRAVEYARD, RAINFOREST, PINES, CAVE = range(15)
# (JUNGLE is the broadleaf "Forest"; RAINFOREST is the wet, palm-filled "Jungle"; PINES the "Evergreen forest")
BIOME_COL = {
    SAND: (224, 205, 146),
    GRASS: (138, 168, 74),
    JUNGLE: (66, 122, 56),
    RAINFOREST: (44, 112, 60),
    PINES: (78, 102, 70),
    CAVE: (44, 40, 38),
    ROCK: (140, 134, 122),
    DESERT: (228, 186, 116),
    OASIS: (84, 168, 74),
    VOLCANO: (72, 64, 62),
    LAVA: (250, 104, 28),
    TARPIT: (118, 98, 72),
    TAR: (26, 22, 26),
    GRAVEYARD: (200, 190, 162),
}
BIOME_NAME = {SAND: "Beach", GRASS: "Grassland", JUNGLE: "Forest", ROCK: "Rock quarry", WATER: "Water",
              DESERT: "Desert", OASIS: "Oasis", VOLCANO: "Volcano", LAVA: "Lava!", TARPIT: "Tar pits", TAR: "Tar",
              GRAVEYARD: "Elephant graveyard", RAINFOREST: "Jungle", PINES: "Evergreen forest", CAVE: "Cave"}
# Winter Wonderland: the same biomes under snow
WINTER_COL = {
    SAND: (214, 216, 212),
    GRASS: (236, 241, 247),
    JUNGLE: (214, 226, 236),
    ROCK: (168, 174, 184),
    OASIS: (226, 236, 244),
    TARPIT: (190, 186, 182),
    GRAVEYARD: (226, 228, 230),
    RAINFOREST: (208, 224, 228),
    PINES: (220, 230, 238),
}
WINTER_NAME = {SAND: "Frozen beach", GRASS: "Snowfield", JUNGLE: "Snowy forest", ROCK: "Icy rocks", OASIS: "Frozen pond",
               TARPIT: "Tar pits", GRAVEYARD: "Frozen graveyard", RAINFOREST: "Frozen jungle", PINES: "Snowy pines"}
WET_SAND = (196, 186, 136)
SHALLOW = (72, 186, 190)
KEY = (255, 0, 255)


def _value_noise(n, cells, rng):
    g = rng.random((cells + 2, cells + 2))
    xs = np.linspace(0, cells, n, endpoint=False)
    i = xs.astype(int)
    f = xs - i
    f = f * f * (3 - 2 * f)
    a = g[np.ix_(i, i)]
    b = g[np.ix_(i + 1, i)]
    c = g[np.ix_(i, i + 1)]
    d = g[np.ix_(i + 1, i + 1)]
    fx = f[:, None]
    fy = f[None, :]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def fbm(n, rng, base=3, octaves=5):
    out = np.zeros((n, n))
    amp, total = 1.0, 0.0
    for k in range(octaves):
        out += _value_noise(n, base * 2 ** k, rng) * amp
        total += amp
        amp *= 0.5
    return out / total


class Island:
    def __init__(self, seed, size=1.0, kind=None):
        """size: how much of the map the island fills (0.55 = a small atoll, 1.0 = the biggest).
        kind: None, "volcano" (a huge volcano, lava rivers and pools everywhere) or "winter" (all under snow)."""
        self.seed = seed
        self.kind = kind
        rng = np.random.default_rng(seed)
        n = MAP + 1
        idx = np.arange(n)
        X, Y = np.meshgrid(idx, idx, indexing="ij")
        c = MAP / 2
        k = MAP / 112          # noise detail scales with the map, so a bigger map gets more hills/bays, not stretched ones
        sc = lambda b: max(b, round(b * k))
        # noisy radial falloff gives an irregular coastline
        ang = np.arctan2(Y - c, X - c)
        wobble = fbm(n, rng, sc(2), 4)
        d = np.hypot(X - c, Y - c) / (MAP / 2)
        d = d * (0.8 + 0.45 * wobble) + 0.05 * np.sin(ang * 3 + rng.random() * 6)
        radial = 1 - (d / (0.8 * size)) ** 2
        base = fbm(n, rng, sc(3), 6)
        h = (base * 1.15 + radial * 1.45 - 1.0) * 4.5
        ridge = 1 - np.abs(fbm(n, rng, sc(2), 5) * 2 - 1)
        h += np.clip(ridge - 0.6, 0, None) * 18 * np.clip(radial, 0, 1)
        h = np.where(h > 0, h * (0.35 + 0.65 * np.clip(h / 2.0, 0, 1)), h)   # flatter beaches
        self.moist = fbm(n, rng, sc(3), 5)
        self.features = {}

        # --- special biomes: each island rolls which it gets (always at least one)
        want = {"desert": rng.random() < 0.5, "volcano": rng.random() < 0.45, "tar": rng.random() < 0.45,
                "graveyard": rng.random() < 0.45}
        if kind == "volcano":
            want["volcano"], want["desert"] = True, False
        elif kind == "winter":                   # no deserts or volcanoes under the snow
            want["volcano"] = want["desert"] = False
            if not any(want.values()):
                want["graveyard"] = True
        if not any(want.values()):
            want[["desert", "volcano", "tar", "graveyard"][rng.integers(4)]] = True
        big_v = kind == "volcano"
        if want["volcano"]:                      # raise the tallest peak into a cone with a lava crater
            pi, pj = np.unravel_index(np.argmax(h), h.shape)
            dv = np.hypot(X - pi, Y - pj)
            R = 52.0 if big_v else 34.0
            h = h + np.clip(1 - dv / R, 0, None) ** 1.6 * (10.0 if big_v else 7.0)
            h = h - np.clip((6.5 if big_v else 4.0) - dv, 0, None) * 1.2
            self.features["volcano"] = (pi + 0.5, pj + 0.5, R)

        def tiles(hh):
            return (hh[:-1, :-1] + hh[1:, :-1] + hh[:-1, 1:] + hh[1:, 1:]) / 4
        th = tiles(h)
        tm = (self.moist[:-1, :-1] + self.moist[1:, 1:]) / 2
        # land biomes from moisture and coolness: open grassland where it's dry, broadleaf forest where it's damper,
        # steamy jungle in the wettest lowlands, evergreen pines on cool high ground
        cool = fbm(MAP, rng, sc(2), 4) + np.clip((tiles(h) - 2.5) / 6, 0, 0.35)
        biome = np.full((MAP, MAP), GRASS, dtype=np.int8)
        biome[tm > 0.535] = JUNGLE
        biome[(tm > 0.56) & (tiles(h) < 3.2) & (cool < 0.62)] = RAINFOREST
        biome[(cool > 0.8) & (tm > 0.42)] = PINES
        biome[th > 6.8] = ROCK
        biome[th < 0.55] = SAND
        biome[th < 0.0] = WATER
        TI, TJ = np.meshgrid(np.arange(MAP) + 0.5, np.arange(MAP) + 0.5, indexing="ij")
        taken = np.zeros((MAP, MAP), bool)       # tiles already claimed by a special region

        def far_from_features(ci, cj, dist):
            return all(math.hypot(ci - f[0], cj - f[1]) > dist + f[2] for f in self.features.values()
                       if isinstance(f, tuple))
        if want["desert"]:                       # the driest grassland bakes into desert
            land = biome == GRASS
            if land.any():
                q = np.quantile(tm[land], 0.35)
                desert = land & (tm < q)
                biome[desert] = DESERT
                # oases: a palm-ringed pond deep inside the desert
                inner = desert.copy()
                for _ in range(5):
                    inner = inner & np.roll(inner, 1, 0) & np.roll(inner, -1, 0) & np.roll(inner, 1, 1) & np.roll(inner, -1, 1)
                cand = np.argwhere(inner)
                oases = []
                for _ in range(int(rng.integers(1, 4)) if len(cand) else 0):
                    ci, cj = cand[rng.integers(len(cand))] + 0.5
                    if any(math.hypot(ci - o[0], cj - o[1]) < 20 for o in oases):
                        continue
                    r = float(rng.uniform(5, 7.5))
                    oases.append((ci, cj, r))
                    dv = np.hypot(X - ci, Y - cj)
                    h = np.where(dv < r * 0.42, np.minimum(h, -0.55), h)          # the pond
                if oases:
                    self.features["oases"] = oases
        if want["tar"]:                          # bubbling pools of tar in the lowlands
            ok = ((biome == GRASS) | (biome == DESERT)) & (th > 0.8) & (th < 3.5)
            cand = np.argwhere(ok)
            for _ in range(40):
                if not len(cand):
                    break
                ci, cj = cand[rng.integers(len(cand))] + 0.5
                if far_from_features(ci, cj, 14):
                    pools = []
                    for k in range(int(rng.integers(4, 8))):
                        a, rr = rng.uniform(0, 2 * np.pi), rng.uniform(0, 10)
                        pools.append((ci + np.cos(a) * rr, cj + np.sin(a) * rr, float(rng.uniform(1.4, 2.6))))
                    self.features["tar"] = (ci, cj, 16.0)
                    self.features["tar_pools"] = pools
                    break
        if want["graveyard"]:                    # where old mammoths go to die
            ok = ((biome == GRASS) | (biome == DESERT) | (biome == ROCK)) & (th > 0.8) & (th < 7)
            cand = np.argwhere(ok)
            for _ in range(40):
                if not len(cand):
                    break
                ci, cj = cand[rng.integers(len(cand))] + 0.5
                if far_from_features(ci, cj, 14):
                    self.features["graveyard"] = (ci, cj, float(rng.uniform(14, 18)))
                    break

        # re-classify after ponds were dug, then lay the special regions over the base biomes
        th = tiles(h)
        biome[th < 0.0] = WATER
        land = th >= 0.0
        if "oases" in self.features:
            for ci, cj, r in self.features["oases"]:
                m = land & (np.hypot(TI - ci, TJ - cj) < r)
                biome[m] = OASIS
        if "graveyard" in self.features:
            ci, cj, r = self.features["graveyard"]
            biome[land & (np.hypot(TI - ci, TJ - cj) < r)] = GRAVEYARD
        if "tar" in self.features:
            ci, cj, r = self.features["tar"]
            biome[land & (np.hypot(TI - ci, TJ - cj) < r)] = TARPIT
            for pi_, pj_, pr in self.features["tar_pools"]:
                biome[land & (np.hypot(TI - pi_, TJ - pj_) < pr)] = TAR
        if "volcano" in self.features:
            ci, cj, R = self.features["volcano"]
            dt_ = np.hypot(TI - ci, TJ - cj)
            biome[land & (dt_ < R * (0.95 if big_v else 0.8)) & (th > (0.7 if big_v else 1.2))] = VOLCANO
            biome[land & (dt_ < (5.6 if big_v else 3.4))] = LAVA
            if big_v:
                self._lava_rivers(biome, th, land, ci, cj, rng)
        self.quick = np.zeros((MAP, MAP), bool)
        self._special_ground(biome, th, land, TI, TJ, np.random.default_rng(seed ^ 0xCA7E))
        self.h = h
        self.zdraw = np.maximum(h, 0.0)
        self.zmax = float(self.zdraw.max())
        self.tile_h = th
        self.biome = biome
        self.hazard = (biome == LAVA) | (biome == TAR) | self.quick   # animals won't set foot in these
        self.lava_tiles = [tuple(t) for t in np.argwhere(biome == LAVA)]
        self._jitter = rng.uniform(0.93, 1.06, (MAP, MAP))
        self._drift = fbm(MAP, rng, 6, 3)[..., None]
        self._flicker = (rng.uniform(0.85, 1.0, (MAP, MAP, 1)), rng.random((MAP, MAP, 1)))
        self.winter = None
        self.paint(kind == "winter")
        self.deep = (h[:-1, :-1] < -3.2) & (h[1:, :-1] < -3.2) & (h[:-1, 1:] < -3.2) & (h[1:, 1:] < -3.2)

        self.chunks = OrderedDict()          # (step, cx, cy) -> (surface, px, py) or None
        self.nchunks = (MAP + CHUNK - 1) // CHUNK
        self._chunk_zr = {}
        for cx in range(self.nchunks):
            for cy in range(self.nchunks):
                sl = self.zdraw[cx * CHUNK:cx * CHUNK + CHUNK + 1, cy * CHUNK:cy * CHUNK + CHUNK + 1]
                self._chunk_zr[(cx, cy)] = (float(sl.min()), float(sl.max()))

    def paint(self, winter):
        """Tile colours (also re-run when the seasons turn: winter lays snow over the island)."""
        if winter == self.winter:
            return
        self.winter = winter
        biome, th = self.biome, self.tile_h
        self.biome_names = {**BIOME_NAME, **(WINTER_NAME if winter else {})}
        col = np.zeros((MAP, MAP, 3))
        for b_, cc in BIOME_COL.items():
            col[biome == b_] = WINTER_COL.get(b_, cc) if winter else cc
        # grass lightens a little with altitude; lava flickers between orange and yellow
        hi = np.clip((th - 1) / 6, 0, 1)[..., None]
        if not winter:
            col = np.where((biome == GRASS)[..., None], col * (1 + 0.12 * hi), col)
        else:                                   # drifts: the snow is a touch bluer in the hollows
            drift = self._drift
            snowy = np.isin(biome, list(WINTER_COL))[..., None]
            col = np.where(snowy, col * (0.95 + 0.07 * drift) - [6, 3, 0] * (1 - drift), col)
        # quicksand: only a slightly smoother, darker patch gives it away
        col = np.where(self.quick[..., None], col * 0.9 + np.array([8, 4, -6]), col)
        fl, fy = self._flicker
        col = np.where((biome == LAVA)[..., None], col * fl + [0, 40, 0] * fy, col)
        # underwater: wet sand -> turquoise -> deep, by depth (the water surface itself is flat)
        dep = np.clip(-th, 0, None)
        t1 = np.clip(dep / 0.6, 0, 1)[..., None]
        t2 = np.clip((dep - 0.6) / 2.6, 0, 1)[..., None]
        wet, shallow = (WET_SAND, SHALLOW) if not winter else ((200, 214, 222), (150, 200, 220))   # icy shallows
        water = (np.array(wet) * (1 - t1) + np.array(shallow) * t1) * (1 - t2) + np.array(OCEAN_DEEP) * t2
        col = col * self._jitter[..., None]
        col = np.where((biome == WATER)[..., None], water, col)
        self.color = np.clip(col, 0, 254)
        if hasattr(self, "chunks"):
            self.chunks.clear()                 # re-render the terrain in the new colours

    def _special_ground(self, biome, th, land, TI, TJ, rng):
        """Caves hollowed into rocky high ground, and hidden pools of quicksand in deserts and jungles."""
        def interior(mask, n):
            m = mask.copy()
            for _ in range(n):
                m = m & np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1)
            return m
        caves = []
        rocky = interior(biome == ROCK, 3)
        if rocky.sum() < 30:                     # no big quarry: dig into the highest forested hills instead
            rocky = interior(land & (th > 3.0) & np.isin(biome, [PINES, JUNGLE, GRASS]), 4)
        cand = np.argwhere(rocky)
        for _ in range(60):
            if not len(cand) or len(caves) >= (3 if self.kind != "volcano" else 2):
                break
            ci, cj = cand[rng.integers(len(cand))] + 0.5
            if any(math.hypot(ci - c[0], cj - c[1]) < 24 for c in caves):
                continue
            r = float(rng.uniform(4.5, 7.0))
            wob = rng.uniform(0, 2 * np.pi, 3)
            ang = np.arctan2(TJ - cj, TI - ci)
            rr = r * (1 + 0.22 * np.sin(ang * 2 + wob[0]) + 0.14 * np.sin(ang * 3 + wob[1]))
            m = land & (np.hypot(TI - ci, TJ - cj) < rr) & (biome != LAVA) & (biome != WATER)
            if m.sum() < 25:
                continue
            biome[m] = CAVE
            caves.append((ci, cj, r))
        self.features["caves"] = caves
        pools = []
        for b_, n in ((DESERT, int(rng.integers(3, 7))), (RAINFOREST, int(rng.integers(2, 5)))):
            cand = np.argwhere(interior(biome == b_, 2))
            for _ in range(n):
                if not len(cand):
                    break
                ci, cj = cand[rng.integers(len(cand))] + 0.5
                r = float(rng.uniform(1.3, 2.4))
                m = (np.hypot(TI - ci, TJ - cj) < r) & (biome == b_)
                self.quick |= m
                pools.append((ci, cj, r))
        self.features["quicksand"] = pools

    def _lava_rivers(self, biome, th, land, ci, cj, rng):
        """Volcano Isle: rivers of lava wind downhill from the crater, and pools of it bubble up all over."""
        for k in range(int(rng.integers(8, 12))):
            a = k * 2 * np.pi / 10 + rng.uniform(-0.3, 0.3)
            x, y = ci + np.cos(a) * 6, cj + np.sin(a) * 6           # spill over the crater rim
            heading = a
            w = rng.uniform(1.1, 2.0)
            for step in range(260):
                i, j = int(x), int(y)
                if not (1 <= i < MAP - 1 and 1 <= j < MAP - 1) or th[i, j] < 0.7:
                    break                                  # it cools before it reaches the beach
                r = int(math.ceil(w))
                for di in range(-r, r + 1):
                    for dj in range(-r, r + 1):
                        if di * di + dj * dj <= w * w and land[i + di, j + dj] and th[i + di, j + dj] > 0.5:
                            biome[i + di, j + dj] = LAVA
                # follow the slope downhill, with a meander
                gx = th[min(i + 1, MAP - 1), j] - th[max(i - 1, 0), j]
                gy = th[i, min(j + 1, MAP - 1)] - th[i, max(j - 1, 0)]
                down = math.atan2(-gy, -gx) if abs(gx) + abs(gy) > 1e-3 else heading
                out = math.atan2(y - cj, x - ci)                    # and keep heading away from the crater
                dx_, dy_ = math.cos(down) + 0.8 * math.cos(out), math.sin(down) + 0.8 * math.sin(out)
                want = math.atan2(dy_, dx_)
                d = (want - heading + math.pi) % (2 * math.pi) - math.pi
                heading += d * 0.3 + rng.uniform(-0.4, 0.4)
                x += math.cos(heading) * 0.8
                y += math.sin(heading) * 0.8
                w = float(np.clip(w + rng.uniform(-0.12, 0.12), 0.9, 2.3))
        cand = np.argwhere(land & (th > 1.0) & (biome != LAVA))
        for _ in range(int(rng.integers(34, 48))):             # bubbling pools on the slopes and lowlands
            if not len(cand):
                break
            pi_, pj_ = cand[rng.integers(len(cand))]
            r = rng.uniform(1.5, 4.5)
            ri = int(math.ceil(r))
            for di in range(-ri, ri + 1):
                for dj in range(-ri, ri + 1):
                    ii, jj = pi_ + di, pj_ + dj
                    if 0 <= ii < MAP and 0 <= jj < MAP and di * di + dj * dj <= r * r and land[ii, jj] and th[ii, jj] > 0.6:
                        biome[ii, jj] = LAVA
        # scorched ash around all that lava
        lava = biome == LAVA
        near = lava.copy()
        for _ in range(3):
            near = near | np.roll(near, 1, 0) | np.roll(near, -1, 0) | np.roll(near, 1, 1) | np.roll(near, -1, 1)
        biome[near & ~lava & land & (th > 0.55) & (biome != WATER)] = VOLCANO

    # --- queries ------------------------------------------------------------------------
    def height(self, x, y):
        """Bilinear terrain height (negative = under the sea)."""
        if x < 0 or y < 0 or x >= MAP or y >= MAP:
            return -10.0
        i, j = int(x), int(y)
        fx, fy = x - i, y - j
        h = self.h
        return ((h[i, j] * (1 - fx) + h[i + 1, j] * fx) * (1 - fy) +
                (h[i, j + 1] * (1 - fx) + h[i + 1, j + 1] * fx) * fy)

    def hazard_at(self, x, y):
        if x < 0 or y < 0 or x >= MAP or y >= MAP:
            return False
        return bool(self.hazard[int(x), int(y)])

    def ground(self, x, y):
        return max(0.0, self.height(x, y))

    def quick_at(self, x, y):
        if x < 0 or y < 0 or x >= MAP or y >= MAP:
            return False
        return bool(self.quick[int(x), int(y)])

    def biome_at(self, x, y):
        if x < 0 or y < 0 or x >= MAP or y >= MAP:
            return WATER
        return int(self.biome[int(x), int(y)])

    # --- rendering ----------------------------------------------------------------------
    def _shade(self, Z, i0, i1, j0, j1, c, s):
        """Flat-shaded colours for the two triangles of each tile; the light is fixed to the camera."""
        z00, z10, z01, z11 = Z[:-1, :-1], Z[1:, :-1], Z[:-1, 1:], Z[1:, 1:]
        lx, ly, lz = LIGHT

        def shade(nx, ny):
            rx, ry = nx * c - ny * s, nx * s + ny * c
            dot = (rx * lx + ry * ly + lz) / np.sqrt(nx * nx + ny * ny + 1)
            return 0.55 + 0.6 * np.clip(dot, 0, None)
        ba = shade(-(z10 - z00), -(z01 - z00))
        bb = shade(-(z11 - z01), -(z11 - z10))
        glow = self.biome[i0:i1, j0:j1] == LAVA                # lava lights itself
        ba = np.where(glow, 1.12, ba)
        bb = np.where(glow, 1.12, bb)
        col = self.color[i0:i1, j0:j1]
        return (np.clip(col * ba[..., None], 0, 254).astype(int),
                np.clip(col * bb[..., None], 0, 254).astype(int))

    def _render_chunk(self, cam, cx, cy):
        i0, j0 = cx * CHUNK, cy * CHUNK
        i1, j1 = min(i0 + CHUNK, MAP), min(j0 + CHUNK, MAP)
        if self.deep[i0:i1, j0:j1].all():
            return None
        c, s, ppu = cam.c, cam.s, cam.ppu
        X, Y = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1), indexing="ij")
        Z = self.zdraw[i0:i1 + 1, j0:j1 + 1]
        PX = (X * c - Y * s) * ppu
        PY = (X * s + Y * c) * ppu * SIN_E - Z * ppu * COS_E
        ox, oy = math.floor(PX.min()) - 1, math.floor(PY.min()) - 1
        w, h = math.ceil(PX.max()) - ox + 2, math.ceil(PY.max()) - oy + 2
        PX = (PX - ox).tolist()
        PY = (PY - oy).tolist()

        ca, cb = self._shade(Z, i0, i1, j0, j1, c, s)
        ca, cb = ca.tolist(), cb.tolist()
        deep = self.deep[i0:i1, j0:j1].tolist()

        surf = pygame.Surface((w, h)).convert()
        surf.fill(KEY)
        surf.set_colorkey(KEY)
        ti, tj = np.meshgrid(np.arange(i1 - i0), np.arange(j1 - j0), indexing="ij")
        order = np.argsort(((ti + i0) * s + (tj + j0) * c).ravel(), kind="stable")
        nj = j1 - j0
        poly = pygame.draw.polygon
        for k in order.tolist():
            a, b = divmod(k, nj)
            if deep[a][b]:
                continue
            p00 = (PX[a][b], PY[a][b])
            p10 = (PX[a + 1][b], PY[a + 1][b])
            p01 = (PX[a][b + 1], PY[a][b + 1])
            p11 = (PX[a + 1][b + 1], PY[a + 1][b + 1])
            poly(surf, ca[a][b], (p00, p10, p01))
            poly(surf, cb[a][b], (p10, p11, p01))
        return surf, ox, oy

    def draw(self, screen, cam, budget=6):
        """Draw visible terrain chunks, far to near. Renders at most `budget` new chunks."""
        opx, opy = cam.origin_px()
        offx, offy = cam.w / 2 - opx, cam.h / 2 - opy
        c, s, ppu = cam.c, cam.s, cam.ppu
        vis = []
        # only chunks near the camera can be on screen (the view is ~35 m across, plus tall hills)
        r = 3
        fcx, fcy = int(cam.fx // CHUNK), int(cam.fy // CHUNK)
        for cx in range(max(0, fcx - r), min(self.nchunks, fcx + r + 1)):
            for cy in range(max(0, fcy - r), min(self.nchunks, fcy + r + 1)):
                x0, y0, x1, y1 = cx * CHUNK, cy * CHUNK, cx * CHUNK + CHUNK, cy * CHUNK + CHUNK
                zlo, zhi = self._chunk_zr[(cx, cy)]
                rxs = [x * c - y * s for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1))]
                rys = [x * s + y * c for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1))]
                sx0 = min(rxs) * ppu + offx
                sx1 = max(rxs) * ppu + offx
                sy0 = min(rys) * ppu * SIN_E - zhi * ppu * COS_E + offy
                sy1 = max(rys) * ppu * SIN_E - zlo * ppu * COS_E + offy
                if sx1 < 0 or sx0 > cam.w or sy1 < 0 or sy0 > cam.h:
                    continue
                vis.append(((x0 + CHUNK / 2) * s + (y0 + CHUNK / 2) * c, cx, cy))
        vis.sort()
        made = 0
        for _, cx, cy in vis:
            key = (cam.step, cx, cy)
            if key in self.chunks:
                self.chunks.move_to_end(key)
                ch = self.chunks[key]
            else:
                if made >= budget:
                    continue
                ch = self._render_chunk(cam, cx, cy)
                made += 1
                self.chunks[key] = ch
                while len(self.chunks) > getattr(self, "max_chunks", 70):     # (more for split screen)
                    self.chunks.popitem(last=False)
            if ch and screen is not None:
                surf, ox, oy = ch
                screen.blit(surf, (ox + offx, oy + offy))
        return made

    def prewarm(self, cam, budget=999):
        """Fill the cache with the chunks visible from `cam` without drawing anything."""
        return self.draw(None, cam, budget=budget)

    def draw_live(self, screen, cam):
        """Draw the visible terrain straight to the screen at any yaw (used while the camera turns)."""
        c, s, ppu = cam.c, cam.s, cam.ppu
        fx, fy, fz = cam.fx, cam.fy, cam.fz
        # world-space box that can appear on screen (screen corners unprojected at lowest/highest ground)
        xs, ys = [], []
        for sx in (0, cam.w):
            for sy in (0, cam.h):
                for z in (0.0, self.zmax):
                    rx = (sx - cam.w / 2) / ppu
                    ry = (sy - cam.h / 2 + (z - fz) * ppu * COS_E) / (ppu * SIN_E)
                    wx, wy = cam.unrot(rx, ry)
                    xs.append(wx + fx)
                    ys.append(wy + fy)
        i0, i1 = max(0, int(min(xs)) - 1), min(MAP, int(max(xs)) + 2)
        j0, j1 = max(0, int(min(ys)) - 1), min(MAP, int(max(ys)) + 2)
        if i1 <= i0 or j1 <= j0:
            return
        X, Y = np.meshgrid(np.arange(i0, i1 + 1) - fx, np.arange(j0, j1 + 1) - fy, indexing="ij")
        Z = self.zdraw[i0:i1 + 1, j0:j1 + 1]
        SX = cam.w / 2 + (X * c - Y * s) * ppu
        SY = cam.h / 2 + (X * s + Y * c) * ppu * SIN_E - (Z - fz) * ppu * COS_E
        ca, cb = self._shade(Z, i0, i1, j0, j1, c, s)
        corners_x = np.stack([SX[:-1, :-1], SX[1:, :-1], SX[:-1, 1:], SX[1:, 1:]])
        corners_y = np.stack([SY[:-1, :-1], SY[1:, :-1], SY[:-1, 1:], SY[1:, 1:]])
        vis = ((corners_x.max(0) > 0) & (corners_x.min(0) < cam.w) &
               (corners_y.max(0) > 0) & (corners_y.min(0) < cam.h) & ~self.deep[i0:i1, j0:j1])
        ti, tj = np.nonzero(vis)
        order = np.argsort((ti + i0) * s + (tj + j0) * c, kind="stable")
        ti, tj = ti[order].tolist(), tj[order].tolist()
        SX, SY = SX.tolist(), SY.tolist()
        ca, cb = ca.tolist(), cb.tolist()
        poly = pygame.draw.polygon
        for a, b in zip(ti, tj):
            p00 = (SX[a][b], SY[a][b])
            p10 = (SX[a + 1][b], SY[a + 1][b])
            p01 = (SX[a][b + 1], SY[a][b + 1])
            p11 = (SX[a + 1][b + 1], SY[a + 1][b + 1])
            poly(screen, ca[a][b], (p00, p10, p01))
            poly(screen, cb[a][b], (p10, p11, p01))

    def minimap(self, size):
        """North-up minimap surface (rotate it with the camera when drawing)."""
        img = np.zeros((MAP, MAP, 3), dtype=np.uint8)
        img[:] = self.color.astype(np.uint8)
        surf = pygame.surfarray.make_surface(img)
        return pygame.transform.smoothscale(surf, (size, size))

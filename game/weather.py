"""Weather: every biome rolls its own weather from its own odds; you feel the weather where you stand.

Types: clear, hot, rain, cold, snow, smoke. Rain soaks you; cold, snow and being wet drain stamina (fur
clothing helps, a campfire cancels it); heat and smoke drain it too (a Leaf Hat or standing in water helps).
"""
import random

from .world import SAND, GRASS, JUNGLE, ROCK, WATER, DESERT, OASIS, VOLCANO, LAVA, TARPIT, TAR, GRAVEYARD, RAINFOREST, PINES, CAVE

TYPES = ("clear", "hot", "rain", "cold", "snow", "smoke")
LABEL = {"clear": "Clear", "hot": "Hot", "rain": "Rainy", "cold": "Cold", "snow": "Snowy", "smoke": "Smoky"}
#                    clear  hot   rain  cold  snow  smoke
ODDS = {
    SAND:      (0.45, 0.30, 0.20, 0.05, 0.00, 0.00),
    GRASS:     (0.50, 0.15, 0.25, 0.10, 0.00, 0.00),
    JUNGLE:    (0.40, 0.15, 0.35, 0.10, 0.00, 0.00),
    RAINFOREST: (0.25, 0.25, 0.50, 0.00, 0.00, 0.00),
    PINES:     (0.40, 0.05, 0.20, 0.22, 0.13, 0.00),
    CAVE:      (1.00, 0.00, 0.00, 0.00, 0.00, 0.00),
    ROCK:      (0.30, 0.05, 0.15, 0.28, 0.22, 0.00),
    DESERT:    (0.32, 0.58, 0.03, 0.07, 0.00, 0.00),
    OASIS:     (0.50, 0.30, 0.15, 0.05, 0.00, 0.00),
    VOLCANO:   (0.20, 0.35, 0.00, 0.00, 0.00, 0.45),
    LAVA:      (0.00, 0.40, 0.00, 0.00, 0.00, 0.60),
    TARPIT:    (0.30, 0.35, 0.05, 0.00, 0.00, 0.30),
    TAR:       (0.30, 0.35, 0.05, 0.00, 0.00, 0.30),
    GRAVEYARD: (0.40, 0.20, 0.10, 0.20, 0.10, 0.00),
    WATER:     (0.50, 0.20, 0.25, 0.05, 0.00, 0.00),
}


#                    clear  hot   rain  cold  snow  smoke
CLIMATE = {
    "winter": (0.28, 0.00, 0.00, 0.36, 0.36, 0.00),        # Winter Wonderland: snow or bitter cold, never rain
    "volcano": (0.25, 0.30, 0.05, 0.00, 0.00, 0.40),       # Volcano Isle: smoky and hot everywhere
}


class Weather:
    def __init__(self, severity=1.0, climate=None):
        self.climate = climate    # an island-wide climate that overrides the biome odds (see CLIMATE)
        self.severity = severity  # later islands: bad weather is likelier (and hits harder - see Game.update_weather)
        self.force = None       # an event overriding everything (an eruption's ash)
        self.now = {}           # biome -> weather type
        self.timer = {}         # biome -> seconds until it changes
        self.mix = {t: 0.0 for t in TYPES}   # what you feel right now, blended across borders (0..1 each)
        self.mix["clear"] = 1.0

    def roll(self, biome, night):
        odds = list(ODDS.get(biome, ODDS[GRASS]))
        clim = CLIMATE.get(getattr(self, "climate", None))
        if clim and biome not in (LAVA, VOLCANO):
            odds = list(clim)
        if night:                               # nights are cooler: heat turns to clear, cold is likelier
            odds[3] += odds[1] * 0.5
            odds[0] += odds[1] * 0.5
            odds[1] = 0.0
        sev = getattr(self, "severity", 1.0)
        odds = [odds[0] / sev] + [o * sev ** 0.5 for o in odds[1:]]
        self.now[biome] = random.choices(TYPES, odds)[0]
        self.timer[biome] = random.uniform(90, 220)

    def at(self, biome, night):
        if biome not in self.now:
            self.roll(biome, night)
        w = self.now[biome]
        if getattr(self, "force", None):
            return self.force
        if night and w == "hot":
            return "clear"
        return w

    def update(self, dt, here, night):
        for b in list(self.timer):
            self.timer[b] -= dt
            if self.timer[b] <= 0:
                self.roll(b, night)
        current = self.at(here, night)
        k = min(1.0, dt * 0.35)                  # ease into new weather over a few seconds
        for t in TYPES:
            self.mix[t] += ((1.0 if t == current else 0.0) - self.mix[t]) * k
        return current

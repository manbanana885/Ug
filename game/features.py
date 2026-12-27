"""Ug - the newer island mechanics, mixed into Game:

fishing (fish shadows in the shallows, fishing spear, bone hook), seasons (winter comes to ordinary islands),
caves (dark hollows with bats, sleeping bears, rare ore and ancient paintings), quicksand, riding (tame calves
and hatchlings grow up into mounts), dinosaur eggs and nests, dawn migrations, herds panicking from wildfire,
the sling turret, pottery (clay, pots, stew), tribe members (stranded or recruited cavemen who help out),
the spirit totem's quests and blessings, and storms (lightning strikes and floods).
"""
import math
import random

import numpy as np
import pygame

from .config import MAP, WIDTH, HEIGHT, DAY_LENGTH, COS_E
from .entities import Prop, Pickup, Projectile
from .fauna import Animal, SIZE_RANK
from .items import ITEMS, EGG_LAYERS, LURE_FRUIT, ROCK_ORDER
from .world import (WATER, SAND, GRASS, JUNGLE, ROCK, DESERT, OASIS, RAINFOREST, PINES, CAVE, GRAVEYARD)

GOLD = (236, 196, 92)
RED = (205, 62, 48)
GREY = (150, 140, 125)
WHITE = (245, 240, 225)
WARN = (230, 150, 90)
SPIRIT = (140, 190, 255)
WATER_BLUE = (120, 180, 255)

# riding: how high the rider sits on each kind of mount (metres, at full size), and its speed boost
RIDE_H = {"mammoth": 2.7, "trike": 1.9, "para": 2.1, "stego": 2.3, "ankylo": 1.3, "galli": 1.9}
TAME_CALVES = {"mammoth", "trike"}           # herd calves you can win over with fruit
GROW_DAYS = 1.5                              # a calf or hatchling is fully grown after this many days
PET_NAMES = ["Fang", "Bonk", "Grr", "Snuff", "Rok", "Woof", "Biter", "Smudge", "Nug", "Howly", "Stompy", "Tusky",
             "Pebble", "Boulder", "Mumu", "Hoot", "Crunch", "Dot", "Lumpy", "Zip"]
TRIBE_NAMES = ["Grok", "Mog", "Zub", "Hurr", "Bluk", "Dok", "Yarg", "Oop", "Bonga", "Ruk", "Tarn", "Ula"]
MIGRANTS = ["mammoth", "elk", "para", "galli", "bronto", "trike", "rhino"]
WINTER_EVERY, WINTER_FROM, WINTER_LEN = 9, 6, 3   # ordinary islands: winter on days 6-8, 15-17, ...

BLESSINGS = {
    "bear": ("Bear Spirit", "hit 15% harder"),
    "wolf": ("Wolf Spirit", "8% quicker on your feet"),
    "turtle": ("Turtle Spirit", "take 10% less damage"),
    "owl": ("Owl Spirit", "see further in the dark"),
    "mammoth": ("Mammoth Spirit", "a bigger stamina tank"),
    "fish": ("Fish Spirit", "wade and swim at full speed; fish bite more"),
    "snake": ("Snake Spirit", "venom can't hurt you"),
}


class Fish:
    __slots__ = ("x", "y", "ang", "spd", "turn_t", "dart_t", "size")

    def __init__(self, x, y):
        self.x, self.y = x, y
        self.ang = random.uniform(0, 2 * math.pi)
        self.spd = random.uniform(0.4, 0.9)
        self.turn_t = random.uniform(0.5, 3)
        self.dart_t = 0.0
        self.size = random.uniform(0.8, 1.25)


class FeaturesMixin:
    # ================================================================ setup
    def init_features(self):
        self.blessings = set()
        self.fish = []
        self.bolts = []
        self.flash_t = 0.0
        self.flood = 0.0
        self.season = "summer"
        self.net_feat = {}
        self.fish_imgs = {}
        self.feat_step = 0.0

    def reset_island_features(self, onward):
        """A new island (host or guest)."""
        if not onward:
            self.blessings = set()
        self.fish = []
        self.bolts = []
        self.flash_t = 0.0
        self.flood, self.rain_t, self.flood_tiles, self.flood_drawn = 0.0, 0.0, None, -1.0
        self.season = "winter" if self.quirk == "winter" else "summer"
        self.seasons_on = self.quirk not in ("winter", "volcano")
        self.season_warned = 0
        self.last_day = 1
        self.migration = None
        self.quest = None
        self.quest_done = False
        self.kill_count = {}
        self.bolt_t = random.uniform(20, 50)
        self.net_feat = {}

    def populate_features(self):
        isl = self.island
        self.cave_mouths = {}
        # caves: walled all round with solid rock, ore and old paintings inside
        for ci, cj, r in isl.features.get("caves", []):
            self.wall_cave(ci, cj, r)
            inside = lambda: (ci + random.uniform(-r, r) * 0.7, cj + random.uniform(-r, r) * 0.7)
            for kind, cnt in (("copper_ore", random.randint(1, 2)), ("iron_ore", random.randint(0, 2)),
                              ("bone_pile", random.randint(1, 3)), ("old_painting", 1)):
                for _ in range(cnt):
                    for _try in range(30):
                        x, y = inside()
                        if isl.biome_at(x, y) == CAVE and not self.blocked(x, y, 1.0):
                            self.add_prop(Prop(kind, x, y))
                            break
            for _ in range(random.randint(1, 3)):              # loot the old ones left behind
                x, y = inside()
                if isl.biome_at(x, y) == CAVE:
                    self.pickups.append(Pickup(random.choice(["Hard Rock", "Flat Rock", "Big Bone", "Tree Resin", "Sharp Bone"]), x, y))
        # clay: on the banks of lakes and pools, and in the mud where grass and jungle meet the sea
        wet = isl.tile_h < 0.0
        near = wet.copy()
        for _ in range(5):                               # (sandy beaches lie between the grass and the sea)
            near = near | np.roll(near, 1, 0) | np.roll(near, -1, 0) | np.roll(near, 1, 1) | np.roll(near, -1, 1)
        land = isl.tile_h > 0.02
        muddy = near & land & np.isin(isl.biome, [GRASS, JUNGLE, RAINFOREST, OASIS])
        fresh = near & land & (self.fresh if self.fresh is not None else False) if self.fresh is not None else muddy & False
        for i, j in np.argwhere(muddy | fresh):
            if random.random() < (0.06 if fresh[i, j] else 0.02):
                self.pickups.append(Pickup("Clay", i + random.uniform(0.2, 0.8), j + random.uniform(0.2, 0.8)))
        # dinosaur nests beside some of the egg-laying herds
        herds = {}
        for a in self.animals:
            if a.sp.id in EGG_LAYERS and not a.calf:
                herds.setdefault(id(a.herd), a.herd)
        for herd in herds.values():
            if random.random() > 0.45:
                continue
            lead = herd[0]
            for _try in range(20):
                ang, rr = random.uniform(0, 2 * math.pi), random.uniform(2.5, 5)
                x, y = lead.x + math.cos(ang) * rr, lead.y + math.sin(ang) * rr
                if isl.height(x, y) > 0.2 and not isl.hazard_at(x, y) and not self.blocked(x, y, 1.0):
                    nest = self.add_prop(Prop("nest", x, y))
                    nest.species, nest.eggs, nest.herd = lead.sp.id, random.randint(2, 3), herd
                    break
        # the spirit totem
        spot = self.far_spot(lambda x, y: isl.biome_at(x, y) in (GRASS, ROCK, PINES, JUNGLE, GRAVEYARD) and
                             isl.height(x, y) > 0.8, 45)
        if spot:
            self.add_prop(Prop("spirit_totem", *spot))
        # a stranded caveman waiting to be found
        if random.random() < 0.6:
            spot = self.far_spot(lambda x, y: isl.biome_at(x, y) in (SAND, GRASS, PINES, ROCK) and isl.height(x, y) > 0.3, 50)
            if spot:
                look = random.choice(("brute", "redbeard", "elder", "youngster"))
                a = Animal(self.rival_species["rival_" + look], *spot)
                a.max_health = a.health = 80.0
                a.stranded = True
                a.tame_name = random.choice(TRIBE_NAMES)
                a.title = "%s, a stranded caveman" % a.tame_name
                self.animals.append(a)

    def wall_cave(self, ci, cj, r):
        """Close a cave in with unbreakable rock along its whole edge, except for one mouth facing walkable land."""
        isl = self.island
        cave = isl.biome == CAVE
        I, J = np.meshgrid(np.arange(MAP), np.arange(MAP), indexing="ij")
        mine = cave & (np.hypot(I + 0.5 - ci, J + 0.5 - cj) < r * 1.6)
        grown = mine.copy()
        for di in (-1, 0, 1):                                   # the ring of tiles touching the cave (8 ways round)
            for dj in (-1, 0, 1):
                grown |= np.roll(np.roll(mine, di, 0), dj, 1)
        ring = [(i + 0.5, j + 0.5) for i, j in np.argwhere(grown & ~cave)]
        if not ring:
            return
        # the mouth: the edge spot whose outside is the easiest walk in (dry land, not too steep, nothing in the way)
        floor = isl.height(ci, cj)
        best = None
        for k in range(24):
            a = k * 2 * math.pi / 24
            ex, ey = ci + math.cos(a) * (r + 3.5), cj + math.sin(a) * (r + 3.5)
            h = isl.height(ex, ey)
            if h < 0.3 or isl.hazard_at(ex, ey) or isl.biome_at(ex, ey) == CAVE:
                continue
            score = abs(h - floor) + (3 if self.blocked(ex, ey, 0.8) else 0)
            if best is None or score < best[0]:
                best = (score, a)
        door = best[1] if best else random.uniform(0, 2 * math.pi)
        half = 1.5 / (r + 0.5)                                  # a gap about 3 m wide

        def in_door(x, y):
            return abs((math.atan2(y - cj, x - ci) - door + math.pi) % (2 * math.pi) - math.pi) < half
        ring.sort(key=lambda t: math.atan2(t[1] - cj, t[0] - ci))
        placed = []
        mouth = []
        for x, y in ring:
            if in_door(x, y):
                mouth.append((x, y))
                continue
            if any((x - px) ** 2 + (y - py) ** 2 < 0.9 ** 2 for px, py in placed):   # (every edge tile: no gaps)
                continue
            for pr in self.props_near(x, y, 1.6):                # clear trees and rocks out of the wall line
                if pr.kind != "cave_wall" and math.hypot(pr.x - x, pr.y - y) < 1.2:
                    self.remove_prop(pr)
            self.add_prop(Prop("cave_wall", x, y))
            placed.append((x, y))
        self.cave_mouths = getattr(self, "cave_mouths", {})
        self.cave_mouths[(ci, cj)] = mouth
        for pr in self.props_near(ci + math.cos(door) * r, cj + math.sin(door) * r, 4):   # keep the mouth clear
            if pr.kind != "cave_wall" and pr.solid and in_door(pr.x, pr.y):
                self.remove_prop(pr)

    # ================================================================ queries
    def blessed(self, name):
        return name in self.blessings or name in self.net_feat.get("bl", ())

    def cave_dark(self):
        p = self.player
        if p is None or self.island.biome_at(p.x, p.y) != CAVE:
            return 0.0
        return 0.93

    def ride_lift(self, p):
        a = getattr(p, "riding", None)
        if a is not None:
            return RIDE_H.get(a.sp.id, 1.5) * a.scale
        return getattr(p, "net_ride", 0.0)

    def season_for_day(self, d):
        if not self.seasons_on:
            return self.season
        return "winter" if WINTER_FROM <= (d - 1) % WINTER_EVERY + 1 < WINTER_FROM + WINTER_LEN else "summer"

    # ================================================================ per-frame (host)
    def update_features(self, dt):
        self.flash_t = max(0.0, self.flash_t - dt)
        for b in self.bolts[:]:
            b["t"] -= dt
            if b["t"] <= 0:
                self.bolts.remove(b)
        self.update_fish(dt)
        self.update_turrets(dt)
        self.update_hatcheries(dt)
        self.feat_step += dt
        if self.feat_step >= 0.5:
            step, self.feat_step = self.feat_step, 0.0
            self.update_seasons()
            self.update_storms(step)
            self.update_panic()
            self.update_migration(step)
            self.update_egg_grudges()
            self.update_hints()

    def update_hints(self):
        """First-time tips as you come across the new things."""
        for q in self.players:
            if q.dead:
                continue
            with self.as_player(q):
                if self.island.biome_at(q.x, q.y) == CAVE:
                    self.note("cave", "A cave! Pitch dark inside - torches light themselves. Bats, bears, ore and old paintings...", SPIRIT)
                for pr in self.props_near(q.x, q.y, 5):
                    d = math.hypot(pr.x - q.x, pr.y - q.y)
                    if pr.kind == "nest" and d < 5 and pr.eggs > 0:
                        self.note("nest", "A dinosaur nest! Space takes an egg - eat it, or warm it by a campfire to hatch it. "
                                          "The parents won't like it...", GOLD)
                    elif pr.kind == "spirit_totem" and d < 5:
                        self.note("totem", "A spirit totem. Press Space to hear what the spirits ask of your tribe.", SPIRIT)
                    elif pr.kind == "old_painting" and d < 4:
                        self.note("painting", "Ancient paintings on the cave wall. Press Space to study them.", SPIRIT)
                if any((f.x - q.x) ** 2 + (f.y - q.y) ** 2 < 16 for f in self.fish):
                    self.note("fish", "Fish in the shallows! Jab them with a spear (a Fishing Spear is best) or cast a "
                                      "Bone Hook from the water's edge.", WATER_BLUE)
                for a in self.animals:
                    if (a.calf and a.sp.id in TAME_CALVES and getattr(a, "owner", None) is None and
                            (a.x - q.x) ** 2 + (a.y - q.y) ** 2 < 64):
                        self.note("calf", "A %s calf! Select fruit (CONSUMABLE) and press Space at it to win it over - "
                                          "grown up, you can ride it." % a.sp.name.split(" (")[0].lower(), GOLD)
                        break

    # ---------------------------------------------------------------- fishing
    def shallow(self, x, y):
        return -1.4 < self.island.height(x, y) < -0.2

    def update_fish(self, dt):
        living = [q for q in self.players if not q.dead]
        if not living:
            return
        keep = []
        for f in self.fish:
            if min((f.x - q.x) ** 2 + (f.y - q.y) ** 2 for q in living) > 38 ** 2:
                continue
            f.turn_t -= dt
            f.dart_t -= dt
            for q in living:                                    # splashing about scares them off
                d2 = (f.x - q.x) ** 2 + (f.y - q.y) ** 2
                if d2 < 2.2 ** 2 and (q.running or (q.anim == "walk" and d2 < 1.2)) and f.dart_t <= 0:
                    f.ang = math.atan2(f.y - q.y, f.x - q.x) + random.uniform(-0.5, 0.5)
                    f.dart_t = 1.2
            if f.turn_t <= 0:
                f.turn_t = random.uniform(1, 4)
                f.ang += random.uniform(-1.4, 1.4)
            spd = f.spd * (4.0 if f.dart_t > 0 else 1.0)
            nx, ny = f.x + math.cos(f.ang) * spd * dt, f.y + math.sin(f.ang) * spd * dt
            if self.shallow(nx, ny):
                f.x, f.y = nx, ny
            else:
                f.ang += math.pi * random.uniform(0.6, 1.0)
            keep.append(f)
        self.fish = keep
        if random.random() < dt * 2 and len(self.fish) < 10 * len(living):
            q = random.choice(living)
            if sum(1 for f in self.fish if abs(f.x - q.x) < 25 and abs(f.y - q.y) < 25) < 8:
                for _ in range(8):
                    ang, r = random.uniform(0, 2 * math.pi), random.uniform(6, 24)
                    x, y = q.x + math.cos(ang) * r, q.y + math.sin(ang) * r
                    if self.shallow(x, y):
                        self.fish.append(Fish(x, y))
                        break

    def fish_in_front(self, reach):
        p = self.player
        fx, fy = math.cos(p.facing), math.sin(p.facing)
        best = None
        for f in self.fish:
            dx, dy = f.x - p.x, f.y - p.y
            d = math.hypot(dx, dy)
            if d <= reach and (d < 0.6 or (dx * fx + dy * fy) / d > 0.4) and (best is None or d < best[0]):
                best = (d, f)
        return best[1] if best else None

    def spear_fish(self):
        """Space with a spear in hand and a fish shadow in front: jab at it."""
        p = self.player
        w = ITEMS.get(p.equipped or "", {})
        if w.get("missile") != "spear":
            return False
        f = self.fish_in_front(w["reach"] + 0.5)
        if f is None:
            return False
        self.swing()
        self.sfx.play("splash", 0.6)
        odds = (0.7 if w.get("fishing") else 0.3) + (0.15 if self.blessed("fish") else 0)
        if random.random() < odds:
            self.fish.remove(f)
            p.add("Raw Fish")
            self.say("Got one! +1 Raw Fish", GOLD)
            self.note("fish_cook", "Cook fish at a campfire, like meat. A Fishing Spear catches far more often.", GOLD)
        else:
            f.dart_t, f.ang = 1.5, f.ang + math.pi
            self.say("Missed - it darts away!" + ("" if w.get("fishing") else " (a Fishing Spear makes it easier)"), GREY)
        return True

    def try_cast(self, water):
        """Space at the water's edge with a Bone Hook and fish about: cast a line."""
        p = self.player
        if not p.count("Bone Hook") or getattr(p, "cast", None):
            return False
        near = [f for f in self.fish if (f.x - p.x) ** 2 + (f.y - p.y) ** 2 < 7 ** 2]
        if not near:
            if water:
                self.note("hook_tip", "No fish close by. Look for dark shadows in the shallows.", GREY)
            return False
        f = min(near, key=lambda f: (f.x - p.x) ** 2 + (f.y - p.y) ** 2)
        p.facing = math.atan2(f.y - p.y, f.x - p.x)
        p.cast = [f.x, f.y, random.uniform(2.0, 4.5) * (0.6 if self.blessed("fish") else 1.0), f]
        p.attack_t, p.action, p.action_asset, p.action_len = 0.0, "throw", p.look_asset("caveman_rock"), 0.33
        p.cooldown = 0.5
        self.sfx.play("plop", 0.7)
        self.say("%s casts the line... keep still." % p.name, WATER_BLUE)
        return True

    def update_cast(self, dt, moving):
        p = self.player
        c = getattr(p, "cast", None)
        if not c:
            return
        if moving:
            p.cast = None
            self.say("Line reeled in.", GREY)
            return
        c[2] -= dt
        if c[2] <= 0:
            p.cast = None
            f = c[3]
            if f in self.fish and random.random() < 0.85:
                self.fish.remove(f)
                p.add("Raw Fish")
                self.sfx.play("splash", 0.7)
                self.say("A bite! %s hauls in a fish. +1 Raw Fish" % p.name, GOLD)
                if random.random() < 0.06:
                    p.take("Bone Hook")
                    self.say("...but the hook snapped off in its mouth.", GREY)
            else:
                self.say("It got away.", GREY)

    # ---------------------------------------------------------------- seasons
    def update_seasons(self):
        d = self.day()
        if not self.seasons_on:
            return
        want = self.season_for_day(d)
        if want != self.season:
            self.set_season(want)
        elif want == "summer" and self.season_for_day(d + 1) == "winter" and self.season_warned != d and self.darkness() > 0.3:
            self.season_warned = d
            self.say_all("The air turns bitter. Winter is coming - get warm clothes, firewood and food stores ready!", SPIRIT)

    def set_season(self, season):
        self.season = season
        winter = season == "winter"
        self.island.paint(winter)
        self.sprites.set_snow(winter)
        self.weather.climate = "winter" if winter else None
        self.weather.now, self.weather.timer = {}, {}
        mm = self.island.minimap(170)
        self.minimaps = [pygame.transform.rotate(mm, -k * 45) for k in range(8)]
        if self.client is not None:
            return
        for pr in self.props:
            if pr.kind == "berry_bush":
                pr.cooldown = 1e9 if winter else random.uniform(0, 40)
        if winter:
            self.weather.force = "snow"
            self.snow_t = 50.0
            self.say_all("Winter! Snow sweeps over the island. The berries are gone - and the big furry beasts come down.", SPIRIT)
            self.start_migration("mammoth" if "mammoth" in self.species else None)
        else:
            self.weather.force = None
            self.say_all("The snow melts away. Spring! The berry bushes bud again.", GREEN_SPRING)

    # ---------------------------------------------------------------- storms: lightning and floods
    def raining_on(self, q):
        b = self.island.biome_at(q.x, q.y)
        return self.weather.at(b, self.is_night()) == "rain"

    def update_storms(self, step):
        if getattr(self, "snow_t", 0) > 0:
            self.snow_t -= step
            if self.snow_t <= 0 and self.weather.force == "snow":
                self.weather.force = None
        living = [q for q in self.players if not q.dead]
        wet = [q for q in living if self.raining_on(q)]
        # floods: the rain keeps on and the lowlands go under
        if wet:
            self.rain_t += step
        else:
            self.rain_t = max(0.0, self.rain_t - step * 2)
        want = min(0.42, max(0.0, (self.rain_t - 45) * 0.004))
        if want > self.flood:
            if self.flood <= 0.08 < want:
                self.say_all("The rain won't stop... the lowlands are flooding! Head for high ground.", WATER_BLUE)
            self.flood = min(want, self.flood + 0.004 * step)
        else:
            self.flood = max(0.0, self.flood - 0.006 * step)
        # lightning
        if not wet:
            return
        self.bolt_t -= step
        if self.bolt_t > 0:
            return
        self.bolt_t = random.uniform(14, 40)
        q = random.choice(wet)
        tall = [pr for pr in self.props_near(q.x, q.y, 24) if pr.kind in ("tree", "pine", "palm", "dead_tree", "coconut_palm") and
                not pr.burning and 6 < math.hypot(pr.x - q.x, pr.y - q.y) < 24]
        if tall and random.random() < 0.75:
            pr = random.choice(tall)
            x, y = pr.x, pr.y
        else:
            ang, r = random.uniform(0, 2 * math.pi), random.uniform(5, 22)
            x, y = q.x + math.cos(ang) * r, q.y + math.sin(ang) * r
        self.lightning(x, y)

    def lightning(self, x, y):
        self.bolts.append({"x": x, "y": y, "t": 0.35, "seed": random.randrange(1 << 20)})
        self.flash_t = 0.3
        self.shake = max(self.shake, 0.4)
        self.sfx.play("thunder", 1.0)
        self.ignite(x, y, 1.4)
        for pr in self.props_near(x, y, 2):
            if pr.kind in ("tree", "pine", "palm", "dead_tree", "coconut_palm", "banana_tree") and math.hypot(pr.x - x, pr.y - y) < 1.5 and not pr.burning:
                self.set_alight(pr)
        src = type("Bolt", (), {"x": x, "y": y, "name": "a bolt of lightning"})()
        for q in self.players:
            if not q.dead and math.hypot(q.x - x, q.y - y) < 2.0:
                with self.as_player(q):
                    self.hurt_player(35, src)
        for a in self.animals[:]:
            if getattr(a, "owner", None) is not None:
                continue                                         # (your own beasts know to duck)
            d = math.hypot(a.x - x, a.y - y)
            if d < 2.0 + a.radius:
                a.health -= 40
                a.flash = 0.2
                if a.health <= 0:
                    self.kill_animal(a)
            elif d < 14 and getattr(a, "owner", None) is None and not getattr(a, "boss", False):
                a.scared, a.fleeing = max(a.scared, 5.0), True
                a.panic_from, a.panic_t = (x, y), 4.0
        self.note_all("lightning", "Lightning! Storms can set trees alight - and it never pays to stand under one.")

    def note_all(self, key, text, color=WARN):
        for q in self.players:
            with self.as_player(q):
                self.note(key, text, color)

    def flooded(self, x, y):
        return self.flood > 0 and 0.0 <= self.island.height(x, y) < self.flood

    # ---------------------------------------------------------------- fire panic
    def update_panic(self):
        if not self.blazes:
            return
        for a in self.animals:
            if getattr(a, "owner", None) is not None or getattr(a, "boss", False) or getattr(a.sp, "rival", False):
                continue
            near = None
            for b in self.blazes:
                d = (b["x"] - a.x) ** 2 + (b["y"] - a.y) ** 2
                if d < 13 ** 2 and (near is None or d < near[0]):
                    near = (d, b)
            if near is None:
                continue
            b = near[1]
            a.panic_from, a.panic_t = (b["x"], b["y"]), 3.0
            a.scared = max(a.scared, 3.0)
            a.fleeing = True
            if not a.sp.carnivore or a.angry <= 0:
                a.angry = 0.0

    # ---------------------------------------------------------------- migrations
    def update_migration(self, step):
        d = self.day()
        if d != self.last_day:
            self.last_day = d
            if d >= 2 and random.random() < 0.6 and self.migration is None:
                self.start_migration()
        m = self.migration
        if m is None:
            return
        m["t"] -= step
        m["herd"] = [a for a in m["herd"] if not a.dead and a in self.animals]
        if not m["herd"] or m["t"] <= 0:
            for a in m["herd"]:
                a.migrate = None
            self.migration = None

    def start_migration(self, spid=None):
        if self.migration is not None:
            return
        kinds = [s for s in MIGRANTS if s in self.species]
        if spid not in self.species:
            spid = random.choice(kinds) if kinds else None
        if spid is None:
            return
        sp = self.species[spid]
        isl = self.island
        c = MAP / 2
        for _try in range(40):                          # shore to shore, through the island's middle
            ang = random.uniform(0, 2 * math.pi)
            ends = []
            for sgn in (1, -1):
                pt = None
                for r in range(int(MAP * 0.48), 10, -2):
                    x, y = c + sgn * math.cos(ang) * r, c + sgn * math.sin(ang) * r
                    if isl.height(x, y) > 0.3 and not isl.hazard_at(x, y):
                        pt = (x, y)
                        break
                ends.append(pt)
            if None in ends:
                continue
            (sx, sy), (tx, ty) = ends
            if math.hypot(tx - sx, ty - sy) < 60 or self.player_dist(sx, sy) < 30:
                continue
            herd = []
            for k in range(random.randint(5, 9)):
                x, y = sx + random.uniform(-4, 4), sy + random.uniform(-4, 4)
                if isl.height(x, y) < 0.2 or self.blocked(x, y, sp.radius):
                    continue
                a = Animal(sp, x, y, herd, calf=(k > 3 and random.random() < 0.3 and spid in TAME_CALVES))
                a.max_health = a.health = a.health * self.diff["beast"]
                self.apply_quirk_to_animal(a)
                off = random.uniform(-3, 3)
                a.migrate = (tx - math.sin(ang) * off, ty + math.cos(ang) * off)
                herd.append(a)
            if len(herd) < 3:
                continue
            self.animals.extend(herd)
            self.migration = {"sp": sp.name, "herd": herd, "path": (sx, sy, tx, ty), "t": 420.0}
            self.say_all("A herd of %s is migrating across the island! Their route is on the map - set your traps."
                         % sp.name.split(" (")[0], GOLD)
            self.sfx.play(sp.sounds[0], 0.9)
            return

    def end_migration(self, a):
        for m in a.herd:
            m.migrate = None

    def migrate_update(self, a, dt):
        if a.hit_t > 0 or a.angry > 0 or a.scared > 0 or a.fleeing or a.stuck_pit is not None or a.attack_t >= 0:
            return False                                 # startled: the normal AI runs (or fights) - then on it goes
        tx, ty = a.migrate
        d = math.hypot(tx - a.x, ty - a.y)
        if d < 3:
            if self.player_dist(a.x, a.y) > 35:
                a.dead = True
                if a in self.animals:
                    self.animals.remove(a)
                return True
            a.migrate = None
            return False
        speed = a.sp.speed * 0.55
        vx, vy = (tx - a.x) / d * speed, (ty - a.y) / d * speed
        vx, vy = a.steer(self, vx, vy, dt, 5.0)
        if vx or vy:
            diff = (math.atan2(vy, vx) - a.facing + math.pi) % (2 * math.pi) - math.pi
            a.facing += max(-4 * dt, min(4 * dt, diff))
        a.move(self, vx, vy, dt)
        a.anim = "walk"
        a.anim_t += dt * 0.55
        return True

    # ---------------------------------------------------------------- nests, eggs and hatchlings
    def take_egg(self, pr):
        p = self.player
        if pr.eggs <= 0:
            self.say("An empty nest.", GREY)
            return
        item = EGG_LAYERS[pr.species]
        self.swing()
        pr.eggs -= 1
        if pr.eggs <= 0:
            pr.cooldown = 1e9
        p.add(item)
        self.sfx.play("pickup", 0.7)
        sp = self.species.get(pr.species)
        name = sp.name.split(" (")[0] if sp else "dinosaur"
        self.say("You snatch a %s! Eat it - or warm it by a campfire to hatch it." % item, GOLD)
        parents = [a for a in self.animals if a.sp.id == pr.species and not a.calf and
                   getattr(a, "owner", None) is None and math.hypot(a.x - pr.x, a.y - pr.y) < 40]
        if parents:
            self.say("The %s parents shriek - they're coming for their egg!" % name, RED)
            self.sfx.play(parents[0].sp.sounds[0], 1.0, (pr.x, pr.y), self)
            for a in parents:
                a.egg_grudge = (p, item, self.time + 150)
                a.angry = max(a.angry, 12)
                a.fleeing = False
                a.scared = 0.0
                a.migrate = None

    def update_egg_grudges(self):
        """Parents track whoever has their egg (for a while)."""
        for a in self.animals:
            g = getattr(a, "egg_grudge", None)
            if g is None:
                continue
            q, item, until = g
            if self.time > until or q.dead or q not in self.players or not q.count(item):
                a.egg_grudge = None
                continue
            if math.hypot(q.x - a.x, q.y - a.y) < 60:
                a.angry = max(a.angry, 4)
                a.scared = 0.0
                a.fleeing = False

    def warm_egg(self, fire):
        """At a campfire with an egg and nothing to cook: set it in the warm ashes to hatch."""
        p = self.player
        egg = next((i for i in EGG_LAYERS.values() if p.count(i)), None)
        if egg is None:
            return False
        spot = None
        for k in range(8):
            a = k * math.pi / 4 + p.facing + math.pi
            x, y = fire.x + math.cos(a) * 1.2, fire.y + math.sin(a) * 1.2
            if not self.blocked(x, y, 0.3):
                spot = (x, y)
                break
        if spot is None:
            self.say("No room by the fire for the egg.", GREY)
            return True
        p.take(egg)
        h = self.add_prop(Prop("hatchery", *spot))
        h.species = ITEMS[egg]["egg"]
        h.owner = p
        h.hatch = 75.0
        self.say("You nestle the %s in the warm ashes. Keep the fire going..." % egg, GOLD)
        return True

    def update_hatcheries(self, dt):
        for h in list(self.props_of("hatchery")):
            fire = self.nearest_fire(h.x, h.y, 4)
            if fire is None or fire[2] > 3.0:
                continue                                 # gone cold: it waits
            h.hatch -= dt
            if h.hatch <= 0:
                sp = self.species.get(h.species)
                self.remove_prop(h)
                if sp is None:
                    continue
                owner = h.owner if h.owner in self.players else next((q for q in self.players if not q.dead), None)
                if owner is None:
                    continue
                a = Animal(sp, h.x, h.y, None, calf=True)
                a.max_health = a.health = a.health * self.diff["beast"]
                self.animals.append(a)
                with self.as_player(owner):
                    self.sfx.play("chirp", 0.9, (h.x, h.y), self)
                    self.tame(a, owner)
                    self.say_all("Crack! A baby %s hatches and imprints on %s." % (sp.name.split(" (")[0], owner.name), GOLD)
                    if sp.id in RIDE_H:
                        self.say("When it's grown, press Space beside it to ride it!", GOLD)

    def feed_calf(self, a):
        """Fruit selected, Space at a mammoth or triceratops calf: win it over."""
        p = self.player
        fruit = p.food
        p.take(fruit)
        self.swing()
        self.sfx.play("eat", 0.6, (a.x, a.y), self)
        a.trust = getattr(a, "trust", 0) + (2 if fruit == "Red Fruit" else 1)
        a.scared = 0.0
        a.fleeing = False
        if p.food is None:
            p.food = self.next_food()
        if a.trust >= 4:
            self.tame(a, p)
            self.say("It will grow up big and strong - then press Space beside it to climb on and ride!", GOLD)
        else:
            self.say("The young %s munches the %s and nuzzles you... (trust %d/4)" %
                     (a.sp.name.split(" (")[0].lower(), fruit.lower(), min(4, a.trust)), GOLD)

    def grow_pet(self, a, dt):
        if not a.calf:
            return
        a.grow = getattr(a, "grow", 0.0) + dt / (DAY_LENGTH * GROW_DAYS)
        adult = getattr(a, "adult_scale", None)
        if adult is None:
            adult = a.adult_scale = self.quirk_scale() if self.quirk in ("tiny", "giant") else 1.0
        g = min(1.0, a.grow)
        frac = a.health / max(1.0, a.max_health)
        # it grows in eight steps, not a hair every frame: each new size needs its whole set of sprites loaded
        a.scale = adult * (0.55 + 0.45 * int(g * 8) / 8)
        a.radius = a.sp.radius * a.scale
        a.shadow = a.sp.radius * 1.1 * a.scale
        a.max_health = a.sp.health * self.diff["beast"] * (0.3 + 0.7 * g)
        a.health = frac * a.max_health
        if g >= 1.0:
            a.calf = False
            a.big = a.sp.size in ("large", "huge")
            name = getattr(a, "tame_name", "Your pet")
            a.title = "%s the %s" % (name, a.sp.name.split(" (")[0].lower())
            with self.as_player(a.owner):
                self.say_all("%s is fully grown!%s" % (name, " Press Space beside it to ride." if a.sp.id in RIDE_H else ""), GOLD)

    def pet_title(self, a, name):
        if getattr(a.sp, "rival", False):
            return "%s of your tribe" % name
        kind = "wolf" if a.sp.id == "direwolf" else a.sp.name.split(" (")[0].lower()
        return "%s the %s%s" % (name, "baby " if a.calf else "", kind)

    # ---------------------------------------------------------------- riding
    def mount(self, a):
        p = self.player
        p.riding = a
        a.rider = p
        a.ally_target = None
        p.radius = min(0.7, a.radius * 0.6)
        p.x, p.y = a.x, a.y
        self.sfx.play(a.sp.sounds[0], 0.8, (a.x, a.y), self)
        self.say("%s climbs onto %s! Space: attack (or hop off). Logs weigh nothing up here." % (p.name, a.tame_name), GOLD)

    def dismount(self, p=None):
        p = p or self.player
        a = getattr(p, "riding", None)
        p.riding = None
        p.__dict__.pop("radius", None)
        if a is not None:
            a.rider = None
            x, y = self.free_spot_near(a.x + math.cos(p.facing + 1.6) * (a.radius + 0.6),
                                       a.y + math.sin(p.facing + 1.6) * (a.radius + 0.6))
            p.x, p.y = x, y

    def ride_attack(self):
        p = self.player
        a = p.riding
        fx, fy = math.cos(p.facing), math.sin(p.facing)
        tail = a.tail_reach()                       # a stegosaurus / ankylosaur swings its tail: all round, more reach
        best = None
        for r in self.animals:
            if r is a or getattr(r, "owner", None) is not None or self.rival_peaceful(r):
                continue
            dx, dy = r.x - p.x, r.y - p.y
            d = math.hypot(dx, dy)
            if tail is not None:
                if d < tail + r.radius + 0.3 and (best is None or d < best[0]):
                    best = (d, r)
                continue
            if d < a.radius + r.radius + 1.4 and (d < 0.5 or (dx * fx + dy * fy) / d > 0.2):
                if best is None or d < best[0]:
                    best = (d, r)
        if best is None:
            return False
        a.attack_t, a.hit_done = 0.0, True
        a.facing = p.facing
        p.cooldown = max(0.6, a.sp.rate * 0.6)
        self.sfx.play(a.sp.sounds[0], 0.7, (a.x, a.y), self)
        self.hurt_animal(best[1], a.sp.attack * 0.9 * a.power, heavy=True)
        return True

    def ride_update(self, a, dt):
        p = a.rider
        if p not in self.players or p.dead or getattr(p, "riding", None) is not a:
            a.rider = None
            return False
        a.x, a.y, a.facing = p.x, p.y, p.facing
        if a.attack_t >= 0:
            a.attack_t += dt
            if a.attack_t >= a.attack_len:
                a.attack_t = -1
        moving = getattr(p, "ride_moving", False)          # (the rider's own anim is "idle": sitting on its back)
        a.anim = "walk" if moving else "idle"
        if moving:
            a.anim_t += dt * p.cur_speed / max(1.5, a.sp.speed * 0.7)     # legs keep pace, as for wild animals
            for r in self.animals[:]:                          # trample anything smaller underfoot
                if r is a or getattr(r, "owner", None) is not None or r.sp.flying or self.rival_peaceful(r):
                    continue
                if SIZE_RANK[r.sp.size] >= SIZE_RANK[a.sp.size]:
                    continue
                if (r.x - a.x) ** 2 + (r.y - a.y) ** 2 < (a.radius + r.radius + 0.2) ** 2:
                    last = getattr(r, "trampled", -9)
                    if self.time - last > 1.0:
                        r.trampled = self.time
                        with self.as_player(p):
                            self.hurt_animal(r, a.sp.attack * 0.5 * a.power, heavy=True)
                        if r in self.animals:
                            ang = math.atan2(r.y - a.y, r.x - a.x)
                            r.move(self, math.cos(ang) * 8, math.sin(ang) * 8, 0.15)
        a.health = min(a.max_health, a.health + 0.3 * dt)
        return True

    # ---------------------------------------------------------------- the sling turret
    def load_turret(self, pr):
        p = self.player
        pr.ammo = getattr(pr, "ammo", [])
        room = 12 - len(pr.ammo)
        n = 0
        for r in ROCK_ORDER:
            while room > 0 and p.count(r) and not (p.equipped == r and p.count(r) == 1):
                p.take(r)
                pr.ammo.append(r)
                room -= 1
                n += 1
        if n:
            self.swing()
            self.sfx.play("clatter", 0.6)
            self.say("Loaded %d rock%s into the sling turret (%d/12). It slings them at predators." %
                     (n, "s" if n > 1 else "", len(pr.ammo)), GOLD)
        elif room <= 0:
            self.say("The sling turret is fully loaded (12/12).", GREY)
        else:
            self.say("Sling turret: %d/12 rocks. Bring rocks to load it." % len(pr.ammo), GREY)

    def update_turrets(self, dt):
        for pr in list(self.props_of("sling_turret")):
            pr.shoot_t = getattr(pr, "shoot_t", 0.0) - dt
            pr.state_flag = "shoot" if pr.shoot_t > 0 else ""
            pr.shoot_cd = getattr(pr, "shoot_cd", 0.0) - dt
            ammo = getattr(pr, "ammo", [])
            if pr.shoot_cd > 0 or not ammo:
                continue
            pr.shoot_cd = 0.3
            best = None
            for a in self.animals:
                if getattr(a, "owner", None) is not None or a.dead or getattr(a.sp, "rival", False) and self.rival_peaceful(a):
                    continue
                threat = (a.sp.carnivore and not a.calf) or a.angry > 0
                if not threat:
                    continue
                d = math.hypot(a.x - pr.x, a.y - pr.y)
                if d < 14 and (best is None or d < best[0]):
                    best = (d, a)
            if best is None:
                continue
            d, a = best
            speed = 26.0
            tx, ty = a.x, a.y
            for _ in range(3):                                     # lead the target: where it'll be when the stone gets there
                t = math.hypot(tx - pr.x, ty - pr.y) / speed
                tx, ty = a.x + a.vx * t, a.y + a.vy * t
            ang = math.atan2(ty - pr.y, tx - pr.x)
            item = ammo.pop()
            pr.facing = ang
            ox, oy = pr.x + math.cos(ang) * 0.8, pr.y + math.sin(ang) * 0.8    # leaves the sling clear of the frame
            pj = Projectile(item, ox, oy, self.island.ground(pr.x, pr.y) + 1.6, ang, math.hypot(tx - ox, ty - oy),
                            speed, 16, "rock")
            pj.hit_r = 0.85                                        # a slung stone is hard to dodge
            t = max(0.05, math.hypot(tx - ox, ty - oy) / speed)   # arc onto its body, uphill or down
            aim_z = self.island.ground(tx, ty) + min(0.9, a.radius * 1.2) + (a.alt if a.sp.flying else 0.0)
            pj.vz = (aim_z - pj.alt + 0.5 * 14.0 * t * t) / t
            builder = getattr(pr, "owner", None)
            pj.owner = builder if builder in self.players else None
            self.projectiles.append(pj)
            pr.shoot_t = 0.3
            pr.shoot_cd = 1.3
            self.sfx.play("throw", 0.7, (pr.x, pr.y), self)

    # ---------------------------------------------------------------- tribe members
    def recruit(self, r):
        """Space at a stranded caveman, or at one of a friendly rival tribe: they join yours."""
        p = self.player
        camp = self.rival_camp
        if getattr(r, "stranded", False):
            r.stranded = False
            name = r.tame_name
            r.loot = []
            self.toughen(r)
            self.tame(r, p, name)
            self.say_all("%s joins the tribe! They'll fight beside %s and fetch things lying about." % (name, p.name), GOLD)
            self.sfx.play("grunt_win", 0.9)
            return True
        if camp is not None and r in camp["members"] and not camp["hostile"]:
            if camp["friendly"] >= 3 and len(camp["members"]) > 1:
                camp["members"].remove(r)
                name = (getattr(r, "title", "") or random.choice(TRIBE_NAMES)).split(" ")[0]
                self.toughen(r)
                self.tame(r, p, name)
                self.say_all("%s leaves the other tribe to join yours!" % name, GOLD)
                self.sfx.play("grunt_win", 0.9)
                return True
            if camp["friendly"] >= 1:
                self.note("recruit_tip", "Keep trading at their totem - good friends might join your tribe.", GREY)
        return False

    def toughen(self, r):
        """A caveman joining the tribe: as hardy as one of you, and swings a proper club."""
        r.max_health = r.health = 110.0
        r.power = 2.4

    def helper_update(self, a, dt):
        """A tribe member with nothing to fight fetches things lying near their human."""
        owner = a.owner
        if owner not in self.players or owner.dead or a.ally_target is not None or a.attack_t >= 0:
            a.fetch = None
            return False
        carry = getattr(a, "carry", None)
        if carry:
            tx, ty = owner.x, owner.y
            if math.hypot(tx - a.x, ty - a.y) < 1.8:
                n = getattr(a, "carry_n", 1)
                owner.add(carry, n)
                with self.as_player(owner):
                    self.say("%s hands you %s." % (a.tame_name, "a %s" % carry if n == 1 else "%d %ss" % (n, carry)), GOLD)
                self.sfx.play("pickup", 0.5, (a.x, a.y), self)
                a.carry = None
                return False
        else:
            f = getattr(a, "fetch", None)
            if f is not None and f not in self.pickups:
                f = a.fetch = None
            a.fetch_think = getattr(a, "fetch_think", 0.0) - dt
            if f is None and a.fetch_think <= 0:
                a.fetch_think = 3.0
                opts = [k for k in self.pickups if k.delay <= 0 and not getattr(k, "lure", False) and
                        k.item not in ("Big Log", "Banana Peel") and math.hypot(k.x - owner.x, k.y - owner.y) < 9 and
                        math.hypot(k.x - owner.x, k.y - owner.y) > 1.5]
                if opts:
                    f = a.fetch = min(opts, key=lambda k: (k.x - a.x) ** 2 + (k.y - a.y) ** 2)
            if f is None:
                return False
            tx, ty = f.x, f.y
            if math.hypot(tx - a.x, ty - a.y) < 0.8:
                self.pickups.remove(f)
                a.carry, a.carry_n, a.fetch = f.item, getattr(f, "count", 1), None
                return True
        vx, vy = a.walk_to(self, tx, ty, a.sp.speed * 0.9, dt)
        a.facing = math.atan2(vy, vx) if (vx or vy) else a.facing
        a.anim = "walk"
        a.anim_t += dt
        return True

    def stranded_update(self, a, dt):
        living = [q for q in self.players if not q.dead]
        a.anim = "idle"
        if not living:
            return
        q = min(living, key=lambda q: (q.x - a.x) ** 2 + (q.y - a.y) ** 2)
        d = math.hypot(q.x - a.x, q.y - a.y)
        if d < 14:
            a.facing = math.atan2(q.y - a.y, q.x - a.x)
            if not getattr(a, "hailed", False):
                a.hailed = True
                self.sfx.play("grunt_attack", 0.8, (a.x, a.y), self)
                with self.as_player(q):
                    self.say("A stranded caveman waves frantically at you! (Space to talk)", GOLD)

    # ---------------------------------------------------------------- the spirit totem
    def make_quest(self):
        present = {a.sp.id for a in self.animals if not getattr(a.sp, "rival", False) and getattr(a, "owner", None) is None}
        opts = []
        for spid, n in (("raptor", 3), ("direwolf", 3), ("boar", 3), ("hyena", 3), ("smilodon", 2), ("cavebear", 1),
                        ("mammoth", 1), ("trike", 1), ("rhino", 1), ("elk", 2), ("megalania", 1), ("dilo", 2), ("bat", 4)):
            if spid in present:
                opts.append({"kind": "kill", "sp": spid, "n": n, "base": self.kill_count.get(spid, 0)})
        bring = [("Raw Fish", 4), ("Clay Pot", 1), ("Smoked Meat", 3), ("Dry Grass", 10)]
        if "mammoth" in present:
            bring.append(("Tusk", 2))
        if "dodo" in present:
            bring.append(("Colorful Feather", 3))
        if present & {"galli", "ptera"}:
            bring.append(("Long Feather", 4))
        if present & {"cavebear", "utah"}:
            bring.append(("Big Claw", 2))
        if self.props_of("copper_ore"):
            bring.append(("Copper Ore", 3))
        if self.props_of("nest"):
            bring.append(("egg", 1))
        for item, n in bring:
            opts.append({"kind": "bring", "item": item, "n": n})
        boss = getattr(self, "boss", None)
        if boss is not None and not boss.dead:
            opts += [{"kind": "boss"}] * 2
        return random.choice(opts) if opts else {"kind": "bring", "item": "Dry Grass", "n": 10}

    def quest_text(self, q=None):
        q = q or self.quest
        if q is None:
            return ""
        if q["kind"] == "kill":
            sp = self.species_for(q["sp"])
            got = min(q["n"], self.kill_count.get(q["sp"], 0) - q["base"])
            return "Slay %d %s (%d/%d)" % (q["n"], sp.name.split(" (")[0] if sp else q["sp"], got, q["n"])
        if q["kind"] == "boss":
            return "Defeat %s" % getattr(self.boss, "title", "the island's great beast")
        if q["item"] == "egg":
            return "Bring a dinosaur egg"
        return "Bring %d %s" % (q["n"], q["item"])

    def quest_met(self):
        q = self.quest
        p = self.player
        if q["kind"] == "kill":
            return self.kill_count.get(q["sp"], 0) - q["base"] >= q["n"]
        if q["kind"] == "boss":
            boss = getattr(self, "boss", None)
            return boss is None or boss.dead
        if q["item"] == "egg":
            return any(p.count(i) for i in EGG_LAYERS.values())
        return p.count(q["item"]) >= q["n"]

    def spirit_totem(self, pr):
        p = self.player
        if self.quest_done:
            self.say("The spirit totem is silent. Its blessing is with the tribe.", GREY)
            return
        if self.quest is None:
            self.quest = self.make_quest()
            self.sfx.play("howl", 0.6)
            self.say_all("The spirit totem whispers: \"%s... and the spirits will bless your tribe forever.\"" %
                         self.quest_text(), SPIRIT)
            return
        if not self.quest_met():
            self.say("The spirits wait: %s." % self.quest_text(), SPIRIT)
            return
        q = self.quest
        if q["kind"] == "bring":
            if q["item"] == "egg":
                p.take(next(i for i in EGG_LAYERS.values() if p.count(i)))
            else:
                p.take(q["item"], q["n"])
        left = [b for b in BLESSINGS if b not in self.blessings]
        self.quest_done = True
        self.swing()
        self.sfx.play("grunt_win", 1.0)
        if not left:
            p.add("Bone Plate Armor")
            self.say_all("The spirits are pleased - but have nothing more to give. They leave Bone Plate Armor.", SPIRIT)
            return
        b = random.choice(left)
        self.blessings.add(b)
        self.shake = 0.5
        self.say_all("The totem glows! The %s blesses the tribe: %s. (It lasts on every island.)" % BLESSINGS[b], SPIRIT)

    # ---------------------------------------------------------------- caves
    def read_painting(self, pr):
        if getattr(pr, "read", False):
            self.say("Old paintings of beasts and hunters, long faded.", GREY)
            return
        pr.read = True
        kinds = [s for s in self.species if s not in self.painted and not s.startswith("rival_")]
        learn = random.sample(kinds, min(2, len(kinds)))
        self.painted |= set(learn)
        names = [self.species[s].name.split(" (")[0] for s in learn]
        self.swing()
        self.sfx.play("craft", 0.6)
        if names:
            self.say_all("Ancient paintings of the %s hunt! The old ones' wisdom joins the tribe's paintings (+%d%% damage)."
                         % (" and ".join(names), 3 * min(10, len(self.painted))), SPIRIT)
        else:
            self.say_all("Ancient paintings... the tribe already knows every beast shown here.", GREY)

    # ================================================================ hooks into the main game
    def feature_interact(self, pr):
        """True if this prop is one of ours (handled here)."""
        kind = pr.kind
        if kind == "nest":
            self.take_egg(pr)
        elif kind == "hatchery":
            self.say("An egg warming by the fire. It hatches in about %d s." % max(1, getattr(pr, "hatch", 0)), GREY)
        elif kind == "sling_turret":
            self.load_turret(pr)
        elif kind == "spirit_totem":
            self.spirit_totem(pr)
        elif kind == "old_painting":
            self.read_painting(pr)
        elif kind == "cave_wall":
            self.say("Solid cave rock - far too big to break. Find the way in.", GREY)
        elif kind == "berry_bush" and self.season == "winter":
            self.say("Bare branches - no berries in winter.", GREY)
        elif kind in ("campfire", "smelter"):
            p = self.player
            fish = p.count("Raw Fish")
            if fish:
                meat = p.count("Raw Meat")
                if meat:
                    p.take("Raw Meat", meat)
                    p.add("Cooked Meat", meat)
                p.take("Raw Fish", fish)
                p.add("Cooked Fish", fish)
                self.say("Cooked %d fish%s. Smells good!" % (fish, " and %d meat" % meat if meat else ""), GOLD)
                self.sfx.play("sizzle", 0.8)
                return True
            if not p.count("Raw Meat") and kind == "campfire" and self.warm_egg(pr):
                return True
            return False
        else:
            return False
        return True

    def feature_action(self):
        """Called first when Space is pressed. True if it was used up here."""
        p = self.player
        if p.cooldown > 0 or p.attack_t >= 0:
            return False
        # stuck in quicksand: struggle
        if getattr(p, "sink", 0) > 0 and self.island.quick_at(p.x, p.y):
            p.sink = max(0.0, p.sink - 0.07)
            ox, oy = p.x, p.y
            p.move(self, math.cos(p.facing) * 4, math.sin(p.facing) * 4, 0.1)
            p.cooldown = 0.12
            self.spend(4)
            self.sfx.play("rustle", 0.5)
            if p.x == ox and p.y == oy:
                p.facing += 0.6
            return True
        # a tribemate sinking right beside you: haul them out
        for q in self.players:
            if q is not p and not q.dead and getattr(q, "sink", 0) > 0.05 and math.hypot(q.x - p.x, q.y - p.y) < 1.8:
                q.sink = 0.0
                q.x, q.y = self.free_spot_near(p.x, p.y)
                self.swing()
                self.say_all("%s hauls %s out of the quicksand!" % (p.name, q.name), GOLD)
                return True
        if getattr(p, "riding", None) is not None:
            if not self.ride_attack():
                self.dismount()
                self.say("%s hops down." % p.name, GREY)
            return True
        fx, fy = math.cos(p.facing), math.sin(p.facing)
        for a in self.animals:
            dx, dy = a.x - p.x, a.y - p.y
            d = math.hypot(dx, dy)
            if d > a.radius + 1.6 or (d > 0.6 and (dx * fx + dy * fy) / d < 0.3):
                continue
            if getattr(a, "owner", None) is p and a.sp.id in RIDE_H and not a.calf:
                if self.handy_here(p, fx, fy, d):
                    continue                                   # pick up / cook first; ride when that's done
                self.mount(a)
                return True
            if (a.calf and a.sp.id in TAME_CALVES and getattr(a, "owner", None) is None and p.food in LURE_FRUIT
                    and p.count(p.food)):
                self.feed_calf(a)
                return True
        return self.spear_fish()

    def handy_here(self, p, fx, fy, pet_d):
        """Something within reach that Space should use before climbing onto a pet: an item at your feet, or a
        fire, rack or other prop in front of you that's nearer than the pet."""
        if any(math.hypot(it.x - p.x, it.y - p.y) < 1.3 for it in self.pickups):
            return True
        for pr in self.props_near(p.x, p.y, 3):
            dx, dy = pr.x - p.x, pr.y - p.y
            d = math.hypot(dx, dy)
            if d <= pr.reach + 0.3 and d < pet_d and (d < 0.6 or (dx * fx + dy * fy) / d > 0.35):
                return True
        return False

    def feature_ground_action(self, water):
        """Space at nothing in particular (after drinking was considered): fishing line, digging clay."""
        p = self.player
        if water and self.try_cast(water):
            return True
        b = self.island.biome_at(p.x, p.y)
        if (water == "fresh" and b in (SAND, GRASS, JUNGLE, RAINFOREST, OASIS, PINES)) or                 (water == "salt" and b in (GRASS, JUNGLE, RAINFOREST, OASIS)):          # muddy banks
            p.attack_t, p.action, p.action_asset, p.action_len = 0.0, "attack", None, None
            p.cooldown = 0.9
            p.add("Clay")
            self.spend(5)
            self.sfx.play("rustle", 0.6)
            self.say("You dig a lump of clay from the bank. +1 Clay", GOLD)
            self.note("clay_tip", "Clay Pots are fired in a smelter (Pottery, C): they carry water, cook stew and keep meat fresh.",
                      GOLD)
            return True
        return False

    def feature_speed(self, p, sp, moving, dt):
        """Adjust the current player's walking speed (and do the per-player ground effects)."""
        mount = getattr(p, "riding", None)
        if mount is not None:
            if mount.dead or mount not in self.animals:
                self.dismount(p)
            else:
                p.running = False                                  # the mount does the running
                k = 1.35 if p.inp[2] else 1.0
                return max(mount.sp.speed * 1.15, 4.6) * k * (0.5 if mount.sticky_t > 0 else 1.0)
        if self.blessed("wolf"):
            sp *= 1.08
        if self.blessed("fish") and self.island.height(p.x, p.y) < 0:
            sp /= 0.55
        if self.flooded(p.x, p.y) and p.alt <= 0:
            sp *= 0.6
            p.wet = min(1.0, p.wet + dt * 0.3)
            if moving:
                self.note("flood", "Wading through floodwater: slow going (and soaking).", WATER_BLUE)
        self.update_cast(dt, moving)
        # quicksand
        if self.island.quick_at(p.x, p.y) and p.alt <= 0 and p.air is None:
            if getattr(p, "sink", 0) <= 0:
                self.say("QUICKSAND! %s is sinking - mash Space to struggle out!" % p.name, RED)
                self.sfx.play("grunt_hurt", 0.7)
                if len(self.players) > 1:
                    self.say_all("%s is stuck in quicksand - get close and press Space to pull them out!" % p.name, WARN)
            p.sink = getattr(p, "sink", 0.0) + dt / 24.0
            if p.sink >= 1.0:
                p.sink = 0.0
                p.health = 0.0
                self.blame("quicksand")
                self.die()
                return 0.0
            return sp * 0.15
        if getattr(p, "sink", 0) > 0:
            p.sink = max(0.0, p.sink - dt * 0.8)
        return sp

    def feature_pre_update(self, a, dt):
        """First thing in an animal's update. True = fully handled here."""
        if getattr(a, "panic_t", 0) > 0:
            a.panic_t -= dt
        if getattr(a, "rider", None) is not None and self.ride_update(a, dt):
            return True
        if getattr(a, "owner", None) is not None:
            self.grow_pet(a, dt)
            if getattr(a.sp, "rival", False) and getattr(a, "called_t", 0) <= 0 and self.helper_update(a, dt):
                return True
            return False
        if getattr(a, "stranded", False):
            self.stranded_update(a, dt)
            return True
        if getattr(a, "migrate", None) is not None:
            return self.migrate_update(a, dt)
        return False

    def feature_kill(self, sp):
        self.kill_count[sp.id] = self.kill_count.get(sp.id, 0) + 1

    def prop_flag(self, q):
        """A prop's look for net guests."""
        if q.rack:
            return "full"
        return q.state_flag if q.kind == "sling_turret" else ""

    # ================================================================ network (guests)
    def feature_snap(self, pl):
        near = lambda x, y: abs(x - pl.x) < 40 and abs(y - pl.y) < 40
        return {"ss": self.season, "fl": round(self.flood, 3), "ft": round(self.flash_t, 2),
                "bo": [[round(b["x"], 2), round(b["y"], 2), round(b["t"], 2), b["seed"]] for b in self.bolts],
                "fi": [[round(f.x, 2), round(f.y, 2), round(f.ang, 2), round(f.size, 2)] for f in self.fish if near(f.x, f.y)],
                "rd": {q.slot: round(self.ride_lift(q), 2) for q in self.players if getattr(q, "riding", None)},
                "sk": {q.slot: round(q.sink, 2) for q in self.players if getattr(q, "sink", 0) > 0},
                "ca": {q.slot: [round(q.cast[0], 2), round(q.cast[1], 2)] for q in self.players if getattr(q, "cast", None)},
                "qt": "" if self.quest is None or self.quest_done else self.quest_text(),
                "bl": sorted(self.blessings),
                "mg": list(self.migration["path"]) if self.migration else None}

    def apply_feature_snap(self, d):
        self.net_feat = d
        if d.get("ss", self.season) != self.season:
            self.set_season(d["ss"])
        self.flood = d.get("fl", 0.0)
        self.flash_t = max(self.flash_t, d.get("ft", 0.0))
        self.bolts = [{"x": x, "y": y, "t": t, "seed": s} for x, y, t, s in d.get("bo", [])]
        self.fish = []
        for x, y, ang, size in d.get("fi", []):
            f = Fish(x, y)
            f.ang, f.size = ang, size
            self.fish.append(f)
        rd, sk, ca = d.get("rd", {}), d.get("sk", {}), d.get("ca", {})
        for q in self.players:
            q.net_ride = float(rd.get(q.slot, rd.get(str(q.slot), 0.0)))
            q.sink = float(sk.get(q.slot, sk.get(str(q.slot), 0.0)))
            c = ca.get(q.slot, ca.get(str(q.slot)))
            q.cast = [c[0], c[1], 1.0, None] if c else None

    # ================================================================ drawing
    def fish_img(self, step):
        img = self.fish_imgs.get(step)
        if img is None:
            ppu = self.cam.ppu
            w, h = int(ppu * 0.9), int(ppu * 0.36)
            s = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.ellipse(s, (10, 30, 40, 110), (w * 0.22, h * 0.15, w * 0.62, h * 0.7))
            pygame.draw.polygon(s, (10, 30, 40, 100), [(w * 0.25, h * 0.5), (0, h * 0.05), (0, h * 0.95)])
            img = pygame.transform.rotate(s, -step * 360 / 16)
            img = pygame.transform.scale(img, (img.get_width(), max(1, int(img.get_height() * 0.72))))
            self.fish_imgs[step] = img
        return img

    def draw_fish(self):
        cam, scr = self.cam, self.screen
        p = self.player
        for f in self.fish:
            if abs(f.x - p.x) > 30 or abs(f.y - p.y) > 30:
                continue
            sx, sy = cam.to_screen(f.x, f.y, 0.0)
            ang = f.ang + cam.angle
            step = int(round(ang / (2 * math.pi) * 16)) % 16
            img = self.fish_img(step)
            if f.size != 1.0:
                img = pygame.transform.scale(img, (int(img.get_width() * f.size), int(img.get_height() * f.size)))
            scr.blit(img, (sx - img.get_width() / 2, sy - img.get_height() / 2))
        for q in self.players:                                   # fishing lines
            c = getattr(q, "cast", None)
            if not c or q.dead:
                continue
            hx, hy = cam.to_screen(q.x, q.y, self.island.ground(q.x, q.y) + 1.5)
            bx, by = cam.to_screen(c[0], c[1], 0.0)
            z = self.render_scale()
            bob = 2 * z * math.sin(self.time * 6)
            pygame.draw.line(scr, (220, 220, 200), (hx + 10 * z, hy), (bx, by + bob), 1)
            pygame.draw.circle(scr, (220, 60, 40), (bx, by + bob), self.px(3))
            pygame.draw.circle(scr, (240, 240, 230), (bx, by + bob - 2 * z), self.px(2))

    def draw_flood(self):
        if self.flood <= 0.01:
            return
        isl, cam, p = self.island, self.cam, self.player
        if self.flood_tiles is None or abs(self.flood - self.flood_drawn) > 0.015:
            self.flood_drawn = self.flood
            self.flood_tiles = np.argwhere((isl.tile_h >= 0.0) & (isl.tile_h < self.flood))
        if not len(self.flood_tiles):
            return
        t = self.flood_tiles
        sel = t[(np.abs(t[:, 0] + 0.5 - p.x) < 26) & (np.abs(t[:, 1] + 0.5 - p.y) < 26)]
        if not len(sel):
            return
        # project every corner at once and draw flat water quads
        from .config import SIN_E
        c, s_, ppu = cam.c, cam.s, cam.ppu
        zoff = (self.flood - cam.fz) * ppu * COS_E
        I = sel[:, 0][:, None] + np.array([0, 1, 1, 0])
        J = sel[:, 1][:, None] + np.array([0, 0, 1, 1])
        dx, dy = I - cam.fx, J - cam.fy
        SX = self.cam.w / 2 + (dx * c - dy * s_) * ppu
        SY = self.cam.h / 2 + (dx * s_ + dy * c) * ppu * SIN_E - zoff
        poly = pygame.draw.polygon
        scr = self.screen
        cols = ((96, 170, 178), (90, 164, 174))               # muddy floodwater, faintly rippled
        for k, (xs, ys) in enumerate(zip(SX.tolist(), SY.tolist())):
            if -40 < xs[0] < self.cam.w + 40 and -40 < ys[0] < self.cam.h + 40:
                poly(scr, cols[k & 1], list(zip(xs, ys)))

    def draw_bolts(self):
        scr, cam = self.screen, self.cam
        for b in self.bolts:
            sx, sy = cam.to_screen(b["x"], b["y"], self.island.ground(b["x"], b["y"]))
            rng = random.Random(b["seed"])
            z = self.render_scale()
            pts = [(sx + rng.uniform(-60, 60) * z, sy - self.cam.h)]
            for k in range(1, 9):
                fy = sy - self.cam.h * (1 - k / 8)
                pts.append((sx + rng.uniform(-28, 28) * z * (1 - k / 9), fy))
            pts[-1] = (sx, sy)
            a = max(0.0, min(1.0, b["t"] / 0.35))
            pygame.draw.lines(scr, (200, 200, 255), False, pts, self.px(7))
            pygame.draw.lines(scr, (255, 255, 240), False, pts, self.px(3))
            pygame.draw.circle(scr, (255, 250, 220), (sx, sy), self.px(14 * a) + self.px(2))
        if self.flash_t > 0:
            ov = pygame.Surface((self.cam.w, self.cam.h))
            ov.fill((255, 255, 255))
            ov.set_alpha(int(150 * min(1.0, self.flash_t / 0.3)))
            scr.blit(ov, (0, 0))

    def draw_sinking(self, e, fr, sx, sy):
        """A caveman sunk partway into quicksand: the bottom of the sprite is hidden in the sand."""
        z = fr.zoom
        img = fr.flash() if e.flash > 0 else fr.img
        ih = img.get_height()
        cut = int(min(0.8, e.sink * 0.85) * fr.ay)
        if cut >= ih:
            return
        part = img.subsurface((0, 0, img.get_width(), ih - cut))
        if z != 1.0:
            part = pygame.transform.scale(part, (int(part.get_width() * z), int(part.get_height() * z)))
        x, y = sx - fr.ax * z, sy - fr.ay * z + cut * z
        self.screen.blit(part, (x, y))
        rw = int(self.cam.ppu * 0.9)
        pygame.draw.ellipse(self.screen, (150, 120, 70), (sx - rw / 2, sy - rw / 6, rw, rw / 3), self.px(3))

    def draw_feature_minimap(self, cx, cy, k):
        scr = self.screen
        for pr in self.props_of("spirit_totem"):
            rx, ry = self.cam.rot(pr.x - MAP / 2, pr.y - MAP / 2)
            if rx * rx + ry * ry < (78 / k) ** 2:
                x, y = cx + rx * k, cy + ry * k
                pygame.draw.polygon(scr, (20, 30, 60), [(x, y - 7), (x + 5, y), (x, y + 7), (x - 5, y)])
                pygame.draw.polygon(scr, SPIRIT, [(x, y - 5), (x + 3, y), (x, y + 5), (x - 3, y)])
        path = self.migration["path"] if self.migration else self.net_feat.get("mg")
        if path:
            sx, sy, tx, ty = path
            a = self.cam.rot(sx - MAP / 2, sy - MAP / 2)
            b = self.cam.rot(tx - MAP / 2, ty - MAP / 2)
            x0, y0, x1, y1 = cx + a[0] * k, cy + a[1] * k, cx + b[0] * k, cy + b[1] * k
            n = 12
            for i in range(n):
                if i % 2 == 0:
                    pygame.draw.line(scr, GOLD, (x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n),
                                     (x0 + (x1 - x0) * (i + 1) / n, y0 + (y1 - y0) * (i + 1) / n), 2)
            ang = math.atan2(y1 - y0, x1 - x0)
            pygame.draw.polygon(scr, GOLD, [(x1, y1), (x1 - 8 * math.cos(ang - 0.5), y1 - 8 * math.sin(ang - 0.5)),
                                            (x1 - 8 * math.cos(ang + 0.5), y1 - 8 * math.sin(ang + 0.5))])

    def feature_hud_lines(self):
        lines = []
        qt = self.net_feat.get("qt") if self.client is not None else (
            "" if self.quest is None or self.quest_done else self.quest_text())
        if qt:
            lines.append(("Spirit quest: " + qt, SPIRIT))
        bl = self.net_feat.get("bl", []) if self.client is not None else sorted(self.blessings)
        if bl:
            lines.append(("Blessed: " + ", ".join(BLESSINGS[b][0].split()[0] for b in bl if b in BLESSINGS), SPIRIT))
        if self.season == "winter" and self.seasons_on:
            lines.append(("Winter: no berries, bitter cold", (200, 220, 255)))
        return lines

    def draw_feature_alerts(self):
        p = self.player
        if p is None or p.dead:
            return
        if getattr(p, "sink", 0) > 0.02:
            pulse = 0.5 + 0.5 * math.sin(self.time * 10)
            col = (255, int(80 + 120 * pulse), 60)
            self.text("SINKING! Mash SPACE to struggle out!", (WIDTH / 2, HEIGHT * 0.2), self.big, col, center=True, plate=True)
            w = 260
            pygame.draw.rect(self.screen, (40, 30, 20), (WIDTH / 2 - w / 2, HEIGHT * 0.2 + 24, w, 12))
            pygame.draw.rect(self.screen, (200, 150, 70), (WIDTH / 2 - w / 2, HEIGHT * 0.2 + 24, w * min(1, p.sink), 12))


GREEN_SPRING = (150, 230, 120)

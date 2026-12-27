"""Ug - the bigger survival systems, mixed into Game:

thirst and drinking, food that spoils, drying racks, gates, taming wolves, bolas, tar, thrown torches and
grass fires, trophies, island bosses, island quirks and the raft voyage choice, random events (eruptions,
stampedes, eclipses), cave paintings, heavy lifting together, the rival tribe, and caveman personality traits.
"""
import copy
import math
import random

import numpy as np
import pygame

from .config import MAP, WIDTH
from .entities import Prop, Pickup
from .fauna import Animal, Species, SIZE_RANK, SIZE_RADIUS
from .items import ITEMS
from .world import (WATER, OASIS, GRASS, JUNGLE, SAND, DESERT, GRAVEYARD, ROCK, TAR, TARPIT, RAINFOREST, PINES, CAVE)
from .features import PET_NAMES

GOLD = (236, 196, 92)
RED = (205, 62, 48)
GREY = (150, 140, 125)
WHITE = (245, 240, 225)
WARN = (230, 150, 90)

# ---------------------------------------------------------------- personality traits
TRAITS = {
    "Brave": "big beasts can't fling you as far",
    "Glutton": "gets hungry faster, but food does half as much again",
    "Swift": "quicker on your feet, but running tires you sooner",
    "Tough": "takes less damage",
    "Sneaky": "animals notice you later",
}

# ---------------------------------------------------------------- island quirks
QUIRKS = {
    "barren": ("Barren Isle", "Hardly a tree grows here - wood is precious."),
    "night": ("Isle of Long Nights", "The dark lasts most of the day."),
    "tiny": ("Isle of Tiny Beasts", "Everything is small... and there's lots of it."),
    "giant": ("Isle of Giants", "Everything here is HUGE."),
    "storm": ("Stormy Isle", "Wild weather, all the time."),
    "bounty": ("Bountiful Isle", "Fruit and useful stuff everywhere."),
    "volcano": ("Volcano Isle", "Rivers of lava, choking smoke - and the mountain never sleeps."),
    "gigantism": ("Isle of Gigantism", "Few beasts live here... but every one is ENORMOUS."),
    "winter": ("Winter Wonderland", "Deep snow. Sabre-tooths and mammoths rule here - keep warm!"),
    "rivals": ("Isle of the Other Tribe", "Someone else already lives here."),
}

# ---------------------------------------------------------------- fire
# how long each kind of thing burns (seconds); anything not listed doesn't catch
FLAMMABLE = {"grass": 4, "bush": 7, "berry_bush": 7, "desert_shrub": 5, "dead_tree": 12, "tree": 14, "palm": 12, "pine": 16,
             "coconut_palm": 12, "banana_tree": 8,
             "lean_to": 10, "grass_hut": 14, "drying_rack": 8, "wall": 18, "gate": 15, "stump": 8, "spike_pit": 6,
             "spike_wall": 9, "sling_turret": 10, "hatchery": 3}
BURNS_TO_STUMP = {"tree", "palm", "dead_tree", "pine", "coconut_palm"}
FIRE_SIZE = {"pine": 1.7, "tree": 1.6, "palm": 1.4, "coconut_palm": 1.4, "banana_tree": 1.2, "dead_tree": 1.3, "grass_hut": 1.8, "wall": 1.2, "gate": 1.1, "lean_to": 1.2, "spike_wall": 1.0}
MAX_BLAZES = 120

# ---------------------------------------------------------------- loot tables
LAIR_LOOT = ["Big Bone", "Tusk", "Giant Tooth", "Thick Hide", "Bone Plate", "Horn", "Big Claw", "Colorful Feather",
             "Torch", "Full Water Skin", "Smoked Meat", "Big Hide"]
CACHE_LOOT = ["Bone Plate", "Giant Tooth", "Thick Hide", "Tusk", "Horn", "Smoked Meat", "Bola", "Full Water Skin",
              "Torch", "Big Claw", "Tar"]
RIVAL_GIFTS = ["Stone Axe", "Bone Spear", "Hide Shirt", "Torch", "Full Water Skin", "Bola", "Tar", "Fur Cloak", "Sling",
               "Atlatl", "Big Hide", "Tusk", "Smoked Meat", "Stone Pick"]
TRADE_FOOD = ["Red Fruit", "Red Berry", "Raw Meat", "Cooked Meat", "Smoked Meat"]
STEAL_SKIP = {"Big Log"}
BOSS_POOL = [("hyena", 1), ("direwolf", 1), ("raptor", 2), ("cavebear", 2), ("smilodon", 3), ("megalania", 3),
             ("utah", 4), ("rhino", 4), ("mammoth", 5), ("spino", 6)]
BOSS_NAMES = ["Old Scar the %s", "Alpha %s", "The Great Grey %s", "One-Eye the %s", "Bonecrusher the %s",
              "The %s King", "Big Mama %s", "Grumbletooth the %s"]
STAMPEDERS = ["mammoth", "trike", "para", "elk", "rhino", "bronto", "stego"]
WOLF_NAMES = ["Fang", "Bonk", "Grr", "Snuff", "Rok", "Woof", "Biter", "Smudge", "Nug", "Howly"]
RIVAL_LOOKS = ("brute", "redbeard", "elder", "youngster")
TAME_SPECIES = {"direwolf"}


def make_rival_species(look):
    row = {"id": "rival_" + look, "name": "Other-tribe caveman", "category": "herbivore", "size": "medium",
           "health": "45", "attack": "7", "attack_rate_s": "1.5", "speed": "4.0", "charge_speed": "",
           "aggression": "2", "active": "both", "fire": "unafraid", "habitat": "grassland", "group": "1",
           "drops": "Sharp Rock x1;Vine x1"}
    sp = Species(row)
    sp.radius = 0.32
    sp.asset = "caveman_%s_club" % look
    sp.sounds = ("grunt_attack", "grunt_hurt", "grunt_death")
    sp.rival = True
    return sp


class ExtrasMixin:
    # ================================================================ setup
    def init_extras(self):
        self.rival_species = {"rival_" + k: make_rival_species(k) for k in RIVAL_LOOKS}
        self.quirk = None
        self.blazes = []
        self.meteors = []
        self.eclipse_t = 0.0
        self.eruption_t = 0.0
        self.event_t = 400.0
        self.fire_step = 0.0
        self.kills = set()
        self.painted = set()
        self.voyage = None
        self.rival_camp = None
        self.boss_say_t = 0.0
        self.fresh = None

    def species_for(self, spid):
        return self.species.get(spid) or self.rival_species.get(spid)

    def reset_island_extras(self):
        """A new island (host or guest): forget the old island's fires and events."""
        self.blazes, self.meteors = [], []
        self.eclipse_t = self.eruption_t = 0.0
        self.fire_step = 0.0
        L = self.level
        self.event_t = random.uniform(240, 420) / (1 + 0.2 * (L - 1)) + (120 if L == 1 else 0)
        self.weather.force = None
        self.rival_camp = None
        self.voyage = None
        self.fresh = self.fresh_water_mask()

    def fresh_water_mask(self):
        """Water that isn't the sea: lakes and oasis pools (anything not joined to the map edge)."""
        wet = self.island.tile_h < 0.0
        sea = np.zeros_like(wet)
        sea[0, :], sea[-1, :], sea[:, 0], sea[:, -1] = wet[0, :], wet[-1, :], wet[:, 0], wet[:, -1]
        for _ in range(MAP * 2):
            grow = sea.copy()
            grow[1:, :] |= sea[:-1, :]
            grow[:-1, :] |= sea[1:, :]
            grow[:, 1:] |= sea[:, :-1]
            grow[:, :-1] |= sea[:, 1:]
            grow &= wet
            if (grow == sea).all():
                break
            sea = grow
        return wet & ~sea

    # ================================================================ traits
    def trait(self, p=None):
        return getattr(p or self.player, "trait", None)

    def pick_trait(self):
        return random.choice(list(TRAITS))

    # ================================================================ trophies & bonuses
    def has_trophy(self, kind, p=None):
        p = p or self.player
        return any(ITEMS.get(i, {}).get("trophy") == kind for i in p.inv)

    def dmg_mult(self):
        m = 1 + 0.03 * min(10, len(self.painted))
        if self.has_trophy("claw"):
            m *= 1.2
        if self.has_trophy("alpha"):
            m *= 1.1
        if self.blessed("bear"):
            m *= 1.15
        return m

    def fear_bonus(self, animal):
        """How much less keen a predator is on you (trophies)."""
        b = 0
        if self.has_trophy("fang"):
            b += 2
        if self.has_trophy("alpha") and SIZE_RANK.get(animal.sp.size, 2) <= 2:
            b += 1
        return b

    # ================================================================ thirst, spoiling, drinking
    def update_survival_extras(self, dt, moving):
        p = self.player
        heat = p.expo.get("heat", 0.0) if isinstance(p.expo.get("heat", 0.0), (int, float)) else 0.0
        drain = (0.2 if moving else 0.15) * (1 + 1.2 * min(1.5, heat)) * self.diff["hunger"] * self.survival_k()
        p.thirst = max(0.0, p.thirst - drain * dt)
        m = self.weather.mix
        if m["rain"] > 0.3 and not p.expo.get("shelter"):
            p.thirst = min(100.0, p.thirst + 0.8 * m["rain"] * dt)       # catching raindrops
        if p.thirst <= 0:
            p.health -= 2.0 * dt
            self.blame("thirst")
            if int(self.time) % 10 == 0 and int(self.time - dt) % 10 != 0:
                self.say("%s is dying of thirst! Find fresh water." % p.name, RED)
        elif p.thirst < 20:
            p.stamina = max(0.0, p.stamina - 1.0 * self.survival_k() * dt)
            self.note("thirsty", "Thirsty! Drink at a spring, lake or oasis (Space at the water's edge).",
                      (120, 180, 255))
        # food goes off
        hot = (1.6 if heat > 0.4 else 1.0) * (0.33 if p.count("Clay Pot") else 1.0)
        for item, life in (("Raw Meat", 120.0), ("Cooked Meat", 300.0), ("Raw Fish", 100.0), ("Cooked Fish", 260.0)):
            if p.count(item):
                p.rot[item] = p.rot.get(item, 0.0) + dt * hot
                if p.rot[item] >= life:
                    p.rot[item] = 0.0
                    p.take(item)
                    p.add("Rotten Meat")
                    if not self.note("rot", "A piece of %s has gone off! Smoke meat on a Drying Rack - it never spoils."
                                     % item.lower(), WARN):
                        self.say("A %s rots." % item.lower(), GREY)
            else:
                p.rot.pop(item, None)

    def rot_pickups(self, dt):
        for k in self.pickups:
            if k.item == "Raw Meat":
                k.age = getattr(k, "age", 0.0) + dt
                if k.age > 200:
                    k.item = "Rotten Meat"
                    k.asset = ITEMS["Rotten Meat"]["sprite"]

    def water_near(self, x, y):
        """('fresh' | 'salt' | None) for water within reach of (x, y)."""
        found = None
        for a in range(12):
            ang = a * math.pi / 6
            for r in (0.6, 1.2, 1.7):
                wx, wy = x + math.cos(ang) * r, y + math.sin(ang) * r
                if self.island.height(wx, wy) < -0.05:
                    i, j = int(wx), int(wy)
                    if self.fresh is not None and 0 <= i < MAP and 0 <= j < MAP and self.fresh[i, j]:
                        return "fresh"
                    found = "salt"
        return found

    def try_ground_action(self):
        """Space with nothing in front: scoop tar, or drink. True if something happened."""
        p = self.player
        near_tar = any(self.island.biome_at(p.x + dx, p.y + dy) in (TAR, TARPIT) and
                       self.island.biome_at(p.x + dx, p.y + dy) == TAR
                       for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)))
        if near_tar:
            p.attack_t, p.action, p.action_asset, p.action_len = 0.0, "attack", None, None
            p.cooldown = 0.8
            p.add("Tar")
            self.sfx.play("rustle", 0.6)
            self.say("You scoop up a lump of sticky tar. +1 Tar", GOLD)
            self.note("tar_use", "Tar makes a Tar Spear: whatever it hits gets stuck and slowed.", GOLD)
            return True
        w = self.water_near(p.x, p.y)
        if w != "fresh" and any(q.kind == "spring" and math.hypot(q.x - p.x, q.y - p.y) < 1.8
                                for q in self.props_near(p.x, p.y, 2)):
            w = "fresh"
        if w == "fresh":
            skins = p.count("Water Skin")
            pots = p.count("Clay Pot")
            if p.thirst > 90 and not skins and not pots:
                if self.feature_ground_action(w):
                    return True
                self.say("Not thirsty.", GREY)
                return True
            p.thirst = 100.0
            if skins:
                p.take("Water Skin", skins)
                p.add("Full Water Skin", skins)
                if p.food is None:
                    p.food = "Full Water Skin"
            if pots:
                p.take("Clay Pot", pots)
                p.add("Pot of Water", pots)
                if p.food is None:
                    p.food = "Pot of Water"
                skins += pots
            p.cooldown = 0.6
            self.sfx.play("splash", 0.5)
            self.say("Glug glug. Fresh water!" + (" Filled %d water skin%s." % (skins, "s" if skins > 1 else "") if skins else ""),
                     (120, 180, 255))
            return True
        if w == "salt" and self.feature_ground_action(w):      # (fishing, clay - sea water isn't for drinking)
            return True
        return False

    # ================================================================ drying rack
    def use_rack(self, pr):
        p = self.player
        rack = pr.rack
        ready = [t for t in rack if t <= 0]
        if ready:
            pr.rack = [t for t in rack if t > 0]
            p.add("Smoked Meat", len(ready))
            self.sfx.play("pickup", 0.6)
            self.say("Took down %d Smoked Meat. It never spoils!" % len(ready), GOLD)
            if p.food is None:
                p.food = "Smoked Meat"
            return
        room = 6 - len(rack)
        n = min(room, p.count("Raw Meat"))
        if n > 0:
            p.take("Raw Meat", n)
            pr.rack += [45.0] * n
            self.sfx.play("sizzle", 0.5)
            self.say("Hung %d raw meat to smoke. Ready in about 45 seconds." % n, GOLD)
        elif rack:
            self.say("Smoking... %d piece%s, ready in %d s." % (len(rack), "s" if len(rack) > 1 else "", max(rack) + 1), GREY)
        elif room <= 0:
            self.say("The rack is full.", GREY)
        else:
            self.say("A drying rack. Hang Raw Meat here to make Smoked Meat.", GREY)

    def update_racks(self, dt):
        for pr in self.props_of("drying_rack"):
            if pr.rack:
                pr.rack = [t - dt for t in pr.rack]

    # ================================================================ taming
    def lure_eaten(self, animal, pk):
        owner = getattr(pk, "owner", None)
        if animal.sp.id not in TAME_SPECIES or owner is None or getattr(animal, "owner", None) is not None:
            return
        if getattr(animal, "boss", False) or owner not in self.players:
            return
        animal.trust = getattr(animal, "trust", 0) + (2 if pk.item in ("Cooked Meat", "Smoked Meat") else 1)
        with self.as_player(owner):
            if animal.trust >= 3:
                self.tame(animal, owner)
            else:
                self.say("The wolf eyes you, licking its chops... (trust %d/3)" % animal.trust, GOLD)
                self.note("tame_tip", "Keep feeding it - a wolf that trusts you joins the tribe.", GOLD)

    def tame(self, a, owner, name=None, quiet=False):
        if a in a.herd:
            a.herd.remove(a)
        a.herd = [a]
        a.owner = owner
        a.tame_name = name or random.choice(WOLF_NAMES if a.sp.id == "direwolf" else PET_NAMES)
        a.title = self.pet_title(a, a.tame_name)
        a.migrate = a.egg_grudge = None
        a.stranded = False
        a.angry = a.scared = 0.0
        a.fleeing = False
        a.quarry = a.foe = a.threat = None
        a.gate_pass = True
        a.warn_cd = 10.0
        a.ally_target = None
        if quiet:
            return
        if a.sp.id == "direwolf":
            self.say("%s trusts you now! %s follows you, fights for you and growls when danger's near." %
                     (a.title, a.tame_name), GOLD)
            self.sfx.play("howl", 0.8, (a.x, a.y), self)
        elif not getattr(a.sp, "rival", False):
            self.say("%s trusts you now and follows you everywhere!" % a.title, GOLD)
            self.sfx.play(a.sp.sounds[0], 0.8, (a.x, a.y), self)

    def companion_update(self, a, dt):
        owner = a.owner
        if owner not in self.players or owner.dead:
            alive = [q for q in self.players if not q.dead]
            if not alive:
                a.anim = "idle"
                return
            owner = a.owner = min(alive, key=lambda q: (q.x - a.x) ** 2 + (q.y - a.y) ** 2)
        a.health = min(a.max_health, a.health + 0.6 * dt)
        od = math.hypot(owner.x - a.x, owner.y - a.y)
        if od > 45:                                            # left far behind: catches up
            a.x, a.y = self.free_spot_near(owner.x, owner.y)
            od = 1.0
        # who to fight: anything hurting or hunting the tribe near its human
        t = a.ally_target
        if t is not None and (t.dead or t not in self.animals or math.hypot(t.x - owner.x, t.y - owner.y) > 16):
            t = a.ally_target = None
        a.think -= dt
        if t is None and a.think <= 0:
            a.think = 0.4
            best = None
            for r in self.animals:
                if r is a or getattr(r, "owner", None) is not None or getattr(r, "rival_friend", False):
                    continue
                d = math.hypot(r.x - owner.x, r.y - owner.y)
                if d > 10:
                    continue
                threat = (r.angry > 0 or r.alerted or r.bold_t > 0 or r.hit_t > 0 or
                          (r.sp.carnivore and d < 6 and r.eating <= 0))
                if threat and (best is None or d < best[0]):
                    best = (d, r)
            t = a.ally_target = best[1] if best else None
        # warn at night
        a.warn_cd -= dt
        if a.warn_cd <= 0 and self.is_night():
            a.warn_cd = 2.0
            for r in self.animals:
                if (r.sp.carnivore and getattr(r, "owner", None) is None and
                        math.hypot(r.x - owner.x, r.y - owner.y) < 20 and r.is_active(self)):
                    with self.as_player(owner):
                        self.say("%s growls into the dark - something's out there!" % a.tame_name, WARN)
                    self.sfx.play("growl", 0.8, (a.x, a.y), self)
                    a.warn_cd = 30.0
                    break
        if getattr(a, "called_t", 0) > 0:                     # the shell horn: drop everything and come
            a.called_t = 0.0 if od < 2.5 else a.called_t - dt
            t = a.ally_target = None
        sp = a.sp
        tail = a.tail_reach()                                  # stegosaurus / ankylosaur: fights with its tail
        reach = (tail if tail is not None else a.radius + 0.7) + (t.radius if t is not None else 0)
        if a.attack_t >= 0:
            a.attack_t += dt
            if t is not None and not a.hit_done and a.attack_t > a.attack_len * 0.5:
                a.hit_done = True
                if (a.tail_hits(t.x, t.y, t.radius) if tail is not None else
                        math.hypot(t.x - a.x, t.y - a.y) < reach + 0.4):
                    self.animal_hits_animal(a, t, sp.attack * 1.2 * a.power * (0.35 if a.calf else 1.0))
            if a.attack_t >= a.attack_len:
                a.attack_t = -1
                a.cooldown = sp.rate
            a.anim = "idle"
            return
        a.cooldown -= dt
        a.aside_t = getattr(a, "aside_t", 0.0) - dt
        if t is not None:
            a.spread_out(self, dt, t.x, t.y)                    # (several pets don't stack on one foe)
            tx, ty, speed = t.x, t.y, sp.speed * 1.15
            if math.hypot(t.x - a.x, t.y - a.y) < reach:
                if tail is not None:
                    ready = a.tail_turn(t.x, t.y, dt)          # back round toward it, then swing
                    a.anim = "walk" if not ready else "idle"
                    a.anim_t += dt * 1.2
                else:
                    a.facing = math.atan2(t.y - a.y, t.x - a.x)
                    ready = True
                    a.anim = "idle"
                if ready and a.cooldown <= 0:
                    a.attack_t, a.hit_done = 0.0, False
                return
        elif od > self.pet_keep(a) + (3.0 if getattr(a, "aside_t", 0) > 0 else 0.0):
            tx, ty = owner.x, owner.y
            speed = sp.speed * (1.4 if getattr(a, "called_t", 0) > 0 else 1.25 if od > 9 else 0.8)
        else:
            away = self.pet_room(a, owner, od, dt)            # big pets give their human room to work
            if away is None:
                a.anim = "idle"
                return
            tx, ty = away
            a.aside_t = 2.0                                    # (and doesn't come straight back)
            speed = sp.speed * 0.6
        vx, vy = a.walk_to(self, tx, ty, speed, dt)         # round trees and rocks, and works itself free
        a.facing = math.atan2(vy, vx) if (vx or vy) else a.facing
        a.anim = "walk"
        a.anim_t += dt * speed / max(0.1, sp.speed)

    def pet_keep(self, a):
        """How close a pet comes before it stops following: the bigger the beast, the more room it leaves."""
        return 3.5 if a.calf else max(3.5, a.radius + 3.0)

    def pet_approached(self, a, owner, od, dt):
        """True while the human is deliberately walking up to the pet (facing it and closing in): it then
        holds still so they can climb on, pat it, and so on. Stays true a moment after they stop."""
        dx, dy = a.x - owner.x, a.y - owner.y
        facing = (dx * math.cos(owner.facing) + dy * math.sin(owner.facing)) / max(0.01, od) > 0.6
        last = getattr(a, "owner_d", od)
        a.owner_d = od
        if not facing:
            a.approach_t = 0.0
        elif od < last - 0.4 * dt:                             # walking toward it
            a.approach_t = 2.5
        elif od < a.radius + 1.6 and getattr(a, "approach_t", 0.0) > 0:          # walked right up to it: waits while faced
            pass
        else:
            a.approach_t = max(0.0, getattr(a, "approach_t", 0.0) - dt)
        return a.approach_t > 0

    def pet_room(self, a, owner, od, dt):
        """A grown pet standing too close to its human (or on top of something lying near them) steps aside,
        unless they're walking up to it on purpose. Returns where to step to, or None to stay put."""
        if a.calf:
            return None
        if self.pet_approached(a, owner, od, dt):
            a.facing = math.atan2(owner.y - a.y, owner.x - a.x)   # turns to its human, ready to be ridden
            return None
        room = a.radius + 1.8
        push_x = push_y = 0.0
        if od < room:                                          # out of their way
            k = (room - od) / room + 0.3
            push_x += (a.x - owner.x) / max(0.01, od) * k
            push_y += (a.y - owner.y) / max(0.01, od) * k
        a.space_t = getattr(a, "space_t", 0.0) - dt
        if a.space_t <= 0:                                     # (a quick look at what's lying about)
            a.space_t = 0.5
            a.on_items = [(it.x, it.y) for it in self.pickups
                          if abs(it.x - a.x) < a.radius + 0.6 and abs(it.y - a.y) < a.radius + 0.6
                          and math.hypot(it.x - owner.x, it.y - owner.y) < 8]
        for ix, iy in getattr(a, "on_items", ()):              # don't stand on the loot
            d = math.hypot(a.x - ix, a.y - iy)
            if d < a.radius + 0.6:
                k = (a.radius + 0.6 - d) / (a.radius + 0.6) + 0.2
                if d < 0.05:                                   # right on top of it: off away from its human
                    push_x += (a.x - owner.x) / max(0.01, od) * k
                    push_y += (a.y - owner.y) / max(0.01, od) * k
                else:
                    push_x += (a.x - ix) / d * k
                    push_y += (a.y - iy) / d * k
        n = math.hypot(push_x, push_y)
        if n < 0.05:
            return None
        return a.x + push_x / n * 2.0, a.y + push_y / n * 2.0

    # ================================================================ animal hooks
    def animal_pre_update(self, a, dt):
        """Called first in Animal.update. True = this animal is fully handled here (skip the normal AI)."""
        if self.tropics_pre_update(a, dt) or self.feature_pre_update(a, dt):
            return True
        if a.tangle_t > 0:
            a.tangle_t -= dt
            a.charge_t = 0.0
        if a.sticky_t > 0:
            a.sticky_t -= dt
        if getattr(a, "owner", None) is not None:
            self.companion_update(a, dt)
            return True
        if getattr(a, "stampede", None) is not None:
            self.stampede_update(a, dt)
            return True
        if getattr(a.sp, "rival", False):
            self.rival_update(a, dt)
            return True
        if getattr(a, "boss", False):
            hx, hy = a.home
            from_home = math.hypot(a.x - hx, a.y - hy)
            if a.hit_t > 0:
                a.returning = False                            # hit it and it comes right back for you
            elif not getattr(a, "returning", False):
                chasing = a.alerted or a.angry > 0 or a.bold_t > 0
                if from_home > 70 or (from_home > 28 and not chasing):
                    a.returning = True                         # lost you (or too far): all the way home
            if getattr(a, "returning", False):
                if from_home < getattr(a, "ret_best", 1e9) - 0.5:
                    a.ret_best, a.ret_t = from_home, 0.0
                else:
                    a.ret_t = getattr(a, "ret_t", 0.0) + dt
                if a.ret_t > 3.0 and all(math.hypot(q.x - a.x, q.y - a.y) > 30 for q in self.players):
                    a.x, a.y = hx, hy                          # wedged somewhere out of sight: back in its lair
                    from_home = 0.0
                if from_home < 5:
                    a.returning = False
                    a.ret_best, a.ret_t = 1e9, 0.0
                else:
                    a.angry = 0.0
                    a.alerted = False
                    nx, ny = a.nav_target(self, hx, hy, dt)
                    dx, dy = nx - a.x, ny - a.y
                    d = max(0.01, math.hypot(dx, dy))
                    vx, vy = dx / d * a.sp.speed, dy / d * a.sp.speed
                    if not a.on_path:
                        vx, vy = a.steer(self, vx, vy, dt, d)
                    a.facing = math.atan2(vy, vx)
                    a.move(self, vx, vy, dt)
                    a.anim = "walk"
                    a.anim_t += dt
                    return True
        return False

    # ================================================================ missiles: bola, torch, tar
    def missile_hit(self, pr, r):
        """Extra effects when a missile strikes an animal."""
        kind = pr.kind
        if kind == "bola":
            t = {"tiny": 6.0, "small": 5.0, "medium": 4.0, "large": 2.5, "huge": 1.2}.get(r.sp.size, 3.0)
            r.tangle_t = max(r.tangle_t, t)
            r.charge_t = 0.0
            self.say("The bola wraps round the %s's legs!" % r.name, GOLD)
        elif kind == "torch" or ITEMS.get(pr.item, {}).get("fire"):
            self.ignite(r.x, r.y)
            self.scare_area(r.x, r.y, 8)
            r.sticky_t = 0.0
            pr.burnt = True
        if ITEMS.get(pr.item, {}).get("sticky"):
            r.sticky_t = max(r.sticky_t, 6.0)

    def missile_landed(self, pr, x, y):
        """A missile came down at (x, y). False = it's used up (no pickup)."""
        if getattr(pr, "burnt", False):
            return False                               # burnt up in the target
        if pr.kind == "torch" or ITEMS.get(pr.item, {}).get("fire"):
            self.ignite(x, y)
            self.scare_area(x, y, 8)
            self.sfx.play("torch_light", 0.8, (x, y), self)
            return False
        return True

    def scare_area(self, x, y, r):
        n = 0
        for a in self.animals:
            if getattr(a, "owner", None) is not None or getattr(a, "boss", False) or a.bold_t > 0:
                continue
            if math.hypot(a.x - x, a.y - y) < r:
                for m in a.herd:
                    if getattr(m, "boss", False):
                        continue
                    m.angry = 0.0
                    m.scared = 8.0
                    m.fleeing = True
                    m.spooked_t = 20.0
                n += 1
        if n:
            self.say("The flames send the beasts running!", GOLD)

    def throw_torch(self):
        """Throw with a Torch in hand: throws a burning torch (the lit one, else a fresh one)."""
        p = self.player
        if p.torch_time > 0:
            p.torch_time = 0.0
        elif p.count("Torch"):
            p.take("Torch")
        else:
            return False
        if p.equipped == "Torch" and not p.count("Torch"):
            p.equipped = None
        from .entities import Projectile
        ground = self.island.ground(p.x, p.y)
        pj = Projectile("Torch", p.x + math.cos(p.facing) * 0.35, p.y + math.sin(p.facing) * 0.35, ground + 1.45,
                        p.facing, 8.0, 12.0, 4, "torch", delay=0.1)
        pj.owner = p
        pj.spin = True
        self.projectiles.append(pj)
        p.attack_t, p.action, p.action_asset, p.action_len = 0.0, "throw", p.look_asset("caveman_rock"), 0.33
        p.cooldown = 0.7
        self.sfx.play("throw", 0.7)
        self.note("torch_throw", "A thrown torch scares off whole packs - and sets dry grass alight. Careful!", GOLD)
        return True

    # ================================================================ fire
    def dryness(self, x, y):
        b = self.island.biome_at(x, y)
        w = self.weather.force or self.weather.at(b, self.is_night())
        k = {"hot": 2.0, "rain": 0.12, "snow": 0.08, "cold": 0.7, "smoke": 1.3}.get(w, 1.0)
        k *= {DESERT: 1.6, GRAVEYARD: 1.4, GRASS: 1.6, JUNGLE: 0.6, RAINFOREST: 0.4, PINES: 0.8, SAND: 0.5}.get(b, 1.0)
        return k

    def ignite(self, x, y, r=1.7):
        lit = 0
        for pr in self.props_near(x, y, r + 1):
            if pr.kind in FLAMMABLE and not getattr(pr, "burning", False) and math.hypot(pr.x - x, pr.y - y) < r:
                self.set_alight(pr)
                lit += 1
        if not lit and len(self.blazes) < MAX_BLAZES and self.island.height(x, y) > 0:
            self.blazes.append({"x": x, "y": y, "t": 5.0, "prop": None, "s": 0.8})

    def set_alight(self, pr):
        if len(self.blazes) >= MAX_BLAZES:
            return
        pr.burning = True
        self.blazes.append({"x": pr.x, "y": pr.y, "t": FLAMMABLE[pr.kind] * random.uniform(0.8, 1.2), "prop": pr,
                            "s": FIRE_SIZE.get(pr.kind, 0.9)})

    def update_fires(self, dt):
        if not self.blazes:
            return
        self.fire_step += dt
        if self.fire_step < 0.25:
            return
        step, self.fire_step = self.fire_step, 0.0
        for b in self.blazes[:]:
            wet = 1 + 4 * (1 - min(1.0, self.dryness(b["x"], b["y"])))
            b["t"] -= step * wet
            pr = b["prop"]
            if pr is not None and pr.dead:
                b["t"] = 0
            if b["t"] <= 0:
                self.blazes.remove(b)
                if pr is not None and not pr.dead:
                    pr.burning = False
                    self.remove_prop(pr)
                    if pr.kind in BURNS_TO_STUMP:
                        self.add_prop(Prop("stump", pr.x, pr.y))
                continue
            # spread
            dry = self.dryness(b["x"], b["y"])
            for q in self.props_near(b["x"], b["y"], 3):
                if (q.kind in FLAMMABLE and not getattr(q, "burning", False) and
                        math.hypot(q.x - b["x"], q.y - b["y"]) < 2.4 and random.random() < 0.22 * step * dry):
                    self.set_alight(q)
            # burns whatever stands in it
            for q in self.players:
                if not q.dead and math.hypot(q.x - b["x"], q.y - b["y"]) < 0.7 + b["s"] * 0.4 and q.alt < 0.5:
                    with self.as_player(q):
                        q.health -= 8 * step
                        self.blame("fire")
                        q.flash = 0.1
                        self.note("fire_hurt", "Ow! Fire! Get out of the flames!", RED)
                        if q.health <= 0:
                            self.die()
            for a in self.animals[:]:
                if math.hypot(a.x - b["x"], a.y - b["y"]) < a.radius + 0.6 + b["s"] * 0.4:
                    a.health -= 8 * step
                    a.flash = 0.1
                    if getattr(a, "owner", None) is None and not getattr(a, "boss", False):
                        a.scared, a.fleeing = 6.0, True
                    if a.health <= 0:
                        self.kill_animal(a)

    def draw_fires(self):
        cam = self.cam
        scr = self.screen
        p = self.player
        for b in self.blazes:
            if abs(b["x"] - p.x) > 26 or abs(b["y"] - p.y) > 26:
                continue
            sx, sy = cam.to_screen(b["x"], b["y"], self.island.ground(b["x"], b["y"]))
            s = b["s"] * cam.ppu / 48
            seed = (b["x"] * 7.3 + b["y"] * 3.1)
            for k in range(3):
                fx = sx + math.sin(seed + k * 2.1) * 12 * s
                h = (34 + 14 * math.sin(self.time * (9 + k) + seed + k)) * s
                w = 11 * s
                base = sy + 2 - k * 2
                for col, sc in (((255, 110, 20), 1.0), ((255, 190, 60), 0.66), ((255, 245, 200), 0.33)):
                    pts = [(fx - w * sc, base), (fx, base - h * sc - 6 * s), (fx + w * sc, base)]
                    pygame.draw.polygon(scr, col, pts)

    # ================================================================ heavy lifting
    def lift_boulder(self, pr):
        p = self.player
        self.swing()
        pr.flash = 0.12
        other = getattr(pr, "lifter", None)
        if other is not None and other is not p and other in self.players and not other.dead and \
                self.time - getattr(pr, "lift_t", -9) < 1.5 and math.hypot(other.x - pr.x, other.y - pr.y) < 3.5:
            self.say_all("Together, %s and %s heave the great boulder aside - something was hidden under it!" %
                         (other.name, p.name), GOLD)
            self.open_cache(pr)
            return
        pr.lifter, pr.lift_t = p, self.time
        tool = self.held_tool("mine", "smash")
        if tool:
            pr.hits += 1
            self.spend(6.0)
            self.sfx.play("mine", 0.8)
            if pr.hits >= 10:
                self.say("CRACK! The great boulder splits open!", GOLD)
                self.open_cache(pr)
            else:
                self.say("Chip... (%d/10)" % pr.hits, GREY)
        else:
            self.sfx.play("grunt_attack", 0.6)
            self.say("Too heavy to lift alone! Two cavemen pressing at once can heave it - or chip at it with a pick or hammer.",
                     GREY)

    def open_cache(self, pr):
        self.remove_prop(pr)
        self.sfx.play("rock_break", 0.9, (pr.x, pr.y), self)
        self.shake = max(self.shake, 0.4)
        self.drop("Hard Rock", pr.x, pr.y, 3, spread=0.8)
        for item in random.sample(CACHE_LOOT, 3):
            self.drop(item, pr.x, pr.y, 1, spread=1.0)

    # ================================================================ cave paintings
    def paint(self, pr):
        p = self.player
        new = self.kills - self.painted
        if new:
            self.painted |= new
            names = sorted(self.species_for(s).name for s in new if self.species_for(s))
            self.swing()
            self.sfx.play("craft", 0.7)
            self.say_all("%s paints %s on the rock! The tribe's hunting spirit grows: +%d%% damage." %
                         (p.name, ", ".join(names[:4]) + (" and more" if len(names) > 4 else ""),
                          3 * min(10, len(self.painted))), GOLD)
        else:
            self.say("The tribe's paintings: %d kinds of beast (+%d%% damage). Hunt new kinds to paint them." %
                     (len(self.painted), 3 * min(10, len(self.painted))), GREY)

    # ================================================================ island setup: bosses, caches, rivals
    def populate_extras(self):
        L = self.level
        self.spawn_boss()
        # freshwater springs: something to drink besides the sea
        n = int(6 + 6 * self.island_size) + (3 if self.quirk == "bounty" else 0)
        for _ in range(n):
            for _try in range(200):
                x, y = random.uniform(10, MAP - 10), random.uniform(10, MAP - 10)
                if self.island.biome_at(x, y) in (GRASS, JUNGLE, ROCK, OASIS, GRAVEYARD, RAINFOREST, PINES) and                         self.island.height(x, y) > 0.3 and not self.blocked(x, y, 1.5):
                    self.add_prop(Prop("spring", x, y))
                    break
        sx, sy = self.player.x, self.player.y               # and one not too far from where you wash up
        for _try in range(300):
            ang, r = random.uniform(0, 2 * math.pi), random.uniform(15, 35)
            x, y = sx + math.cos(ang) * r, sy + math.sin(ang) * r
            if 5 < x < MAP - 5 and 5 < y < MAP - 5 and self.island.height(x, y) > 0.3 and not self.blocked(x, y, 1.5):
                self.add_prop(Prop("spring", x, y))
                break
        # great boulders hiding caches
        for _ in range(random.randint(3, 5)):
            for _try in range(200):
                x, y = random.uniform(10, MAP - 10), random.uniform(10, MAP - 10)
                if self.island.biome_at(x, y) in (ROCK, GRASS, DESERT, GRAVEYARD) and self.island.height(x, y) > 0.3 \
                        and not self.blocked(x, y, 1.6):
                    self.add_prop(Prop("big_boulder", x, y))
                    break
        if self.quirk == "rivals" or (L >= 2 and random.random() < 0.5):
            self.spawn_rivals()

    def far_spot(self, ok, min_dist=60):
        sx, sy = self.player.x, self.player.y
        for _ in range(600):
            x, y = random.uniform(15, MAP - 15), random.uniform(15, MAP - 15)
            if math.hypot(x - sx, y - sy) > min_dist and ok(x, y) and not self.blocked(x, y, 2.0):
                return x, y
        return None

    def spawn_boss(self):
        L = self.level
        pool = [s for s, lvl in BOSS_POOL if lvl <= L + 1 and s in self.species]
        random.shuffle(pool)
        pool.sort(key=lambda s: -dict(BOSS_POOL)[s])            # the toughest this island allows...
        pool = pool[:3]
        random.shuffle(pool)                                    # ...one of the top few
        for sid in pool:
            base = self.species[sid]
            spot = self.far_spot(lambda x, y: self.habitat_ok(base, x, y), 70)
            if spot is None:
                continue
            bsp = copy.copy(base)
            bsp.health = base.health * (4 + L) * self.diff["beast"]
            bsp.attack = base.attack * (1.5 + 0.1 * L)
            bsp.aggression = max(base.aggression, 6) + 2
            bsp.fire = "campfire_only"
            bsp.territory = 14.0
            bsp.active = {"both"}                               # a lair guardian never sleeps
            bsp.size = {"tiny": "medium", "small": "large", "medium": "large", "large": "huge"}.get(base.size, "huge")
            bsp.radius = base.radius * 1.6
            bsp.carnivore = True if base.carnivore else base.carnivore
            a = Animal(bsp, spot[0], spot[1])
            a.scale = 1.7 * min(self.quirk_scale(), 1.4)        # (on Gigantism the boss is big enough already)
            a.boss = True
            a.home = spot
            a.big = True
            a.title = random.choice(BOSS_NAMES) % base.name
            a.appetite = 1e9
            self.animals.append(a)
            self.boss = a
            # the lair: bones and treasure
            for k in range(3):
                ang = k * 2.1
                bx, by = spot[0] + math.cos(ang) * 3.5, spot[1] + math.sin(ang) * 3.5
                if self.island.height(bx, by) > 0.1 and not self.blocked(bx, by, 0.6):
                    self.add_prop(Prop("bone_pile" if k else "ribcage", bx, by))
            for item in random.sample(LAIR_LOOT, random.randint(4, 6)):
                ang = random.uniform(0, 2 * math.pi)
                r = random.uniform(1.5, 3.5)
                px, py = spot[0] + math.cos(ang) * r, spot[1] + math.sin(ang) * r
                if self.island.height(px, py) > 0.05:
                    self.pickups.append(Pickup(item, px, py))
            self.boss_say_t = 9.0
            return a
        self.boss = None
        return None

    def spawn_rivals(self):
        spot = self.far_spot(lambda x, y: self.island.biome_at(x, y) in (GRASS, JUNGLE, SAND, PINES) and
                             self.island.height(x, y) > 0.3, 70)
        if spot is None:
            return
        x, y = spot
        totem = self.add_prop(Prop("totem", x, y))
        self.add_prop(Prop("campfire", x + 3, y + 1))
        if not self.blocked(x - 4, y - 3, 1.5):
            self.add_prop(Prop("grass_hut", x - 4, y - 3))
        camp = {"x": x, "y": y, "hostile": False, "friendly": 0, "thief_t": random.uniform(90, 160), "totem": totem,
                "members": []}
        self.rival_camp = camp
        for k in range(random.randint(3, 4)):
            look = random.choice(RIVAL_LOOKS)
            sp = self.rival_species["rival_" + look]
            a = Animal(sp, x + random.uniform(-4, 4), y + random.uniform(-4, 4))
            a.max_health = a.health = sp.health * self.diff["beast"]
            a.home = (x, y)
            a.loot = []
            a.job = "home"
            a.title = random.choice(["Gruk", "Mog", "Zub", "Hurr", "Bluk", "Dok", "Yarg", "Oop"]) + " of the other tribe"
            camp["members"].append(a)
            self.animals.append(a)

    # ================================================================ the rival tribe
    def rival_update(self, a, dt):
        camp = self.rival_camp
        if camp is None:
            a.anim = "idle"
            return
        a.cooldown -= dt
        a.think -= dt
        hx, hy = a.home
        living = [q for q in self.players if not q.dead]
        # attack animation
        if a.attack_t >= 0:
            a.attack_t += dt
            tgt = a.target if isinstance(a.target, type(self.player)) else None
            if tgt is not None and not a.hit_done and a.attack_t > a.attack_len * 0.5:
                a.hit_done = True
                if math.hypot(tgt.x - a.x, tgt.y - a.y) < 1.6 and not tgt.dead:
                    with self.as_player(tgt):
                        self.animal_hits_player(a, a.sp.attack)
            if a.attack_t >= a.attack_len:
                a.attack_t = -1
                a.cooldown = a.sp.rate
            a.anim = "idle"
            return
        goal = None
        speed = a.sp.speed
        if camp["hostile"]:
            near = [q for q in living if math.hypot(q.x - hx, q.y - hy) < 30]
            if near:
                q = min(near, key=lambda q: (q.x - a.x) ** 2 + (q.y - a.y) ** 2)
                a.target = q
                if math.hypot(q.x - a.x, q.y - a.y) < 1.3:
                    a.facing = math.atan2(q.y - a.y, q.x - a.x)
                    if a.cooldown <= 0:
                        a.attack_t, a.hit_done = 0.0, False
                    a.anim = "idle"
                    return
                goal, speed = (q.x, q.y), speed * 1.15
        elif a.job == "steal":
            q = a.target if isinstance(a.target, type(self.player)) else None
            if q is None or q.dead or q not in self.players:
                a.job = "home"
            else:
                goal = (q.x, q.y)
                if math.hypot(q.x - a.x, q.y - a.y) < 1.2:
                    loot = [i for i in q.inv if i not in STEAL_SKIP and i != q.equipped]
                    if loot:
                        item = random.choice(loot)
                        q.take(item)
                        a.loot.append(item)
                        with self.as_player(q):
                            self.say("A rival caveman snatches your %s and runs! Get it back!" % item, RED)
                        self.sfx.play("grunt_win", 0.7, (a.x, a.y), self)
                    a.job = "flee"
        if a.job == "flee" and not camp["hostile"]:
            goal, speed = (hx, hy), speed * 1.35
            if math.hypot(a.x - hx, a.y - hy) < 3:
                a.job = "home"
        if goal is None:
            if a.think <= 0:
                a.think = random.uniform(2, 5)
                ang = random.uniform(0, 2 * math.pi)
                a.goal = (hx + math.cos(ang) * random.uniform(1, 7), hy + math.sin(ang) * random.uniform(1, 7))
            goal = getattr(a, "goal", None)
            speed *= 0.4
            if goal and math.hypot(goal[0] - a.x, goal[1] - a.y) < 0.6:
                a.goal = goal = None
        if goal is None:
            a.anim = "idle"
            return
        vx, vy = a.walk_to(self, goal[0], goal[1], speed, dt)
        if vx or vy:
            a.facing = math.atan2(vy, vx)
        a.anim = "walk"
        a.anim_t += dt * speed / a.sp.speed

    def update_rivals(self, dt):
        camp = self.rival_camp
        if camp is None:
            return
        camp["members"] = [m for m in camp["members"] if not m.dead]
        if not camp["members"] or camp["hostile"] or camp["friendly"] > 0:
            return
        camp["thief_t"] -= dt * (1.6 if self.is_night() else 1.0)
        if camp["thief_t"] <= 0:
            camp["thief_t"] = random.uniform(100, 180)
            idle = [m for m in camp["members"] if m.job == "home"]
            marks = [q for q in self.players if not q.dead and q.inv and not self.has_trophy("shell", q) and
                     math.hypot(q.x - camp["x"], q.y - camp["y"]) < 90]
            if idle and marks:
                thief = random.choice(idle)
                thief.job, thief.target = "steal", random.choice(marks)

    def rival_peaceful(self, a):
        """One of the other tribe, and they're not at war with you."""
        if getattr(a, "stranded", False):
            return True
        return getattr(a.sp, "rival", False) and not (self.rival_camp and self.rival_camp["hostile"])

    def rival_hurt(self, a):
        camp = self.rival_camp
        if camp is not None and not camp["hostile"] and a in camp["members"]:
            camp["hostile"] = True
            camp["friendly"] = 0
            self.say_all("The other tribe is furious! They grab their clubs...", RED)

    def rival_killed(self, a):
        for item in getattr(a, "loot", []):
            self.drop(item, a.x, a.y, 1, spread=0.5)

    def trade(self, pr):
        p = self.player
        camp = self.rival_camp
        if camp is None or not camp["members"]:
            self.say("An abandoned totem. Nobody's left to trade with.", GREY)
            return
        offer, value = [], 0
        for item in TRADE_FOOD:
            while p.count(item) and len(offer) < 4 and value < 60:
                p.take(item)
                offer.append(item)
                value += ITEMS[item]["food"]
        if not offer:
            self.say("The other tribe's totem. Bring food here to trade (fruit, berries or meat).", GREY)
            return
        if camp["hostile"] and value < 60:
            for item in offer:
                p.add(item)
            self.say("They're still angry with you. A bigger offering (lots of meat) might calm them.", RED)
            return
        gift = random.choice(RIVAL_GIFTS)
        p.add(gift)
        camp["hostile"] = False
        was = camp["friendly"]
        camp["friendly"] += 2 if self.has_trophy("shell") else 1         # they like a fellow shell-wearer
        self.sfx.play("grunt_win", 0.8)
        self.say("You leave %s. The other tribe grunts happily and gives you: %s!" % (", ".join(offer), gift), GOLD)
        if was == 0:
            self.say_all("The other tribe is friendly now - no more stealing.", GOLD)

    # ================================================================ events
    def update_events(self, dt):
        L = self.level
        self.event_t -= dt
        if self.event_t <= 0:
            self.event_t = random.uniform(240, 420) / (1 + 0.2 * (L - 1))
            opts = [("stampede", 3)]
            if not self.is_night():
                opts.append(("eclipse", 2))
            if self.island.lava_tiles or self.quirk == "volcano":
                opts.append(("eruption", 9 if self.quirk == "volcano" else 3))
            if self.quirk == "volcano":
                self.event_t *= 0.6                         # the mountain never sleeps for long
            kind = random.choices([o[0] for o in opts], [o[1] for o in opts])[0]
            getattr(self, "start_" + kind)()
        if self.eclipse_t > 0:
            self.eclipse_t -= dt
        if self.eruption_t > 0:
            self.eruption_t -= dt
            if random.random() < dt * (1.4 + 0.15 * L):
                living = [q for q in self.players if not q.dead]
                if living:
                    q = random.choice(living)
                    ang = random.uniform(0, 2 * math.pi)
                    r = random.uniform(0, 12)
                    x, y = q.x + math.cos(ang) * r, q.y + math.sin(ang) * r
                    if not self.under_rock(x, y):
                        self.meteors.append([x, y, 1.8])
            if self.eruption_t <= 0:
                self.weather.force = None
                self.say_all("The mountain falls quiet again.", GREY)
        for m in self.meteors[:]:
            m[2] -= dt
            if m[2] <= 0:
                self.meteors.remove(m)
                self.meteor_impact(m[0], m[1])

    def start_eclipse(self):
        self.eclipse_t = 60.0
        self.say_all("The sun goes dark! An eclipse... the night hunters stir.", WARN)
        self.sfx.play("howl", 0.8)

    def start_eruption(self):
        self.eruption_t = 40.0
        self.weather.force = "smoke"
        self.shake = 1.2
        self.sfx.play("roar", 1.0)
        self.say_all("KA-BOOM! The volcano erupts - watch for falling rocks (look for their shadows)!", RED)

    def under_rock(self, x, y, room=3):
        """In a cave, or near enough that a falling rock (and its fire) would reach inside?"""
        isl = self.island
        return any(isl.biome_at(x + i, y + j) == CAVE for i in range(-room, room + 1) for j in range(-room, room + 1))

    def meteor_impact(self, x, y):
        self.sfx.play("rock_break", 1.0, (x, y), self)
        self.shake = max(self.shake, 0.5)
        src = type("Rock", (), {"x": x, "y": y, "name": "a falling rock from the volcano"})()
        for q in self.players:
            if not q.dead and math.hypot(q.x - x, q.y - y) < 1.5:
                with self.as_player(q):
                    self.hurt_player(18, src)
                    if not q.dead:
                        self.launch(q, x, y, 4.0)
        for a in self.animals[:]:
            if math.hypot(a.x - x, a.y - y) < 1.5 + a.radius:
                a.health -= 25
                a.flash = 0.15
                if a.health <= 0:
                    self.kill_animal(a)
        if random.random() < 0.4:
            self.ignite(x, y, 1.5)
        if random.random() < 0.5 and self.island.height(x, y) > 0:
            self.pickups.append(Pickup("Hard Rock", x, y, delay=0.5))

    def start_stampede(self):
        living = [q for q in self.players if not q.dead]
        kinds = [s for s in STAMPEDERS if s in self.species]
        if not living or not kinds:
            return
        sp = self.species[random.choice(kinds)]
        q = random.choice(living)
        herd = []
        for _attempt in range(16):                      # find a direction with land to run across
            ang = random.uniform(0, 2 * math.pi)
            cx, cy = math.cos(ang), math.sin(ang)
            dist = random.choice((45, 38, 30))
            sx, sy = q.x - cx * dist, q.y - cy * dist
            tx, ty = q.x + cx * 60, q.y + cy * 60
            herd = []
            for k in range(random.randint(8, 12)):
                off = (k - 5) * 2.4 + random.uniform(-0.8, 0.8)
                back = random.uniform(0, 8)
                x, y = sx - cy * off - cx * back, sy + cx * off - cy * back
                if not (4 < x < MAP - 4 and 4 < y < MAP - 4) or self.island.height(x, y) < 0.1 or                         self.blocked(x, y, sp.radius):
                    continue
                a = Animal(sp, x, y, herd)
                a.stampede = (tx - cy * off, ty + cx * off)
                a.stampede_t = 40.0
                a.trample = {}
                a.scale *= self.quirk_scale()
                herd.append(a)
            if len(herd) >= 5:
                break
        if len(herd) < 3:
            return
        self.animals.extend(herd)
        self.shake = 1.0
        self.say_all("The ground rumbles... a %s STAMPEDE! Get out of the way!" % sp.name, RED)
        self.sfx.play(sp.sounds[0], 1.0)

    def stampede_update(self, a, dt):
        a.stampede_t -= dt
        tx, ty = a.stampede
        d = math.hypot(tx - a.x, ty - a.y)
        if d < 2 or a.stampede_t <= 0:
            a.dead = True
            if a in self.animals:
                self.animals.remove(a)
            return
        speed = max(a.sp.charge, a.sp.speed * 1.7)
        vx, vy = (tx - a.x) / d * speed, (ty - a.y) / d * speed
        vx, vy = a.steer(self, vx, vy, dt, 6.0)
        a.facing = math.atan2(vy, vx)
        a.move(self, vx, vy, dt)
        a.anim = "walk"
        a.anim_t += dt * speed / max(0.1, a.sp.speed)
        for q in self.players:
            if q.dead or q.alt > 0.5:
                continue
            if math.hypot(q.x - a.x, q.y - a.y) < a.radius + 0.5 and a.trample.get(id(q), 0) < self.time:
                a.trample[id(q)] = self.time + 2.0
                with self.as_player(q):
                    self.animal_hits_player(a, a.sp.attack * 0.6, charge=True)

    def eclipse_dark(self):
        e = self.eclipse_t
        if e <= 0:
            return 0.0
        return 0.95 * min(1.0, min(60 - e, e) / 8)

    def draw_meteors(self):
        cam = self.cam
        for x, y, t in self.meteors:
            gz = self.island.ground(x, y)
            sx, sy = cam.to_screen(x, y, gz)
            k = 1 - t / 1.8
            r = max(2, self.px(8 + 22 * k))
            sh = pygame.Surface((r * 2, r), pygame.SRCALPHA)
            pygame.draw.ellipse(sh, (0, 0, 0, int(60 + 120 * k)), (0, 0, r * 2, r))
            self.screen.blit(sh, (sx - r, sy - r / 2))
            fx, fy = cam.to_screen(x, y, gz + t * 9)
            pygame.draw.circle(self.screen, (255, 120, 30), (fx, fy), self.px(9))
            pygame.draw.circle(self.screen, (90, 60, 50), (fx, fy), self.px(6))

    # ================================================================ quirks
    def quirk_scale(self):
        return {"tiny": 0.6, "giant": 1.35, "gigantism": 2.0}.get(self.quirk, 1.0)

    def quirk_spawn_mult(self, thing):
        if self.quirk == "barren" and thing in ("tree", "palm", "dead_tree", "pine", "coconut_palm", "banana_tree"):
            return 0.25
        if self.quirk == "winter" and thing in ("palm", "desert_shrub", "coconut_palm", "banana_tree"):
            return 0.12                                     # palms don't like the snow
        if self.quirk == "winter" and thing in ("berry_bush", "Red Fruit"):
            return 0.4                                      # slim pickings in winter
        if self.quirk == "volcano" and thing in ("tree", "palm", "pine", "bush", "grass", "coconut_palm", "banana_tree"):
            return 0.6
        if self.quirk == "bounty":
            return 2.0 if thing == "berry_bush" else (1.7 if thing in ITEMS else 1.0)
        return 1.0

    def apply_quirk_to_animal(self, a):
        k = self.quirk_scale()
        if k != 1.0:
            a.scale *= k
            a.radius *= k
            a.shadow *= k
            mult = {"tiny": 0.5, "giant": 1.7, "gigantism": 3.2}[self.quirk]
            a.max_health = a.health = a.health * mult
            a.power = {"tiny": 0.6, "giant": 1.3, "gigantism": 1.8}[self.quirk]

    WINTER_BEASTS = {"smilodon": 4.0, "mammoth": 4.0, "rhino": 2.0, "direwolf": 1.6, "elk": 1.6, "cavebear": 1.5,
                     "boar": 0.8, "hyena": 0.8}

    def quirk_species_mult(self, sp):
        """How many groups of this species the island's quirk wants, relative to normal."""
        if self.quirk == "gigantism":
            return 0.35                                    # few beasts... but huge
        if self.quirk == "winter":
            if sp.id in self.WINTER_BEASTS:
                return self.WINTER_BEASTS[sp.id]
            return 0.15                                    # the cold-blooded and the tropical mostly stay away
        if getattr(self, "season", "") == "winter":        # winter on an ordinary island: the furry beasts come
            return self.WINTER_BEASTS.get(sp.id, 0.6)
        return 1.0

    def island_kind(self):
        return self.quirk if self.quirk in ("volcano", "winter") else None

    def roll_quirks(self, n):
        keys = list(QUIRKS)
        random.shuffle(keys)
        return keys[:n]

    # ================================================================ voyage
    def start_voyage(self, big):
        self.voyage = {"big": big, "options": self.roll_quirks(2 if big else 1), "pick": 0}

    def voyage_pick(self, d):
        v = self.voyage
        if v and len(v["options"]) > 1:
            v["pick"] = (v["pick"] + d) % len(v["options"])

    def draw_voyage(self, y):
        v = self.voyage
        if not v:
            return
        opts = v["options"]
        from .ui import wrap
        w, gap = 380, 24
        # every box is as tall as the longest description needs (wrapped to fit inside)
        wrapped = [wrap(QUIRKS[q][1], self.font, w - 32) for q in opts]
        lh = self.font.get_linesize()
        h = 50 + lh * max(len(ls) for ls in wrapped) + 14
        x0 = WIDTH / 2 - (len(opts) * w + (len(opts) - 1) * gap) / 2
        for k, q in enumerate(opts):
            name = QUIRKS[q][0]
            x = x0 + k * (w + gap)
            sel = k == v["pick"]
            box = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(box, (28, 22, 16, 235), (0, 0, w, h), border_radius=8)
            self.screen.blit(box, (x, y))
            pygame.draw.rect(self.screen, GOLD if sel else GREY, (x, y, w, h), 3 if sel else 1, border_radius=8)
            self.text(name, (x + w / 2, y + 22), self.big if self.big.size(name)[0] < w - 24 else self.font,
                      GOLD if sel else WHITE, center=True)
            for i, line in enumerate(wrapped[k]):
                self.text(line, (x + w / 2, y + 52 + lh * i + lh / 2), self.font, WHITE, center=True)
        if len(opts) > 1:
            self.text("The Big Raft lets you choose - Left / Right to pick", (WIDTH / 2, y + h + 18), self.font, (215, 205, 185),
                      center=True, plate=True)

    # ================================================================ HUD bits
    def draw_boss_bar(self):
        p = self.player
        for a in self.animals:
            if getattr(a, "boss", False) and abs(a.x - p.x) < 24 and abs(a.y - p.y) < 24:
                frac = a.health / a.max_health if self.client is None else getattr(a, "hp_frac", 1.0)
                w = 420
                x, y = WIDTH / 2 - w / 2, getattr(self, "boss_y", 34)     # (lower in the compact HUD)
                pygame.draw.rect(self.screen, (15, 12, 9), (x, y, w, 14), border_radius=4)
                pygame.draw.rect(self.screen, (170, 40, 40), (x + 2, y + 2, max(0, (w - 4) * frac), 10), border_radius=3)
                self.text(a.name.upper(), (WIDTH / 2, y + 16), self.font, (240, 170, 120), center=True)
                return

    def update_extras(self, dt):
        """Host, once a frame."""
        self.rot_pickups(dt)
        self.update_racks(dt)
        self.update_fires(dt)
        self.update_events(dt)
        self.update_rivals(dt)
        self.update_features(dt)
        if self.boss_say_t > 0:
            self.boss_say_t -= dt
            if self.boss_say_t <= 0 and getattr(self, "boss", None) is not None and not self.boss.dead:
                self.say_all("Something huge rules this island: %s. Its lair is heaped with treasure..." %
                             self.boss.title, WARN)

"""Animals: species from data/animals.csv and the behaviour they share.

Carnivores hunt (more at night, some track you from afar); torches and campfires repel most of them.
Herbivores keep to themselves; hit one and it may fight back - the bigger it is, the more likely - and
herd animals defend each other and their calves. Each species' `special` is implemented in Animal below.
"""
import csv
import heapq
import math
import os
import random

from .config import DATA
from .entities import Creature, FIRE_FEAR
from .items import ITEMS

SIZE_RADIUS = {"tiny": 0.25, "small": 0.4, "medium": 0.6, "large": 0.95, "huge": 1.6}
SIZE_FIGHT = {"tiny": 0.2, "small": 0.35, "medium": 0.5, "large": 0.8, "huge": 1.0}   # chance to fight back when hit
SIZE_GROUPS = {"tiny": 1.0, "small": 1.0, "medium": 0.8, "large": 0.55, "huge": 0.3}  # groups per 10k land tiles (x0.6)
FIXED_GROUPS = {"trex": 1, "spino": 1, "bronto": 1}                                    # one of each per island
ARMOURED = {"ankylo", "glypto"}
SIZE_RANK = {"tiny": 0, "small": 1, "medium": 2, "large": 3, "huge": 4}
RADIUS = {"galli": 0.6}     # body radius for species drawn bigger than their size class (gallimimus: 2x, still "small")
PACK_HUNTERS = {"raptor", "direwolf", "compy", "hyena"}      # with packmates around they take prey one size up
DEFEND_HERD = {"mammoth", "trike"}         # hit one and the whole herd turns on you
RALLY = {"mammoth", "trike", "stego"}       # a predator attacks one and the herd (and any of their kind nearby) gang up on it
TAIL_SWING = {"stego": 1.9, "ankylo": 1.7}  # fight with the tail (how far it reaches past the body): turn their back, then swing
SPIN_RATE = 5.5                             # rad/s: how fast they swing round to put the tail toward you
APEX = {"trex"}                             # hunts even the giants (and pays for it when the herd rallies)
CALVES = {"mammoth", "trike"}
CHARGE_HIT_KNOCK = {"pachy": 5.0, "rhino": 4.5, "trike": 4.5, "mammoth": 4.0, "boar": 2.5, "elk": 3.0, "smilodon": 2.0,
                    "cavebear": 3.0, "utah": 2.0, "trex": 4.0, "megalania": 2.0}
# (alert, hurt, die) sound names from assets/sfx
SOUNDS = {
    "compy": ("chirp", "chirp", "chirp"), "raptor": ("raptor_screech", "raptor_hurt", "raptor_die"),
    "dilo": ("hiss", "raptor_hurt", "raptor_die"), "utah": ("raptor_screech", "raptor_hurt", "raptor_die"),
    "trex": ("roar", "roar", "roar"), "ptera": ("raptor_screech", "raptor_hurt", "raptor_die"),
    "spino": ("roar", "bellow", "roar"), "direwolf": ("howl", "growl", "growl"), "smilodon": ("growl", "growl", "roar"),
    "cavebear": ("roar", "growl", "roar"), "hyena": ("growl", "chirp", "growl"), "megalania": ("hiss", "hiss", "hiss"),
    "galli": ("chirp", "chirp", "chirp"), "para": ("honk", "honk", "bellow"), "pachy": ("bellow", "bellow", "bellow"),
    "trike": ("bellow", "bellow", "bellow"), "stego": ("bellow", "bellow", "bellow"), "ankylo": ("bellow", "bellow", "bellow"),
    "bronto": ("bellow", "bellow", "bellow"), "mammoth": ("trumpet", "trumpet", "trumpet"), "rhino": ("bellow", "squeal", "bellow"),
    "sloth": ("bellow", "bellow", "bellow"), "glypto": ("bellow", "bellow", "bellow"), "elk": ("bellow", "bellow", "bellow"),
    "boar": ("squeal", "squeal", "squeal"), "beaver": ("chirp", "chirp", "chirp"), "dodo": ("honk", "honk", "honk"),
    "bat": ("squeak", "squeak", "squeak"), "hermit_crab": ("click", "click", "click"),
}


class Species:
    def __init__(self, row):
        self.id = row["id"]
        self.name = row["name"]
        self.carnivore = row["category"] == "carnivore"
        self.size = row["size"]
        self.health = float(row["health"])
        self.attack = float(row["attack"])
        self.rate = float(row["attack_rate_s"])
        self.speed = float(row["speed"])
        self.charge = float(row["charge_speed"]) if row["charge_speed"] else 0.0
        self.aggression = int(row["aggression"])
        self.active = set(row["active"].split("|"))
        self.fire = row["fire"]
        self.habitat = row["habitat"].split("|")
        lo, _, hi = row["group"].partition("-")
        self.group = (int(lo), int(hi or lo))
        self.drops = []
        for part in row["drops"].split(";"):
            part = part.strip()
            if not part:
                continue
            name, _, n = part.rpartition(" x")
            if not name or not n.isdigit():
                name, n = part, "1"
            if name not in ITEMS:
                print("!! animals.csv: %s drops unknown item %r" % (self.id, name))
                continue
            self.drops.append((name, int(n)))
        self.radius = RADIUS.get(self.id, SIZE_RADIUS.get(self.size, 0.6))
        self.asset = "raptor" if self.id == "raptor" else "animal_" + self.id
        self.flying = self.id in ("ptera", "bat")
        self.armoured = self.id in ARMOURED
        self.territory = 8.0 if self.id == "rhino" else 5.0
        self.sounds = SOUNDS.get(self.id, ("bellow", "bellow", "bellow"))
        self.night_hunter = self.carnivore and ("night" in self.active or "dusk" in self.active)


def load_species():
    path = os.path.join(DATA, "animals.csv")
    out = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(l for l in fh if not l.startswith("#")):
            if row.get("id"):
                try:
                    sp = Species(row)
                    out[sp.id] = sp
                except (ValueError, KeyError) as e:
                    print("!! animals.csv: bad row", row.get("id"), e)
    return out


class Spit:
    """Dilophosaurus venom glob."""
    def __init__(self, x, y, tx, ty, owner):
        d = max(0.1, math.hypot(tx - x, ty - y))
        self.x, self.y = x, y
        self.vx, self.vy = (tx - x) / d * 10, (ty - y) / d * 10
        self.life = d / 10 + 0.3
        self.owner = owner


class Animal(Creature):
    avoid_hazard = True

    def __init__(self, sp, x, y, herd=None, calf=False):
        super().__init__(x, y)
        self.sp = sp
        self.calf = calf
        self.scale = 0.55 if calf else 1.0
        self.max_health = self.health = sp.health * (0.3 if calf else 1.0)
        self.radius = sp.radius * self.scale
        self.shadow = sp.radius * 1.1 * self.scale
        self.big = sp.size in ("large", "huge") and not calf
        self.herd = herd if herd is not None else [self]
        self.stag = True                      # elk: only stags fight back (set by the spawner)
        self.state = "wander"
        self.angry = 0.0
        self.rage = 0.0            # hits taken from people (cools off): furious beasts brave the firelight
        self.hit_t = 0.0           # just got hit
        self.bold_t = 0.0          # charging into the firelight right now
        self.spooked_t = 0.0       # chased off from a campfire: keeps away from it for a while
        self.prowl_t = 0.0         # how long it's been prowling at the edge of someone's firelight
        self.patience = random.uniform(25, 45)   # ...before it rushes in anyway
        self.scared = 0.0
        self.cooldown = 0.0
        self.charge_t = 0.0
        self.charge_cd = random.uniform(0.3, 1.5)
        self.charge_dir = 0.0
        self.charge_hit = False
        self.spit_cd = random.uniform(0.2, 0.8)
        self.dare = random.uniform(2, 5)
        self.think = 0.0
        self.target = None
        self.hit_done = False
        self.alerted = False
        self.fleeing = False       # once spooked, keeps running until well clear (no stop-start twitching)
        self.dodge = 0.0           # flee angle offset while steering round something in the way
        self.dodge_t = 0.0
        self.stuck_t = 0.0
        self.vx = self.vy = 0.0    # smoothed velocity
        # animal vs animal: predators get hungry and hunt smaller animals; prey flees or fights back
        self.appetite = random.uniform(20, 200) if sp.carnivore and not sp.flying else 1e9
        self.hunt_think = random.uniform(0, 2)
        self.quarry = None         # the animal it's hunting
        self.foe = None            # an animal it's fighting back against
        self.foe_t = 0.0
        self.threat = None         # a predator hunting it
        self.threat_t = 0.0
        self.eating = 0.0          # seconds left eating a kill
        self.meal = None           # (x, y, species, calf) of the kill: leftovers are dropped when it's done
        self.lure = None           # tossed food it's heading for
        self.lure_think = random.uniform(0, 0.6)
        self.sated_t = 0.0         # just ate something tossed to it: lazy, much less interested in you
        self.stuck_pit = None      # fallen into a spike pit
        self.wall_cd = 0.0
        self.on_path = False
        self.tangle_t = 0.0        # bola round its legs
        self.sticky_t = 0.0        # tar spear
        self.power = 1.0           # damage multiplier (giants, bosses)
        self.avoid_side = 1        # which way it's steering round an obstacle (kept for a moment: no dithering)
        self.avoid_t = 0.0
        self.path = None           # waypoints round obstacles while chasing
        self.repath = 0.0
        self.ai_acc = 0.0          # time saved up while waiting for its turn to think (Performance settings)
        self.going = (0.0, 0.0, 0.0, 0.0)   # how x, y, height and legs were changing at its last turn
        self.los_t = 0.0           # when to re-check the straight line to the target
        self.los_clear = True
        self.alt = (2.4 if sp.id == "bat" else 5.0) if sp.flying else 0.0
        self.land_height = -99 if sp.flying else (-1.4 if "shallows" in sp.habitat else -0.2)
        self.min_height = self.land_height
        size_k = {"tiny": 1.5, "small": 1.2, "medium": 1.0, "large": 0.8, "huge": 0.6}[sp.size]
        self.walk_fps = 8 * size_k
        self.attack_len = max(0.35, min(0.8, sp.rate * 0.45))

    @property
    def name(self):
        t = getattr(self, "title", None)
        return t if t else ("young " if self.calf else "") + self.sp.name

    def move(self, game, vx, vy, dt):
        k = 0.12 if self.tangle_t > 0 else (0.5 if self.sticky_t > 0 else 1.0)
        super().move(game, vx * k, vy * k, dt)

    def frame(self, game):
        return self.anim_frame(game, self.sp.asset, self.scale)

    def anim_frame(self, game, asset, scale=1.0):
        d = game.cam.sprite_dir(self.facing)
        if self.attack_t >= 0:
            n = game.sprites.frames(asset, "attack")
            return game.sprites.get(asset, "attack", d, min(n - 1, int(self.attack_t / self.attack_len * n)), scale)
        if self.anim == "walk":
            return game.sprites.get(asset, "walk", d, int(self.anim_t * self.walk_fps), scale)
        return game.sprites.get(asset, "idle", d, 0, scale)

    # ------------------------------------------------------------------ tail fighters (stegosaurus, ankylosaur)
    def tail_reach(self):
        """How far the tail swing reaches from its middle (None: it doesn't fight with its tail)."""
        extra = TAIL_SWING.get(self.sp.id)
        return None if extra is None or self.calf else self.radius + extra

    def tail_turn(self, tx, ty, dt):
        """Swing round to put the tail toward (tx, ty). True once it's lined up to strike."""
        away = math.atan2(self.y - ty, self.x - tx)
        diff = (away - self.facing + math.pi) % (2 * math.pi) - math.pi
        if abs(diff) < 0.35:
            return True
        step = SPIN_RATE * dt
        self.facing += max(-step, min(step, diff))
        self.spin_t = 0.15                              # (legs shuffle while it turns on the spot)
        return False

    def tail_hits(self, tx, ty, r=0.0):
        """Is something at (tx, ty) (radius r) inside the sweep of the tail: behind or beside it, in reach?"""
        reach = self.tail_reach()
        dx, dy = tx - self.x, ty - self.y
        d = math.hypot(dx, dy)
        if reach is None or d > reach + r + 0.5:
            return False
        return d < self.radius + r or (dx * math.cos(self.facing) + dy * math.sin(self.facing)) / d < 0.4

    # ------------------------------------------------------------------ crowding
    def spread_out(self, game, dt, tx=None, ty=None):
        """Don't pile up on one spot: ease apart from others on the same level (fliers from fliers, walkers from
        walkers), the small giving way to the big. With a target (tx, ty) it fans out round it - sliding to the
        side rather than backing off - so a group surrounds its prey instead of stacking on it."""
        fly = self.sp.flying
        gap = 0.8 + self.radius * 2 if fly else 0.25      # (fliers need room for their wings: pteranodons more than bats)
        px = py = 0.0
        for o in game.animals:
            if o is self or o.dead or o.sp.flying != fly:
                continue
            dx, dy = self.x - o.x, self.y - o.y
            need = self.radius + o.radius + gap
            if abs(dx) >= need or abs(dy) >= need:
                continue
            d = math.hypot(dx, dy)
            if d >= need:
                continue
            if d < 0.01:                                    # exactly on top: split along a fixed per-animal angle
                a = (id(self) // 16) % 628 / 100.0
                dx, dy, d = math.cos(a), math.sin(a), 1.0
            k = (need - d) / need * (2 * o.radius / (self.radius + o.radius))
            px += dx / d * k
            py += dy / d * k
        if not (px or py):
            return
        if tx is not None:
            ax, ay = tx - self.x, ty - self.y
            ad = math.hypot(ax, ay)
            if ad > 0.01:
                ax, ay = ax / ad, ay / ad
                along = px * ax + py * ay
                side = -px * ay + py * ax                   # push across the line to the target
                mag = math.hypot(px, py)
                if abs(side) < 0.4 * mag:                   # queued straight behind another: pick a side and go round
                    side = mag * (0.8 if (id(self) // 16) % 2 else -0.8)
                if along < 0:
                    along *= 0.3                            # (don't get shoved away from the fight)
                px, py = ax * along - ay * side, ay * along + ax * side
        speed = 3.5 if fly else 3.0
        if fly:
            self.x += px * speed * dt
            self.y += py * speed * dt
        else:
            self.move(game, px * speed, py * speed, dt)

    # ------------------------------------------------------------------ behaviour
    def is_active(self, game):
        a = self.sp.active
        night = game.is_night()
        return ("both" in a or (night and "night" in a) or (not night and "day" in a) or
                ("dusk" in a and game.darkness() > 0.15))

    def update(self, game, dt):
        if game.animal_pre_update(self, dt):
            return
        if self.stuck_pit is not None:                      # caught in a spike pit: thrashing, going nowhere
            self.anim, self.vx, self.vy = "idle", 0.0, 0.0
            self.flash = max(self.flash, 0.0)
            return
        sp, p = self.sp, game.player
        dx, dy = p.x - self.x, p.y - self.y
        dist = max(0.01, math.hypot(dx, dy))
        night, torch = game.is_night(), game.torch_lit()
        active = self.is_active(game)
        self.rage = max(0.0, self.rage - dt * 0.08)
        self.wall_cd -= dt
        for attr in ("angry", "scared", "cooldown", "charge_cd", "spit_cd", "think", "dare", "hit_t", "bold_t", "spooked_t"):
            setattr(self, attr, getattr(self, attr) - dt)
        if self.dare < -1.4:
            self.dare = random.uniform(3, 6)

        # how keen is it, and how far does it notice you?
        a = 0 if self.calf else sp.aggression + ((game.diff["aggr"] - game.fear_bonus(self)) if sp.carnivore else 0)
        if sp.carnivore:
            if not active:
                a -= 4                                   # resting: only snaps if you get right up close
            elif night and not torch:
                a += 1
            if torch and sp.fire in ("repelled", "wary"):
                a -= 1
            self.sated_t -= dt
            if self.sated_t > 0:
                a -= 3                                   # full: can't be bothered with you
            if sp.id == "hyena" and p.health < 50:
                a += 3                                   # smells weakness
        stealth = game.stealth()
        sight = (4 + max(a, 0) * 1.4) * stealth
        if sp.carnivore and night and not torch and active:
            sight *= 1.4
        if a >= 9 and active:
            sight = max(sight, 24 * stealth)
        if not sp.carnivore and not active:
            sight *= 0.6

        hostile = self.angry > 0 and not self.calf and p.health > 0
        if not hostile and p.health > 0 and not self.calf:
            if sp.carnivore:
                hostile = (a >= 5 and dist < sight) or (a >= 3 and dist < 2.5)
            elif a >= 5 and dist < sp.territory * stealth:
                hostile = True
        # --- other animals: hunting when hungry, fighting back, running from hunters
        self.appetite -= dt
        self.hunt_think -= dt
        self.foe_t -= dt
        self.threat_t -= dt
        if self.quarry is not None and self.quarry.dead:
            self.quarry = None
        foe = self.foe if (self.foe is not None and not self.foe.dead and self.foe_t > 0) else None
        threat = self.threat if (self.threat is not None and not self.threat.dead and self.threat_t > 0) else None
        if (sp.carnivore and not self.calf and self.appetite <= 0 and self.quarry is None and
                self.eating <= 0 and self.hunt_think <= 0 and not (hostile and dist < 4)):
            self.hunt_think = 1.5
            # active hunters range far; a resting one still ambushes anything that wanders close
            self.quarry = game.find_quarry(self, 25.0 if active else 8.0)
            if self.quarry is not None and sp.id in PACK_HUNTERS:
                for m in self.herd:                          # the pack hunts together
                    if m is not self and not m.dead and m.quarry is None:
                        m.quarry = self.quarry
        # big hunters go for whatever's nearest: an animal closer than you gets chased instead (unless you hurt it)
        if (sp.carnivore and not self.calf and not sp.flying and SIZE_RANK.get(sp.size, 2) >= 3 and hostile and
                self.angry <= 0 and self.eating <= 0 and self.hunt_think <= 0):
            self.hunt_think = 1.0
            near = game.find_quarry(self, min(dist - 0.5, 25.0)) if dist > 1.0 else None
            if near is not None:
                self.quarry = near
            elif self.quarry is not None and math.hypot(self.quarry.x - self.x, self.quarry.y - self.y) > dist + 2:
                self.quarry = None                           # you're the nearer meal now
        tgt = None                                           # an animal target instead of the player
        qd = math.hypot(self.quarry.x - self.x, self.quarry.y - self.y) if self.quarry is not None else 99.0
        if foe is not None and not (self.angry > 0 and dist < 3):
            tgt = foe
        elif self.quarry is not None and self.eating <= 0 and not (self.angry > 0 or dist < min(3, qd)):
            tgt = self.quarry
        if tgt is not None:
            hostile = True
            dx, dy = tgt.x - self.x, tgt.y - self.y
            dist = max(0.01, math.hypot(dx, dy))
            if tgt is self.quarry and dist < 18:
                tgt.threat, tgt.threat_t = self, 2.0         # it knows it's being hunted
        eating_now = self.eating > 0 and tgt is None and not (hostile and dist < 3)
        if self.eating > 0 and tgt is None:
            self.eating -= dt
            if self.eating <= 0:
                game.leftovers(self)
        if threat is not None and tgt is None and not hostile:
            if (sp.carnivore or sp.aggression >= 3) and not self.calf:
                self.foe, self.foe_t = threat, 8.0           # brave ones turn and fight
            else:
                self.fleeing = True
        flee = False
        if not hostile:
            trigger = {0: 9, 1: 6, 2: 4}.get(a, 2.5) * stealth
            if self.fleeing:
                if dist > trigger * 2.8 and self.scared <= 0:
                    self.fleeing = False                 # safe now: settle down
            elif not sp.carnivore and dist < trigger:
                for m in self.herd:                      # the whole flock bolts together
                    m.fleeing = True
            elif self.health < self.max_health * 0.25 and sp.size in ("tiny", "small", "medium"):
                self.fleeing = True
            flee = self.fleeing or self.scared > 0
            if threat is not None and not flee:
                flee = True
        else:
            self.fleeing = False
        # tossed food: predators go for meat, timid herbivores for fruit (unless you've just been hitting them)
        lure = None
        if self.eating <= 0 and not self.calf and self.angry <= 2 and self.bold_t <= 0 and tgt is None and not sp.flying:
            want = "meat" if sp.carnivore else ("fruit" if sp.aggression <= 2 and self.scared <= 0 else None)
            if want:
                if self.lure is not None and self.lure not in game.pickups:
                    self.lure = None
                self.lure_think -= dt
                if self.lure is None and self.lure_think <= 0:
                    self.lure_think = 0.6
                    self.lure = game.find_lure(self, want, 20.0 if want == "meat" else 10.0)
                if self.lure is not None and not (hostile and dist < 2.5):
                    lure = self.lure
                    if math.hypot(lure.x - self.x, lure.y - self.y) < self.radius + 0.7:
                        game.eat_lure(self, lure)
                        self.lure = lure = None
                    else:
                        hostile = False
                        flee = False
        tpos = (tgt.x, tgt.y) if tgt is not None else (p.x, p.y)
        # hunters wade into the shallows after you (as deep as you can go); otherwise they keep to dry land
        self.min_height = min(self.land_height, -0.5) if hostile else self.land_height
        if hostile and not self.alerted and tgt is None:
            self.alerted = True
            game.animal_alert(self)
        elif not hostile:
            self.alerted = False

        fire = None if sp.fire == "unafraid" or sp.flying else game.nearest_fire(self.x, self.y)
        pf = None if sp.fire == "unafraid" else game.nearest_fire(p.x, p.y)
        safe = pf is not None and pf[2] < FIRE_FEAR            # you're camped by a fire
        repelled = torch and sp.fire == "repelled" and self.angry <= 3
        wary = torch and sp.fire == "wary" and self.angry <= 0 and self.dare > 0
        if tgt is not None:                                     # torches / campfires are about the player
            safe = repelled = wary = False
        # packmates close by: a big pack is braver at the fire, a lone one more skittish
        mates = ([m for m in self.herd if m is not self and not m.dead and not m.calf and
                  abs(m.x - self.x) < 20 and abs(m.y - self.y) < 20] if sp.id in PACK_HUNTERS else [])
        pack_n = 1 + len(mates)

        def rush_in(who):
            for m in who:
                if m.bold_t <= 0:
                    m.bold_t = 6.0
                    m.angry = max(m.angry, 8.0)
                    m.spooked_t = 0.0
                    m.prowl_t = 0.0
            game.sfx.play(sp.sounds[0], 0.9, (self.x, self.y), game)

        # provoked at the edge of the firelight: furious enough -> charge in anyway; otherwise run off into the dark
        if tgt is None and sp.fire != "unafraid" and self.hit_t > 0 and self.bold_t <= 0 and (safe or fire is not None):
            need = {"campfire_only": 1, "wary": 2, "repelled": 3}.get(sp.fire, 3)
            if sp.size in ("large", "huge") or sp.aggression >= 8:
                need -= 1
            if sp.id in PACK_HUNTERS:
                need += {1: 1, 2: 0, 3: -1}.get(pack_n, -2)     # alone: +1 hit to dare it; a pack of 4+: 2 fewer
            if self.rage + 0.25 >= max(1, need) and not self.calf and (sp.carnivore or self.angry > 0):
                rush_in([self] + mates)                          # the pack comes in together
            elif self.bold_t <= 0:
                for m in [self] + mates:                         # ...and runs off together
                    m.angry = 0.0
                    m.scared = 7.0                               # a proper run off into the dark
                    m.fleeing = True
                    m.spooked_t = 25.0
                    m.prowl_t = 0.0
                hostile = False
                flee = True
        elif tgt is None and self.spooked_t > 0 and self.bold_t <= 0 and safe and self.angry <= 0:
            hostile = False                                     # learned its lesson: leaves your camp alone for now
            flee = self.fleeing or self.scared > 0
        # left to prowl at the edge long enough, its patience runs out and it rushes in anyway (packs sooner)
        prowling = (tgt is None and hostile and safe and self.bold_t <= 0 and sp.carnivore and not self.calf and
                    sp.fire != "unafraid")
        self.prowl_t = self.prowl_t + dt if prowling else max(0.0, self.prowl_t - dt)
        if prowling and self.prowl_t >= self.patience / (1 + 0.35 * (pack_n - 1)):
            rush_in([self] + mates)
            game.say("The %s%s loses patience!" % (sp.name, " pack" if pack_n > 1 else ""), (230, 120, 90))
        if 0 < self.bold_t <= dt * 1.5:                         # the fury fades: back off into the dark for a while
            self.bold_t = 0.0
            self.angry = 0.0
            self.rage = 0.0
            self.spooked_t = 20.0
            self.scared = 7.0
            self.fleeing = True
            hostile, flee = False, True
        if self.bold_t > 0 and tgt is None:                     # too angry to care about fire or torches
            fire = None
            safe = repelled = wary = False
            hostile = True
            flee = False
        rest = sp.rate * (0.6 if sp.carnivore and night and not torch else 1.0)
        reach = self.radius + (1.2 if sp.size == "huge" else 0.9)
        tail = self.tail_reach()
        self.spin_t = getattr(self, "spin_t", 0.0) - dt

        vx = vy = 0.0
        speed = sp.speed
        mode = "other"
        self.on_path = False
        if tgt is not None and tgt is self.quarry and dist < 9:
            speed *= 1.2                                        # the final sprint
        look = 99.0                                     # never feel further ahead than where it's going
        self.dodge_t -= dt
        if sp.flying:
            low, cruise = (0.8, 2.4) if sp.id == "bat" else (1.0, 5.0)      # bats flit about under the cave roof
            want_alt = low if (hostile and dist < 7 and self.cooldown <= 0) else cruise
            self.alt += (want_alt - self.alt) * min(1, dt * 2.5)
        if self.attack_t >= 0:
            self.attack_t += dt
            if not self.hit_done and self.attack_t > self.attack_len * 0.5:
                self.hit_done = True
                if tail is not None:
                    hit = self.tail_hits(tpos[0], tpos[1], tgt.radius if tgt is not None else 0.3)
                else:
                    hit = dist < reach + 0.5 and (not sp.flying or self.alt < 2.5)
                if hit:
                    if tgt is None:
                        game.animal_hits_player(self, sp.attack)
                    else:
                        game.animal_hits_animal(self, tgt, sp.attack)
            if self.attack_t >= self.attack_len:
                self.attack_t = -1
                self.cooldown = rest
        elif self.charge_t > 0:
            self.charge_t -= dt
            self.facing = self.charge_dir
            vx, vy = math.cos(self.charge_dir) * sp.charge, math.sin(self.charge_dir) * sp.charge
            if not self.charge_hit and dist < self.radius + (tgt.radius if tgt is not None else 0) + 0.75:
                self.charge_hit = True
                if tgt is None:
                    game.animal_hits_player(self, sp.attack, charge=True)
                else:
                    game.animal_hits_animal(self, tgt, sp.attack * 1.25)
        elif eating_now:
            if self.meal:                                       # head down over the kill, now and then a bite
                self.facing = math.atan2(self.meal[1] - self.y, self.meal[0] - self.x)
            if random.random() < dt * 0.8:
                self.attack_t, self.hit_done = 0.0, True
        elif fire and fire[2] < FIRE_FEAR:
            fx, fy = self.x - fire[0], self.y - fire[1]
            fd = max(0.1, fire[2])
            self.facing = math.atan2(fy, fx)
            vx, vy = fx / fd * speed, fy / fd * speed
        elif lure is not None:                              # off after the tossed food
            mode = "free"
            tx, ty = self.nav_target(game, lure.x, lure.y, dt)
            tdx, tdy = tx - self.x, ty - self.y
            td = max(0.01, math.hypot(tdx, tdy))
            look = td
            vx, vy = tdx / td * speed, tdy / td * speed
        elif hostile and sp.size in ("large", "huge") and not self.calf and self.wall_cd <= 0 and                 game.wall_between(self, tpos) is not None:
            wall = game.wall_between(self, tpos)                # a wall in the way: smash straight through it
            wdx, wdy = wall.x - self.x, wall.y - self.y
            wd = max(0.01, math.hypot(wdx, wdy))
            self.facing = math.atan2(wdy, wdx)
            if wd < wall.solid + self.radius + 0.9:
                self.wall_cd = sp.rate
                self.attack_t, self.hit_done = 0.0, True
                game.damage_wall(wall, sp.attack, self)
            else:
                vx, vy = wdx / wd * speed, wdy / wd * speed
        elif hostile:
            close_tail = tail is not None and dist < tail + (tgt.radius if tgt is not None else 0.3) + 0.3
            if not close_tail:
                self.facing = math.atan2(dy, dx)
            if close_tail:                                      # turn its back on you, then swing the tail
                if self.tail_turn(tpos[0], tpos[1], dt) and self.cooldown <= 0:
                    self.attack_t = 0.0
                    self.hit_done = False
                    game.sfx.play(sp.sounds[0], 0.6, (self.x, self.y), game, chance=0.5)
            elif safe and fire and fire[2] < FIRE_FEAR + 1.5:
                pass                                            # prowl at the edge of the firelight
            elif repelled and dist < 5.5:
                vx, vy = -dx / dist * speed * 0.6, -dy / dist * speed * 0.6
            elif wary and dist < 3.4:
                vx, vy = -dx / dist * 2.2, -dy / dist * 2.2
            elif wary and dist < 4.2:
                pass
            elif sp.id == "dilo" and tgt is None and 2.5 < dist < 8 and self.spit_cd <= 0:
                game.spits.append(Spit(self.x, self.y, p.x, p.y, self))
                game.sfx.play("spit", 0.8, (self.x, self.y), game)
                self.spit_cd = 3.5
            elif sp.charge and 3.5 < dist < 13 and self.charge_cd <= 0 and not safe and self.line_clear(game, *tpos):
                self.charge_dir = math.atan2(dy, dx)
                self.charge_t = min(1.8, (dist + 3) / sp.charge)
                self.charge_cd = random.uniform(4, 7)
                self.charge_hit = False
                game.sfx.play("thump" if sp.size in ("large", "huge") else sp.sounds[0], 0.8, (self.x, self.y), game)
            elif dist < reach and self.cooldown <= 0 and (not sp.flying or self.alt < 2.2):
                self.attack_t = 0.0
                self.hit_done = False
            elif dist > reach * 0.8:
                tx, ty = self.nav_target(game, tpos[0], tpos[1], dt)   # straight at its target, or round obstacles
                tdx, tdy = tx - self.x, ty - self.y
                td = max(0.01, math.hypot(tdx, tdy))
                look = td
                vx, vy = tdx / td * speed, tdy / td * speed
                if safe and pf:                                  # never walk into the light
                    nx, ny = self.x + vx * dt * 6, self.y + vy * dt * 6
                    if math.hypot(nx - pf[0], ny - pf[1]) < FIRE_FEAR + 1.0:
                        vx = vy = 0.0
        elif flee:
            mode = "free"
            if threat is not None:                              # run from the hunter, not from you
                ang = math.atan2(self.y - threat.y, self.x - threat.x)
            elif getattr(self, "panic_t", 0) > 0:               # run from the flames
                ang = math.atan2(self.y - self.panic_from[1], self.x - self.panic_from[0])
                speed = max(speed, sp.speed * 1.2)
            else:
                ang = math.atan2(-dy, -dx)
            if sp.id == "dodo":
                ang += math.sin(game.time * 3 + id(self) % 7) * 1.2     # runs in silly circles
            vx, vy = math.cos(ang) * speed, math.sin(ang) * speed
        else:
            mode = "free"
            leader = self.herd[0] if self.herd else self
            if leader is not self and not leader.dead and math.hypot(leader.x - self.x, leader.y - self.y) > 7:
                lx, ly = leader.x - self.x, leader.y - self.y
                ld = math.hypot(lx, ly)
                vx, vy = lx / ld * speed * 0.45, ly / ld * speed * 0.45
            else:
                if self.think <= 0:
                    self.think = random.uniform(1.5, 5)
                    if random.random() < 0.55:
                        ang = random.uniform(0, 2 * math.pi)
                        self.target = (self.x + math.cos(ang) * 6, self.y + math.sin(ang) * 6)
                    else:
                        self.target = None
                if self.target:
                    tx, ty = self.target[0] - self.x, self.target[1] - self.y
                    td = math.hypot(tx, ty)
                    if td < 0.5:
                        self.target = None
                    else:
                        vx, vy = tx / td * speed * 0.35, ty / td * speed * 0.35
            if sp.id == "beaver" and random.random() < dt * 0.02:
                game.beaver_fells_tree(self)

        if (vx or vy) and self.dodge_t > 0:                    # stuck against something a moment ago: sidestep
            c, s_ = math.cos(self.dodge), math.sin(self.dodge)
            vx, vy = vx * c - vy * s_, vx * s_ + vy * c
        elif (vx or vy) and not sp.flying and self.charge_t <= 0 and not self.on_path:
            vx, vy = self.steer(game, vx, vy, dt, look)         # walk round trees, rocks and water
                                                                # (a planned route is already clear of them)
        # steer smoothly instead of snapping between directions (charges stay snappy)
        k = 1.0 if (self.charge_t > 0 or self.attack_t >= 0) else min(1.0, dt * 6)
        self.vx += (vx - self.vx) * k
        self.vy += (vy - self.vy) * k
        if math.hypot(self.vx, self.vy) < 0.15 and not (vx or vy):
            self.vx = self.vy = 0.0
        vx, vy = self.vx, self.vy
        if mode == "free" and math.hypot(vx, vy) > 0.4:
            # turn toward where it's going at a limited rate: no instant about-faces
            diff = (math.atan2(vy, vx) - self.facing + math.pi) % (2 * math.pi) - math.pi
            turn = 7.0 * dt
            self.facing += max(-turn, min(turn, diff))
        if vx or vy:
            if sp.flying:
                self.x += vx * dt
                self.y += vy * dt
            else:
                ox, oy = self.x, self.y
                self.move(game, vx, vy, dt)
                moved = abs(self.x - ox) + abs(self.y - oy)
                if moved < 0.2 * dt * math.hypot(vx, vy):
                    self.target = None
                    if self.charge_t > 0:
                        self.charge_t = 0
                    self.stuck_t += dt
                    if hostile and sp.size in ("large", "huge") and not self.calf and self.wall_cd <= 0:
                        wall = next((q for q in game.props_near(self.x, self.y, 3) if q.kind in ("wall", "spike_wall") and
                                     math.hypot(q.x - self.x, q.y - self.y) < q.solid + self.radius + 0.8), None)
                        if wall is not None:                    # big beasts batter walls down to get at you
                            self.wall_cd = sp.rate
                            self.attack_t, self.hit_done = 0.0, True
                            self.facing = math.atan2(wall.y - self.y, wall.x - self.x)
                            game.damage_wall(wall, sp.attack, self)
                    if self.stuck_t > 0.25 and self.dodge_t <= 0:   # pinned against something: try another way round
                        self.dodge = random.choice((-1.2, 1.2))
                        self.dodge_t = 0.6
                        self.stuck_t = 0.0
                        self.path = None
                else:
                    self.stuck_t = 0.0
            self.anim = "walk"
            self.anim_t += dt * math.hypot(vx, vy) / max(1.5, sp.speed * 0.7)
        elif self.spin_t > 0:                                   # turning on the spot
            self.anim = "walk"
            self.anim_t += dt * 1.2
        else:
            self.anim = "walk" if sp.flying else "idle"
            if sp.flying:
                self.anim_t += dt * 0.6
        if (hostile or sp.flying) and self.charge_t <= 0 and self.attack_t < 0:
            self.spread_out(game, dt, *(tpos if hostile else (None, None)))     # fan out round the target

    # ------------------------------------------------------------------ getting round things
    def collide_r(self):
        # big beasts may brush past trunks (their sprites overlap a little) rather than never fitting through a wood
        return min(self.radius * 0.6, 0.5)

    def clear_at(self, game, x, y):
        return (game.island.height(x, y) >= self.min_height and not game.island.hazard_at(x, y) and
                not game.blocked(x, y, self.collide_r() + 0.05))

    def steer(self, game, vx, vy, dt, look=99.0):
        """Feel ahead; if the way is blocked, take the nearest clear direction (sticking to one side)."""
        spd = math.hypot(vx, vy)
        ang = math.atan2(vy, vx)
        far = min(self.collide_r() + 1.4, look)
        near = min(self.collide_r() + 0.35, far)

        def ok(a):
            c, s = math.cos(a), math.sin(a)
            return (self.clear_at(game, self.x + c * near, self.y + s * near) and
                    self.clear_at(game, self.x + c * far, self.y + s * far))
        self.avoid_t -= dt
        if ok(ang):
            return vx, vy
        side = self.avoid_side if self.avoid_t > 0 else random.choice((-1, 1))
        for step in (0.35, 0.7, 1.05, 1.4, 1.9, 2.4):
            for sgn in (side, -side):
                a = ang + sgn * step
                if ok(a):
                    self.avoid_side = sgn
                    self.avoid_t = 0.6
                    return math.cos(a) * spd, math.sin(a) * spd
        return vx, vy                                          # boxed in: let the slide-along-walls move try

    def carry_on(self, game, dt):
        """Between turns (Performance > Nearby animals): keep going the same way, legs and all, without thinking."""
        vx, vy, vz, legs = self.going
        if self.sp.flying:
            self.x += vx * dt
            self.y += vy * dt
            self.alt += vz * dt
        elif vx or vy:
            Creature.move(self, game, vx, vy, dt)
        self.anim_t += legs * dt

    def take_turn(self, game, dt):
        """Think for all the time saved up, but only move one frame's worth: carry_on has done the rest."""
        step, self.ai_acc = min(max(self.ai_acc, dt), 0.4), 0.0
        x, y, alt, legs = self.x, self.y, self.alt, self.anim_t
        self.update(game, step)
        dx, dy = self.x - x, self.y - y
        if math.hypot(dx, dy) > self.sp.speed * 2.5 * step + 0.5:     # moved bodily (freed from a tree...): leave it there
            self.going = (0.0, 0.0, 0.0, 0.0)
            return
        self.going = (dx / step, dy / step, (self.alt - alt) / step, max(0.0, self.anim_t - legs) / step)
        k = dt / step
        self.x, self.y, self.alt, self.anim_t = x + dx * k, y + dy * k, alt + (self.alt - alt) * k, legs + (self.anim_t - legs) * k

    def walk_to(self, game, tx, ty, speed, dt):
        """Head for (tx, ty) the smart way (tamed animals and tribe cavemen): round obstacles on a planned route,
        and if it stops getting anywhere, sidestep and plan a fresh way round; still wedged after a while, it
        scrambles to the nearest open ground toward where it's going. Moves it, and returns its velocity."""
        if game.blocked(self.x, self.y, self.collide_r() * 0.8, self):  # squeezed inside a tree or rock: step out
            self.unstick(game, tx, ty)
        nx, ny = self.nav_target(game, tx, ty, dt)
        dx, dy = nx - self.x, ny - self.y
        d = max(0.01, math.hypot(dx, dy))
        vx, vy = dx / d * speed, dy / d * speed
        self.dodge_t -= dt
        if self.dodge_t > 0:                                   # sidestepping out of a dead end
            c, s_ = math.cos(self.dodge), math.sin(self.dodge)
            vx, vy = vx * c - vy * s_, vx * s_ + vy * c
        elif not self.on_path:
            vx, vy = self.steer(game, vx, vy, dt, d)
        ox, oy = self.x, self.y
        self.move(game, vx, vy, dt)
        moved = math.hypot(self.x - ox, self.y - oy)
        if speed > 0.3 and moved < 0.3 * speed * dt:
            self.stuck_t += dt
        else:
            self.stuck_t = max(0.0, self.stuck_t - dt * 2)
            self.wedged_t = max(0.0, getattr(self, "wedged_t", 0.0) - dt)
        if self.stuck_t > 0.4 and self.dodge_t <= 0:
            self.path, self.repath = None, 0.0                 # plan a proper route round it...
            self.los_clear, self.los_t = False, 1.5            # (even if the straight line looked clear)
            self.dodge = random.choice((-1.3, 1.3))            # ...and sidestep meanwhile
            self.dodge_t = 0.6
            self.wedged_t = getattr(self, "wedged_t", 0.0) + self.stuck_t
            self.stuck_t = 0.0
            if self.wedged_t > 2.0:                            # nothing's working: scramble free
                self.unstick(game, tx, ty)
                self.wedged_t = 0.0
        return vx, vy

    def unstick(self, game, tx, ty):
        """Hop to the nearest open ground, preferring the side toward (tx, ty)."""
        best = None
        for r in (0.8, 1.4, 2.2, 3.0):
            for k in range(12):
                a = k * math.pi / 6
                x, y = self.x + math.cos(a) * r, self.y + math.sin(a) * r
                if self.clear_at(game, x, y) and not game.blocked(x, y, self.collide_r() + 0.1, self):
                    score = r * 2 + math.hypot(tx - x, ty - y) * 0.5
                    if best is None or score < best[0]:
                        best = (score, x, y)
            if best is not None:
                break
        if best is not None:
            self.x, self.y = best[1], best[2]
            self.path = None
            self.dodge_t = 0.0

    def line_clear(self, game, tx, ty, max_len=16.0):
        dx, dy = tx - self.x, ty - self.y
        d = math.hypot(dx, dy)
        n = int(min(d, max_len) / 0.8)
        for i in range(1, n + 1):
            t = i * 0.8 / d
            if not self.clear_at(game, self.x + dx * t, self.y + dy * t):
                return False
        return True

    def nav_target(self, game, tx, ty, dt):
        """Where to head for now: the target itself if the way is clear, else the next waypoint round the obstacle."""
        self.los_t -= dt
        self.repath -= dt
        if self.los_t <= 0:
            self.los_t = 0.3
            self.los_clear = self.line_clear(game, tx, ty)
        if self.los_clear:
            if self.path is not None:
                self.path, self.repath = None, 0.0
            return tx, ty
        if self.repath <= 0 and game.path_budget > 0:
            game.path_budget -= 1
            self.path = game.find_path(self, tx, ty)
            # no way there at all (you're on a rock, across water...): that's the slowest search of the lot, so
            # wait before trying again instead of repeating it every frame
            self.repath = 1.2 if self.path else random.uniform(2.0, 3.0)
        if self.path:
            while self.path and math.hypot(self.path[0][0] - self.x, self.path[0][1] - self.y) < 0.9:
                self.path.pop(0)
            while len(self.path) > 1 and self.line_clear(game, *self.path[1], max_len=6):   # cut corners
                self.path.pop(0)
            if self.path:
                self.on_path = True
                return self.path[0]
        return tx, ty


def find_path(game, animal, tx, ty, max_nodes=1500):
    """A* over 1 m cells near the animal and its target. Returns a list of (x, y) waypoints, or None."""
    sx, sy = int(animal.x), int(animal.y)
    gx, gy = int(tx), int(ty)
    margin = 14
    x0, x1 = min(sx, gx) - margin, max(sx, gx) + margin
    y0, y1 = min(sy, gy) - margin, max(sy, gy) + margin
    walk = {}

    def ok(c):
        v = walk.get(c)
        if v is None:
            v = x0 <= c[0] <= x1 and y0 <= c[1] <= y1 and animal.clear_at(game, c[0] + 0.5, c[1] + 0.5)
            walk[c] = v
        return v
    start, goal = (sx, sy), (gx, gy)
    openq = [(0.0, 0.0, start)]
    came = {start: None}
    cost = {start: 0.0}
    found = None
    n = 0
    while openq and n < max_nodes:
        _, g, cur = heapq.heappop(openq)
        n += 1
        if abs(cur[0] - goal[0]) <= 1 and abs(cur[1] - goal[1]) <= 1:
            found = cur
            break
        for ddx, ddy, step in ((1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1),
                               (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)):
            nb = (cur[0] + ddx, cur[1] + ddy)
            if not ok(nb):
                continue
            if ddx and ddy and not (ok((cur[0] + ddx, cur[1])) and ok((cur[0], cur[1] + ddy))):
                continue                                   # don't squeeze diagonally between two obstacles
            ng = g + step
            if ng < cost.get(nb, 1e9):
                cost[nb] = ng
                came[nb] = cur
                h = max(abs(nb[0] - gx), abs(nb[1] - gy)) + 0.414 * min(abs(nb[0] - gx), abs(nb[1] - gy))
                heapq.heappush(openq, (ng + h, ng, nb))
    if found is None:
        return None
    pts = []
    c = found
    while c is not None and c != start:
        pts.append((c[0] + 0.5, c[1] + 0.5))
        c = came[c]
    pts.reverse()
    return pts

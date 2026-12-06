"""World objects: props (trees, rocks, structures), pickups, the caveman and thrown missiles."""
import math
import random

from .items import ITEMS

# kind: (solid radius or 0, interact radius, shadow radius, asset list)
PROPS = {
    "palm": (0.25, 1.2, 1.0, ["palm_0", "palm_1"]),
    "coconut_palm": (0.25, 1.3, 1.0, ["coconut_palm"]),
    "banana_tree": (0.3, 1.3, 1.0, ["banana_tree"]),
    "tree": (0.35, 1.3, 1.5, ["tree_0", "tree_1"]),
    "pine": (0.3, 1.3, 1.2, ["pine_0", "pine_1"]),
    "bush": (0.0, 1.0, 0.6, ["bush"]),
    "berry_bush": (0.0, 1.0, 0.6, ["berry_bush"]),
    "grass": (0.0, 0.7, 0.0, ["grass"]),
    "boulder": (0.75, 1.4, 1.0, ["boulder_0", "boulder_1"]),
    "stump": (0.3, 0.9, 0.35, ["stump"]),
    "campfire": (0.45, 1.2, 0.0, ["campfire"]),
    "lean_to": (0.0, 1.6, 1.2, ["lean_to"]),
    "wooden_raft": (0.0, 2.0, 0.0, ["wooden_raft"]),
    "mammoth_skull": (0.7, 1.5, 0.9, ["mammoth_skull"]),
    "ribcage": (0.5, 1.6, 1.0, ["ribcage"]),
    "bone_pile": (0.0, 0.9, 0.0, ["bone_pile"]),
    "dead_tree": (0.3, 1.3, 0.8, ["dead_tree_0", "dead_tree_1"]),
    "desert_shrub": (0.0, 0.8, 0.0, ["desert_shrub"]),
    "basalt": (0.75, 1.4, 1.0, ["basalt_0", "basalt_1"]),
    "wall": (0.8, 1.5, 0.0, ["wall"]),
    "spike_pit": (0.0, 1.2, 0.0, ["spike_pit"]),
    "grass_hut": (0.0, 2.2, 1.6, ["grass_hut"]),
    "drying_rack": (0.0, 1.4, 0.5, ["drying_rack"]),
    "spring": (0.0, 1.5, 0.0, ["spring"]),
    "gate": (0.8, 1.5, 0.0, ["gate"]),
    "spike_wall": (0.75, 1.4, 0.0, ["spike_wall"]),
    "paint_rock": (0.5, 1.4, 0.6, ["paint_rock"]),
    "totem": (0.35, 1.6, 0.4, ["totem"]),
    "big_raft": (0.0, 2.6, 0.0, ["wooden_raft"]),
    "big_boulder": (1.25, 2.0, 1.6, ["boulder_0", "boulder_1"]),
    "copper_ore": (0.75, 1.4, 1.0, ["copper_ore"]),
    "smelter": (0.6, 1.5, 0.8, ["smelter"]),
    "iron_ore": (0.75, 1.4, 1.0, ["iron_ore"]),
    "nest": (0.0, 1.1, 0.0, ["nest"]),
    "hatchery": (0.0, 0.9, 0.0, ["nest"]),
    "sling_turret": (0.45, 1.4, 0.5, ["sling_turret"]),
    "spirit_totem": (0.35, 1.6, 0.4, ["spirit_totem"]),
    "old_painting": (0.5, 1.4, 0.6, ["paint_rock"]),
    "cave_wall": (0.95, 1.6, 0.0, ["boulder_0", "boulder_1", "basalt_0"]),
}
PROP_SCALE = {"big_raft": 1.45, "big_boulder": 1.7, "cave_wall": 1.35}


def blocks(prop, mover):
    """Does this prop stop that mover? Gates let cavemen (and tame wolves) through."""
    return prop.solid and not (prop.kind == "gate" and getattr(mover, "gate_pass", False))


class Entity:
    radius = 0.0
    solid = 0.0
    shadow = 0.4
    big = False

    def __init__(self, x, y):
        self.x, self.y = x, y
        self.facing = random.uniform(0, 2 * math.pi)
        self.dead = False
        self.flash = 0.0

    def frame(self, game):
        raise NotImplementedError


class Prop(Entity):
    def __init__(self, kind, x, y, variant=None):
        super().__init__(x, y)
        self.kind = kind
        self.solid, self.reach, self.shadow, assets = PROPS[kind]
        self.asset = assets[variant if variant is not None else random.randrange(len(assets))]
        self.facing = random.randrange(8) * math.pi / 4
        self.big = kind in ("palm", "tree", "pine", "lean_to", "dead_tree", "grass_hut", "coconut_palm", "banana_tree")
        self.hits = 0
        self.cooldown = 0.0        # time until it can be harvested again
        self.hp = {"wall": 60.0, "spike_pit": 4.0, "gate": 45.0, "spike_wall": 24.0}.get(kind, 0.0)   # walls take a beating; pits wear out
        self.scale = PROP_SCALE.get(kind, 1.0)
        self.burning = False
        self.rack = []             # drying rack: seconds left on each hanging piece of meat
        self.state_flag = ""       # net guests: "full" (rack) / "burn"
        if kind in ("big_boulder", "big_raft", "cave_wall"):
            self.big = True

    def frame(self, game):
        d = game.cam.sprite_dir(self.facing)
        if self.kind in ("berry_bush", "nest", "coconut_palm", "banana_tree"):
            return game.sprites.get(self.asset, "full" if self.cooldown <= 0 else "empty", d)
        if self.kind == "hatchery":
            return game.sprites.get(self.asset, "full", d, 0, 0.6)
        if self.kind == "sling_turret" and self.state_flag == "shoot":
            return game.sprites.get(self.asset, "shoot", d, int((game.time * 10) % 3))
        if self.kind in ("campfire", "smelter"):
            return game.sprites.get(self.asset, "idle", d, int(game.time * 8))
        if self.kind == "drying_rack":
            return game.sprites.get(self.asset, "full" if (self.rack or self.state_flag == "full") else "empty", d)
        if self.kind == "gate":
            near = any(not q.dead and abs(q.x - self.x) < 1.9 and abs(q.y - self.y) < 1.9 for q in game.players)
            return game.sprites.get(self.asset, "open" if near else "shut", d)
        return game.sprites.get(self.asset, "idle", d, 0, self.scale)


class Pickup(Entity):
    shadow = 0.0

    def __init__(self, item, x, y, delay=0.0, count=1):
        super().__init__(x, y)
        self.item = item
        self.count = count      # a pile of several of the same thing (what a fallen caveman leaves): one pickup
        self.asset = ITEMS[item]["sprite"]
        self.delay = delay      # can't be picked up until this runs out (lets drops be seen)
        self.pop = 0.0          # little hop when spawned from a harvest

    def frame(self, game):
        scale = 1.0 if ITEMS[self.item].get("place") else 1.35
        return game.sprites.get(self.asset, "idle", game.cam.sprite_dir(self.facing), 0, scale)


GRAVITY = 14.0     # a bit more than real gravity: snappier arcs
FIRE_FEAR = 7.0    # most predators won't come closer than this to a campfire


class Projectile(Entity):
    """A thrown rock or spear. Flies in an arc, hits animals / solid props / the ground, then becomes a Pickup."""
    shadow = 0.18

    def __init__(self, item, x, y, alt, angle, dist, speed, dmg, kind, delay=0.0):
        super().__init__(x, y)
        self.item = item
        self.asset = ITEMS[item]["sprite"]
        self.kind = kind
        self.dmg = dmg
        self.facing = angle
        self.alt = alt                      # absolute height of the missile (metres)
        self.vx, self.vy = math.cos(angle) * speed, math.sin(angle) * speed
        t = max(0.15, dist / speed)         # time to reach the target distance...
        drop = 1.4                          # ...falling from hand height to the ground there
        self.vz = GRAVITY * t / 2 - drop / t
        self.delay = delay                  # released partway through the throw animation
        self.spin = kind == "rock"

    def frame(self, game):
        return game.sprites.get(self.asset, "idle", game.cam.sprite_dir(self.facing), 0, 1.35)


class Boomerang(Entity):
    """Curves out in a loop and comes back to whoever threw it, hitting animals both ways."""
    shadow = 0.18

    def __init__(self, item, x, y, angle, speed, dmg, owner):
        super().__init__(x, y)
        self.item = item
        self.asset = ITEMS[item]["sprite"]
        self.heading = angle
        self.facing = angle
        self.speed = speed
        self.dmg = dmg
        self.owner = owner
        self.alt = 0.0
        self.age = 0.0
        self.back = False          # on its way home
        self.hit = set()           # animals already struck on this throw (each one once per throw)
        self.delay = 0.1
        self.spin = True
        self.kind = "boomerang"

    def frame(self, game):
        return game.sprites.get(self.asset, "idle", game.cam.sprite_dir(self.facing), 0, 1.35)


class Creature(Entity):
    avoid_hazard = False       # animals won't walk into lava or tar; the caveman can (at his peril)

    def __init__(self, x, y):
        super().__init__(x, y)
        self.anim = "idle"
        self.anim_t = 0.0
        self.attack_t = -1.0       # >= 0 while an attack / throw animation plays
        self.action = "attack"     # which animation attack_t is playing
        self.action_asset = None   # sprite set to use for it (a throw uses the thrower's sprite)
        self.action_len = None

    def anim_frame(self, game, asset):
        d = game.cam.sprite_dir(self.facing)
        if self.attack_t >= 0:
            asset = self.action_asset or asset
            length = self.action_len or self.attack_len
            n = game.sprites.frames(asset, self.action)
            return game.sprites.get(asset, self.action, d, min(n - 1, int(self.attack_t / length * n)))
        if self.anim == "walk":
            return game.sprites.get(asset, "walk", d, int(self.anim_t * self.walk_fps))
        return game.sprites.get(asset, "idle", d)

    def collide_r(self):
        return self.radius

    def move(self, game, vx, vy, dt):
        """Move with collision against solid props and deep water."""
        # try the x step, then the y step from wherever x ended up (so we slide along obstacles)
        for ddx, ddy in ((vx * dt, 0.0), (0.0, vy * dt)):
            px, py = self.x + ddx, self.y + ddy
            if (game.island.height(px, py) < self.min_height or game.blocked(px, py, self.collide_r(), self) or
                    (self.avoid_hazard and game.island.hazard_at(px, py))):
                continue
            self.x, self.y = px, py
        # gently push out of anything we ended up inside
        for p in game.props_near(self.x, self.y, 2):
            if blocks(p, self):
                dx, dy = self.x - p.x, self.y - p.y
                d = math.hypot(dx, dy)
                m = p.solid + self.collide_r()
                if 0.001 < d < m:
                    self.x += dx / d * (m - d)
                    self.y += dy / d * (m - d)


class Player(Creature):
    gate_pass = True
    radius = 0.3
    shadow = 0.38
    min_height = -0.45
    walk_fps = 9
    attack_len = 0.3

    def __init__(self, name, x, y, slot=0, look="classic"):
        super().__init__(x, y)
        self.name = name
        self.slot = slot           # 0..3: which tribe member this is
        self.look = look           # caveman model ("classic", "redbeard", "elder", "cavewoman", "brute", "youngster")
        self.local = True          # controlled on this computer (False: a net guest)
        self.pad_slot = slot       # which controller (pad.py) drives a local player
        self.inp = (0.0, 0.0, False)   # move direction (world) and run, set each frame from keys / pad / the network
        self.cur_speed = self.speed if hasattr(self, "speed") else 4.4
        self.dead = False
        self.respawn_t = 0.0
        self.crafting = False      # crafting menu open (the world keeps going)
        # per-player UI / feedback state (the Game reads these through properties)
        self.messages = []
        self.notes = set()
        self.slot_flash = {"weapon": 0.0, "food": 0.0}
        self.step_frame = -1
        self.wound_tip = False
        self.craft_tab = 0
        self.craft_pick = None
        self.craft_scroll = 0
        self.expo = {}
        self.burn_t = 0.0
        self.hurt_t = 0.0
        self.sounds = []           # net: sounds this (remote) player should hear
        self.msg_out = []          # net: messages not yet sent to this (remote) player
        self.health = 100.0
        self.wound = 0.0           # max health lost to enemy hits; only cooked meat heals it
        self.hunger = 100.0
        self.thirst = 100.0
        self.rot = {}              # how far each kind of meat in the bag has gone off
        self.trait = None          # personality (see extras.TRAITS)
        self.cause, self.cause_t = None, -99.0   # what last hurt them (for "killed by ...")
        self.stamina = 100.0
        self.exhausted = False     # ran the tank dry: no running until it recovers a bit
        self.running = False
        self.speed = 4.4
        self.cooldown = 0.0
        self.equipped = None       # weapon / tool in hand (None = bare fists)
        self.ammo = None           # which arrows the bow shoots ("Arrow" / "Fire Arrow")
        self.food = None           # selected consumable
        self.torch_time = 0.0      # seconds left on the torch in hand (lights at dusk, snuffed at dawn)
        self.stun_t = 0.0          # pounced: can't move
        self.slow_t = 0.0          # venom spit: half speed
        self.poison_t = 0.0        # venomous bite: health drains
        self.wet = 0.0             # 0 dry .. 1 soaked (rain, wading); wet + cold drains stamina
        self.air = None            # [vx, vy, vz] while flung through the air by a big beast
        self.alt = 0.0             # height above the ground while flying
        self.tumble = 0.0          # ragdoll spin (radians) for drawing
        self.spin = 0.0
        self.down_t = 0.0          # lying flat after landing
        self.inv = {}

    @property
    def max_health(self):
        return 100.0 - self.wound

    def heal(self, amount):
        self.health = min(self.max_health, self.health + amount)

    def asset(self):
        base = ITEMS[self.equipped]["held"] if self.equipped and "held" in ITEMS[self.equipped] else "caveman"
        return self.look_asset(base)

    def look_asset(self, base):
        """'caveman_club' -> this player's model, e.g. 'caveman_brute_club'."""
        if self.look == "classic":
            return base
        return base.replace("caveman", "caveman_" + self.look, 1)

    def frame(self, game):
        return self.anim_frame(game, self.asset())

    def count(self, item):
        return self.inv.get(item, 0)

    def add(self, item, n=1):
        self.inv[item] = self.inv.get(item, 0) + n

    def take(self, item, n=1):
        self.inv[item] -= n
        if self.inv[item] <= 0:
            del self.inv[item]
            if self.equipped == item:
                self.equipped = None
            if self.food == item:
                self.food = None

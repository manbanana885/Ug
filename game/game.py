"""Game state, rules and drawing."""
import contextlib
import copy
import math
import random
import time

import pygame

from .camera import Camera
from .config import WIDTH, HEIGHT, MAP, DAY_LENGTH, OCEAN_DEEP, SIN_E, COS_E
from .entities import Prop, Pickup, Player, Projectile, Boomerang
from .fauna import (Animal, find_path, load_species, FIXED_GROUPS, SIZE_GROUPS, SIZE_FIGHT, DEFEND_HERD, CALVES, RALLY, APEX,
                    CHARGE_HIT_KNOCK, SIZE_RANK, PACK_HUNTERS)
from .items import ITEMS, FIST, MISSILE, ROCK_ORDER, LURE_MEAT, LURE_FRUIT, load_recipes, random_name, has_need
from .pad import Pad
from . import controls
from .controls_ui import ControlsEditor
from .perf_ui import PerfScreen, HudScreen
from .audio import Music, Sfx
from . import settings as prefs
from .world import (Island, SAND, GRASS, JUNGLE, ROCK, WATER, DESERT, OASIS, VOLCANO, LAVA, TARPIT, TAR, GRAVEYARD,
                    RAINFOREST, PINES, CAVE,
                    BIOME_NAME)
from .weather import Weather, LABEL as WEATHER_LABEL
from .extras import ExtrasMixin, QUIRKS, TRAITS
from .features import FeaturesMixin
from .tropics import TropicsMixin, TROPIC_TREES
from .ui import text_surface, wrap
from .entities import blocks

WHITE = (245, 240, 225)
INK = (28, 22, 16)
PANEL = (34, 27, 20)
GOLD = (236, 196, 92)
RED = (205, 62, 48)
GREEN = (126, 196, 90)
GREY = (150, 140, 125)
PLAYER_COLORS = ((236, 196, 92), (120, 200, 255), (150, 230, 120), (240, 140, 200))

# chance per tile of spawning each thing, by biome (ground items are scaled by ITEM_DENSITY)
ITEM_DENSITY = 0.25
TORCH_BURN = 150.0
# stamina
RUN_MULT = 1.5              # running speed vs walking
FAR_AI = 22.0               # animals further than this from every player are off screen (Performance setting)
WALK_PUSH, RUN_PUSH = 0.5, 0.9   # stick pushed up to half way: walking (slower the less it's pushed); 90%+: running


def pace_for(push, can_run):
    """Speed multiplier for how far the stick is pushed (keyboard = 1), and how much of a run that is (0..1)."""
    if push <= WALK_PUSH:
        return push / WALK_PUSH, 0.0
    if not can_run:
        return 1.0, 0.0
    frac = min(1.0, (push - WALK_PUSH) / (RUN_PUSH - WALK_PUSH))
    return 1.0 + (RUN_MULT - 1.0) * frac, frac
RUN_COST = 11.0             # stamina per second while running
# difficulty modes: how fast tiredness, hunger and thirst build up (1 = normal)
MODES = {"normal": 1.0, "kids": 0.1}
SWING_COST = 6.0            # per attack / harvest swing
WORK_COST = 6.0             # extra for chopping trees and breaking boulders
THROW_COST = 8.0
STARVE_DRAIN = 30.0         # stamina per second lost when hunger has worn you down to 1 health
STAMINA_HUNGER = 0.08       # hunger lost per point of stamina spent
REST_REGEN = 14.0           # stamina per second standing still (when well fed)          # seconds of darkness one torch lasts
ANIMAL_ACTIVE = 75.0        # animals further than this from the player don't think (saves CPU)
HABITAT = {"beach": (SAND,), "grassland": (GRASS,), "jungle": (JUNGLE, RAINFOREST), "rocky": (ROCK,), "desert": (DESERT,),
           "oasis": (OASIS,), "volcano": (VOLCANO,), "tarpit": (TARPIT,), "graveyard": (GRAVEYARD,), "pines": (PINES,),
           "cave": (CAVE,)}
FIRE_WARMTH = 5.0           # metres from a campfire that keep the cold off
SPAWN = {
    SAND: [("palm", 0.014), ("coconut_palm", 0.024), ("Spiral Shell", 0.012), ("Flat Rock", 0.004), ("Short Stick", 0.004)],
    GRASS: [("grass", 0.24), ("tree", 0.006), ("bush", 0.012), ("berry_bush", 0.008),          # open grassland: tall grass
            ("boulder", 0.006), ("Sharp Rock", 0.008), ("Hard Rock", 0.006), ("Flat Rock", 0.004),
            ("Long Stick", 0.006), ("Short Stick", 0.007), ("Strong Stick", 0.004), ("Pointy Stick", 0.002),
            ("Dry Grass", 0.005)],
    JUNGLE: [("tree", 0.10), ("palm", 0.008), ("bush", 0.05), ("berry_bush", 0.018), ("grass", 0.02),
             ("Vine", 0.02), ("Big Leaf", 0.014), ("Long Stick", 0.008), ("Strong Stick", 0.008),
             ("Bendy Stick", 0.006), ("Red Fruit", 0.006), ("Short Stick", 0.006), ("Pointy Stick", 0.003)],
    ROCK: [("boulder", 0.035), ("Sharp Rock", 0.03), ("Hard Rock", 0.03), ("Flat Rock", 0.02), ("grass", 0.02)],
    DESERT: [("desert_shrub", 0.03), ("dead_tree", 0.006), ("boulder", 0.004), ("Flat Rock", 0.006), ("Sharp Rock", 0.004),
             ("Dry Grass", 0.008)],
    OASIS: [("palm", 0.09), ("berry_bush", 0.03), ("grass", 0.06), ("bush", 0.02), ("Red Fruit", 0.02), ("Big Leaf", 0.02),
            ("Vine", 0.015)],
    RAINFOREST: [("palm", 0.05), ("banana_tree", 0.025), ("tree", 0.05), ("bush", 0.07), ("berry_bush", 0.02), ("grass", 0.03), ("Vine", 0.04),
                 ("Big Leaf", 0.03), ("Red Fruit", 0.012), ("Bendy Stick", 0.008), ("Long Stick", 0.004)],
    PINES: [("pine", 0.09), ("boulder", 0.008), ("bush", 0.01), ("grass", 0.01), ("Tree Resin", 0.008), ("Long Stick", 0.008),
            ("Strong Stick", 0.008), ("Short Stick", 0.006)],
    CAVE: [],
    VOLCANO: [("basalt", 0.05), ("copper_ore", 0.012), ("iron_ore", 0.006), ("Sharp Rock", 0.03), ("Hard Rock", 0.02)],
    LAVA: [],
    TARPIT: [("dead_tree", 0.02), ("bone_pile", 0.015), ("grass", 0.02), ("Small Bone", 0.01), ("Sharp Bone", 0.006)],
    TAR: [],
    GRAVEYARD: [("mammoth_skull", 0.011), ("ribcage", 0.011), ("bone_pile", 0.025), ("Big Bone", 0.02), ("Small Bone", 0.02),
                ("Tusk", 0.004)],
}
TREE_DROPS = [("Long Stick", 3), ("Short Stick", 3), ("Strong Stick", 2), ("Bendy Stick", 2), ("Pointy Stick", 1),
              ("Vine", 3), ("Big Leaf", 2)]


def weighted(table):
    total = sum(w for _, w in table)
    r = random.uniform(0, total)
    for name, w in table:
        r -= w
        if r <= 0:
            return name
    return table[-1][0]


def radial_light(radius, color=(255, 255, 255)):
    """A pool of light: `color` in the middle fading smoothly to transparent (blended over the night tint)."""
    s = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    steps = 64
    for k in range(steps, 0, -1):
        t = k / steps
        a = int(255 * (1 - t) ** 1.3 * min(1.0, (1 - t) * 4))
        pygame.draw.ellipse(s, (*color, a), (radius * (1 - t), radius * (1 - t), radius * 2 * t, radius * 2 * t))
    return pygame.transform.smoothscale(s, (radius * 2, int(radius * 2 * SIN_E)))


def _per_player(name):
    """A Game attribute that really lives on the current player (see Game.as_player)."""
    return property(lambda self: getattr(self.player, name), lambda self, v: setattr(self.player, name, v))


FEMALE_NAMES = {"Nia", "Uma", "Tika", "Brea", "Kira", "Zia", "Runa", "Mira", "Tala", "Luma", "Suki", "Nara", "Kiva",
                "Yara", "Oona", "Tula", "Rika", "Muna", "Vela", "Zuna"}
MALE_LOOKS = ("classic", "redbeard", "elder", "brute", "youngster")
LEASH = 18.0                # local co-op: how far apart two players on one screen can get
RESPAWN_TIME = 15.0


class Game(ExtrasMixin, FeaturesMixin, TropicsMixin):
    # per-player state, read through whichever player is current
    messages = _per_player("messages")
    notes = _per_player("notes")
    slot_flash = _per_player("slot_flash")
    step_frame = _per_player("step_frame")
    wound_tip = _per_player("wound_tip")
    craft_tab = _per_player("craft_tab")
    craft_pick = _per_player("craft_pick")
    craft_scroll = _per_player("craft_scroll")
    expo = _per_player("expo")
    burn_t = _per_player("burn_t")
    hurt_t = _per_player("hurt_t")

    def __init__(self, screen, sprites, host=None, client=None, mode="normal"):
        self.screen = screen
        self.sprites = sprites
        self.recipes = load_recipes()
        self.species = load_species()
        self.font = pygame.font.SysFont("trebuchetms,arial", 18)
        self.small = pygame.font.SysFont("trebuchetms,arial", 14)
        self.big = pygame.font.SysFont("trebuchetms,arial", 30, bold=True)
        self.huge = pygame.font.SysFont("georgia,trebuchetms,arial", 64, bold=True)
        self.shadows = {}
        self.lights = {}
        self.menu = None            # None, or the highlighted option of the Esc menu
        self.controls_ui = None     # the controls editor, open over the Esc menu
        self.perf_ui = None         # the Performance settings, open over the Esc menu
        self.quit = False           # set when the player confirms quitting; main.py exits
        self.pad = Pad()
        self.prefs = prefs.load()
        self.music = Music(self.prefs["music"])
        self.ghost_props, self.ghost_imgs = {}, {}     # see-through building previews
        self.sfx = Sfx(self.music)
        self.sfx.set_enabled(self.prefs["sfx"])
        self.sfx.router = self.route_sound
        self.mode = mode if mode in MODES else "normal"    # difficulty, picked before the game (menus.difficulty_screen)
        self.host = host            # NetHost when hosting a net game
        self.client = client        # NetClient when playing in someone else's game
        self.players = []
        self.player = None
        self.init_extras()
        self.init_features()
        self.init_tropics()
        self.level = 1
        self.set_difficulty()
        self.to_title = False       # main.py goes back to the title screen
        self.loading("Waking up...")
        # pickups are drawn at 1.35x (placeables at 1x); see Pickup.frame
        self.world_surf = None      # what the world is drawn on at a lower render scale (then stretched to the screen)
        self.gpu = None             # gpu.Compositor while the graphics chip puts the picture together
        self.gpu_ok = True          # (False once it has failed: the processor does it all from then on)
        self.gpu_frame = False      # is the current frame one of those?
        self.hud_now = True         # redraw the HUD layer at once (something was pressed)
        self.labels = []            # name tags etc. collected by draw_world, drawn sharp over the stretched world
        self.fps_now = 0.0          # measured frame rate (main.py), for the FPS counter
        self.draw_times = (0.0, 0.0, 0.0)
        self.split_views = None     # split screen: [(player, Rect)] this frame, or None for one shared screen
        self.split_on = False
        self.view_fx = {}           # each split view's own sparkles, rain, smoke and surfaces
        self.frame_no = 0
        self.sprites.set_view_scale(self.render_scale())
        self.preload_sprites()
        if client is None:
            self.new_run()

    # ------------------------------------------------------------------ players
    @property
    def networked(self):
        return self.host is not None or self.client is not None

    @property
    def local_players(self):
        return [q for q in self.players if q.local]

    @contextlib.contextmanager
    def as_player(self, pl):
        """Run game code on behalf of one player (actions, survival, an animal biting them...)."""
        prev = self.player
        self.player = pl
        try:
            yield pl
        finally:
            # (a new island replaces everyone: don't hand back a caveman who no longer exists)
            if prev in self.players or not self.players:
                self.player = prev
            else:
                self.player = self.local_players[0] if self.local_players else self.players[0]

    def player_for_slot(self, pad_slot):
        return next((q for q in self.local_players if q.pad_slot == pad_slot), None)

    @staticmethod
    def pick_look(name, taken=()):
        if name in FEMALE_NAMES:
            return "cavewoman"
        free = [l for l in MALE_LOOKS if l not in taken] or list(MALE_LOOKS)
        return random.choice(free)

    def make_player(self, name=None, slot=None, local=True, look=None, avoid=()):
        name = name or random_name()
        slot = slot if slot is not None else next(i for i in range(4) if i not in [q.slot for q in self.players])
        look = look or self.pick_look(name, [q.look for q in self.players] + list(avoid))
        anchor = next((q for q in self.players if not q.dead), None)
        if anchor:
            x, y = self.free_spot_near(anchor.x, anchor.y)
        else:
            x, y = self.find_start()
        pl = Player(name, x, y, slot, look)
        pl.trait = self.pick_trait()
        pl.local = local
        pl.facing = math.atan2(MAP / 2 - y, MAP / 2 - x)
        self.players.append(pl)
        for asset in self.look_assets(look):
            self.sprites.warm(asset)
        return pl

    def look_assets(self, look):
        base = ["caveman", "caveman_club", "caveman_spear", "caveman_rock", "caveman_axe", "caveman_boomerang",
                "caveman_bow", "caveman_meat", "caveman_knife"]
        return [b if look == "classic" else b.replace("caveman", "caveman_" + look, 1) for b in base]

    def free_spot_near(self, x, y):
        for _ in range(40):
            a, r = random.uniform(0, 6.28), random.uniform(1.2, 3.0)
            px, py = x + math.cos(a) * r, y + math.sin(a) * r
            if self.island.height(px, py) > 0.05 and not self.blocked(px, py, 0.5) and not self.island.hazard_at(px, py):
                return px, py
        return x, y

    def join_local(self, controller_id):
        """A spare controller pressed START: a new tribe member drops in on this screen."""
        if self.client is not None or self.state != "play" or len(self.players) >= 4:
            return
        used = {q.pad_slot for q in self.local_players}
        pad_slot = next(i for i in range(1, 4) if i not in used)
        self.pad.owner[controller_id] = pad_slot
        pl = self.make_player()
        pl.pad_slot = pad_slot
        self.say_all("%s joins the tribe!" % pl.name, GOLD)
        self.sfx.play("grunt_win", 0.7)

    def say_all(self, text, color=WHITE):
        for q in self.players:
            with self.as_player(q):
                self.say(text, color)

    def route_sound(self, name, vol, pos):
        """Sfx.play asks this first. Hosting: sounds for a net guest go to them (False = don't play here)."""
        if self.host is None:
            return True
        cur = self.player
        if pos is None:
            if cur is not None and not cur.local:
                cur.sounds.append((name, vol, None))
                return False
            return True
        for q in self.players:
            if not q.local and abs(q.x - pos[0]) < 30 and abs(q.y - pos[1]) < 30:
                q.sounds.append((name, vol, (round(pos[0], 1), round(pos[1], 1))))
        return any(abs(q.x - pos[0]) < 30 and abs(q.y - pos[1]) < 30 for q in self.local_players)

    def load_net_world(self, seed, now, me, size=1.0, level=1, quirk=None):
        """A guest: build the host's island from its seed. Everything that moves arrives in snapshots."""
        self.loading("Paddling to the island...")
        self.seed = seed
        self.level = level
        self.quirk = quirk
        self.set_difficulty()
        self.island_size = size
        self.sprites.set_snow(self.quirk == "winter")
        self.island = Island(seed, size, self.island_kind())
        self.cam = self.make_camera()
        self.grid, self.props, self.pickups, self.animals, self.spits, self.projectiles, self.fires = {}, [], [], [], [], [], []
        self.shake, self.animal_timer, self.last_roar = 0.0, 0.0, -99.0
        self.head_count = []
        self.weather = Weather(self.diff["weather"], self.island_kind())
        self.drops_fx, self.puffs = [], []
        self.reset_island_extras()
        self.reset_island_features(True)
        pl = Player(me["name"], me["x"], me["y"], me["slot"], me["look"])
        pl.trait = me.get("trait")
        pl.local, pl.pad_slot = True, 0
        self.players = [pl]
        self.player = pl
        for asset in self.look_assets(pl.look):
            self.sprites.warm(asset)
        self.time = now
        self.state = "play"
        self.craft_hit = {"tabs": [], "rows": []}
        self.fade_t, self.intro_t, self.end_t = 0.0, 6.0, 0.0
        self.sparkles = []
        self.view_fx = {}                            # (split views' effects belong to the old island)
        mm = self.island.minimap(170)
        self.minimaps = [pygame.transform.rotate(mm, -k * 45) for k in range(8)]
        self.cam.focus(pl.x, pl.y, self.island.ground(pl.x, pl.y))
        self.island.prewarm(self.cam)

    # ------------------------------------------------------------------ setup
    def loading(self, text):
        self.screen.fill((20, 16, 12))
        img = self.big.render(text, True, GOLD)
        self.screen.blit(img, img.get_rect(center=(WIDTH / 2, HEIGHT / 2)))
        pygame.display.flip()
        pygame.event.pump()

    def preload_animals(self, near=60):
        """Load the sprites of the beasts living near the tribe's landing spot now, behind the loading screen, so
        they don't have to stream in (and cost frames) the moment play starts. The rest stream in as you go."""
        want = set()
        for a in self.animals:
            if any(abs(a.x - q.x) < near and abs(a.y - q.y) < near for q in self.players):
                want.add((a.sp.asset, a.scale))
        for asset, scale in sorted(want):
            self.sprites.load_now(asset, scale)

    def preload_sprites(self):
        self.sprites.preload({ITEMS[i]["sprite"]: (1.0, 1.35) for i in ITEMS if not ITEMS[i].get("place")})

    # ------------------------------------------------------------------ performance settings (perf_ui.py)
    def render_scale(self):
        k = self.prefs.get("render_scale", 1.0)
        return k if k in (1.0, 0.75, 0.5, 0.25) else 1.0

    def px(self, n):
        """A size in full-resolution pixels, at the current render scale (never thinner than 1)."""
        return max(1, round(n * self.render_scale()))

    def light_fx(self):
        return self.prefs.get("effects") == "light"

    def make_camera(self):
        k = self.render_scale()
        return Camera(self.sprites.ppu * k, round(WIDTH * k), round(HEIGHT * k))

    def apply_perf(self):
        """After the Performance settings change: a new render scale reloads the sprites and terrain at that size."""
        if not self.sprites.set_view_scale(self.render_scale()):
            return
        self.loading("Redrawing the island...")
        self.preload_sprites()
        old, cam = self.cam, self.make_camera()
        for a in ("step", "angle", "target", "turn_from", "turn_t", "fx", "fy", "fz"):
            setattr(cam, a, getattr(old, a))
        cam._update_trig()
        self.cam = cam
        self.island.chunks.clear()
        self.shadows.clear()
        self.lights.clear()
        self.fish_imgs.clear()
        self.ghost_imgs.clear()
        self.view_fx = {}
        self.drops_fx, self._tint = [], None
        self.world_surf = None

    def set_difficulty(self):
        """Each island is harder than the last: more and tougher beasts, scarcer stuff, wilder weather."""
        L = self.level - 1
        self.diff = {"animals": 1 + 0.25 * L,          # population
                     "beast": 1 + 0.12 * L,            # animal health and damage
                     "aggr": min(3, L // 2),           # predators get bolder every couple of islands
                     "items": max(0.5, 1 - 0.08 * L),  # ground items
                     "weather": 1 + 0.2 * L,           # bad weather likelier, and its stamina drain
                     "hunger": 1 + 0.06 * L}
        if self.quirk == "storm":
            self.diff["weather"] += 0.8
        if self.quirk == "tiny":
            self.diff["animals"] *= 1.6

    def new_run(self, seed=None, onward=False, quirk=None, big=False):
        """A new island. onward=True: the tribe sailed here and keeps its cavemen and belongings (and it's harder);
        otherwise it's a whole new game from Island 1 with new cavemen."""
        old = [(q.name if q.local else None, q.local, q.pad_slot, q) for q in self.players]
        last_look = old[0][3].look if old else None
        wolves = [(a.owner.name, a.tame_name, a.health / a.max_health, a.sp.id, a.calf, getattr(a, "grow", 0.0))
                  for a in getattr(self, "animals", [])
                  if getattr(a, "owner", None) is not None and not a.dead] if onward else []
        if onward and old:
            self.level = getattr(self, "level", 1) + 1
            name = old[0][3].name
            self.quirk = quirk
        else:
            self.level = 1
            name = random_name()                    # a new game: a new caveman (and a new look)
            self.quirk = None
            self.kills, self.painted = set(), set()
        self.set_difficulty()
        self.loading("%s dreams of an island..." % name if self.level == 1 else "Paddling to Island %d..." % self.level)
        self.seed = seed if seed is not None else random.randrange(1 << 30)
        L = self.level
        size_rng = random.Random(self.seed ^ 0x51ED)
        self.island_size = size_rng.uniform(min(0.9, 0.68 + 0.03 * L), 1.0)   # sizes vary (later ones tend bigger)
        random.seed(self.seed)
        self.sprites.set_snow(self.quirk == "winter")
        self.island = Island(self.seed, self.island_size, self.island_kind())
        self.cam = self.make_camera()
        self.grid = {}
        self.props = []
        self.pickups = []
        self.animals = []
        self.spits = []
        self.shake = 0.0
        self.animal_timer = 0.0
        self.head_count = []        # species still to be checked (see maintain_animals)
        self.last_roar = -99.0
        self.projectiles = []
        self.weather = Weather(self.diff["weather"], self.island_kind())
        self.drops_fx = []          # rain streaks / snowflakes / ash (screen space)
        self.puffs = []             # volcano smoke
        self.fires = []             # campfires (predators fear them; checked a lot, so kept apart)
        self.reset_island_extras()
        self.reset_island_features(bool(onward and old))
        self.populate()
        self.players = []
        if onward and old:
            self.player = self.make_player(name, 0, look=old[0][3].look)
            self.carry_over(old[0][3], self.player, big)
        else:
            self.player = self.make_player(name, 0, avoid=(last_look,) if last_look else ())
        for oname, olocal, opad, oplayer in old[1:]:          # the rest of the tribe comes along to the new island
            if onward:
                q = self.make_player(oplayer.name, local=olocal, look=oplayer.look)
                self.carry_over(oplayer, q, big)
            else:
                q = self.make_player(None if olocal else oplayer.name, local=olocal)   # net guests keep the name they typed
            q.pad_slot = opad
            if not olocal:
                q.net_id = getattr(oplayer, "net_id", None)
        sx, sy = self.player.x, self.player.y
        self.cam.focus(sx, sy, self.island.ground(sx, sy))
        self.time = DAY_LENGTH * 0.04
        self.populate_animals()
        self.populate_extras()
        self.populate_features()
        for oname, wname, frac, spid, calf, grow in wolves:  # tame beasts and tribe members sail with their humans
            owner = next((q for q in self.players if q.name == oname), self.player)
            sp = self.species_for(spid)
            if sp:
                wx, wy = self.free_spot_near(owner.x, owner.y)
                w = Animal(sp, wx, wy, None, calf)
                w.max_health *= self.diff["beast"]
                if getattr(sp, "rival", False):
                    self.toughen(w)
                w.health = max(0.5, frac) * w.max_health
                w.grow = grow
                self.animals.append(w)
                with self.as_player(owner):
                    self.tame(w, owner, wname, quiet=True)
        self.state = "play"          # play / dead (the whole tribe is down) / won
        self.craft_hit = {"tabs": [], "rows": []}    # clickable rects from the last draw
        self.fade_t = 0.0
        self.intro_t = 6.0
        self.end_t = 0.0
        self.sparkles = []
        self.view_fx = {}                            # (split views' effects belong to the old island)
        mm = self.island.minimap(170)
        self.minimaps = [pygame.transform.rotate(mm, -k * 45) for k in range(8)]
        self.loading("Waking the animals...")
        self.preload_animals()
        self.loading("Carving the island...")
        self.island.prewarm(self.cam)
        if self.host is not None:
            self.host.new_world(self)

    def props_of(self, kind):
        """Every prop of one kind (there are thousands of trees and rocks to skip over, and few of most things)."""
        if getattr(self, "_kinds_for", None) is not self.props:      # a new island: sort them out afresh
            self._kinds_for, self._kinds = self.props, {}
            for q in self.props:
                self._kinds.setdefault(q.kind, []).append(q)
        return self._kinds.get(kind, ())

    def add_prop(self, p):
        self.props_of(p.kind)                          # (makes sure the index is this island's)
        self._kinds.setdefault(p.kind, []).append(p)
        if p.kind in ("campfire", "smelter"):          # a smelter is a fire too
            self.fires.append(p)
        self.props.append(p)
        p.gz = self.island.ground(p.x, p.y)        # (the ground never changes under a prop)
        self.grid.setdefault((int(p.x) >> 2, int(p.y) >> 2), []).append(p)   # 4 m cells (see props_near)
        return p

    def remove_prop(self, p):
        if p in self.fires:
            self.fires.remove(p)
        p.dead = True
        if p in self.props_of(p.kind):
            self._kinds[p.kind].remove(p)
        self.props.remove(p)
        self.grid[(int(p.x) >> 2, int(p.y) >> 2)].remove(p)

    def populate(self):
        isl = self.island
        for i in range(2, MAP - 2):
            for j in range(2, MAP - 2):
                b = int(isl.biome[i, j])
                if b == WATER:
                    continue
                for thing, chance in SPAWN[b]:
                    if thing in ITEMS:
                        chance *= ITEM_DENSITY * self.diff["items"]
                    chance *= self.quirk_spawn_mult(thing)
                    if random.random() < chance:
                        x, y = i + random.uniform(0.1, 0.9), j + random.uniform(0.1, 0.9)
                        if thing in ITEMS:
                            self.pickups.append(Pickup(thing, x, y))
                        else:
                            if isl.height(x, y) < 0.15 or self.blocked(x, y, 0.9):
                                continue
                            self.add_prop(Prop(thing, x, y))
                        break

    def find_start(self):
        """A beach spot next to grass, roughly facing the island's middle."""
        isl = self.island
        cands = []
        for i in range(3, MAP - 3):
            for j in range(3, MAP - 3):
                if isl.biome[i, j] == SAND and 0.2 < isl.tile_h[i, j] < 0.5:
                    near = isl.biome[i - 2:i + 3, j - 2:j + 3]
                    if (near == GRASS).any() or (near == JUNGLE).any() or (near == RAINFOREST).any():
                        cands.append((i + 0.5, j + 0.5))
        random.shuffle(cands)
        for x, y in cands:
            if not self.blocked(x, y, 0.6):
                return x, y
        return MAP / 2, MAP / 2

    # ------------------------------------------------------------------ animals: spawning
    def groups_wanted(self, sp):
        if sp.id in FIXED_GROUPS:
            return FIXED_GROUPS[sp.id] * min(1.0, self.quirk_species_mult(sp))
        base = SIZE_GROUPS.get(sp.size, 0.6) * self.land / 10000 * 0.6
        if sp.night_hunter:
            base *= 1.5 if self.is_night() else 0.6       # the night brings the hunters out
        base *= self.diff["animals"] * self.quirk_species_mult(sp)
        return base

    def populate_animals(self):
        self.land = int((self.island.biome != WATER).sum())
        for sp in self.species.values():
            want = self.groups_wanted(sp)
            for _ in range(int(want) + (1 if random.random() < want % 1 else 0)):
                self.spawn_group(sp, min_dist=30)

    def habitat_ok(self, sp, x, y):
        h = self.island.height(x, y)
        if "shallows" in sp.habitat and -1.2 < h < -0.1:
            return True
        if h < 0.05:
            return False
        return self.island.biome_at(x, y) in [b for k in sp.habitat if k in HABITAT for b in HABITAT[k]]

    def spawn_group(self, sp, min_dist=30, tries=300):
        for _ in range(tries):
            x, y = random.uniform(4, MAP - 4), random.uniform(4, MAP - 4)
            if not self.habitat_ok(sp, x, y):
                continue
            if self.player_dist(x, y) < min_dist:
                continue
            fire = self.nearest_fire(x, y)
            if fire and fire[2] < 16 and sp.fire != "unafraid":
                continue
            herd = []
            for k in range(random.randint(*sp.group)):
                ax, ay = x + random.uniform(-3, 3) * (k > 0), y + random.uniform(-3, 3) * (k > 0)
                if (sp.flying or self.habitat_ok(sp, ax, ay)) and not self.blocked(ax, ay, sp.radius * 0.5):
                    a = Animal(sp, ax, ay, herd)
                    a.max_health = a.health = a.health * self.diff["beast"]
                    a.stag = k == 0 or random.random() < 0.3
                    self.apply_quirk_to_animal(a)
                    herd.append(a)
            if herd and sp.id in CALVES and random.random() < 0.6:
                calf = Animal(sp, x + 1.5, y + 1.5, herd, calf=True)
                self.apply_quirk_to_animal(calf)
                herd.append(calf)
            self.animals.extend(herd)
            return herd
        return None

    def player_dist(self, x, y):
        return min([math.hypot(x - q.x, y - q.y) for q in self.players] + [1e9])

    def maintain_animals(self):
        """Top up one species if it's short (out of sight), or thin out extra night hunters at dawn. Every few
        seconds they all go on self.head_count; one is seen to each frame, so the job never holds up a frame."""
        sp, goes = self.head_count.pop()
        have = len({id(a.herd) for a in self.animals if a.sp.id == sp.id})
        want = self.groups_wanted(sp)
        if have < int(want):
            if self.spawn_group(sp, min_dist=40, tries=60) is None and goes > 1:
                self.head_count.append((sp, goes - 1))          # nowhere suitable yet: look some more next frame
        elif sp.night_hunter and have > want + 1:
            far = [a for a in self.animals if a.sp is sp and self.player_dist(a.x, a.y) > 40]
            if far:
                herd = far[0].herd
                self.animals = [a for a in self.animals if a.herd is not herd]

    # ------------------------------------------------------------------ queries
    def props_near(self, x, y, r):
        """Props standing on the whole metres from int(x - r) to int(x + r) (and the same for y)."""
        return self.props_in(int(x - r), int(x + r), int(y - r), int(y + r))

    def props_in(self, x0, x1, y0, y1):
        """Props whose whole-metre square lies in x0..x1, y0..y1 (inclusive). The grid keeps props in 4 m cells,
        so even a big search looks at a few dozen cells instead of thousands; cells on the edge of the search are
        trimmed so the answer is exactly what it would be with 1 m cells."""
        out = []
        get = self.grid.get
        for i in range(x0 >> 2, (x1 >> 2) + 1):
            edge_i = (i << 2) < x0 or (i << 2) + 3 > x1
            for j in range(y0 >> 2, (y1 >> 2) + 1):
                cell = get((i, j))
                if cell:
                    if edge_i or (j << 2) < y0 or (j << 2) + 3 > y1:
                        out.extend(p for p in cell if x0 <= int(p.x) <= x1 and y0 <= int(p.y) <= y1)
                    else:
                        out.extend(cell)
        return out

    def island_zmax(self):
        """The island's highest ground (for working out how much of it a view can show)."""
        isl = self.island
        if getattr(isl, "_zmax", None) is None:
            isl._zmax = float(isl.h.max())
        return isl._zmax

    def blocked(self, x, y, r, ignore=None):
        for p in self.props_near(x, y, r + 1):
            if blocks(p, ignore) and p is not ignore and (x - p.x) ** 2 + (y - p.y) ** 2 < (p.solid + r) ** 2:
                return True
        return False

    def nearest_fire(self, x, y, within=20):
        """(x, y, distance) of the closest campfire within `within` metres, or None."""
        best = None
        for p in self.fires:
            d = math.hypot(p.x - x, p.y - y)
            if d < within and (best is None or d < best[2]):
                best = (p.x, p.y, d)
        for b in self.blazes:                       # wildfires scare beasts (and warm you) too
            if abs(b["x"] - x) < within and abs(b["y"] - y) < within:
                d = math.hypot(b["x"] - x, b["y"] - y)
                if d < within and (best is None or d < best[2]):
                    best = (b["x"], b["y"], d)
        return best

    def torch_lit(self):
        return self.player.torch_time > 0 and self.darkness() > 0.25

    def update_torch(self, dt):
        """Torches light themselves at dusk, burn while it's dark, and are snuffed (not used up) at dawn."""
        p = self.player
        if self.darkness() <= 0.25:
            return
        if p.torch_time <= 0 and p.count("Torch"):
            held = p.equipped
            p.take("Torch")
            p.equipped = held                       # (lighting your last torch keeps it in your hand)
            p.torch_time = TORCH_BURN
            self.say("%s lights a torch." % p.name, GOLD)
            self.sfx.play("torch_light", 0.8)
        if p.torch_time > 0:
            p.torch_time -= dt * (1 + 0.6 * self.weather.mix["rain"])      # rain sputters it
            if p.torch_time <= 0:
                p.torch_time = 0.0
                self.sfx.play("torch_out", 0.8)
                self.say("The torch burns out!" + ("" if p.count("Torch") else " Predators grow bold..."), RED)

    def update_weather(self, dt):
        """What the weather (and the ground) is doing to you: wet, cold, heat, smoke - and lava."""
        p = self.player
        b = self.island.biome_at(p.x, p.y)
        night = self.is_night()
        cur = self.weather.update(dt, b, night)
        m = self.weather.mix
        shelter = any((q.kind == "lean_to" and math.hypot(q.x - p.x, q.y - p.y) < 1.8) or
                      (q.kind == "grass_hut" and math.hypot(q.x - p.x, q.y - p.y) < 2.2) for q in self.props_near(p.x, p.y, 3))
        in_hut = any(q.kind == "grass_hut" and math.hypot(q.x - p.x, q.y - p.y) < 2.2 for q in self.props_near(p.x, p.y, 3))
        fire = self.nearest_fire(p.x, p.y)
        warm_fire = fire is not None and fire[2] < FIRE_WARMTH
        in_water = self.island.height(p.x, p.y) < 0
        rain = 0.0 if shelter else m["rain"]
        if in_water:
            p.wet = 1.0
        elif rain > 0.3:
            p.wet = min(1.0, p.wet + 0.12 * rain * dt)
        else:
            p.wet = max(0.0, p.wet - (0.02 + 0.15 * m["hot"] + (0.3 if warm_fire else 0.0)) * dt)
        warmth = max([ITEMS[i].get("warmth", 0) for i in p.inv] + [0])
        shade = max([ITEMS[i].get("shade", 0) for i in p.inv] + [0])
        cold = m["cold"] + 1.5 * m["snow"] * (0 if shelter else 1) + 0.8 * p.wet * (1 - m["hot"])
        if night and b in (ROCK, DESERT, GRAVEYARD):
            cold += 0.25                                     # chilly nights up high and in the desert
        cold *= 1 - warmth
        if in_hut:
            cold *= 0.5                                      # out of the wind
        if self.torch_lit():
            cold *= 0.75
        if warm_fire:
            cold = 0.0
        heat = m["hot"] + (0.8 if b in (LAVA, VOLCANO) else 0.0)
        heat *= 1 - shade
        if in_water or b == OASIS:
            heat *= 0.4
        smoke = m["smoke"]
        sev = self.diff["weather"]                        # later islands: the same weather bites harder
        cold, heat, smoke = cold * sev, heat * sev, smoke * sev
        drain = cold * 3.0 + heat * 2.5 + smoke * 1.5
        if drain > 0.05:
            k = self.survival_k()
            p.stamina = max(0.0, p.stamina - drain * k * dt)
            p.hunger = max(0.0, p.hunger - cold * 0.04 * k * dt)      # shivering burns food
        if cold > 0.5:
            self.note("cold", "Brrr! The cold drains stamina. Fur clothes or a campfire will warm you.", (170, 200, 255))
        if heat > 0.6:
            self.note("heat", "Phew, it's hot! Heat drains stamina. A Leaf Hat or a dip in water helps.", (255, 190, 110))
        if smoke > 0.5:
            self.note("smoke", "Cough! The smoke saps your stamina.", GREY)
        if b == LAVA:                                        # don't
            p.health -= 30 * dt
            self.blame("lava")
            p.flash = 0.1
            self.burn_t -= dt
            if self.burn_t <= 0:
                self.burn_t = 1.0
                self.say("It burns! Get out of the lava!", RED)
                self.sfx.play("grunt_hurt", 0.9)
        self.expo = {"weather": cur, "biome": b, "cold": cold, "heat": heat, "smoke": smoke, "wet": p.wet,
                     "fire": warm_fire, "shelter": shelter, "drain": drain, "warmth": warmth, "shade": shade}

    def stamina_max(self):
        """Hunger shrinks the stamina tank: full above 60% hunger, down to 40 when starving."""
        return 40.0 + 60.0 * min(1.0, self.player.hunger / 60.0) + (25.0 if self.blessed("mammoth") else 0.0)

    def survival_k(self):
        """Kids mode: tiredness, hunger and thirst build up at a tenth of the normal rate."""
        return MODES.get(self.mode, 1.0)

    def spend(self, amount):
        """Effort: uses stamina and makes you hungrier."""
        p = self.player
        amount *= self.survival_k()
        p.stamina = max(0.0, p.stamina - amount)
        p.hunger = max(0.0, p.hunger - amount * STAMINA_HUNGER)
        if p.stamina <= 0 and not p.exhausted:
            p.exhausted = True
            self.note("tired", "%s is exhausted! Stand still to get your breath back." % p.name, RED)

    def tired_factor(self):
        """Low stamina slows you down: full speed above 30, 60% when empty."""
        return 0.6 + 0.4 * min(1.0, self.player.stamina / 30.0)

    def hunger_damage(self):
        """Health lost per second from hunger: 1 at 50% and below, 2 at 25% and below, 3 when empty."""
        h = self.player.hunger
        if h > 50:
            return 0
        if h > 25:
            return 1
        if h > 0:
            return 2
        return 3

    def darkness(self):
        d = max(self._darkness(), self.eclipse_dark(), self.cave_dark())
        return d * 0.8 if self.blessed("owl") else d

    def _darkness(self):
        ph = (self.time % DAY_LENGTH) / DAY_LENGTH
        if self.quirk == "night":                   # a short day: most of the cycle is night
            ph = ph * 0.6 / 0.25 if ph < 0.25 else 0.6 + (ph - 0.25) * 0.4 / 0.75
        if ph < 0.6:
            return 0.0
        if ph < 0.7:
            return (ph - 0.6) / 0.1
        if ph < 0.92:
            return 1.0
        return 1 - (ph - 0.92) / 0.08

    def is_night(self):
        return self.darkness() > 0.5

    def day(self):
        return int(self.time // DAY_LENGTH) + 1

    def say(self, text, color=WHITE):
        if self.player is None:
            return
        self.messages.append([text, 3.5, color])
        self.messages = self.messages[-5:]
        if not self.player.local:                   # a net guest: it goes out with their next snapshot
            self.player.msg_out.append((text, list(color)))

    def weapon(self):
        p = self.player
        return ITEMS[p.equipped] if p.equipped else FIST

    def armor(self):
        a = max([ITEMS[i].get("armor", 0) for i in self.player.inv] + [0])
        a += max([ITEMS[i].get("helmet", 0) for i in self.player.inv] + [0])     # worn as well as body armour
        if self.trait() == "Tough":
            a += 0.15
        if self.has_trophy("alpha"):
            a += 0.2
        if self.blessed("turtle"):
            a += 0.1
        return min(0.85, a)

    def salvage(self, item, keep=0.5):
        """What's left of a broken item: each piece it was made from survives with chance `keep`
        (a weapon it was upgraded from falls apart into its own pieces in turn)."""
        rc = next((r for r in self.recipes if r.result == item), None)
        if rc is None:
            return []
        out = []
        for n, c in rc.ingredients:
            if "dmg" in ITEMS[n] or "throw" in ITEMS[n]:
                out += self.salvage(n, keep)
            else:
                out += [n] * sum(random.random() < keep for _ in range(c))
        return out

    def break_on_rock(self, pr):
        """Hacking at rock with a knife or spear: the blade snaps. Some of what it was made of can be picked up."""
        p = self.player
        item = p.equipped
        if not item or not p.count(item) or not (ITEMS[item].get("knife") or self._base_kind(item) == "spear"):
            return False
        self.swing()
        pr.flash = 0.12
        p.take(item)
        bits = self.salvage(item)
        if not bits:                                       # always something to show for it
            rc = next((r for r in self.recipes if r.result == item), None)
            plain = [n for n, _ in rc.ingredients if "dmg" not in ITEMS[n]] if rc else []
            bits = plain[:1]
        for n in bits:
            self.drop(n, pr.x + (p.x - pr.x) * 0.5, pr.y + (p.y - pr.y) * 0.5)
        self.sfx.play("rock_break", 0.7)
        self.sfx.play("clatter", 0.8)
        self.sfx.play("grunt_hurt", 0.5)
        kinds = sorted(set(bits))
        self.say("Snap! The %s breaks on the rock.%s" % (item, (" Left: " + ", ".join(
            "%s%s" % ("%d " % bits.count(k) if bits.count(k) > 1 else "", k) for k in kinds)) if bits else ""), RED)
        self.note("rock_blades", "Knives and spears break on rock - use a pick or a hammer.", GOLD)
        if not p.count(item):
            p.equipped = self.best_of_kind(self.weapon_kind(item))
        self.slot_flash["weapon"] = 0.5
        return True

    ORE = {"copper_ore": ("Copper Ore", 4.0, 1), "iron_ore": ("Iron Ore", 5.0, 3)}   # drop, work needed, pick tier needed

    def mine_ore(self, pr):
        """Ore rocks in volcanic regions: break them with a pick for Copper / Iron Ore (iron needs a Copper Pick+)."""
        ore, work, tier = self.ORE[pr.kind]
        self.swing()
        pr.flash = 0.12
        self.sfx.play("mine", 0.8)
        pick = self.held_tool("mine")
        if not pick:
            self.bare_hand_hurt(4, "a rock")
            if not self.tool_hint(("mine",), "mine it"):
                self.say("Glinting %s in the rock! A pick would dig it out." % ore.lower(), GREY)
            return
        if ITEMS[pick].get("tier", 1) < tier:
            self.say("Clang! The %s barely scratches it - iron ore needs a Copper Pick or better." % pick, RED)
            self.sfx.play("clatter", 0.6)
            return
        pr.hits += ITEMS[pick].get("power", 1)
        self.spend(WORK_COST)
        if pr.hits >= work:
            self.drop(ore, pr.x, pr.y, random.randint(2, 3))
            self.drop("Sharp Rock" if pr.kind == "copper_ore" else "Hard Rock", pr.x, pr.y)
            self.remove_prop(pr)
            self.say("Crack! %s! Work it into tools at a fire." % ore, GOLD)
            self.sfx.play("rock_break", 0.9)
        else:
            self.say("Chink!", GREY)

    def held_tool(self, *kinds):
        """The tool in hand if it does one of these jobs (no more switching weapons for you)."""
        p = self.player
        if p.equipped and ITEMS[p.equipped].get("tool") in kinds:
            return p.equipped
        return None

    def tool_hint(self, kinds, job):
        owned = next((i for i in self.player.inv if ITEMS[i].get("tool") in kinds), None)
        if owned:
            return self.note("hold_" + job, "Hold your %s to %s (%s)." % (owned, job, self.key_pair_text("weapon_prev", "weapon_next")), GOLD)
        return False

    def bare_hand_hurt(self, dmg, what):
        """Thumping trees and rocks with your fists hurts."""
        p = self.player
        if p.equipped is not None:
            return
        p.health -= dmg
        self.blame("punching %s with bare hands" % what)
        p.flash = 0.12
        p.hurt_t = 0.25
        self.sfx.play("grunt_hurt", 0.7)
        if not self.note("fists_" + what, "Ow! Hitting %s with bare hands hurts. Hold a weapon or tool." % what, RED):
            self.say("Ouch!", RED)
        if p.health <= 0:
            self.die()

    def has_tool(self, kind):
        return next((i for i in self.player.inv if ITEMS[i].get("tool") == kind), None)

    # ------------------------------------------------------------------ input
    def menu_items(self):
        return [("resume", "Keep playing"),
                ("fullscreen", "Fullscreen: %s" % ("On" if self.prefs["fullscreen"] else "Off")),
                ("music", "Music: %s" % ("On" if self.prefs["music"] else "Off")),
                ("sfx", "Sound effects: %s" % ("On" if self.prefs["sfx"] else "Off")),
                ("controls", "Controls"), ("hud", "HUD"), ("performance", "Performance"),
                ("title", "Leave net game" if self.networked else "Quit to title"),
                ("quit", "Quit game")]

    def menu_buttons(self):
        w = max([280] + [self.font.size(l)[0] + 40 for _, l in self.menu_items()])     # fit the longest label
        return [pygame.Rect(WIDTH / 2 - w / 2, HEIGHT / 2 - 162 + i * 42, w, 36) for i in range(len(self.menu_items()))]

    def menu_choose(self, i):
        what = self.menu_items()[i][0]
        self.sfx.play("ui_select", 0.6)
        if what == "quit":
            self.quit = True
        elif what == "title":
            self.to_title = True
        elif what == "fullscreen":
            self.toggle_fullscreen()
        elif what == "music":
            self.toggle_music()
        elif what == "hud":
            self.perf_ui = HudScreen(self.prefs, self.sfx)
        elif what == "performance":
            self.perf_ui = PerfScreen(self.prefs, self.sfx)
        elif what == "controls":
            self.controls_ui = ControlsEditor(self.prefs, "pad" if self.pad.active else "keys", self.sfx)
        elif what == "sfx":
            self.prefs["sfx"] = not self.prefs["sfx"]
            self.sfx.set_enabled(self.prefs["sfx"])
            prefs.save(self.prefs)
        else:
            self.menu = None

    def toggle_fullscreen(self):
        self.drop_gpu()
        try:
            pygame.display.toggle_fullscreen()
        except pygame.error as e:
            print("!! fullscreen toggle failed:", e)
            return
        self.prefs["fullscreen"] = not self.prefs["fullscreen"]
        prefs.save(self.prefs)

    def toggle_music(self):
        self.prefs["music"] = not self.prefs["music"]
        self.music.set_enabled(self.prefs["music"])
        prefs.save(self.prefs)

    def handle_menu(self, ev):
        if ev.type == pygame.KEYDOWN:
            k = ev.key
            if k in (pygame.K_ESCAPE, pygame.K_n):
                self.menu = None
            elif k == pygame.K_y:
                self.quit = True
            elif k in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s):
                self.menu = (self.menu + (1 if k in (pygame.K_DOWN, pygame.K_s) else -1)) % len(self.menu_items())
                self.sfx.play("ui_move", 0.5)
            elif k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.menu_choose(self.menu)
        elif ev.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
            for i, r in enumerate(self.menu_buttons()):
                if r.collidepoint(ev.pos):
                    self.menu = i
                    if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                        self.menu_choose(i)

    def handle(self, ev, pad_slot=0):
        if ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
            self.hud_now = True
        elif ev.type == pygame.RENDER_DEVICE_RESET:
            self.drop_gpu()
        pl = self.player_for_slot(pad_slot) or (self.local_players[0] if self.local_players else None)
        if pl is None:
            return
        with self.as_player(pl):
            self._handle(ev, pad_slot)

    def _handle(self, ev, pad_slot=0):
        if pad_slot != 0 and ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE and self.menu is None:
            self.player.crafting = False            # player 2's START closes their menu; only player 1 pauses
            return
        if ev.type == pygame.KEYDOWN and (ev.key == pygame.K_F11 or
                                          (ev.key == pygame.K_RETURN and ev.mod & pygame.KMOD_ALT)):
            self.toggle_fullscreen()
            return
        acts = self.event_actions(ev, pad_slot)
        if "music" in acts:
            self.toggle_music()
            self.say("Music %s" % ("on" if self.prefs["music"] else "off"), GREY)
            return
        if self.menu is not None:
            self.handle_menu(ev)
            return
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
            if self.player.crafting:
                self.player.crafting = False  # Esc backs out of the crafting menu first
            else:
                self.menu = 0
            return
        if self.state in ("dead", "won"):
            if ev.type == pygame.KEYDOWN:
                k = ev.key
                if self.state == "won" and k in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d) and self.client is None:
                    self.voyage_pick(-1 if k in (pygame.K_LEFT, pygame.K_a) else 1)
                if k == pygame.K_r and self.end_t > 1.0 and self.client is None:
                    if self.state == "won":                     # sailed away: on to the next island
                        v = self.voyage or {"options": [None], "pick": 0, "big": False}
                        self.new_run(onward=True, quirk=v["options"][v["pick"]], big=v["big"])
                    else:
                        self.new_run()
            return
        if self.player.dead:
            return
        if "craft" in acts:
            self.player.crafting = not self.player.crafting
            self.craft_pick = None
            return
        if self.player.crafting:
            self.handle_crafting(ev)
            return
        for a in acts:
            if a in ("cam_left", "cam_right"):
                self.rotate(1 if a == "cam_left" else -1)
            elif self.state == "play" and a in self.ACTION_COMMANDS:
                self.do(*self.ACTION_COMMANDS[a])

    # what each bound action does in play (camera turning and crafting are handled in _handle)
    ACTION_COMMANDS = {"act": ("action",), "use": ("use",), "throw": ("throw",), "drop": ("drop",), "toss": ("toss",),
                       "weapon_prev": ("weapon", -1), "weapon_next": ("weapon", 1),
                       "food_prev": ("food", -1), "food_next": ("food", 1)}

    def event_actions(self, ev, pad_slot=0):
        """The bound actions an event triggers: a controller's (already worked out by Pad), or player 1's keyboard
        and mouse (looked up in the bindings)."""
        if ev.type == controls.ACTION:
            return [ev.action]
        if pad_slot != 0 or getattr(ev, "pad", False):
            return []
        return controls.actions_for(self.prefs, "keys", controls.event_binding(ev))

    def handle_crafting(self, ev):
        """The crafting menu's own fixed keys (and the mouse)."""
        if ev.type == pygame.KEYDOWN:
            k = ev.key
            if k in (pygame.K_UP, pygame.K_w):
                self.craft_move(-1)
            elif k in (pygame.K_DOWN, pygame.K_s):
                self.craft_move(1)
            elif k in (pygame.K_q, pygame.K_a, pygame.K_LEFT):
                self.craft_tab_move(-1)
            elif k in (pygame.K_e, pygame.K_d, pygame.K_RIGHT):
                self.craft_tab_move(1)
            elif k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                rc = self.craft_selected()
                if rc:
                    self.do("craft", rc.result)
        elif ev.type == pygame.MOUSEWHEEL and ev.y:
            self.craft_move(-1 if ev.y > 0 else 1)
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for r, i in self.craft_hit["tabs"]:
                if r.collidepoint(ev.pos):
                    self.craft_tab = i
                    self.craft_pick = None
                    return
            for r, rc in self.craft_hit["rows"]:
                if r.collidepoint(ev.pos):
                    self.craft_pick = rc
                    self.do("craft", rc.result)
                    return
        elif ev.type == pygame.MOUSEMOTION:
            for r, rc in self.craft_hit["rows"]:
                if r.collidepoint(ev.pos):
                    self.craft_pick = rc

    def rotate(self, delta):
        own = self.own_cam(self.player)
        (own or self.cam).rotate(delta)                 # split screen: each player turns their own view

    def own_cam(self, q):
        """Split screen: this player's own camera (its turn); None while everyone shares the one screen."""
        return getattr(q, "view_cam", None) if self.split_on else None

    def north_cam(self):
        """The shared camera turned to face north (maps while each split view has its own turn)."""
        cam = copy.copy(self.cam)
        cam.step, cam.angle, cam.target, cam.turn_t = 0, 0.0, 0.0, 1.0
        cam._update_trig()
        return cam

    def do(self, cmd, *args):
        """A player command: run it here, or (as a net guest) send it to the host to run."""
        if self.client is not None:
            self.client.command(cmd, *args)
            if cmd == "craft" and ITEMS.get(args[0], {}).get("place"):
                self.player.crafting = False        # buildings close the menu (the host builds it in front of you)
            return
        self.run_command(self.player, cmd, args)

    def run_command(self, pl, cmd, args):
        with self.as_player(pl):
            if pl.dead or self.state != "play":
                return
            if cmd == "action":
                self.action()
            elif cmd == "use":
                self.use_consumable()
            elif cmd == "throw":
                self.throw()
            elif cmd == "toss":
                self.toss()
            elif cmd == "drop":
                self.drop_held()
            elif cmd == "weapon" and args:
                self.cycle_weapon(1 if args[0] > 0 else -1)
            elif cmd == "food" and args:
                self.cycle_food(1 if args[0] > 0 else -1)
            elif cmd == "craft" and args:
                rc = next((r for r in self.recipes if r.result == args[0]), None)
                if rc:
                    self.craft(rc)

    # ------------------------------------------------------------------ actions
    def action(self):
        p = self.player
        if p.cooldown > 0 or p.attack_t >= 0:
            return
        if self.feature_action():
            return
        w = self.weapon()
        fx, fy = math.cos(p.facing), math.sin(p.facing)

        def in_front(ex, ey, reach):
            dx, dy = ex - p.x, ey - p.y
            d = math.hypot(dx, dy)
            return d <= reach and (d < 0.6 or (dx * fx + dy * fy) / d > 0.35), d

        # 1. hit an animal (never a peaceful rival caveman by accident)
        best = None
        peaceful = None
        for r in self.animals:
            if (r.sp.flying and r.alt > 2.5) or getattr(r, "owner", None) is not None:
                continue
            ok, d = in_front(r.x, r.y, w["reach"] + r.radius)
            if not ok:
                continue
            if self.rival_peaceful(r):
                if getattr(r, "provoke_t", -99) > self.time - 3.0:
                    best = (d, r)                            # second press: you asked for it
                    break
                if peaceful is None or d < peaceful[0]:
                    peaceful = (d, r)
                continue
            if best is None or d < best[0]:
                best = (d, r)
        knife = self.best_of_kind("knife") if w.get("bow") else None
        if best and knife and best[0] <= ITEMS[knife]["reach"] + best[1].radius:
            kw = ITEMS[knife]                               # bow in hand: up close, the knife comes out
            self.swing()
            p.action_asset = p.look_asset(kw["held"])
            self.hurt_animal(best[1], kw["dmg"] * self.dmg_mult(), heavy=kw.get("heavy", False))
            self.note("bow_knife", "Up close, %s stabs with the %s (bow stays ready to shoot)." % (p.name, knife), GOLD)
            return
        if best and w.get("bow"):
            if self.throwable():
                self.throw()                                # a bow shoots, it doesn't swing
            else:
                self.say("No arrows! Craft Arrows from Short Sticks and a Sharp Rock.", GREY)
            return
        if best:
            self.swing()
            if w.get("sticky"):
                best[1].sticky_t = max(best[1].sticky_t, 5.0)
            self.hurt_animal(best[1], w["dmg"] * self.dmg_mult(), heavy=w.get("heavy", False), pierce=w.get("missile") == "spear")
            self.wear_tool(p.equipped)
            return
        # 2. use the prop in front
        best = None
        for pr in self.props_near(p.x, p.y, 3):
            ok, d = in_front(pr.x, pr.y, pr.reach + 0.3)
            if ok and (best is None or d < best[0]):
                best = (d, pr)
        if best:
            pr = best[1]
            p.facing = math.atan2(pr.y - p.y, pr.x - p.x)
            self.interact(pr)
            self.wear_tool(p.equipped)
            return
        if peaceful is not None and self.recruit(peaceful[1]):
            return
        if peaceful is not None:                             # face to face with one of the other tribe
            r = peaceful[1]
            r.provoke_t = self.time
            r.facing = math.atan2(p.y - r.y, p.x - r.x)
            self.sfx.play("grunt_attack", 0.6, (r.x, r.y), self)
            self.say("%s grunts and points at the totem: bring food there to trade. (Press again to start a fight!)"
                     % r.name.split(" ")[0], (230, 170, 120))
            return
        # 3. pick something up
        best = None
        for it in self.pickups:
            d = math.hypot(it.x - p.x, it.y - p.y)
            if d < 1.3 and (best is None or d < best[0]):
                best = (d, it)
        if best:
            self.pick_up(best[1])
            return
        if self.try_ground_action():
            return
        self.swing()

    def swing(self):
        p = self.player
        self.sfx.play("swing", 0.7)
        self.sfx.play("grunt_attack", 0.6, chance=0.35)
        p.attack_t = 0.0
        p.action, p.action_asset, p.action_len = "attack", None, None
        if p.equipped and ITEMS[p.equipped].get("bow"):
            p.action_asset = p.look_asset("caveman")           # gathering with a bow in hand: a free-hand swipe
        p.cooldown = 0.42 * (1.6 if p.stamina < 15 else 1.0)    # worn out: slower swings
        self.spend(SWING_COST)

    # ------------------------------------------------------------------ throwing
    def throwable(self):
        """What the throw button would throw: the weapon in your hand (a bow shoots its arrows instead).
        Empty-handed, you throw a rock from your bag."""
        p = self.player
        if p.equipped and ITEMS[p.equipped].get("bow"):
            return self.ammo()
        if p.equipped and p.count(p.equipped):
            return p.equipped if ITEMS[p.equipped].get("throw") else None
        return next((r for r in ROCK_ORDER if p.count(r)), None)

    def throw_stats(self, item):
        info = ITEMS[item]
        m = MISSILE[info["missile"]]
        boosted = self.player.count(m["launcher"]) > 0
        st = dict(m["boosted"]) if boosted else {"range": m["range"], "speed": m["speed"], "cooldown": m["cooldown"], "dmg": 1.0}
        st["dmg"] = info["throw"] * st["dmg"] * self.dmg_mult()
        bow = self.player.equipped
        if info["missile"] == "arrow" and bow and ITEMS[bow].get("bow"):
            st["dmg"] *= ITEMS[bow].get("bow_power", 1.0)          # a Bone Bow drives arrows harder
        st["boosted"] = boosted
        st["launcher"] = m["launcher"]
        return st

    def throw(self):
        p = self.player
        if p.attack_t >= 0 or p.cooldown > 0:
            return
        if p.equipped == "Meat Bait":
            self.throw_bait()
            return
        if p.equipped == "Torch":
            if not self.throw_torch():
                self.say("No torch to throw.", GREY)
            return
        if p.equipped in ("Banana", "Banana Peel") and p.count("Banana Peel"):
            self.throw_peel()                               # (a banana with no peels: the banana is thrown, below)
            return
        item = self.throwable()
        if not item:
            if p.equipped and ITEMS[p.equipped].get("bow"):
                self.say("No arrows! Craft Arrows from Short Sticks and a Sharp Rock.", GREY)
            else:
                self.say("Nothing to throw. Whatever weapon you hold gets thrown - or carry rocks.", GREY)
            return
        st = self.throw_stats(item)
        kind = ITEMS[item]["missile"]
        # aim assist: snap to an animal roughly in front, and lob exactly to it
        angle, dist = p.facing, st["range"]
        best = None
        for r in self.animals:
            if getattr(r, "owner", None) is not None or self.rival_peaceful(r):
                continue                                     # aim assist never picks your wolf or a peaceful rival
            dx, dy = r.x - p.x, r.y - p.y
            d = math.hypot(dx, dy)
            off = abs((math.atan2(dy, dx) - p.facing + math.pi) % (2 * math.pi) - math.pi)
            if d <= st["range"] + 1 and off < 0.5 and (best is None or d < best[0]):
                best = (d, math.atan2(dy, dx), r)
        if best:
            dist = max(1.5, best[0] + 0.6)       # aim just past its middle so the arc passes through it
            angle = best[1]
        p.facing = angle
        was_held = p.equipped == item
        if kind in ("club", "axe", "knife") and not p.count(item) > 1:
            self.note("throw_weapon", "You threw your %s! Pick it up where it lands. Spears fly furthest, then rocks, "
                                      "knives, axes - clubs only a few steps." % item.lower(), GOLD)
        p.take(item)
        if p.equipped is None and ITEMS[item].get("dmg") and p.count(item):
            p.equipped = item
        ground = self.island.ground(p.x, p.y)
        sx, sy = p.x + math.cos(angle) * 0.35, p.y + math.sin(angle) * 0.35
        if kind == "boomerang":
            pj = Boomerang(item, sx, sy, angle, st["speed"], st["dmg"], p)
            pj.alt = ground + 1.2
            pj.was_held = was_held
        else:
            pj = Projectile(item, sx, sy, ground + 1.45, angle, dist, st["speed"], st["dmg"], kind, delay=0.1)
            pj.spin = kind in ("rock", "axe", "club", "knife")         # tumbling end over end
            if best:                                     # aim at its body, uphill or down
                tgt = best[2]
                tz = self.island.ground(tgt.x, tgt.y) + min(0.8, tgt.radius) + (tgt.alt if tgt.sp.flying else 0)
                t = max(0.15, dist / st["speed"])
                pj.vz = 14.0 * t / 2 - (pj.alt - tz) / t
        pj.owner = p
        self.projectiles.append(pj)
        # throw animation, using the sprite that holds what's being thrown
        p.attack_t = 0.0
        p.action = "throw"
        p.action_asset = p.look_asset(MISSILE[kind]["held"])
        p.action_len = 0.33
        p.cooldown = st["cooldown"] * (1.6 if p.stamina < 15 else 1.0)
        self.spend(THROW_COST)
        self.slot_flash["weapon"] = 0.25
        self.sfx.play("throw", 0.8)
        self.sfx.play("grunt_attack", 0.6, chance=0.5)

    def toss(self):
        """Lob your selected consumable a few metres ahead: meat lures predators, fruit lures timid herbivores."""
        p = self.player
        if p.attack_t >= 0 or p.cooldown > 0:
            return
        food = p.food if p.food and p.count(p.food) else None
        if food is None and self.build_recipe(p.food):
            self.say("Build it with %s - the see-through %s shows where." % (self.key_of("use"), p.food), GREY)
            return
        if food is None:
            self.say("Nothing to toss. Pick a food with %s." % self.key_pair_text("food_prev", "food_next"), GREY)
            return
        if ITEMS[food].get("horn"):
            self.blow_horn()
            return
        if "drink" in ITEMS[food]:
            self.say("Better drink that than throw it (%s)." % self.key_of("use"), GREY)
            return
        p.take(food)
        if p.food is None:
            opts = self.consumables()
            p.food = opts[0] if opts else None
        ground = self.island.ground(p.x, p.y)
        pj = Projectile(food, p.x + math.cos(p.facing) * 0.35, p.y + math.sin(p.facing) * 0.35, ground + 1.4,
                        p.facing, 7.0, 10.0, 0, "food", delay=0.08)
        pj.owner = p
        self.projectiles.append(pj)
        p.attack_t, p.action, p.action_asset, p.action_len = 0.0, "throw", p.look_asset("caveman_rock"), 0.33
        p.cooldown = 0.5
        self.slot_flash["food"] = 0.3
        self.sfx.play("throw", 0.6)
        if food in LURE_MEAT:
            self.note("lure", "Tossed meat draws predators away from you - they stop to eat it.", GOLD)

    def drop_held(self):
        """Put down what's in your hand, just in front of you. It stays there (you won't walk straight back over it
        and pick it up) until someone picks it up - a club for a friend, a banana peel for a raptor."""
        p = self.player
        if p.attack_t >= 0:
            return
        item = p.equipped
        if item is None:
            self.say("Nothing in your hand to drop.", GREY)
            return
        if item == "Meat Bait":                             # (bait is your meat, thrown: drop a piece of it)
            item = self.bait_meat()
            if not item:
                return
        if item == "Banana" and p.count("Banana Peel"):     # like throwing: peels go first, the banana stays in hand
            item = "Banana Peel"
        if item == "Torch" and not p.count("Torch"):
            if p.torch_time <= 0:
                return
            p.torch_time = 0.0                              # the lit one: put down, it goes out
            p.equipped = None
        elif p.count(item):
            p.take(item)
        else:
            return
        x, y = p.x + math.cos(p.facing) * 0.8, p.y + math.sin(p.facing) * 0.8
        if self.island.height(x, y) < -0.3 or self.blocked(x, y, 0.2):
            x, y = p.x, p.y
        pk = Pickup(item, x, y, delay=0.3)
        pk.pop = 0.2
        pk.born = self.time
        pk.dropped_by = p                                   # not picked up by walking over it until you step away
        self.pickups.append(pk)
        p.cooldown = max(p.cooldown, 0.25)
        self.slot_flash["weapon"] = 0.25
        self.sfx.play("land", 0.5)
        self.say("%s puts down the %s." % (p.name, item.lower()), GREY)

    def find_lure(self, animal, want, rng):
        items = LURE_MEAT if want == "meat" else LURE_FRUIT
        best, bd = None, rng * rng
        for k in self.pickups:
            if getattr(k, "lure", False) and k.item in items:
                d = (k.x - animal.x) ** 2 + (k.y - animal.y) ** 2
                if d < bd:
                    best, bd = k, d
        return best

    def eat_lure(self, animal, pk):
        if pk not in self.pickups:
            return
        self.take_one(pk)
        animal.eating = 5.0 if animal.sp.carnivore else 3.0
        animal.meal = None
        animal.appetite = random.uniform(120, 240)
        animal.sated_t = 40.0                                   # full and lazy: much less interested in you
        animal.quarry = None
        self.lure_eaten(animal, pk)
        self.sfx.play("eat", 0.6, (animal.x, animal.y), self)
        for q in self.players:
            if not q.dead and math.hypot(q.x - pk.x, q.y - pk.y) < 25:
                with self.as_player(q):
                    self.say("The %s gobbles up the %s." % (animal.sp.name, pk.item), (230, 170, 120))

    def wall_between(self, animal, target):
        """A wall standing between an animal and where it wants to go (within ~6 m of it), or None."""
        tx, ty = target
        dx, dy = tx - animal.x, ty - animal.y
        d = math.hypot(dx, dy)
        if d < 0.5:
            return None
        for q in self.props_near(animal.x, animal.y, 6):
            if q.kind not in ("wall", "gate", "spike_wall"):
                continue
            wx, wy = q.x - animal.x, q.y - animal.y
            along = (wx * dx + wy * dy) / d                 # how far along the line to the target
            if 0 < along < min(d, 6.5):
                off = abs(wx * dy - wy * dx) / d            # how far off that line
                if off < q.solid + animal.radius * 0.6:
                    return q
        return None

    def damage_wall(self, wall, dmg, by=None):
        if wall.dead or wall not in self.props:
            return
        wall.hp -= dmg
        wall.flash = 0.15
        self.sfx.play("chop", 0.9, (wall.x, wall.y), self)
        if by is not None and wall.kind == "spike_wall":
            self.spike(by, wall, dmg)                       # battering a spike wall hurts
        if wall.hp <= 0:
            self.remove_prop(wall)
            if wall.kind == "spike_wall":
                self.drop("Pointy Stick", wall.x, wall.y, 1, spread=0.6)
            else:
                self.drop("Big Log", wall.x, wall.y, 1, spread=0.6)
            if wall.kind == "gate":
                self.drop("Vine", wall.x, wall.y, 1, spread=0.6)
            self.sfx.play("tree_fall", 0.8, (wall.x, wall.y), self)
            for q in self.players:
                if not q.dead and math.hypot(q.x - wall.x, q.y - wall.y) < 25:
                    with self.as_player(q):
                        self.say("%s comes crashing down%s!" % ("A spike wall" if wall.kind == "spike_wall" else "A wall",
                                                                 " - the %s smashed it" % by.sp.name if by else ""),
                                 RED if by else GREY)

    SPIKE_DMG = 10            # a spike wall jabs whatever bumps into it this hard (cavemen get off lighter)

    def spike(self, a, wall, force=0.0):
        """An animal blunders into (or batters, with `force`) a spike wall: the harder it hits, the deeper the stakes go."""
        if a.dead or getattr(a, "spike_cd", 0) > 0:
            return
        a.spike_cd = 0.9
        a.health -= max(self.SPIKE_DMG, force * 0.6)
        a.flash = 0.15
        wall.hp -= 1                                    # every jab wears the stakes a bit
        wall.flash = 0.1
        ang = math.atan2(a.y - wall.y, a.x - wall.x)
        a.move(self, math.cos(ang) * 4, math.sin(ang) * 4, 0.08)     # flinch back off the points
        if not a.sp.carnivore and not getattr(a, "boss", False):
            a.scared = max(getattr(a, "scared", 0), 3.0)
        self.sfx.play(a.sp.sounds[1], 0.8, (a.x, a.y), self, chance=0.7)
        self.sfx.play("thump", 0.5, (wall.x, wall.y), self)
        if a.health <= 0:
            self.kill_animal(a)
            for q in self.players:
                if not q.dead and math.hypot(q.x - wall.x, q.y - wall.y) < 30:
                    with self.as_player(q):
                        self.say("The %s runs onto the spike wall - dead!" % a.sp.name, GOLD)

    def update_spike_walls(self, dt):
        """Spike walls jab anything that bumps into them - beasts hard, cavemen (who should know better) lightly."""
        walls = [q for q in self.props_of("spike_wall") if not q.dead]
        if not walls:
            return
        for a in self.animals:
            a.spike_cd = getattr(a, "spike_cd", 0.0) - dt
        for p in self.players:
            p.spike_cd = getattr(p, "spike_cd", 0.0) - dt
        for w in walls:
            for a in self.animals:
                if a.dead or a.sp.flying or getattr(a, "owner", None) is not None:
                    continue
                if abs(a.x - w.x) < 3 and abs(a.y - w.y) < 3 and \
                        math.hypot(a.x - w.x, a.y - w.y) < w.solid + a.radius + 0.15:
                    self.spike(a, w)
                    if w.hp <= 0:
                        self.damage_wall(w, 0)          # worn to splinters
                        break
            for p in self.players:
                push = getattr(p, "push", None)
                if p.dead or p.health <= 0 or p.spike_cd > 0 or not push:
                    continue
                if math.hypot(p.x - w.x, p.y - w.y) < w.solid + p.radius + 0.12 and push[0] * (w.x - p.x) + push[1] * (w.y - p.y) > 0:
                    p.spike_cd = 1.5
                    with self.as_player(p):
                        p.health -= 4 * (1 - self.armor())
                        self.blame("walking into a spike wall")
                        p.flash = 0.12
                        p.hurt_t = 0.25
                        self.sfx.play("grunt_hurt", 0.7)
                        ang = math.atan2(p.y - w.y, p.x - w.x)
                        p.move(self, math.cos(ang) * 4, math.sin(ang) * 4, 0.08)
                        self.note("spikewall", "Ouch! Mind the spikes.", RED)
                        if p.health <= 0:
                            self.die()

    def update_traps(self, dt):
        """Spike pits: big beasts get spiked crossing them, smaller ones fall in, stick and die."""
        pits = list(self.props_of("spike_pit"))
        if not pits:
            return
        for a in self.animals[:]:
            a.pit_cd = getattr(a, "pit_cd", 0.0) - dt
            pit = getattr(a, "stuck_pit", None)
            if pit is not None:
                if pit.dead:
                    a.stuck_pit = None
                    continue
                a.x, a.y = pit.x, pit.y                     # stuck fast
                a.health -= 9 * dt
                if random.random() < dt * 2:
                    a.flash = 0.12
                    self.sfx.play(a.sp.sounds[1], 0.6, (a.x, a.y), self, chance=0.5)
                if a.health <= 0:
                    a.stuck_pit = None
                    self.kill_animal(a)
                continue
            if a.sp.flying:
                continue
            for pit in pits:
                if abs(a.x - pit.x) < 0.9 and abs(a.y - pit.y) < 0.9:
                    if SIZE_RANK.get(a.sp.size, 2) <= 2 or a.calf:
                        a.stuck_pit = pit                   # in it goes
                        a.charge_t = 0
                        a.attack_t = -1
                        self.sfx.play("thump", 0.8, (pit.x, pit.y), self)
                        self.sfx.play(a.sp.sounds[1], 0.9, (pit.x, pit.y), self)
                        for q in self.players:
                            if not q.dead and math.hypot(q.x - pit.x, q.y - pit.y) < 30:
                                with self.as_player(q):
                                    self.say("%s falls into the spike pit!" % ("The young " + a.sp.name if a.calf else "The " + a.sp.name),
                                             GOLD)
                    elif a.pit_cd <= 0:                     # too big to fall in: a nasty spiking instead
                        a.pit_cd = 1.2
                        a.health -= 18
                        a.flash = 0.15
                        a.angry = max(a.angry, 5.0)
                        pit.hp -= 1
                        self.sfx.play(a.sp.sounds[1], 0.9, (pit.x, pit.y), self)
                        if a.health <= 0:
                            self.kill_animal(a)
                        if pit.hp <= 0:
                            self.remove_prop(pit)
                            for q in self.players:
                                if not q.dead and math.hypot(q.x - pit.x, q.y - pit.y) < 30:
                                    with self.as_player(q):
                                        self.say("The %s tramples the spike pit to splinters." % a.sp.name, GREY)
                    break

    def update_boomerang(self, b, dt):
        """Out in a curve, then home to the thrower; hits each animal once; drops if it hits something solid."""
        isl = self.island
        b.age += dt
        b.facing += dt * 16
        owner = b.owner if b.owner in self.players and not b.owner.dead else None
        if not b.back and b.age > 0.85:
            b.back = True
        if b.back and owner is not None:
            want = math.atan2(owner.y - b.y, owner.x - b.x)
            diff = (want - b.heading + math.pi) % (2 * math.pi) - math.pi
            b.heading += max(-6 * dt, min(6 * dt, diff))     # swing round towards home
        else:
            b.heading += (0.5 if b.age < 0.45 else 3.6) * dt  # fairly straight out, then the loop round
        b.x += math.cos(b.heading) * b.speed * dt
        b.y += math.sin(b.heading) * b.speed * dt
        b.alt = isl.ground(b.x, b.y) + 1.2
        for r in self.animals:
            if id(r) not in b.hit and (r.x - b.x) ** 2 + (r.y - b.y) ** 2 < (r.radius + 0.4) ** 2 and \
                    (not r.sp.flying or r.alt < 2.5):
                b.hit.add(id(r))
                self.hurt_animal(r, b.dmg)
                if r in self.animals:
                    self.say("Bonk!", GOLD)
        landed = None
        for q in self.props_near(b.x, b.y, 2):
            if q.solid and (q.x - b.x) ** 2 + (q.y - b.y) ** 2 < (q.solid + 0.15) ** 2:
                q.flash = 0.12
                self.sfx.play("chop", 0.7, (b.x, b.y), self)
                landed = (b.x - math.cos(b.heading) * 0.5, b.y - math.sin(b.heading) * 0.5)
                break
        if owner is not None and b.back and math.hypot(owner.x - b.x, owner.y - b.y) < 0.9:
            self.projectiles.remove(b)                        # caught!
            owner.add(b.item)
            if getattr(b, "was_held", False) or owner.equipped is None:
                owner.equipped = b.item
            self.sfx.play("pickup", 0.6)
            with self.as_player(owner):
                self.say("Caught it!", GOLD)
            return
        if landed is None and (b.age > 4.0 or not (0 < b.x < MAP and 0 < b.y < MAP)):
            landed = (b.x, b.y)
        if landed is not None:
            self.projectiles.remove(b)
            if isl.height(*landed) < -0.45:
                self.say("The boomerang sinks out of reach.", GREY)
            else:
                self.pickups.append(Pickup(b.item, landed[0], landed[1], delay=0.3))

    PROP_HEIGHT = {"tree": 3.5, "pine": 4.5, "palm": 4.5, "coconut_palm": 4.5, "banana_tree": 2.6, "boulder": 2.2, "stump": 0.6, "campfire": 0.7, "basalt": 2.2, "dead_tree": 3.0,
                   "mammoth_skull": 1.4, "ribcage": 1.2, "wall": 1.9, "spike_wall": 1.3,
                   "gate": 1.6, "big_boulder": 2.0, "copper_ore": 1.4, "iron_ore": 1.4, "totem": 2.3, "paint_rock": 1.8,
                   "sling_turret": 1.4, "spirit_totem": 3.0, "cave_wall": 3.0, "old_painting": 1.8, "smelter": 2.3}   # how high a missile can hit them

    def update_projectiles(self, dt):
        isl = self.island
        prev = self.player
        for pr in self.projectiles[:]:
            owner = getattr(pr, "owner", None)
            self.player = owner if owner in self.players else prev        # hits and messages are the thrower's
            if pr.delay > 0:
                pr.delay -= dt
                continue
            if isinstance(pr, Boomerang):
                self.update_boomerang(pr, dt)
                continue
            if pr.spin:
                pr.facing += dt * 14
            done = None
            for _ in range(3):                 # substeps so fast missiles don't skip through things
                h = dt / 3
                pr.x += pr.vx * h
                pr.y += pr.vy * h
                pr.vz -= 14.0 * h
                pr.alt += pr.vz * h
                g = isl.ground(pr.x, pr.y)
                above = pr.alt - g
                for r in (self.animals if pr.kind not in ("food", "peel") else ()):   # tossed food / peels don't hurt anyone
                    if getattr(r, "owner", None) is not None:
                        continue                           # never your own wolf
                    tall = r.radius * 2.2 + 0.6
                    low = r.alt - 0.8 if r.sp.flying else 0
                    if low <= above < low + tall and (r.x - pr.x) ** 2 + (r.y - pr.y) ** 2 < (r.radius + getattr(pr, "hit_r", 0.35)) ** 2:
                        self.missile_hit(pr, r)
                        self.hurt_animal(r, pr.dmg, pierce=True)
                        if r in self.animals:              # (hurt_animal already announces a kill)
                            self.say("Hit!", GOLD)
                        done = ("hit", r.x, r.y)
                        break
                if done:
                    break
                for p in self.props_near(pr.x, pr.y, 2):
                    if p.solid and above < self.PROP_HEIGHT.get(p.kind, 1.5) and \
                            (p.x - pr.x) ** 2 + (p.y - pr.y) ** 2 < (p.solid + 0.15) ** 2:
                        p.flash = 0.12
                        self.sfx.play("clatter" if p.kind in ("boulder", "basalt") else "chop", 0.8, (pr.x, pr.y), self)
                        self.missile_struck_prop(pr, p)
                        if p.kind in ("boulder", "basalt") and pr.kind == "spear":
                            pr.item = "Long Stick"
                            self.say("The spear tip shatters on the rock!", GREY)
                        sp = math.hypot(pr.vx, pr.vy)       # bounce back off the surface a little
                        done = ("prop", pr.x - pr.vx / sp * 0.45, pr.y - pr.vy / sp * 0.45)
                        break
                if done:
                    break
                if above <= 0:
                    done = ("ground", pr.x, pr.y)
                    self.sfx.play("splash" if isl.height(pr.x, pr.y) < 0 else "land", 0.7, (pr.x, pr.y), self)
                    break
                if not (0 < pr.x < MAP and 0 < pr.y < MAP):
                    done = ("lost", pr.x, pr.y)
                    break
            if done:
                self.projectiles.remove(pr)
                _, x, y = done
                if done[0] == "lost" or isl.height(x, y) < -0.45:
                    self.say("The %s sinks out of reach." % pr.item.lower(), GREY)
                    continue
                if not self.missile_landed(pr, x, y):
                    continue
                if pr.kind == "arrow" and random.random() < 0.4:
                    continue                               # snapped
                if ITEMS.get(pr.item, {}).get("fragile") and random.random() < 0.6:
                    self.say("The %s shatters." % pr.item.lower(), GREY)
                    continue
                pk = Pickup(pr.item, x, y, delay=0.35)
                pk.owner = owner
                pk.lure = pr.kind == "food" or pr.item in LURE_FRUIT      # (a thrown banana draws herbivores too)
                pk.born = self.time
                self.pickups.append(pk)
        self.player = prev

    def drop(self, item, x, y, n=1, spread=0.0):
        p = self.player
        for _ in range(n):
            a = math.atan2(p.y - y, p.x - x) + random.uniform(-1.2, 1.2)
            r = random.uniform(0.7, 1.3) + random.uniform(0, spread)
            px, py = x + math.cos(a) * r, y + math.sin(a) * r
            if self.island.height(px, py) < -0.3:
                px, py = p.x, p.y
            pk = Pickup(item, px, py, delay=0.4)
            pk.pop = 0.35
            self.pickups.append(pk)

    def interact(self, pr):
        p = self.player
        kind = pr.kind
        if self.fruit_smash(pr) or self.feature_interact(pr) or self.tropics_interact(pr):
            return
        if kind == "berry_bush":
            if pr.cooldown <= 0:
                self.swing()
                self.drop("Red Berry", pr.x, pr.y, random.randint(2, 3))
                self.sfx.play("rustle", 0.8)
                pr.cooldown = 150
            else:
                self.say("No berries yet. Come back later.", GREY)
        elif kind in ("mammoth_skull", "ribcage", "bone_pile"):
            self.swing()
            pr.flash = 0.12
            self.sfx.play("mine", 0.7)
            loot = {"mammoth_skull": (("Tusk", 2), ("Big Bone", 1)), "ribcage": (("Big Bone", 2), ("Small Bone", 2)),
                    "bone_pile": (("Small Bone", 2), ("Sharp Bone", 1))}[kind]
            for item, n in loot:
                self.drop(item, pr.x, pr.y, n)
            self.remove_prop(pr)
        elif kind == "desert_shrub":
            self.swing()
            self.sfx.play("rustle", 0.6)
            self.drop("Dry Grass", pr.x, pr.y, random.randint(1, 2))
            if random.random() < 0.5:
                self.drop("Short Stick", pr.x, pr.y)
            self.remove_prop(pr)
        elif kind in ("tree", "palm", "dead_tree", "pine", "coconut_palm"):
            self.swing()
            pr.flash = 0.12
            axe = self.held_tool("chop")
            if not axe:
                self.bare_hand_hurt(3, "a tree")
                self.tool_hint(("chop",), "chop it")
            if axe:
                pr.hits += ITEMS[axe].get("power", 1)
                self.spend(WORK_COST)
                self.sfx.play("chop", 0.9)
                if pr.hits >= 3:
                    self.drop("Big Log", pr.x, pr.y, {"tree": 3, "palm": 2, "dead_tree": 1, "pine": 3, "coconut_palm": 2}[kind])
                    if kind == "pine":
                        self.drop("Tree Resin", pr.x, pr.y, random.randint(1, 2))      # pines are full of resin
                    if kind == "tree":
                        if random.random() < 0.6:
                            self.drop("Tree Resin", pr.x, pr.y)
                        self.drop("Strong Stick", pr.x, pr.y)
                    self.remove_prop(pr)
                    self.add_prop(Prop("stump", pr.x, pr.y))
                    self.say("Timber!")
                    self.sfx.play("tree_fall", 0.9)
                else:
                    self.say("Chop!", GREY)
            elif pr.cooldown <= 0:
                self.sfx.play("rustle", 0.9)
                if kind == "dead_tree":                     # dry, brittle wood
                    for _ in range(2):
                        self.drop(weighted([("Long Stick", 3), ("Short Stick", 3), ("Strong Stick", 1)]), pr.x, pr.y)
                elif kind == "pine":
                    for _ in range(2):
                        self.drop(weighted([("Long Stick", 3), ("Short Stick", 2), ("Strong Stick", 1), ("Tree Resin", 1)]), pr.x, pr.y)
                elif kind == "tree":
                    for _ in range(2):
                        self.drop(weighted(TREE_DROPS), pr.x, pr.y)
                    if random.random() < 0.3:
                        self.drop("Red Fruit", pr.x, pr.y)
                else:
                    self.drop("Big Leaf", pr.x, pr.y)
                    if random.random() < 0.6:
                        self.drop("Red Fruit", pr.x, pr.y)
                    if random.random() < 0.4:
                        self.drop("Vine", pr.x, pr.y)
                pr.cooldown = 90
            elif not self.tool_hint(("chop",), "chop it"):
                self.say("Nothing falls. A Stone Axe could chop it.", GREY)
        elif kind == "bush":
            if pr.cooldown <= 0:
                self.swing()
                self.sfx.play("rustle", 0.8)
                for _ in range(random.randint(1, 2)):
                    self.drop(weighted([("Short Stick", 3), ("Dry Grass", 3), ("Vine", 2), ("Red Berry", 1)]), pr.x, pr.y)
                pr.cooldown = 120
            else:
                self.say("Just leaves.", GREY)
        elif kind == "grass":
            self.swing()
            self.drop("Dry Grass", pr.x, pr.y, random.randint(1, 2))
            self.sfx.play("rustle", 0.6)
            self.remove_prop(pr)
        elif kind in ("boulder", "basalt") and self.break_on_rock(pr):
            pass
        elif kind in ("boulder", "basalt"):
            self.swing()
            pr.flash = 0.12
            pick = self.held_tool("mine", "smash")
            self.sfx.play("mine", 0.8)
            if not pick:
                self.bare_hand_hurt(4, "a rock")
                self.tool_hint(("mine", "smash"), "break it")
            if pick:
                pr.hits += ITEMS[pick].get("power", 1)
                self.spend(WORK_COST)
                if pr.hits >= 3:
                    for item, n in (("Sharp Rock", 2), ("Hard Rock", 2), ("Flat Rock", 1)):
                        self.drop(item, pr.x, pr.y, n)
                    self.remove_prop(pr)
                    self.say("Crack!")
                    self.sfx.play("rock_break", 0.9)
            elif random.random() < 0.35:
                self.drop("Sharp Rock", pr.x, pr.y)
                self.say("A chip flakes off.", GREY)
            elif not self.tool_hint(("mine", "smash"), "break it"):
                self.say("A Stone Pick or Hammer would break it.", GREY)
        elif kind in ("copper_ore", "iron_ore"):
            if not self.break_on_rock(pr):
                self.mine_ore(pr)
        elif kind in ("wall", "spike_wall"):
            self.swing()
            tool = self.held_tool("chop", "smash")
            if tool:
                self.damage_wall(pr, (30 if ITEMS[tool]["tool"] == "smash" else 21) * ITEMS[tool].get("power", 1) ** 0.5)
                self.spend(WORK_COST)
            else:
                pr.flash = 0.12
                self.sfx.play("chop", 0.6)
                self.bare_hand_hurt(6 if kind == "spike_wall" else 3, "a " + kind.replace("_", " "))
                if p.equipped is not None and not self.tool_hint(("chop", "smash"), "break the wall"):
                    self.say("It bounces off. An axe or a hammer would break the wall.", GREY)
        elif kind == "gate":
            tool = self.held_tool("chop", "smash")
            if tool:
                self.swing()
                self.damage_wall(pr, 30 if ITEMS[tool]["tool"] == "smash" else 21)
                self.spend(WORK_COST)
            else:
                self.say("Your gate: cavemen walk through, beasts can't. (An axe or hammer takes it down.)", GREY)
        elif kind == "drying_rack":
            self.use_rack(pr)
        elif kind == "spring":
            if not self.try_ground_action():
                self.say("A cool spring. Fresh water!", GREY)
        elif kind == "paint_rock":
            self.paint(pr)
        elif kind == "totem":
            self.trade(pr)
        elif kind == "big_boulder":
            self.lift_boulder(pr)
        elif kind == "spike_pit":
            self.say("Your spike pit. Lure something across it...", GREY)
        elif kind == "stump":
            if self.held_tool("chop"):
                self.swing()
                self.drop("Short Stick", pr.x, pr.y, 2)
                self.remove_prop(pr)
        elif kind in ("campfire", "smelter"):
            n = p.count("Raw Meat")
            if n:
                p.take("Raw Meat", n)
                p.add("Cooked Meat", n)
                self.say("Cooked %d meat. Smells good!" % n, GOLD)
                self.sfx.play("sizzle", 0.8)
            elif kind == "smelter":
                self.say("The smelter roars. Copper and iron tools are made here (Metalwork, C).", GREY)
            else:
                self.say("The fire crackles. Raw meat cooks here.", GREY)
        elif kind in ("lean_to", "grass_hut"):
            self.sleep(50 if kind == "grass_hut" else 30)
        elif kind in ("wooden_raft", "big_raft"):
            self.sfx.play("grunt_win", 0.9)
            self.start_voyage(kind == "big_raft")
            self.state = "won"
            self.end_t = 0.0

    def sleep(self, heal=30):
        p = self.player
        if not self.is_night() and self.darkness() < 0.2:
            self.say("Not sleepy. Sleep comes at night.", GREY)
            return
        if any(r.sp.carnivore and math.hypot(r.x - p.x, r.y - p.y) < 14 for r in self.animals):
            self.say("Too dangerous - a predator is near!", RED)
            return
        ph = (self.time % DAY_LENGTH) / DAY_LENGTH
        self.time += ((1.0 - ph) % 1.0 + 0.02) * DAY_LENGTH
        p.heal(heal)
        p.stamina = self.stamina_max()
        p.exhausted = False
        p.hunger = max(0, p.hunger - 20)
        self.fade_t = 1.0
        self.say("%s sleeps until morning. Day %d." % (p.name, self.day()), GOLD)
        self.sfx.play("snore", 0.8)

    def take_one(self, pk):
        """One thing off a pile on the ground (the pile goes when it's empty)."""
        pk.count = getattr(pk, "count", 1) - 1
        if pk.count <= 0 and pk in self.pickups:
            self.pickups.remove(pk)

    def pick_up(self, it):
        self.sfx.play("pickup", 0.5)
        self.sfx.play("grunt_pickup", 0.45, chance=0.12)
        n = getattr(it, "count", 1)
        self.player.add(it.item, n)
        self.pickups.remove(it)
        self.say("+%d %s" % (n, it.item))
        w = ITEMS[it.item]
        if "dmg" in w and self.player.equipped is None:          # only fills empty hands
            self.player.equipped = it.item
            self.slot_flash["weapon"] = 0.6
        if "food" in w and self.player.food is None:
            self.player.food = it.item
            self.slot_flash["food"] = 0.6

    def stealth(self):
        s = min([ITEMS[i]["stealth"] for i in self.player.inv if "stealth" in ITEMS[i]] + [1.0])
        return s * (0.8 if self.trait() == "Sneaky" else 1.0)

    def note(self, key, text, color=GOLD):
        if key not in self.notes:
            self.notes.add(key)
            self.say(text, color)
            return True
        return False

    def animal_alert(self, a):
        """An animal has decided to come for you."""
        sp = a.sp
        pos = (a.x, a.y)
        if sp.id == "trex":
            if self.time - self.last_roar > 25:
                self.last_roar = self.time
                self.shake = 0.9
                self.say("The ground trembles... a Tyrannosaurus!", RED)
                self.sfx.play("roar", 1.0)
            return
        if sp.id == "direwolf":
            if a.herd and a.herd[0] is a:
                self.sfx.play("howl", 0.9, pos, self)
            return
        if sp.id == "cavebear":
            self.sfx.play("roar", 0.9, pos, self)
            return
        self.sfx.play(sp.sounds[0], 0.8, pos, self, chance=0.7)

    def animal_hits_player(self, a, dmg, charge=False):
        p = self.player
        sid = a.sp.id
        self.hurt_player(dmg * (1.25 if charge else 1.0) * self.diff["beast"] * getattr(a, "power", 1.0), a)
        if p.health <= 0:
            return
        power = 0.0 if a.calf else {"large": 6.0, "huge": 8.0}.get(a.sp.size, 0.0)
        if sid == "pachy":
            power = 6.5                                     # that head is made for this
        if power:
            self.launch(p, a.x, a.y, power * (1.25 if charge else 1.0))
        kb = 0 if power else (CHARGE_HIT_KNOCK.get(sid, 0) if charge else 0)
        if kb:
            ang = math.atan2(p.y - a.y, p.x - a.x)
            p.move(self, math.cos(ang) * kb * 10, math.sin(ang) * kb * 10, 0.1)
            self.shake = max(self.shake, 0.25)
            self.sfx.play("thump", 0.9)
        if sid == "smilodon" and charge:
            p.stun_t = 0.8
            self.say("Pounced!", RED)
        if sid == "ankylo":
            p.stun_t = max(p.stun_t, 0.7)
            self.note("tailclub", "Clubbed by the tail! Keep away from an ankylosaur's back end.", RED)
        if sid == "stego":
            self.note("tailspike", "Tail spikes! A stegosaurus fights with its tail - stay out of its swing.", RED)
        if sid == "megalania":
            p.poison_t = 6.0
            self.note("venom", "Venomous bite! Your health drains for a while.", RED)
        if sid == "ptera" and random.random() < 0.4:
            food = [i for i in ITEMS if "food" in ITEMS[i] and p.count(i)]
            if food:
                f = random.choice(food)
                p.take(f)
                self.say("The Pteranodon snatches your %s!" % f, RED)

    def launch(self, p, fx, fy, power):
        """Send a player flying like a ragdoll (big beasts, head-butts, charges)."""
        if p.dead:
            return
        ang = math.atan2(p.y - fy, p.x - fx) + random.uniform(-0.25, 0.25)
        if getattr(p, "trait", None) == "Brave":
            power *= 0.6
        p.air = [math.cos(ang) * power, math.sin(ang) * power, 3.0 + power * 0.5]
        p.alt = max(p.alt, 0.05)
        p.spin = random.choice((-1, 1)) * random.uniform(7, 12)
        p.attack_t = -1
        p.running = False
        self.shake = max(self.shake, 0.35 + power * 0.03)
        if p.local:
            self.pad.rumble(1.0, 350, slot=p.pad_slot)
        self.sfx.play("thump", 1.0)
        self.note("ragdoll", "WHUMP! Big beasts can send you flying.", RED)

    def update_ragdoll(self, p, dt):
        """Flying / bouncing / lying flat. Returns True while the player can't control themselves."""
        if p.air is not None:
            vx, vy, vz = p.air
            ox, oy = p.x, p.y
            p.move(self, vx, vy, dt)
            moved = math.hypot(p.x - ox, p.y - oy)
            if moved < 0.5 * math.hypot(vx, vy) * dt:          # smacked into a tree or rock mid-air: bounce off
                vx, vy = -vx * 0.35, -vy * 0.35
                self.sfx.play("thump", 0.8)
            vz -= 14.0 * dt
            p.alt += vz * dt
            p.tumble += p.spin * dt
            if p.alt <= 0:
                p.alt = 0.0
                if vz < -5:                                    # bounce
                    vz = -vz * 0.35
                    vx, vy = vx * 0.45, vy * 0.45
                    p.spin *= 0.6
                    self.sfx.play("land", 0.9)
                    self.shake = max(self.shake, 0.2)
                else:                                          # land in a heap
                    p.air = None
                    p.down_t = 0.8
                    p.tumble = math.copysign(math.pi / 2, p.spin)
                    self.sfx.play("land", 0.7)
                    self.sfx.play("grunt_hurt", 0.6, chance=0.5)
                    return True
            p.air = [vx, vy, vz]
            return True
        if p.down_t > 0:
            p.down_t -= dt
            if p.down_t <= 0:
                p.tumble = 0.0
            return True
        return False

    # ------------------------------------------------------------------ animals vs animals
    def can_eat(self, pred, prey):
        if prey is pred or prey.dead or prey.sp is pred.sp or prey.sp.flying:
            return False
        pr = SIZE_RANK.get(pred.sp.size, 2)
        qr = SIZE_RANK.get(prey.sp.size, 2) - (1 if prey.calf else 0)
        if prey.sp.armoured and pr < 4:
            return False
        if pred.sp.id in APEX and pr == 4 and not prey.sp.carnivore:
            return True                                     # the T rex takes on anything that eats plants
        pack = pred.sp.id in PACK_HUNTERS and sum(1 for m in pred.herd if not m.dead) >= 2
        return qr < pr or (pack and qr <= pr + 1)          # packs take on something a size bigger

    def find_quarry(self, pred, rng):
        best, bd = None, rng * rng
        for a in self.animals:
            dx, dy = a.x - pred.x, a.y - pred.y
            if abs(dx) > rng or abs(dy) > rng:
                continue
            d = dx * dx + dy * dy
            if d < bd and self.can_eat(pred, a) and not self.island.hazard_at(a.x, a.y):
                best, bd = a, d
        return best

    def animal_hits_animal(self, att, vic, dmg):
        if vic.dead:
            return
        if vic.sp.armoured and att.sp.size != "huge":
            dmg *= 0.5
        vic.health -= dmg
        vic.flash = 0.15
        pos = (vic.x, vic.y)
        self.sfx.play("hit", 0.7, pos, self)
        self.sfx.play(vic.sp.sounds[1], 0.6, pos, self, chance=0.6)
        if SIZE_RANK.get(vic.sp.size, 2) < SIZE_RANK.get(att.sp.size, 2):
            ang = math.atan2(vic.y - att.y, vic.x - att.x)
            vic.move(self, math.cos(ang) * 5, math.sin(ang) * 5, 0.1)
        if vic.health > 0:
            rally = vic.sp.id in RALLY and att.sp.carnivore
            brave = (vic.sp.carnivore or vic.sp.aggression >= 3 or rally) and not vic.calf
            if brave:
                vic.foe, vic.foe_t = att, 8.0
            else:
                vic.threat, vic.threat_t, vic.fleeing = att, 4.0, True
            kin = list(vic.herd)
            if rally:                                           # ...and any of its kind close by join in
                kin += [m for m in self.animals if m.sp is vic.sp and m not in kin and
                        abs(m.x - vic.x) < 16 and abs(m.y - vic.y) < 16]
            for m in kin:
                if m is vic or m.dead:
                    continue
                if (vic.sp.id in DEFEND_HERD or rally) and not m.calf:
                    m.foe, m.foe_t = att, 10.0                  # the herd rallies
                    m.fleeing, m.eating = False, 0.0
                elif not m.sp.carnivore:
                    m.threat, m.threat_t, m.fleeing = att, 4.0, True
            if rally and not getattr(att, "mobbed_said", False) and sum(1 for m in kin if m.foe is att) >= 2:
                att.mobbed_said = True                          # (said once per predator)
                for q in self.players:
                    if not q.dead and math.hypot(q.x - vic.x, q.y - vic.y) < 30:
                        with self.as_player(q):
                            self.say("The %s herd gangs up on the %s!" % (vic.sp.name, att.sp.name), (230, 170, 120))
            return
        # the kill
        vic.dead = True
        if vic in self.animals:
            self.animals.remove(vic)
        if vic in vic.herd:
            vic.herd.remove(vic)
        self.sfx.play(vic.sp.sounds[2], 0.8, pos, self)
        if not att.sp.carnivore:                                # a herbivore defending itself doesn't eat the body
            for name, n in vic.sp.drops:
                self.drop(name, vic.x, vic.y, n, spread=vic.radius)
            for q in self.players:
                if not q.dead and math.hypot(q.x - vic.x, q.y - vic.y) < 30:
                    with self.as_player(q):
                        self.say("The %s fights off the %s!" % (att.sp.name, vic.sp.name), (230, 170, 120))
            return
        for name, n in vic.sp.drops:                            # hide, bones and parts stay; the meat gets eaten
            if name != "Raw Meat" and not vic.calf:
                self.drop(name, vic.x, vic.y, n, spread=vic.radius)
        hunters = [m for m in att.herd if not m.dead and m.quarry is vic] or [att]
        for m in hunters + [att]:
            m.quarry = None
            m.appetite = random.uniform(150, 300)
        att.eating = random.uniform(6, 9)
        att.meal = (vic.x, vic.y, vic.sp, vic.calf)
        for q in self.players:
            if not q.dead and math.hypot(q.x - vic.x, q.y - vic.y) < 30:
                with self.as_player(q):
                    self.say("%s %s brings down %s!" % ("A" if att.sp.name[0] not in "AEIOU" else "An", att.sp.name,
                                                        ("a young " if vic.calf else ("an " if vic.sp.name[0] in "AEIOU" else "a ")) + vic.sp.name),
                             (230, 170, 120))

    def leftovers(self, pred):
        """A predator finished eating: whatever meat it left behind is there for the taking."""
        if not pred.meal:
            return
        x, y, sp, calf = pred.meal
        pred.meal = None
        meat = next((n for name, n in sp.drops if name == "Raw Meat"), 0)
        left = max(1 if not calf else 0, meat // 2 if not calf else meat // 4)
        if left:
            self.drop("Raw Meat", x, y, left, spread=0.5)

    def beaver_fells_tree(self, b):
        for t in self.props_near(b.x, b.y, 3):
            if t.kind in ("tree", "palm", "pine", "coconut_palm") and math.hypot(t.x - b.x, t.y - b.y) < 2.5:
                self.remove_prop(t)
                self.add_prop(Prop("stump", t.x, t.y))
                self.drop("Big Log", t.x, t.y, 2)
                self.sfx.play("tree_fall", 0.8, (t.x, t.y), self)
                return

    def find_path(self, animal, tx, ty):
        return find_path(self, animal, tx, ty)

    def separate_animals(self):
        """Nudge overlapping animals apart so herds don't pile up on one spot."""
        cells = {}
        near = [a for a in self.animals if not a.sp.flying and
                any(abs(a.x - q.x) < 40 and abs(a.y - q.y) < 40 for q in self.players)]
        for a in near:
            cells.setdefault((int(a.x // 3), int(a.y // 3)), []).append(a)
        for a in near:
            cx, cy = int(a.x // 3), int(a.y // 3)
            for i in (cx - 1, cx, cx + 1):
                for j in (cy - 1, cy, cy + 1):
                    for b in cells.get((i, j), ()):
                        if b is a or id(b) < id(a):
                            continue
                        dx, dy = b.x - a.x, b.y - a.y
                        d = math.hypot(dx, dy)
                        m = (a.radius + b.radius) * 0.85
                        if d < m:
                            if d < 1e-3:
                                dx, dy, d = random.uniform(-1, 1), random.uniform(-1, 1), 1.0
                            push = (m - d) * 0.5 / d
                            for c, sgn in ((a, -1), (b, 1)):
                                nx, ny = c.x + sgn * dx * push, c.y + sgn * dy * push
                                if self.island.height(nx, ny) > c.min_height and not self.blocked(nx, ny, c.radius * 0.5):
                                    c.x, c.y = nx, ny

    def update_spits(self, dt):
        for s in self.spits[:]:
            s.x += s.vx * dt
            s.y += s.vy * dt
            s.life -= dt
            hit = next((q for q in self.players if not q.dead and math.hypot(s.x - q.x, s.y - q.y) < 0.6), None)
            if hit:
                self.spits.remove(s)
                with self.as_player(hit):
                    self.hurt_player(s.owner.sp.attack * 0.5, s.owner)
                    hit.slow_t = 3.0
                    self.say("Venom spit! You feel sluggish.", RED)
            elif s.life <= 0:
                self.spits.remove(s)

    def hurt_animal(self, a, dmg, heavy=False, pierce=False):
        sp = a.sp
        if sp.armoured and not (heavy or pierce):
            dmg *= 0.5
            self.note("armour_" + sp.id, "Clang! Its armour soaks up the blow. Spears and heavy weapons work better.", GREY)
        if getattr(sp, "rival", False):
            self.rival_hurt(a)
            a.health -= dmg
            a.flash = 0.15
            self.sfx.play("hit", 0.9, (a.x, a.y), self)
            if a.health <= 0:
                self.kill_animal(a)
            return
        a.health -= dmg
        a.flash = 0.15
        a.rage += 1.0                                            # enough of this and fire won't stop it
        a.hit_t = 3.0
        pos = (a.x, a.y)
        self.sfx.play("hit", 0.9, pos, self)
        self.sfx.play(sp.sounds[1], 0.7, pos, self, chance=0.6)
        p = self.player
        if sp.size in ("tiny", "small", "medium"):
            ang = math.atan2(a.y - p.y, a.x - p.x)
            a.move(self, math.cos(ang) * 6, math.sin(ang) * 6, 0.1)
        # how does it (and its herd) react?
        if a.calf:
            a.scared = 8
            for m in a.herd:
                if not m.calf:
                    m.angry = 15                                 # don't touch the baby
        elif sp.carnivore:
            for m in a.herd:
                m.angry = max(m.angry, 12 if m is a else 8)
        else:
            k = SIZE_FIGHT.get(sp.size, 0.5)
            fight = (sp.aggression >= 5 or (sp.aggression >= 3 and random.random() < k) or
                     (sp.aggression >= 1 and random.random() < k * 0.4))
            if sp.id == "elk" and not a.stag:
                fight = False
            if fight:
                a.angry = 10
            else:
                a.scared = 8
            if sp.id in DEFEND_HERD:
                for m in a.herd:
                    if not m.calf:
                        m.angry = 15
            else:
                for m in a.herd:
                    if m is not a and m.angry <= 0:
                        m.scared = 6
            if sp.id == "para":                                  # the honk carries...
                self.sfx.play("honk", 1.0, pos, self)
                for c in self.animals:
                    if c.sp.carnivore and math.hypot(c.x - a.x, c.y - a.y) < 30:
                        c.angry = max(c.angry, 5)
        if a.health <= 0:
            self.kills.add(sp.id)                                # for the cave paintings
            self.feature_kill(sp)
            self.kill_animal(a)

    def kill_animal(self, a):
        sp = a.sp
        a.dead = True
        if a in self.animals:
            self.animals.remove(a)
        if a in a.herd:
            a.herd.remove(a)
        for name, n in sp.drops:
            if a.calf:
                if name != "Raw Meat":
                    continue
                n = max(1, n // 3)
            self.drop(name, a.x, a.y, n, spread=a.radius)
        self.say("%s falls!" % (a.name if getattr(a, "title", None) else "The " + a.name), GOLD)
        self.sfx.play(sp.sounds[2], 0.9, (a.x, a.y), self)
        if getattr(a, "boss", False):
            self.drop("Alpha Trophy", a.x, a.y, 1, spread=a.radius)
            self.drop("Raw Meat", a.x, a.y, 4, spread=a.radius)
            self.say_all("%s has slain %s! Its Alpha Trophy lies there for the taking." % (self.player.name, a.title), GOLD)
            self.sfx.play("grunt_win", 1.0)
        if getattr(sp, "rival", False):
            self.rival_killed(a)
        if sp.id == "compy":
            for m in a.herd:
                m.angry = 0
                m.scared = 5                                     # the swarm scatters

    def hurt_player(self, dmg, src):
        p = self.player
        dealt = dmg * (1 - self.armor())
        p.health -= dealt
        self.blame(self.who(src))
        p.wound = min(90.0, p.wound + dealt / 2)      # half of every enemy hit lowers max health
        if not self.wound_tip:
            self.wound_tip = True
            self.say("Wounded! Max health drops until you eat Cooked Meat.", RED)
        if p.local:
            self.pad.rumble(0.7 if dealt > 8 else 0.45, slot=p.pad_slot)
        self.sfx.play("bite", 0.9)
        self.sfx.play("grunt_hurt", 0.8)
        p.flash = 0.15
        self.hurt_t = 0.35
        a = math.atan2(p.y - src.y, p.x - src.x)
        p.move(self, math.cos(a) * 5, math.sin(a) * 5, 0.1)
        if p.health <= 0:
            self.die()

    def blame(self, cause):
        """Remember what's hurting the current player, so a death can say what did it."""
        self.player.cause, self.player.cause_t = cause, self.time

    @staticmethod
    def who(src):
        """'a Velociraptor' / 'Old Scar the Cave Bear' / 'a falling rock'."""
        if getattr(src, "title", None):
            return src.title
        name = getattr(src, "name", None) or "something"
        if name.lower().startswith(("a ", "an ", "the ", "young ")):
            return name if not name.lower().startswith("young ") else "a " + name
        return ("an " if name[0].upper() in "AEIOU" else "a ") + name

    def death_cause(self, p):
        return p.cause if p.cause and self.time - p.cause_t < 8 else None

    def die(self):
        p = self.player
        if p.dead:
            return
        p.health = 0
        p.dead = True
        p.crafting = False
        if getattr(p, "riding", None) is not None:
            self.dismount(p)
        p.cast, p.sink = None, 0.0
        p.respawn_t = RESPAWN_TIME
        self.sfx.play("grunt_death", 1.0)
        if all(q.dead for q in self.players):
            self.state = "dead"                     # the whole tribe is down
            self.end_t = 0.0
            return
        kinds = list(p.inv.items())                 # belongings stay where they fell: one pile per kind of thing
        for k, (item, n) in enumerate(kinds):
            a = k * 2 * math.pi / max(1, len(kinds)) + random.uniform(-0.3, 0.3)
            r = random.uniform(0.6, 1.4) if len(kinds) > 1 else 0.0
            px, py = p.x + math.cos(a) * r, p.y + math.sin(a) * r
            if self.island.height(px, py) < -0.3:
                px, py = p.x, p.y
            pk = Pickup(item, px, py, delay=0.4, count=n)
            pk.pop = 0.35
            self.pickups.append(pk)
        p.inv = {}
        p.equipped = p.food = None
        p.torch_time = 0.0
        cause = self.death_cause(p)
        self.say_all("%s is down%s! Back with the tribe in %d seconds." %
                     (p.name, " (killed by %s)" % cause if cause else "", RESPAWN_TIME), RED)

    def carry_over(self, old, new, big=False):
        """Sailing on: keep belongings and condition (a rest on the raft tops health up a little)."""
        new.trait = old.trait or new.trait
        if old.dead:
            new.health = 60.0                       # fished out of the water, empty-handed
            return
        new.inv = dict(old.inv)
        new.equipped, new.food, new.ammo = old.equipped, old.food, old.ammo
        new.torch_time = old.torch_time
        new.wound = old.wound
        new.health = min(100.0 - old.wound, max(old.health, 60.0))
        new.hunger = old.hunger
        new.thirst = old.thirst
        new.rot = dict(old.rot)
        new.notes = set(old.notes)
        if big:                                     # the Big Raft: arrive rested, fed and watered
            new.health = new.max_health
            new.hunger = max(new.hunger, 80.0)
            new.thirst = 100.0

    def respawn(self, p):
        buddy = next((q for q in self.players if not q.dead), None)
        if buddy is None:
            return
        p.x, p.y = self.free_spot_near(buddy.x, buddy.y)
        p.dead = False
        p.health, p.wound = 60.0, 0.0
        p.hunger = max(p.hunger, 60.0)
        p.thirst = max(p.thirst, 60.0)
        p.stamina, p.exhausted = 60.0, False
        p.stun_t = p.slow_t = p.poison_t = 0.0
        p.wet = 0.0
        with self.as_player(p):
            self.say("%s is back! (your things are where you fell)" % p.name, GOLD)

    WEAPON_KINDS = ("club", "spear", "knife", "axe", "pick", "hammer", "bow", "boomerang", "bola", "rock", "torch",
                    "coconut", "banana")
    AMMO = ("Iron Arrow", "Copper Arrow", "Arrow", "Tar Arrow", "Fire Arrow")                           # each kind you carry is its own bow entry

    @staticmethod
    def weapon_kind(item):
        """Which family a weapon belongs to: the weapon cycle shows only the best of each.
        Tar (sticky) and flaming varieties are families of their own, so they stay selectable."""
        w = ITEMS[item]
        base = Game._base_kind(item)
        if w.get("sticky"):
            return base + "_tar"
        if w.get("fire"):
            return base + "_fire"
        return base

    @staticmethod
    def _base_kind(item):
        w = ITEMS[item]
        if w.get("torch_weapon"):
            return "torch"
        if w.get("peel_weapon"):
            return "banana"
        if w.get("missile") == "coconut":
            return "coconut"
        if w.get("bow"):
            return "bow"
        if w.get("knife"):
            return "knife"
        tool = w.get("tool")
        if tool:
            return {"chop": "axe", "mine": "pick", "smash": "hammer"}[tool]
        m = w.get("missile")
        if m in ("boomerang", "bola", "rock"):
            return m
        if m == "spear" or w.get("held") == "caveman_spear":
            return "spear"
        return "club"

    @staticmethod
    def weapon_rank(item):
        w = ITEMS[item]
        return (w["dmg"], bool(w.get("heavy")), w.get("throw", 0), bool(w.get("sticky")))

    def best_of_kind(self, kind):
        have = [i for i in ITEMS if "dmg" in ITEMS[i] and self.player.count(i) and self.weapon_kind(i) == kind]
        return max(have, key=self.weapon_rank) if have else None

    def weapons(self):
        """Bare hands, then the best weapon you own of each kind (no scrolling past three lesser knives).
        Entries are (item, ammo): the bow appears once per kind of arrow you carry."""
        out = [(None, None)]
        for kind in self.WEAPON_KINDS:
            for k in (kind, kind + "_tar", kind + "_fire"):
                best = self.best_of_kind(k)
                if not best:
                    continue
                if ITEMS[best].get("bow"):
                    ammo = [a for a in self.AMMO if self.player.count(a)]
                    out += [(best, a) for a in ammo] or [(best, None)]
                else:
                    out.append((best, None))
        if self.player.torch_time > 0 and not self.player.count("Torch"):
            out.append(("Torch", None))                     # the lit torch in your hand, even with no spares
        if self.bait_meat():
            out.append(("Meat Bait", None))                 # throw meat to distract beasts / tame wolves
        return out

    BAIT_ORDER = ("Rotten Meat", "Raw Meat", "Cooked Meat", "Smoked Meat")

    def bait_meat(self):
        """The piece of meat Meat Bait would throw next (the least useful to you first)."""
        return next((m for m in self.BAIT_ORDER if self.player.count(m)), None)

    def throw_bait(self):
        p = self.player
        meat = self.bait_meat()
        if meat is None:
            p.equipped = None
            self.say("Out of meat to throw.", GREY)
            return
        # aim at the nearest beast roughly in front, landing a little short of it
        angle, dist = p.facing, 9.0
        best = None
        for r in self.animals:
            if getattr(r, "owner", None) is not None:
                continue
            dx, dy = r.x - p.x, r.y - p.y
            d = math.hypot(dx, dy)
            off = abs((math.atan2(dy, dx) - p.facing + math.pi) % (2 * math.pi) - math.pi)
            if d <= 14 and off < 0.6 and (best is None or d < best[0]):
                best = (d, math.atan2(dy, dx))
        if best:
            angle, dist = best[1], max(2.0, best[0] - 1.8)
        p.facing = angle
        p.take(meat)
        ground = self.island.ground(p.x, p.y)
        pj = Projectile(meat, p.x + math.cos(angle) * 0.35, p.y + math.sin(angle) * 0.35, ground + 1.45,
                        angle, dist, 11.0, 0, "food", delay=0.1)
        pj.owner = p
        self.projectiles.append(pj)
        p.attack_t, p.action, p.action_asset, p.action_len = 0.0, "throw", p.look_asset("caveman_meat"), 0.33
        p.cooldown = 0.55
        self.spend(THROW_COST * 0.5)
        self.slot_flash["weapon"] = 0.25
        self.sfx.play("throw", 0.7)
        self.note("bait", "Thrown meat distracts predators - and feed a dire wolf 3 times to tame it.", GOLD)
        if not self.bait_meat():
            p.equipped = None
            self.say("That was the last of your meat.", GREY)

    def ammo(self):
        """The arrow the bow will shoot: the chosen kind, else whatever's left."""
        p = self.player
        if p.ammo and p.count(p.ammo):
            return p.ammo
        return next((a for a in self.AMMO if p.count(a)), None)

    def consumables(self, buildings=True):
        """What the CONSUMABLE slot cycles through: food, drinks, torches - and anything you could build right now."""
        opts = [i for i in ITEMS if ("food" in ITEMS[i] or "drink" in ITEMS[i] or "toss" in ITEMS[i] or "horn" in ITEMS[i])
                and self.player.count(i)]
        if buildings:
            for rc in self.recipes:
                if ITEMS[rc.result].get("place") and rc.result not in opts and self.can_craft(rc):
                    opts.append(rc.result)
        return opts

    def build_recipe(self, item):
        """The recipe to build this placeable item, if the current player can afford it right now."""
        if not item or not ITEMS.get(item, {}).get("place"):
            return None
        rc = next((r for r in self.recipes if r.result == item), None)
        return rc if rc is not None and self.can_craft(rc) else None

    def food_ok(self, item):
        """Is this a usable CONSUMABLE selection: something carried, or a building you can afford?"""
        return bool(item) and (self.player.count(item) > 0 or self.build_recipe(item) is not None)

    def next_food(self):
        """After using up the selection: move on to the next real consumable (never straight onto a building,
        so mashing 'eat' can't put up a wall by accident)."""
        opts = self.consumables(buildings=False)
        return opts[0] if opts else None

    def cycle_weapon(self, d=1):
        p = self.player
        opts = self.weapons()
        if len(opts) == 1:
            self.say("No weapons yet - craft a Club (C).", GREY)
        cur = (p.equipped, self.ammo() if p.equipped and ITEMS[p.equipped].get("bow") else None)
        if cur in opts:
            i = opts.index(cur)
        elif p.equipped:                                    # holding a lesser one: count it as its kind's slot
            best = self.best_of_kind(self.weapon_kind(p.equipped))
            i = next((k for k, o in enumerate(opts) if o[0] == best), 0)
        else:
            i = 0
        p.equipped, ammo = opts[(i + d) % len(opts)]
        if ammo:
            p.ammo = ammo
        self.slot_flash["weapon"] = 0.4

    def cycle_food(self, d=1):
        p = self.player
        opts = self.consumables()
        if not opts:
            self.say("Nothing to eat. Try berry bushes and trees.", GREY)
            return
        i = opts.index(p.food) if p.food in opts else (-1 if d > 0 else 0)
        p.food = opts[(i + d) % len(opts)]
        self.slot_flash["food"] = 0.4

    def use_consumable(self):
        p = self.player
        if not self.food_ok(p.food):
            p.food = self.next_food()
        food = p.food
        if not food:
            self.say("Nothing to eat!", RED)
            return
        info = ITEMS[food]
        if info.get("horn"):
            self.blow_horn()
            return
        if info.get("place"):                   # a building: put it up where the see-through preview stands
            rc = self.build_recipe(food)
            if rc is not None:
                self.craft(rc)
            if not self.food_ok(food):
                p.food = self.next_food()
            self.slot_flash["food"] = 0.3
            return
        if "drink" in info:
            if p.thirst > 97:
                self.say("Not thirsty.", GREY)
                return
            p.take(food)
            p.add(info["empty"])
            p.thirst = min(100.0, p.thirst + info["drink"])
            self.sfx.play("splash", 0.4)
            self.say("Glug glug. Ahh.", (120, 180, 255))
            if p.food is None:
                p.food = self.next_food()
            self.slot_flash["food"] = 0.3
            return
        glut = 1.5 if self.trait() == "Glutton" else 1.0
        helps = p.health < p.max_health or (info.get("mend") and p.wound > 0)
        if p.hunger > 95 and not helps:
            self.say("%s is full." % p.name, GREY)
            return
        p.take(food)
        if info.get("empty"):
            p.add(info["empty"])                # the pot is kept
        p.hunger = min(100, p.hunger + info["food"] * glut)
        p.thirst = min(100.0, p.thirst + {"Red Fruit": 10, "Red Berry": 3, "Coconut": 30, "Banana": 3}.get(food, 0))   # juicy
        if food in LURE_MEAT:
            p.thirst = max(0.0, p.thirst - 5 * self.survival_k())    # salty, chewy meat: makes you a little thirstier
        if food == "Banana":
            self.note("peel", "Keep the peel! Hold a Banana as your weapon and throw (%s) to toss a peel - beasts slip on it."
                      % ("B" if self.pad.active else "R"))
        if info.get("mend") and p.wound > 0:
            p.wound = max(0.0, p.wound - info["mend"] * glut)
            self.say("Wounds mend. Max health %d." % p.max_health, GOLD)
        p.heal(info.get("heal", 0) * glut)
        self.sfx.play("eat", 0.7)
        if random.random() < info.get("sick", 0):
            p.health -= 8
            self.blame("bad meat")
            self.say("%s... tummy hurts." % ("Rotten meat" if food == "Rotten Meat" else "Raw meat"), RED)
            self.sfx.play("grunt_hurt", 0.6)
        else:
            self.say("Ate %s. Nom." % food)
            self.sfx.play("grunt_eat", 0.55, chance=0.5)
        if p.food is None:                      # ate the last one: move on to the next kind
            p.food = self.next_food()
        self.slot_flash["food"] = 0.3

    # ------------------------------------------------------------------ crafting menu
    CAT_SHORT = {"Fire & Cooking": "Fire", "Shelter & Storage": "Shelter", "Clothing & Armor": "Clothing"}

    def craft_categories(self):
        cats = []
        for rc in self.recipes:
            if rc.category not in cats:
                cats.append(rc.category)
        return ["All"] + cats

    def craft_list(self, tab=None):
        """Recipes in a tab, craftable ones first (otherwise in recipes.csv order)."""
        cat = self.craft_categories()[self.craft_tab if tab is None else tab]
        rcs = [rc for rc in self.recipes if cat == "All" or rc.category == cat]
        return sorted(rcs, key=lambda rc: not self.can_craft(rc))

    def craft_selected(self):
        lst = self.craft_list()
        if self.craft_pick not in lst:
            self.craft_pick = lst[0] if lst else None
        return self.craft_pick

    def craft_move(self, d):
        self.sfx.play("ui_move", 0.4)
        lst = self.craft_list()
        if lst:
            i = lst.index(self.craft_selected())
            self.craft_pick = lst[(i + d) % len(lst)]

    def craft_tab_move(self, d):
        self.sfx.play("ui_move", 0.5)
        self.craft_tab = (self.craft_tab + d) % len(self.craft_categories())
        self.craft_pick = None              # lands on the tab's first (most craftable) recipe

    def can_craft(self, rc):
        return (all(self.player.count(n) >= c for n, c in rc.ingredients) and
                all(self.need_met(need) for need in rc.needs))

    def need_met(self, need):
        """A recipe's '@' requirement: a tool kind you carry (e.g. any knife), or 'fire': standing by a fire."""
        p = self.player
        if need == "fire":
            return self.nearest_fire(p.x, p.y, FIRE_WARMTH) is not None
        if need == "smelter":                          # a smelter is built on a fire, so this covers both
            return any(q.kind == "smelter" and math.hypot(q.x - p.x, q.y - p.y) < 4.0 for q in self.fires)
        return has_need(self.player.inv, need)

    @staticmethod
    def need_label(need):
        return {"fire": "near a fire", "smelter": "at a smelter"}.get(need, "any %s" % need)

    def craft(self, rc):
        p = self.player
        if not self.can_craft(rc):
            self.say("Need more stuff for %s." % rc.result, RED)
            return
        place = ITEMS[rc.result].get("place")
        if place:
            spot = self.place_spot(place)
            if not spot:
                return
        for n, c in rc.ingredients:
            p.take(n, c)
        if place:
            if place == "smelter":                      # the chimney goes up over the campfire
                f = self.campfire_for_smelter()
                if f is not None:
                    self.remove_prop(f)
            pr = self.add_prop(Prop(place, *spot))
            pr.facing = self.place_facing(place)
            pr.owner = p
            p.crafting = False
            self.say("%s built %s!" % (p.name, rc.result), GOLD)
            self.sfx.play("craft", 0.8)
            self.sfx.play("grunt_craft", 0.7)
            if place in ("wooden_raft", "big_raft"):
                self.say("Use it (Space) to sail away!", GOLD)
            return
        p.add(rc.result, rc.qty)
        self.say("Crafted %s!" % rc.result, GOLD)
        self.sfx.play("craft", 0.8)
        self.sfx.play("grunt_craft", 0.6, chance=0.6)
        w = ITEMS[rc.result]
        if "dmg" in w and p.equipped is None:
            p.equipped = rc.result
            self.slot_flash["weapon"] = 0.6

    def place_facing(self, kind):
        """Most things open toward the builder; walls face out, their braces / back stakes on the builder's side."""
        turn = 0.0 if kind in ("wall", "spike_wall") else math.pi
        return round((self.player.facing + turn) / (math.pi / 4)) * math.pi / 4

    def place_xy(self):
        p = self.player
        return p.x + math.cos(p.facing) * 1.8, p.y + math.sin(p.facing) * 1.8

    def campfire_for_smelter(self):
        """The campfire a smelter would be built onto: the one in front of you (or right beside you)."""
        p = self.player
        x, y = self.place_xy()
        cands = [f for f in self.fires if f.kind == "campfire" and
                 (math.hypot(f.x - x, f.y - y) < 2.2 or math.hypot(f.x - p.x, f.y - p.y) < 2.6)]
        return min(cands, key=lambda f: math.hypot(f.x - x, f.y - y)) if cands else None

    def place_spot(self, kind, quiet=False):
        x, y = self.place_xy()
        isl = self.island
        if kind == "smelter":
            f = self.campfire_for_smelter()
            if f is None:
                if not quiet:
                    self.say("A smelter is built onto a campfire - stand by one.", RED)
                return None
            return f.x, f.y
        if kind in ("wooden_raft", "big_raft"):
            near_water = any(isl.height(x + math.cos(a) * 2.5, y + math.sin(a) * 2.5) < -0.3
                             for a in [k * math.pi / 6 for k in range(12)])
            if not near_water or isl.height(x, y) > 1.0:
                if not quiet:
                    self.say("The raft must be built at the water's edge.", RED)
                return None
            return x, y
        if isl.height(x, y) < 0.05 or self.blocked(x, y, 0.8):
            if not quiet:
                self.say("No room here. Face an open spot.", RED)
            return None
        return x, y

    def draw_build_ghosts(self):
        """A see-through preview of the building selected in the CONSUMABLE slot, where it would go
        (tinted red where it can't)."""
        cam = self.cam
        for q in self.local_players:
            if q.dead or q.crafting:
                continue
            with self.as_player(q):
                if not self.build_recipe(q.food) or q.count(q.food):
                    continue
                kind = ITEMS[q.food]["place"]
                spot = self.place_spot(kind, quiet=True)
                x, y = spot or self.place_xy()
                gp = self.ghost_props.get(kind)
                if gp is None:
                    gp = self.ghost_props[kind] = Prop(kind, x, y, variant=0)
                gp.x, gp.y, gp.facing = x, y, self.place_facing(kind)
                fr = gp.frame(self)
                sx, sy = cam.to_screen(x, y, self.island.ground(x, y))
                key = (id(fr.img), spot is not None)
                img = self.ghost_imgs.get(key)
                if img is None:
                    if len(self.ghost_imgs) > 64:
                        self.ghost_imgs.clear()
                    img = fr.img.copy()
                    if spot is None:
                        img.fill((255, 90, 80, 255), special_flags=pygame.BLEND_RGBA_MULT)
                    else:
                        img.fill((40, 60, 40, 0), special_flags=pygame.BLEND_RGBA_ADD)
                    img.set_alpha(150)
                    self.ghost_imgs[key] = img
                z = fr.zoom
                if z != 1.0:
                    img = pygame.transform.scale(img, (int(img.get_width() * z), int(img.get_height() * z)))
                scr = self.screen
                scr.blit(img, (sx - fr.ax * z, sy - fr.ay * z))
                pulse = 0.5 + 0.5 * math.sin(self.time * 5)
                col = (120, 230, 110) if spot is not None else (240, 90, 80)
                rw = int(cam.ppu * 1.4)
                pygame.draw.ellipse(scr, col, (sx - rw / 2, sy - rw / 4, rw, rw / 2), 2 if pulse > 0.5 else 1)

    # ------------------------------------------------------------------ music
    DAY_TRACKS = ("day", "day_beach", "day_march")
    NIGHT_TRACKS = ("night", "night_ocarina")

    def in_danger(self):
        """Something is hunting a local caveman (or the island boss is on the loose nearby)."""
        guest = self.client is not None
        for q in self.local_players:
            if q.dead or q.health <= 0:
                continue
            for a in self.animals:
                if a.dead or getattr(a, "owner", None) is not None:
                    continue
                d = math.hypot(a.x - q.x, a.y - q.y)
                if guest:                          # guests only see animation: an attacking beast close by
                    if d < 12 and a.anim == "attack" and a.sp.attack > 0:
                        return True
                    continue
                if getattr(a, "boss", False) and d < 30 and not getattr(a, "returning", False) and (a.alerted or a.angry > 0):
                    return True
                if d < 20 and a.angry > 0 and not a.calf and not getattr(a, "stampede", None):
                    return True
        return False

    def pick_music(self, dt):
        """Battle music while something hunts you (held a few seconds after), otherwise a day or night tune
        that changes with each new day and island."""
        self.battle_t = getattr(self, "battle_t", 0.0)
        if self.in_danger():
            self.battle_t = 7.0 if self.battle_t > 0 or getattr(self, "calm_t", 9) > 1.5 else self.battle_t
        else:
            self.battle_t = max(0.0, self.battle_t - dt)
        self.calm_t = 0.0 if self.battle_t > 0 else getattr(self, "calm_t", 9) + dt
        if self.battle_t > 0:
            return "battle"
        k = self.level + self.day() - 2          # Island 1, day 1 starts on the original tunes
        if self.quirk == "winter":
            return "winter_night" if self.darkness() > 0.5 else "winter"
        if self.darkness() > 0.5:
            return self.NIGHT_TRACKS[k % len(self.NIGHT_TRACKS)]
        return self.DAY_TRACKS[k % len(self.DAY_TRACKS)]

    # ------------------------------------------------------------------ update
    def update(self, dt):
        if self.client is not None and self.client.state != "playing":
            self.client.poll(self)          # joining: nothing to run until the host's island arrives
            return
        if self.state == "dead":
            self.music.want("death", loop=False)
        elif self.state == "won":
            self.music.want("victory", loop=False)
        else:
            self.music.want(self.pick_music(dt))
        self.music.update()
        if self.menu is not None and not self.networked:
            return                          # the Esc menu pauses a local game (a net game keeps going)
        self.fade_t = max(0.0, self.fade_t - dt)
        self.intro_t = max(0.0, self.intro_t - dt)
        self.cam.update(dt)
        for q in self.local_players:
            if getattr(q, "view_cam", None) is not None:
                q.view_cam.update(dt)
        for q in self.players:
            q.hurt_t = max(0.0, q.hurt_t - dt)
            for k in q.slot_flash:
                q.slot_flash[k] = max(0.0, q.slot_flash[k] - dt)
            for m in q.messages:
                m[1] -= dt
            q.messages = [m for m in q.messages if m[1] > 0]
        if self.state in ("dead", "won"):
            self.end_t += dt
        if self.client is not None:
            self.client.update(self, dt)    # a guest: the host runs the world
            return
        if self.state != "play":
            if self.host is not None:
                self.host.update(self, dt)
            return
        self.time += dt
        self.read_local_inputs()
        for q in self.players:
            with self.as_player(q):
                self.update_player(dt)
        if self.state != "play":
            return
        lp = self.local_players[0] if self.local_players else self.players[0]
        fire = self.nearest_fire(lp.x, lp.y)                 # campfire crackle gets louder as you get close
        self.sfx.fire_volume(max(0.0, 1 - fire[2] / 14) * 0.6 if fire else 0.0)
        for it in self.pickups:
            it.delay -= dt
            it.pop = max(0.0, it.pop - dt)
        for pr in [q for q in self.props if q.flash > 0]:
            pr.flash -= dt
        self.regrow_t = getattr(self, "regrow_t", 0.0) + dt
        if self.regrow_t >= 0.5:                            # regrowing takes minutes: no need to count it every frame
            for pr in self.props:
                if pr.cooldown > 0:
                    pr.cooldown -= self.regrow_t
            self.regrow_t = 0.0
        self.update_projectiles(dt)
        self.update_extras(dt)
        self.update_tropics(dt)
        self.path_budget = 2            # A* searches allowed this frame (see Animal.nav_target)
        living = [q for q in self.players if not q.dead]
        self.frame_no += 1
        self.update_animals(dt, living)
        self.update_traps(dt)
        self.update_spike_walls(dt)
        self.separate_animals()
        self.update_spits(dt)
        self.sprites.pump(6, 3.0)                                   # (time-limited: never stalls a frame)
        self.animal_timer -= dt
        if self.animal_timer <= 0:
            self.animal_timer = 3.0
            self.head_count = [(sp, 5) for sp in self.species.values()]
            self.sprites.evict(keep={a.sp.asset for a in self.animals})   # keep the island's own beasts loaded
        elif self.head_count:
            self.maintain_animals()
        self.shake = max(0.0, self.shake - dt)
        self.follow_camera(dt)
        if self.host is not None:
            self.host.update(self, dt)

    def update_animals(self, dt, living):
        """Every beast's turn to think and move - fewer of them each frame with the Performance settings:
        far_ai (out of sight): "throttled" = every 3rd frame, "asleep" = not at all until somebody comes near;
        near_ai (in sight): "turns" = one thinks each frame while the rest carry on the way they were going."""
        far_ai, turns = self.prefs.get("far_ai"), self.prefs.get("near_ai") == "turns"
        waiting = []
        for r in self.animals[:]:
            r.flash = max(0, r.flash - dt)
            if not living:
                break
            prey = min(living, key=lambda q: (q.x - r.x) ** 2 + (q.y - r.y) ** 2)
            if abs(r.x - prey.x) >= ANIMAL_ACTIVE or abs(r.y - prey.y) >= ANIMAL_ACTIVE:
                continue
            if any(abs(r.x - q.x) < 45 and abs(r.y - q.y) < 45 for q in self.local_players):
                self.sprites.warm(r.sp.asset, r.scale)              # stream its sprites in before it's on screen
            step = dt
            if not any(abs(r.x - q.x) < FAR_AI and abs(r.y - q.y) < FAR_AI for q in living):
                if far_ai == "asleep" and not self.kept_awake(r):
                    r.ai_acc = 0.0
                    continue
                if far_ai in ("throttled", "asleep"):
                    # off-screen ones think every few frames, with the time saved up
                    r.ai_acc += dt
                    if (self.frame_no + (id(r) >> 4)) % 3:
                        continue
                    step, r.ai_acc = min(r.ai_acc, 0.2), 0.0
            elif turns and not self.in_a_fight(r, prey):
                r.ai_acc += dt
                waiting.append((r, prey))
                continue
            else:
                r.ai_acc = 0.0
            with self.as_player(prey):                              # it hunts / flees / reacts to its nearest human
                r.update(self, step)
        if waiting:
            turn = max(waiting, key=lambda w: w[0].ai_acc)          # whoever has waited longest
            for w in waiting:
                if w is not turn:
                    w[0].carry_on(self, dt)
            r, prey = turn
            if r in self.animals:
                with self.as_player(prey):
                    r.take_turn(self, dt)

    @staticmethod
    def kept_awake(r):
        """Far-off animals that never sleep: the tribe's own, ones after somebody, and herds on the move."""
        return (getattr(r, "owner", None) is not None or getattr(r, "rider", None) is not None or r.angry > 0 or
                r.alerted or r.hit_t > 0 or getattr(r, "stampede", None) is not None)

    @staticmethod
    def in_a_fight(r, prey):
        """Nearby animals that must think every frame: ridden, attacking, just hit, or right beside somebody."""
        return (getattr(r, "rider", None) is not None or r.attack_t >= 0 or r.charge_t > 0 or r.hit_t > 0 or
                (r.x - prey.x) ** 2 + (r.y - prey.y) ** 2 < 36)

    def read_local_inputs(self):
        """Keyboard (player 1) and each local controller -> every local player's move direction."""
        keys = pygame.key.get_pressed()
        mouse = pygame.mouse.get_pressed(5)
        held = {a: controls.held(self.prefs, a, keys, mouse) for a in ("up", "down", "left", "right")}
        for q in self.local_players:
            if q.dead or q.crafting:
                q.inp = (0.0, 0.0, False)
                continue
            ix = iy = 0.0
            run = False
            if q.pad_slot == 0:
                ix = held["right"] - held["left"]
                iy = held["down"] - held["up"]
            if not (ix or iy):
                ix, iy = self.pad.move(q.pad_slot)                # analog left stick: any direction
            run = True                                            # running is automatic (stamina permitting)
            if ix or iy:
                push = min(1.0, math.hypot(ix, iy))               # keyboard: all the way; stick: how far it's pushed
                wx, wy = (self.own_cam(q) or self.cam).screen_dir_to_world(ix, iy)
                n = math.hypot(wx, wy)
                q.inp = (wx / n * push, wy / n * push, run)
            else:
                q.inp = (0.0, 0.0, run)

    def follow_camera(self, dt):
        """Local players share the camera: it sits between them (smoothing height so bumps don't jitter)."""
        group = [q for q in self.local_players if not q.dead] or self.local_players
        if not group:
            return
        x = sum(q.x for q in group) / len(group)
        y = sum(q.y for q in group) / len(group)
        cz = self.cam.fz + (self.island.ground(x, y) - self.cam.fz) * min(1, dt * 4)
        self.cam.focus(x, y, cz)
        for q in self.local_players:                    # each player's own view height, for split screen
            g = self.island.ground(q.x, q.y)
            q.view_fz = getattr(q, "view_fz", g) + (g - getattr(q, "view_fz", g)) * min(1, dt * 4)

    def update_player(self, dt):
        """One player's turn: moving, effort, hunger, weather, picking things up, status effects."""
        p = self.player
        if p.dead:
            p.respawn_t -= dt
            if p.respawn_t <= 0:
                self.respawn(p)
            return
        mx, my, want_run = p.inp
        if p.equipped == "Meat Bait" and not self.bait_meat():
            p.equipped = None           # the last meat went (thrown, tossed, eaten, dropped, cooked, rotted away...)
        if self.update_ragdoll(p, dt):
            mx = my = 0.0
            want_run = False
        if p.stun_t > 0:
            p.stun_t -= dt
            mx = my = 0.0
        moving = (mx or my) and p.attack_t < 0
        p.push = (mx, my) if moving else None             # (spike walls only jab a caveman walking into them)
        if p.exhausted and p.stamina > 25:
            p.exhausted = False
        # running is automatic: you run while you have the breath for it, slow to a walk when it runs low,
        # and pick the pace back up once you've got some back (walking recovers it slowly)
        if p.stamina < 15:
            p.run_ok = False
        elif p.stamina >= min(40.0, self.stamina_max() * 0.85):   # (starving, the tank tops out at 40: 34 will do)
            p.run_ok = True
        push = min(1.0, math.hypot(mx, my))
        if push > 0:
            mx, my = mx / push, my / push
        pace, run_frac = pace_for(push, bool(want_run and not p.exhausted and getattr(p, "run_ok", True)))
        p.running = bool(moving and run_frac > 0)
        p.run_frac = run_frac if moving else 0.0
        sp = p.speed * (0.55 if self.island.height(p.x, p.y) < 0 else 1.0) * (0.5 if p.slow_t > 0 else 1.0)
        sp *= pace * self.tired_factor()
        logs = p.count("Big Log")
        if logs:
            sp *= max(0.55, 1 - 0.08 * logs)                # heavy logs: let a tribemate keep watch
            if logs >= 3:
                self.note("heavy", "Big Logs are heavy - carrying %d slows you down." % logs, GREY)
        if p.trait == "Swift":
            sp *= 1.12
        if any(q.kind == "spike_pit" and abs(q.x - p.x) < 0.9 and abs(q.y - p.y) < 0.9
               for q in self.props_near(p.x, p.y, 1)):
            sp *= 0.5                                       # picking your way across your own spike pit
        if self.island.biome_at(p.x, p.y) == TAR:
            sp *= 0.3                                       # stuck in the tar
            if moving:
                self.note("tar", "Sticky tar! You can barely move.", RED)
        sp = self.feature_speed(p, sp, moving, dt)
        if p.dead:
            return
        p.cur_speed = sp                                    # (net guests predict their own movement with this)
        if moving:
            ox, oy = p.x, p.y
            p.facing = math.atan2(my, mx)
            p.move(self, mx * sp, my * sp, dt)
            if p.local and len(self.local_players) > 1 and self.prefs.get("split", "auto") == "off":   # one screen: stay together
                for q in self.local_players:
                    if q is not p and not q.dead and math.hypot(p.x - q.x, p.y - q.y) > LEASH:
                        if math.hypot(p.x - q.x, p.y - q.y) > math.hypot(ox - q.x, oy - q.y):
                            p.x, p.y = ox, oy
            p.anim = "walk"
            p.anim_t += dt * sp / p.speed                  # legs keep pace with the speed
            if p.running:                                   # (half-running costs half as much)
                self.spend(RUN_COST * p.run_frac * dt * (1.2 if p.trait == "Swift" else 1.0) *
                           (0.75 if self.has_trophy("tusk") else 1.0))
        else:
            p.anim = "idle"
        p.ride_moving = bool(moving)
        if getattr(p, "riding", None) is not None:
            p.anim = "idle"                                 # sitting up on its back
        cap = self.stamina_max()
        if p.attack_t < 0 and not p.running:               # catching your breath (slower when hungry; slow on the move)
            p.stamina = min(cap, p.stamina + REST_REGEN * (0.4 + 0.6 * p.hunger / 100) * dt *
                            (1.4 if self.has_trophy("tusk") else 1.0) * (0.35 if moving else 1.0))
        if p.stamina > cap:                                 # hunger shrinks the tank
            p.stamina = max(cap, p.stamina - 8 * dt)
        if p.attack_t >= 0:
            p.attack_t += dt
            if p.attack_t >= (p.action_len or p.attack_len):
                p.attack_t = -1
        p.cooldown -= dt
        p.flash = max(0, p.flash - dt)

        # survival
        p.hunger = max(0.0, p.hunger - dt * (0.32 if moving else 0.24) * self.diff["hunger"] *
                       (1.3 if p.trait == "Glutton" else 1.0) * self.survival_k())
        self.update_survival_extras(dt, moving)
        starve = self.hunger_damage()
        if starve:
            if p.health > 1:                         # hunger alone never kills: it wears you down to 1 health...
                p.health = max(1.0, p.health - dt * starve)
                self.blame("starvation")
            else:                                    # ...and then there's no strength left: stamina drains away
                p.stamina = max(0.0, p.stamina - STARVE_DRAIN * self.survival_k() * dt)
                if p.stamina <= 0 and not p.exhausted:
                    p.exhausted = True
                self.note("weak", "%s is too weak from hunger to run or fight. Eat something!" % p.name, RED)
            if int(self.time) % 10 == 0 and int(self.time - dt) % 10 != 0:
                self.say("%s is %s!" % (p.name, "starving" if starve >= 3 else "very hungry" if starve == 2 else "hungry"), RED)
        self.update_torch(dt)
        self.update_weather(dt)
        if p.poison_t > 0 and self.blessed("snake"):
            p.poison_t = 0.0
        if p.poison_t > 0:
            p.poison_t -= dt
            p.health -= dt * 2.0
            self.blame("venom")
        p.slow_t = max(0.0, p.slow_t - dt)
        if p.health <= 0:
            self.die()
            return

        # footsteps on walk frames 0 and 2
        if p.anim == "walk":
            f = int(p.anim_t * p.walk_fps) % 4
            if f != self.step_frame and f in (0, 2):
                self.sfx.play("step", 0.22)
            self.step_frame = f
        # walk-over pickups
        for it in self.pickups[:]:
            if getattr(it, "dropped_by", None) is p:        # just put down: leave it until you've stepped away
                if abs(it.x - p.x) > 1.2 or abs(it.y - p.y) > 1.2:
                    it.dropped_by = None
                continue
            if it.delay <= 0 and abs(it.x - p.x) < 0.7 and abs(it.y - p.y) < 0.7:
                if math.hypot(it.x - p.x, it.y - p.y) < 0.6:
                    if it.item == "Banana Peel" and p.running:
                        if self.time - getattr(it, "born", -99.0) > 2.0:   # (one you just threw is safe a moment)
                            self.slip_player(p, it)
                            break
                        continue                    # running: you don't stop to pick peels up - walk to do that
                    self.pick_up(it)

    # ------------------------------------------------------------------ drawing
    def shadow(self, r):
        s = self.shadows.get(r)
        if s is None:
            ppu = self.cam.ppu
            w, h = int(r * 2 * ppu), int(r * 2 * ppu * SIN_E)
            s = pygame.Surface((w, h), pygame.SRCALPHA)
            for k in range(6):
                t = 1 - k / 6
                pygame.draw.ellipse(s, (0, 0, 0, 16), (w * (1 - t) / 2, h * (1 - t) / 2, w * t, h * t))
            self.shadows[r] = s
        return s

    def draw(self):
        view = self.local_players[0] if self.local_players else self.player
        with self.as_player(view):
            self._draw()

    def _draw(self):
        real = self.screen
        views = self.split_views = self.split_layout()
        self.island.max_chunks = 70 if views is None else 150
        self.scale_time = 0.0
        t0 = time.perf_counter()
        comp = self.compositor()
        self.gpu_frame = comp is not None
        if comp is not None:
            self.draw_layers(comp, views, t0)
            return
        if views is None:
            self.draw_view(real, self.cam)
        else:
            for i, (q, rect) in enumerate(views):
                with self.as_player(q):
                    self.draw_view(real.subsurface(rect), self.view_camera(q, rect), i)
            self.draw_split_extras(views)
        t1 = time.perf_counter()
        self.draw_overlays()
        self.draw_times = (t1 - t0 - self.scale_time, self.scale_time, time.perf_counter() - t1)   # (for --profile)

    # ---- letting the graphics chip put it together (gpu.py)
    def compositor(self):
        if not self.prefs.get("gpu") or not self.gpu_ok:
            self.gpu = None
        elif self.gpu is None:
            try:
                from .gpu import Compositor
                self.gpu = Compositor()
                self.hud_now = True
            except Exception as ex:
                self.gpu_failed(ex)
        return self.gpu

    def gpu_failed(self, ex):
        print("!! the graphics chip can't be used for drawing (%s): the processor does it instead" % ex)
        self.gpu_ok = False
        self.drop_gpu()

    def drop_gpu(self):
        """Let go of the graphics chip's textures: always before the window changes or closes."""
        self.gpu = None

    def draw_layers(self, comp, views, t0):
        """The world on its own small canvas, and (now and then) the HUD on its own see-through layer."""
        real = self.screen
        canvas = comp.world((self.cam.w, self.cam.h))
        k = self.render_scale()
        for i, (q, rect) in enumerate(views or ()):
            with self.as_player(q):
                cam = self.view_camera(q, rect)
                self.draw_view(canvas.subsurface((round(rect.x * k), round(rect.y * k), cam.w, cam.h)), cam, i, rect)
        if not views:
            self.draw_view(canvas, self.cam, None, real.get_rect())
        comp.fills = self.flashes()
        t1 = time.perf_counter()
        layout = (len(views or ()), self.menu is None, self.state)
        if layout != getattr(self, "_hud_layout", None):          # split or merged, a menu opened...
            self._hud_layout, self.hud_now = layout, True
        busy = self.menu is not None or self.state != "play" or any(q.crafting for q in self.local_players)
        if comp.hud_due(self.hud_now, busy):
            self.hud_now = False
            self.screen = comp.hud
            try:
                if views:
                    self.draw_split_extras(views)
                self.draw_overlays()
            finally:
                self.screen = real
        self.draw_times = (t1 - t0, 0.0, time.perf_counter() - t1)

    def present(self):
        """Show the finished frame."""
        if self.gpu_frame and self.gpu is not None:
            try:
                self.gpu.present()
                return
            except Exception as ex:
                self.gpu_failed(ex)
                return                                  # (the next frame is drawn the ordinary way)
        pygame.display.flip()

    FX_STATE = ("sparkles", "drops_fx", "puffs", "_tint", "world_surf")

    def draw_view(self, target, cam, key=None, rect=None):
        """Draw the world through cam onto target (the screen, or one split-screen view of it). At a lower render
        scale the world is drawn small and stretched to fit in one pass. key: which split view (its own effects).
        rect: where on the screen the view ends up, when the graphics chip does the stretching."""
        real, main_cam = self.screen, self.cam
        saved = None
        if key is not None:                             # this view's own particles and surfaces
            saved = {a: getattr(self, a, None) for a in self.FX_STATE}
            mine = self.view_fx.setdefault(key, {"sparkles": [], "drops_fx": [], "puffs": [], "_tint": None,
                                                 "world_surf": None})
            for a, v in mine.items():
                setattr(self, a, v)
        self.cam = cam
        small = (cam.w, cam.h) != target.get_size()
        self.labels = []
        if small:
            if self.world_surf is None or self.world_surf.get_size() != (cam.w, cam.h):
                self.world_surf = pygame.Surface((cam.w, cam.h)).convert()
            self.screen = self.world_surf
        else:
            self.screen = target
        try:
            self.draw_world()
        finally:
            self.screen, self.cam = real, main_cam
            if small:
                t = time.perf_counter()
                pygame.transform.scale(self.world_surf, target.get_size(), target)
                self.scale_time += time.perf_counter() - t
            view = rect or target.get_rect()                # name tags go on top at full size, however small the world is
            for img, x, y in self.labels:
                r = img.get_rect(center=(view.x + x * view.w / cam.w, view.y + y * view.h / cam.h))
                if rect is not None:
                    self.gpu.labels.append((img, r, view))
                else:
                    target.blit(img, r)
            if key is not None:
                self.view_fx[key] = {a: getattr(self, a, None) for a in self.FX_STATE}
                for a, v in saved.items():
                    setattr(self, a, v)

    def view_camera(self, q, rect):
        """A camera for one split-screen view: the shared camera's turn, centred on player q, sized to the view."""
        cam = copy.copy(self.cam)
        own = self.own_cam(q)
        if own is not None:                             # this player's own turn
            cam.step, cam.angle, cam.target = own.step, own.angle, own.target
            cam.turn_from, cam.turn_t = own.turn_from, own.turn_t
            cam._update_trig()
        k = self.render_scale()
        cam.w, cam.h = round(rect.w * k), round(rect.h * k)
        fx, fy = q.x, q.y
        if rect.h < HEIGHT * 0.75:                      # a quarter view: the card sits in its outer corner, so the
            side = 1 if rect.x == 0 else -1             # player stands off-centre, toward the middle of the screen
            dx, dy = cam.unrot(-side * rect.w * 0.12 * k / cam.ppu, 0)
            fx, fy = fx + dx, fy + dy
        cam.focus(fx, fy, getattr(q, "view_fz", self.island.ground(q.x, q.y)))
        return cam

    SPLIT_AT = (WIDTH / 2 - 150, HEIGHT / 2 - 110)      # split when someone is this far (px) from the shared centre

    def split_layout(self):
        """Split screen: [(player, Rect)] when local players are too far apart for one screen, else None."""
        locs = self.local_players
        if len(locs) < 2 or self.prefs.get("split", "auto") == "off" or self.state != "play":
            self.split_on = False
            return None
        live = [q for q in locs if not q.dead] or locs
        cx, cy = self.cam.w / 2, self.cam.h / 2
        k = self.render_scale()
        far = 0.0
        for q in live:
            sx, sy = self.cam.to_screen(q.x, q.y, self.island.ground(q.x, q.y))
            far = max(far, abs(sx - cx) / k / self.SPLIT_AT[0], abs(sy - cy) / k / self.SPLIT_AT[1])
        was = self.split_on
        if far > 1.0:
            self.split_on = True
        elif far < 0.7:                                  # (back together: merge, with some slack so it doesn't flicker)
            self.split_on = False
        if self.split_on and not was:                    # splitting: everyone starts from the shared view's turn
            for q in locs:
                q.view_cam = copy.copy(self.cam)
        elif was and not self.split_on:                  # merging: the shared view takes player 1's turn
            own = getattr(locs[0], "view_cam", None)
            if own is not None:
                for a in ("step", "angle", "target", "turn_from", "turn_t"):
                    setattr(self.cam, a, getattr(own, a))
                self.cam._update_trig()
            for q in locs:
                q.view_cam = None
        if not self.split_on:
            return None
        if len(locs) == 2:
            rects = [pygame.Rect(0, 0, WIDTH // 2, HEIGHT), pygame.Rect(WIDTH // 2, 0, WIDTH - WIDTH // 2, HEIGHT)]
        else:
            hw, hh = WIDTH // 2, HEIGHT // 2
            rects = [pygame.Rect(0, 0, hw, hh), pygame.Rect(hw, 0, WIDTH - hw, hh),
                     pygame.Rect(0, hh, hw, HEIGHT - hh), pygame.Rect(hw, hh, WIDTH - hw, HEIGHT - hh)]
        return list(zip(locs, rects))

    def draw_split_extras(self, views):
        """Split screen: the island map in a spare quarter (3 players), and the lines between the views."""
        scr = self.screen
        if len(views) == 3:
            r = pygame.Rect(WIDTH // 2, HEIGHT // 2, WIDTH - WIDTH // 2, HEIGHT - HEIGHT // 2)
            scr.fill((22, 32, 48), r)
            size = min(r.w, r.h) - 40
            key = (self.island, size)
            if getattr(self, "_big_map", (None,))[0] != key:
                self._big_map = (key, self.island.minimap(size))     # (north up: each view has its own turn)
            mm = self._big_map[1]
            scr.blit(mm, mm.get_rect(center=r.center))
            kk = size / MAP
            for q in self.players:
                if q.dead:
                    continue
                rx, ry = q.x - MAP / 2, q.y - MAP / 2
                pos = (r.centerx + rx * kk, r.centery + ry * kk)
                pygame.draw.circle(scr, (255, 255, 255), pos, 6)
                pygame.draw.circle(scr, PLAYER_COLORS[q.slot % 4], pos, 4)
            self.text("The tribe", (r.centerx, r.y + 14), self.font, GOLD, center=True)
        for q, r in views:                              # dark seams between the views
            pygame.draw.rect(scr, (14, 10, 8), r, 2)



    def draw_world(self):
        """Everything in the world, on self.screen (the screen, or the smaller world surface)."""
        scr = self.screen
        cam = self.cam
        p = self.player
        scr.fill(OCEAN_DEEP)
        if cam.turning:
            self.island.draw_live(scr, cam)
            self.island.prewarm(cam.at_rest(), budget=1)    # build the destination angle's cache meanwhile
        else:
            self.island.draw(scr, cam)
        self.draw_sparkles()
        self.draw_fish()
        self.draw_flood()

        # gather what's on screen: props and pickups from just the patch of ground this view can show (sized to
        # the view, so a quarter view gathers far less), with a cheap camera-space test before the exact one
        cx, cy = cam.fx, cam.fy                         # round the camera, not this player (who may be down far away)
        k = self.render_scale()
        mx, mt, mb = 300 * k, 200 * k, 450 * k           # room for the widest / tallest sprites past the edges
        ppu, pys = cam.ppu, cam.ppu * SIN_E
        zmax = self.island_zmax()
        rx0, rx1 = (-cam.w / 2 - mx) / ppu, (cam.w / 2 + mx) / ppu
        ry0 = (-cam.h / 2 - mt) / pys - max(0.0, cam.fz) * COS_E / SIN_E    # (low ground far off shows lower down)
        ry1 = (cam.h / 2 + mb) / pys + max(0.0, zmax - cam.fz) * COS_E / SIN_E   # (high ground near shows higher up)
        corners = [cam.unrot(a, b) for a in (rx0, rx1) for b in (ry0, ry1)]
        wx0 = cx + min(c[0] for c in corners); wx1 = cx + max(c[0] for c in corners)
        wy0 = cy + min(c[1] for c in corners); wy1 = cy + max(c[1] for c in corners)
        c_, s_ = cam.c, cam.s
        ground = self.island.ground
        to_screen = cam.to_screen
        vis = []
        sx0, sx1, sy0, sy1 = -mx, cam.w + mx, -mt, cam.h + mb
        cand = self.props_in(int(wx0), int(wx1), int(wy0), int(wy1))
        cand += [e for e in self.pickups if wx0 <= e.x <= wx1 and wy0 <= e.y <= wy1]
        for e in cand:
            dx, dy = e.x - cx, e.y - cy
            rx, ry = dx * c_ - dy * s_, dx * s_ + dy * c_
            if rx0 <= rx <= rx1 and ry0 <= ry <= ry1:
                sx, sy = to_screen(e.x, e.y, e.gz if e.__class__ is Prop else ground(e.x, e.y))
                if sx0 < sx < sx1 and sy0 < sy < sy1:
                    vis.append((e.x * s_ + e.y * c_, sx, sy, e))
        ents = [e for e in self.animals if abs(e.x - cx) < 32 and abs(e.y - cy) < 32]    # (flyers: keep it generous)
        ents += [e for e in self.projectiles if e.delay <= 0]
        ents += [q for q in self.players if not q.dead]
        for e in ents:
            z = ground(e.x, e.y)
            sx, sy = to_screen(e.x, e.y, z)
            if -400 < sx < cam.w + 400 and -100 < sy < cam.h + 600:
                d = cam.depth(e.x, e.y)
                if isinstance(e, Player) and self.ride_lift(e):
                    d += 0.05                                       # the rider draws over the mount
                vis.append((d, sx, sy, e))
        vis.sort(key=lambda v: v[0])
        batch = []                                      # (handing over a whole list is quicker than blit by blit)
        for _, sx, sy, e in vis:
            if e.shadow:
                sh = self.shadow(e.shadow)
                batch.append((sh, (sx - sh.get_width() / 2, sy - sh.get_height() / 2)))
        scr.blits(batch, False)
        pd = cam.depth(p.x, p.y)
        psx, psy = cam.to_screen(p.x, p.y, self.island.ground(p.x, p.y))
        batch = []
        for depth, sx, sy, e in vis:
            fr = e.frame(self)
            if e.__class__ is Prop and e.flash <= 0 and fr.zoom == 1.0:     # trees, rocks...: most of what's on screen
                img = fr.img
                x, y = sx - fr.ax, sy - fr.ay
                if e.big and depth > pd and abs(psx - sx) < img.get_width() * 0.3 and \
                        y < psy - 30 * k < y + img.get_height() * 0.8:
                    img = fr.ghost()
                batch.append((img, (x, y)))
                continue
            if batch:                                   # (everything behind this one goes down first)
                scr.blits(batch, False)
                batch = []
            lift = 0
            if isinstance(e, Pickup) and e.pop > 0:
                lift = math.sin(e.pop / 0.35 * math.pi) * 18 * self.render_scale()
            elif isinstance(e, Projectile):
                lift = (e.alt - self.island.ground(e.x, e.y)) * cam.ppu * COS_E
            elif isinstance(e, Animal) and e.sp.flying:
                lift = e.alt * cam.ppu * COS_E
            elif isinstance(e, Animal) and getattr(e, "slip_t", 0) > 0:
                self.draw_slipped(scr, e, fr, sx, sy)
                continue
            elif isinstance(e, Animal) and getattr(e, "stuck_pit", None) is not None:
                lift = -0.35 * cam.ppu * COS_E                # down among the stakes
            elif isinstance(e, Player) and self.ride_lift(e):
                lift = self.ride_lift(e) * cam.ppu * COS_E
            elif isinstance(e, Player) and getattr(e, "sink", 0) > 0 and not e.alt:
                self.draw_sinking(e, fr, sx, sy)
                continue
            elif isinstance(e, Player) and (e.alt > 0 or e.tumble):
                lift = e.alt * cam.ppu * COS_E               # ragdoll: tumble through the air, then lie flat
                img = fr.flash() if e.flash > 0 else fr.img
                rot = pygame.transform.rotate(img, math.degrees(e.tumble))
                cy = sy - lift - fr.ay * 0.5 * abs(math.cos(e.tumble)) - 10 * abs(math.sin(e.tumble))
                scr.blit(rot, rot.get_rect(center=(sx, cy)))
                continue
            z = fr.zoom
            x, y = sx - fr.ax * z, sy - fr.ay * z - lift
            w, h = fr.img.get_width() * z, fr.img.get_height() * z
            img = fr.img
            if e.flash > 0:
                img = fr.flash()
            elif e.big and depth > pd and abs(psx - sx) < w * 0.3 and y < psy - 30 * k < y + h * 0.8:
                img = fr.ghost()
            if z != 1.0:
                img = pygame.transform.scale(img, (int(w), int(h)))
            scr.blit(img, (x, y))
            if isinstance(e, Pickup) and getattr(e, "count", 1) > 1:   # a pile: how many are in it
                num = text_surface(str(e.count), self.small, WHITE)
                self.labels.append((num, sx, y + 4 * k - num.get_height() * k / 2))
        if batch:
            scr.blits(batch, False)
        if len(self.players) > 1:                                  # name tags over the tribe
            for q in self.players:
                if not q.dead:
                    nx, ny = cam.to_screen(q.x, q.y, self.island.ground(q.x, q.y) + 2.2)
                    self.labels.append((text_surface(q.name, self.small, PLAYER_COLORS[q.slot % 4]), nx, ny))
        self.draw_build_ghosts()
        self.draw_fires()
        self.draw_meteors()
        for s in self.spits:                                       # venom globs
            gx, gy = cam.to_screen(s.x, s.y, self.island.ground(s.x, s.y) + 1.0)
            pygame.draw.circle(scr, (120, 200, 60), (gx, gy), self.px(6))
            pygame.draw.circle(scr, (200, 255, 140), (gx - 2 * k, gy - 2 * k), self.px(2))

        self.draw_weather()
        self.draw_night(vis)
        self.draw_bolts()

    def flashes(self):
        """See-through colour over the world: red when hurt, black fading out after sleep. [(rect, colour)]"""
        whole = pygame.Rect(0, 0, WIDTH, HEIGHT)
        if self.split_views:                            # split screen: only the hurt player's view flashes
            hurts = [(r, q.hurt_t) for q, r in self.split_views]
        else:
            hurts = [(whole, max([q.hurt_t for q in self.local_players] + [0]))]
        out = [(r, (180, 0, 0, min(255, int(110 * h / 0.35)))) for r, h in hurts if h > 0]
        if self.fade_t > 0:
            out.append((whole, (0, 0, 0, int(255 * min(1, self.fade_t / 0.25)))))
        return out

    def draw_overlays(self):
        """Full-size, over the world: the hurt flash, fades, the HUD and menus."""
        scr = self.screen
        if not self.gpu_frame:                          # (else the graphics chip lays these over the world)
            for r, col in self.flashes():
                v = pygame.Surface(r.size, pygame.SRCALPHA)
                v.fill(col)
                scr.blit(v, r)
        self.draw_hud()
        self.draw_feature_alerts()
        crafters = [q for q in self.local_players if q.crafting]
        for q in crafters:                                   # everyone's menu at once, each in their own space
            with self.as_player(q):
                self.draw_craft()
        if not crafters and self.state in ("dead", "won"):
            self.draw_end()
        if self.prefs.get("show_fps"):
            self.text("%d fps" % round(self.fps_now), (WIDTH / 2, 30 if self.networked else 10), self.small,
                      GREEN if self.fps_now >= self.prefs.get("fps", 60) * 0.9 else GOLD, center=True)
        if self.menu is not None:
            self.draw_menu()
            if self.controls_ui is not None:
                self.controls_ui.draw(scr)
            if self.perf_ui is not None:
                self.perf_ui.draw(scr)

    def draw_menu(self):
        scr = self.screen
        ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        ov.fill((10, 6, 4, 170))
        scr.blit(ov, (0, 0))
        box = pygame.Rect(WIDTH / 2 - 210, HEIGHT / 2 - 245, 420, 500)
        panel = pygame.Surface(box.size, pygame.SRCALPHA)
        panel.fill((*PANEL, 240))
        scr.blit(panel, box)
        pygame.draw.rect(scr, GOLD, box, 2, border_radius=8)
        self.text("PAUSED" if not self.networked else "MENU  (the game keeps going)", (WIDTH / 2, box.y + 34), self.big, GOLD, center=True)
        self.text("Leaving loses %s's island." % self.player.name if self.client is None else "You can rejoin while the host plays.",
                  (WIDTH / 2, box.y + 66), self.small, GREY, center=True)
        if self.host is not None:                    # how friends find this game
            info = pygame.Rect(box.x, box.bottom + 8, box.w, 30 + 20 * len(self.host.address_lines()))
            pnl = pygame.Surface(info.size, pygame.SRCALPHA)
            pnl.fill((*PANEL, 240))
            scr.blit(pnl, info)
            pygame.draw.rect(scr, GOLD, info, 1, border_radius=6)
            self.text("Game name: %s" % self.host.name, (info.x + 14, info.y + 6), self.font, GOLD)
            for k, (label, addr) in enumerate(self.host.address_lines()):
                self.text("%s:  %s" % (label, addr), (info.x + 14, info.y + 32 + 20 * k), self.small, WHITE)
        for i, (r, (_, label)) in enumerate(zip(self.menu_buttons(), self.menu_items())):
            sel = i == self.menu
            pygame.draw.rect(scr, (110, 86, 40) if sel else (60, 48, 36), r, border_radius=6)
            if sel:
                pygame.draw.rect(scr, GOLD, r, 2, border_radius=6)
            self.text(label, r.center, self.font, WHITE if sel else GREY, center=True)
        hint = "A choose    B keep playing" if self.pad.active else "Esc keep playing    Y quit    F11 fullscreen    M music"
        self.text(hint, (WIDTH / 2, box.bottom - 18), self.small, GREY, center=True)

    def draw_sparkles(self):
        if self.light_fx():
            return
        cam = self.cam
        p = self.player
        while len(self.sparkles) < 70:
            x, y = p.x + random.uniform(-26, 26), p.y + random.uniform(-26, 26)
            if self.island.height(x, y) < -0.8:
                self.sparkles.append([x, y, 0.0, random.uniform(1.5, 3.5)])
            elif random.random() < 0.3:
                self.sparkles.append([0, 0, 9, 0])        # placeholder that dies at once
        keep = []
        dt = 1 / 60
        for s in self.sparkles:
            s[2] += dt
            if s[2] >= s[3] or abs(s[0] - p.x) > 30 or abs(s[1] - p.y) > 30:
                continue
            keep.append(s)
            a = math.sin(s[2] / s[3] * math.pi)
            sx, sy = cam.to_screen(s[0], s[1], 0)
            if 0 < sx < self.cam.w and 0 < sy < self.cam.h:
                c = (int(31 + 150 * a), int(95 + 130 * a), int(139 + 100 * a))
                w = (6 + 6 * a) * self.render_scale()
                pygame.draw.line(self.screen, c, (sx - w, sy), (sx + w, sy), self.px(2))
        self.sparkles = keep

    def draw_weather(self, dt=1 / 60):
        scr = self.screen
        m = self.weather.mix
        # one combined tint: warm haze, cold blue, white snow-light, rain gloom, grey smoke
        parts = ((m["hot"], (255, 190, 110), 45), (m["cold"], (180, 210, 255), 45), (m["snow"], (190, 200, 222), 85),
                 (m["rain"], (55, 65, 85), 75), (m["smoke"], (95, 88, 82), 130))
        alpha = sum(w * a for w, _, a in parts)
        if alpha > 2:
            col = [sum(w * a * c[k] for w, c, a in parts) / alpha for k in range(3)]
            if getattr(self, "_tint", None) is None or self._tint.get_size() != (self.cam.w, self.cam.h):
                self._tint = pygame.Surface((self.cam.w, self.cam.h), pygame.SRCALPHA)
            alpha *= min(1.5, self.diff["weather"] ** 0.5)
            self._tint.fill((int(col[0]), int(col[1]), int(col[2]), int(min(190, alpha))))
            scr.blit(self._tint, (0, 0))
        # particles: rain streaks, snowflakes, ash
        vis = min(1.8, self.diff["weather"] ** 0.8)          # storms look wilder on later islands
        if self.light_fx():
            vis *= 0.4
        want = {"rain": int(280 * m["rain"] * vis), "snow": int(300 * m["snow"] * vis), "ash": int(110 * m["smoke"] * vis)}
        have = {"rain": 0, "snow": 0, "ash": 0}
        keep = []
        z = self.render_scale()
        for d in self.drops_fx:
            kind = d[0]
            if have[kind] >= want[kind]:
                continue
            have[kind] += 1
            if kind == "rain":
                d[1] -= 120 * z * dt
                d[2] += 820 * z * dt
                pygame.draw.line(scr, (170, 190, 220), (d[1], d[2]), (d[1] - 5 * z, d[2] + 16 * z), 1)
            elif kind == "snow":
                d[1] += math.sin(self.time * 1.5 + d[3]) * 25 * z * dt - 15 * z * dt
                d[2] += 55 * z * dt
                r = max(1.0, (3.4 if d[3] > 3 else 2.4) * z)
                if z > 0.4:
                    pygame.draw.circle(scr, (150, 160, 180), (d[1], d[2]), r + 1)      # faint outline: visible on pale ground
                pygame.draw.circle(scr, (252, 253, 255), (d[1], d[2]), r)
            else:
                d[1] += 20 * z * dt
                d[2] -= 18 * z * dt
                pygame.draw.circle(scr, (70, 64, 60), (d[1], d[2]), max(1.0, 1.5 * z))
            if -20 < d[1] < self.cam.w + 20 and -20 < d[2] < self.cam.h + 20:
                keep.append(d)
        for kind in have:
            for _ in range(min(12, want[kind] - have[kind])):
                keep.append([kind, random.uniform(0, self.cam.w + 200), random.uniform(-40, self.cam.h) if kind != "ash" else self.cam.h + 10,
                             random.uniform(0, 6.28)])
        self.drops_fx = keep
        # the volcano smokes (and on Volcano Isle, so does all the lava around you)
        v = self.island.features.get("volcano")
        px, py = self.cam.fx, self.cam.fy               # (smoke near what's on screen)
        if v and abs(v[0] - px) < 70 and abs(v[1] - py) < 70:
            if random.random() < (0.6 if self.quirk == "volcano" else 0.25):
                k = 2.5 if self.quirk == "volcano" else 1.0
                self.puffs.append([v[0] + random.uniform(-k, k), v[1] + random.uniform(-k, k),
                                   self.island.ground(v[0], v[1]) + 1, 0.8 * k ** 0.5, 0.0])
        for f in self.fires:                               # smelter chimneys smoke
            if f.kind == "smelter" and abs(f.x - px) < 40 and abs(f.y - py) < 40 and random.random() < 0.3:
                self.puffs.append([f.x + random.uniform(-0.1, 0.1), f.y + random.uniform(-0.1, 0.1),
                                   self.island.ground(f.x, f.y) + 2.4, 0.3, 3.0])
        if self.quirk == "volcano":
            lava = self.lava_near(px, py, 34)
            if lava and random.random() < (0.3 if self.light_fx() else 0.8):
                i, j = lava[random.randrange(len(lava))]
                x, y = i + random.random(), j + random.random()
                self.puffs.append([x, y, self.island.ground(x, y) + 0.3, 0.5, 2.5])   # (starts part-way: a shorter plume)
        if self.puffs:
            alive = []
            for pf in self.puffs:
                pf[2] += 1.6 * dt
                pf[0] += 0.5 * dt
                pf[3] += 0.35 * dt
                pf[4] += dt
                if pf[4] < 9 and abs(pf[0] - px) < 80 and abs(pf[1] - py) < 80:
                    alive.append(pf)
                    sx, sy = self.cam.to_screen(pf[0], pf[1], pf[2])
                    r = int(pf[3] * self.cam.ppu * 0.5)
                    a = int(150 * (1 - pf[4] / 9))
                    if -r < sx < self.cam.w + r and -r < sy < self.cam.h + r:
                        s = self.smoke_puff(r)
                        s.set_alpha(a)
                        scr.blit(s, (sx - r, sy - r))
            self.puffs = alive[-(80 if self.light_fx() else 260):]

    def lava_near(self, x, y, r):
        """Lava tiles within a box around (x, y) - cached per 8 m step of the player."""
        key = (int(x // 8), int(y // 8), r)
        c = getattr(self, "_lava_cache", None)
        if c is None or c[0] is not self.island or c[1] != key:
            import numpy as np
            t = getattr(self.island, "_lava_arr", None)
            if t is None:
                t = self.island._lava_arr = np.array(self.island.lava_tiles or [(-999, -999)])
            m = (np.abs(t[:, 0] - x) < r) & (np.abs(t[:, 1] - y) < r)
            self._lava_cache = c = (self.island, key, [tuple(v) for v in t[m]])
        return c[2]

    def smoke_puff(self, r):
        r = max(4, r // 4 * 4)
        key = ("puff", r)
        s = self.lights.get(key)
        if s is None:
            s = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            for k in range(8, 0, -1):
                t = k / 8
                pygame.draw.circle(s, (80, 76, 74, int(255 * (1 - t) ** 0.8)), (r, r), r * t)
            self.lights[key] = s
        return s

    def light(self, r):
        s = self.lights.get(r)
        if s is None:
            s = radial_light(r, (255, 210, 150))
            self.lights[r] = s
        return s

    def draw_night(self, vis):
        dk = self.darkness()
        if dk <= 0:
            return
        base = (int(255 - 190 * dk), int(255 - 175 * dk), int(255 - 120 * dk))
        mask = pygame.Surface((self.cam.w, self.cam.h))
        mask.fill(base)
        ppu = self.cam.ppu
        for _, sx, sy, e in vis:
            if isinstance(e, Prop) and e.kind in ("campfire", "smelter"):
                l = self.light(int(7 * ppu))
                mask.blit(l, (sx - l.get_width() / 2, sy - l.get_height() / 2 - 10))
        p0 = self.player
        for b in self.blazes:                             # wildfires light up the night
            if abs(b["x"] - p0.x) < 26 and abs(b["y"] - p0.y) < 26:
                bx, by = self.cam.to_screen(b["x"], b["y"], self.island.ground(b["x"], b["y"]))
                l = self.light(int(4 * ppu * b["s"]) // 8 * 8)
                mask.blit(l, (bx - l.get_width() / 2, by - l.get_height() / 2 - 10))
        p = self.player
        for i, j in self.island.lava_tiles:               # lava glows in the dark
            if abs(i - p.x) < 26 and abs(j - p.y) < 26 and (i + j) % (4 if self.light_fx() else 2) == 0:
                lx, ly = self.cam.to_screen(i + 0.5, j + 0.5, self.island.ground(i + 0.5, j + 0.5))
                l = self.light(int(2.5 * ppu))
                mask.blit(l, (lx - l.get_width() / 2, ly - l.get_height() / 2))
        lit = []
        for q in self.players:
            if q.dead:
                continue
            with self.as_player(q):
                on = self.torch_lit() if self.client is None else getattr(q, "net_torch", False)
            if on:
                qx, qy = self.cam.to_screen(q.x, q.y, self.island.ground(q.x, q.y))
                lit.append((qx, qy))
                flick = 1 + 0.04 * math.sin(self.time * 23) + 0.03 * math.sin(self.time * 37)
                l = self.light(int(6 * ppu * flick) // 8 * 8)      # a handful of cached sizes, not one per frame
                mask.blit(l, (qx - l.get_width() / 2, qy - l.get_height() / 2 - 20))
        self.screen.blit(mask, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        k = self.render_scale()
        for qx, qy in lit:                                # the flame itself, held up beside the head
            fx, fy = qx + 14 * k, qy - 74 * k
            for rad, col in ((9, (255, 120, 20)), (6, (255, 190, 60)), (3, (255, 245, 200))):
                pygame.draw.circle(self.screen, col, (fx, fy - 3 * k * math.sin(self.time * 17)),
                                   rad * k * (1 + 0.15 * math.sin(self.time * 29 + rad)))

    def text(self, s, pos, font=None, color=WHITE, center=False, shadow=True, plate=False):
        """shadow: a dark outline round the letters; plate: a dark panel behind (for text over the world)."""
        font = font or self.font
        img = text_surface(s, font, color, shadow, plate)
        pad = (12 if plate else 0) + (2 if shadow else 0), (4 if plate else 0) + (2 if shadow else 0)
        r = img.get_rect(center=pos) if center else img.get_rect(topleft=(pos[0] - pad[0], pos[1] - pad[1]))
        self.screen.blit(img, r)
        return r.inflate(-2 * pad[0], -2 * pad[1])

    def bar(self, x, y, w, frac, color, label):
        pygame.draw.rect(self.screen, (15, 12, 9), (x, y, w, 16), border_radius=4)
        pygame.draw.rect(self.screen, color, (x + 2, y + 2, max(0, (w - 4) * frac), 12), border_radius=3)
        self.text(label, (x + 6, y - 1), self.small)

    def chip(self, x, y, label, h=22, pad=False):
        """A key / button cap (pad=True: a controller button, drawn the way that controller shows it). Returns its width."""
        return controls.draw_chip(self.screen, self.small, x, y, label, h, pad, controls.style(self.prefs))

    def chip_w(self, label, h=22, pad=False):
        return controls.chip_width(self.small, label, h, pad, controls.style(self.prefs))

    def chips(self, x, y, labels, h=22, pad=False):
        for lab in labels:
            x += self.chip(x, y, lab, h, pad) + 3
        return x

    def bind_labels(self, action, pad=None):
        """Every binding's name for action, on the device in use (or pad=True / False)."""
        dev = "pad" if (self.pad.active if pad is None else pad) else "keys"
        st = controls.style(self.prefs)
        return [controls.label(b, dev, st) for b in controls.binds(self.prefs, dev).get(action, [])]

    def key_of(self, action, pad=None):
        """The first binding's name, for guides and hints ("unbound" when there's none)."""
        v = self.bind_labels(action, pad)
        return v[0] if v else "unbound"

    def key_pair(self, a, b, pad=None):
        """Chip labels for a pair of actions, e.g. ["1", "2"], or ["D-pad up/down"] for two D-pad directions."""
        la, lb = self.bind_labels(a, pad)[:1], self.bind_labels(b, pad)[:1]
        if la and lb and la[0].startswith("D-pad ") and lb[0].startswith("D-pad "):
            return ["D-pad %s/%s" % (la[0][6:], lb[0][6:])]
        return la + lb

    def key_pair_text(self, a, b):
        return " / ".join(self.key_pair(a, b)) or "unbound"

    def move_keys(self):
        ks = [self.key_of(a, False) for a in ("up", "left", "down", "right")]
        if all(len(k) == 1 for k in ks):
            return "".join(ks)
        if ks == ["Up", "Left", "Down", "Right"]:
            return "Arrows"
        return "/".join(ks)

    def controls(self):
        """What the guide bar shows, for the device in use. (keys, action) pairs."""
        st = controls.style(self.prefs)
        face = controls.FACE[st]
        if self.menu is not None:
            return ([(["D-pad"], "choose"), ([face[0]], "select"), ([face[1]], "back")] if self.pad.active else
                    [(["W", "S"], "choose"), (["Enter"], "select"), (["Esc"], "back")])
        if self.player.crafting:
            lb = controls.label("b:%d" % pygame.CONTROLLER_BUTTON_LEFTSHOULDER, "pad", st)
            rb = controls.label("b:%d" % pygame.CONTROLLER_BUTTON_RIGHTSHOULDER, "pad", st)
            return ([([lb, rb], "category"), (["D-pad up/down"], "choose"), ([face[0]], "craft"), ([face[1]], "close")]
                    if self.pad.active else
                    [(["Q", "E"], "category"), (["W", "S"], "choose"), (["Enter", "Click"], "craft"),
                     (["Esc"], "close")])
        one = lambda a: self.bind_labels(a)[:1]
        if self.pad.active:
            out = [(["L-stick"], "move")]
        else:
            out = [([self.move_keys()], "move")]
        out += [(one("act"), "act"), (self.key_pair("cam_left", "cam_right"), "camera"), (one("throw"), "throw"),
                (one("drop"), "drop")]
        if one("toss"):
            out.append((one("toss"), "toss food"))
        out += [(self.key_pair("weapon_prev", "weapon_next"), "weapon"), (self.key_pair("food_prev", "food_next"), "food"),
                (one("use"), "eat"), (one("craft"), "craft"),
                ([controls.start_label(st) if self.pad.active else "Esc"], "menu")]
        return [(k, a) for k, a in out if k]

    def draw_guide(self):
        """Control guide along the bottom edge. Returns the y of its top."""
        h = 30
        top = HEIGHT - h
        bar = pygame.Surface((WIDTH, h), pygame.SRCALPHA)
        bar.fill((16, 12, 9, 215))
        self.screen.blit(bar, (0, top))
        entries = self.controls()
        # measure, then centre
        widths = []
        for keys, action in entries:
            w = sum(self.chip_w(k, 22, self.pad.active) + 3 for k in keys) + self.small.size(action)[0] + 18
            widths.append(w)
        x = (WIDTH - sum(widths)) / 2
        for (keys, action), w in zip(entries, widths):
            nx = self.chips(x, top + 4, keys, 22, self.pad.active)
            self.text(action, (nx + 2, top + 6), self.small, (225, 215, 195), shadow=False)
            x += w
        return top

    def draw_equipped(self, x, bottom):
        """The WEAPON and CONSUMABLE slots, with the buttons that change them. Returns the panel's top."""
        p = self.player
        pad = self.pad.active
        w, row = 322, 64
        top = bottom - (row * 2 + 12)
        panel = pygame.Surface((w, row * 2 + 12), pygame.SRCALPHA)
        panel.fill((*PANEL, 215))
        self.screen.blit(panel, (x, top))
        weapon = p.equipped
        wstats = ITEMS[weapon] if weapon else FIST
        detail = "Damage %d" % wstats["dmg"]
        if weapon and ITEMS[weapon].get("tool"):
            detail += "  -  %s" % {"chop": "chops trees", "mine": "breaks boulders",
                                  "smash": "breaks walls & boulders"}.get(ITEMS[weapon]["tool"], "")
        wname = weapon or "Bare fists"
        if weapon and ITEMS[weapon].get("sticky"):
            detail += "  -  sticky"
        if weapon == "Torch":
            detail = "Damage 4  -  throw it burning  x%d" % (p.count("Torch") + (1 if p.torch_time > 0 else 0))
        if weapon == "Banana Peel":
            detail = "Damage 1  -  throws peels  x%d" % p.count("Banana Peel")
        if weapon == "Banana":
            detail = ("Damage 1  -  throws peels  x%d" % p.count("Banana Peel") if p.count("Banana Peel")
                      else "Damage 1  -  no peels: throws a banana  x%d" % p.count("Banana"))
        if weapon == "Meat Bait":
            meat = self.bait_meat()
            n = sum(p.count(m) for m in self.BAIT_ORDER)
            detail = "Throw: %s next  x%d meat" % (meat.lower(), n) if meat else "No meat!"
        if weapon and ITEMS[weapon].get("bow"):
            ammo = self.ammo()
            if ammo:
                wname = "%s - %ss" % (weapon, ammo)
                st = self.throw_stats(ammo)
                detail = "Shoots %d dmg  x%d%s" % (st["dmg"], p.count(ammo), "  sets fires" if ITEMS[ammo].get("fire") else "")
            else:
                detail = "No arrows!"
        if weapon and ITEMS[weapon].get("throw"):
            st = self.throw_stats(weapon)
            detail += "  throw %d%s  x%d" % (st["dmg"], " (%s)" % st["launcher"].lower() if st["boosted"] else "",
                                             p.count(weapon))
        food = p.food if self.food_ok(p.food) else None
        if food:
            info = ITEMS[food]
            if info.get("place") and not p.count(food):
                rc = self.build_recipe(food)
                fdetail = "build it - uses " + ", ".join("%d %s" % (c, n) for n, c in rc.ingredients)
                while self.small.size(fdetail)[0] > w - row - 14 and "," in fdetail:
                    fdetail = fdetail[:fdetail.rindex(",")] + "..."
            elif "drink" in info:
                fdetail = "x%d   +%d thirst" % (p.count(food), info["drink"])
            elif info.get("horn"):
                fdetail = "blow it (%s): calls your tribe" % self.key_of("use")
            else:
                fdetail = "x%d   +%d food  +%d hp" % (p.count(food), info["food"], info.get("heal", 0)) + \
                    ("  heals wounds" if info.get("mend") else "")
        else:
            fdetail = "nothing to eat"
        rows = [
            ("WEAPON", wname, weapon, detail, self.slot_flash["weapon"],
             self.key_pair("weapon_prev", "weapon_next"), None),
            ("CONSUMABLE", food or "None", food, fdetail, self.slot_flash["food"],
             self.key_pair("food_prev", "food_next"), self.bind_labels("use")[0] if self.bind_labels("use") else None),
        ]
        for k, (label, name, item, det, flash, keys, use) in enumerate(rows):
            ry = top + 6 + k * row
            box = pygame.Rect(x + 6, ry, row - 6, row - 6)
            pygame.draw.rect(self.screen, (70, 56, 40) if not flash else (130, 102, 48), box, border_radius=7)
            pygame.draw.rect(self.screen, GOLD if (item and label == "WEAPON") or flash else
                             GREEN if item else (100, 86, 66), box, 2, border_radius=7)
            if item:
                ic = self.sprites.icon(ITEMS[item]["sprite"], row - 16)
                self.screen.blit(ic, ic.get_rect(center=box.center))
            else:
                self.text("-", box.center, self.big, GREY, center=True, shadow=False)
            tx = box.right + 8
            self.text(label, (tx, ry - 1), self.small, GREY, shadow=False)
            self.text(name, (tx, ry + 13), self.font, GOLD if flash else WHITE)
            self.text(det, (tx, ry + 35), self.small, (200, 190, 170), shadow=False)
            cx = x + w - 6
            labels = keys + ([use] if use else [])
            cw = sum(self.chip_w(l, 18, pad) + 3 for l in labels)
            nx = self.chips(cx - cw, ry - 2, keys, 18, pad)
            if use:
                self.chips(nx, ry - 2, [use], 18, pad)
        return top

    def weather_icon(self, kind, x, y):
        scr = self.screen
        if kind in ("clear", "hot"):
            c = (255, 210, 80) if kind == "clear" else (255, 130, 50)
            for k in range(8):
                a = k * math.pi / 4
                pygame.draw.line(scr, c, (x + math.cos(a) * 8, y + math.sin(a) * 8), (x + math.cos(a) * 12, y + math.sin(a) * 12), 2)
            pygame.draw.circle(scr, c, (x, y), 6)
        elif kind in ("rain", "smoke"):
            c = (170, 175, 185) if kind == "rain" else (110, 104, 100)
            for dx, dy, r in ((-5, 0, 6), (3, -3, 7), (9, 1, 5)):
                pygame.draw.circle(scr, c, (x + dx, y + dy - 2), r)
            if kind == "rain":
                for dx in (-5, 1, 7):
                    pygame.draw.line(scr, (110, 160, 230), (x + dx, y + 6), (x + dx - 2, y + 12), 2)
        else:
            c = (200, 225, 255)
            for k in range(3):
                a = k * math.pi / 3
                pygame.draw.line(scr, c, (x - math.cos(a) * 10, y - math.sin(a) * 10), (x + math.cos(a) * 10, y + math.sin(a) * 10), 2)
            if kind == "cold":
                pygame.draw.circle(scr, (120, 170, 255), (x, y), 4)

    def weather_lines(self):
        """This player's weather effects (and feature notes) as (text, colour) lines."""
        e = self.expo
        k = self.survival_k()                       # (kids mode drains a tenth as fast)
        lines = []
        if e["fire"]:
            lines.append(("Warm by the fire", (255, 190, 110)))
        elif e["cold"] > 0.05:
            lines.append(("Cold  -%.1f stamina/s" % (e["cold"] * 3 * k) + ("  (fur %d%%)" % (e["warmth"] * 100) if e["warmth"] else ""),
                          (170, 200, 255)))
        if e["heat"] > 0.05:
            lines.append(("Hot  -%.1f stamina/s" % (e["heat"] * 2.5 * k) + ("  (shade)" if e["shade"] else ""), (255, 170, 100)))
        if e["smoke"] > 0.05:
            lines.append(("Smoke  -%.1f stamina/s" % (e["smoke"] * 1.5 * k), (190, 180, 170)))
        if e["wet"] > 0.1:
            lines.append(("Wet %d%%" % (e["wet"] * 100) + ("  (sheltered)" if e["shelter"] else ""), (130, 180, 240)))
        lines += self.feature_hud_lines()
        return lines

    def draw_weather_panel(self, x=WIDTH - 262, y=192):
        e = self.expo
        if not e:
            return
        w = 250
        lines = self.weather_lines()
        h = 34 + 18 * len(lines)
        panel = pygame.Surface((w, h), pygame.SRCALPHA)
        panel.fill((*PANEL, 200))
        self.screen.blit(panel, (x, y))
        self.weather_icon(e["weather"], x + 20, y + 17)
        self.text(WEATHER_LABEL[e["weather"]], (x + 40, y + 6), self.font, WHITE)
        self.text(self.island.biome_names.get(e["biome"], ""), (x + 40 + self.font.size(WEATHER_LABEL[e["weather"]])[0] + 8, y + 10), self.small, GREY)
        for k, (t, c) in enumerate(lines):
            self.text(t, (x + 12, y + 32 + 18 * k), self.small, c)

    def stamina_bar(self, x, y, w):
        """Stamina fill; the part hunger has taken off the top is shaded."""
        p = self.player
        scr = self.screen
        cap = self.stamina_max()
        pygame.draw.rect(scr, (15, 12, 9), (x, y, w, 16), border_radius=4)
        inner = w - 4
        tired = p.stamina < 30
        col = (230, 180, 50) if tired else (110, 190, 80)
        if p.exhausted and int(self.time * 4) % 2:
            col = (200, 80, 40)
        pygame.draw.rect(scr, col, (x + 2, y + 2, max(0, inner * p.stamina / 100), 12), border_radius=3)
        if cap < 100:
            cx = x + 2 + inner * cap / 100
            pygame.draw.rect(scr, (60, 48, 30), (cx, y + 2, x + 2 + inner - cx, 12))
            pygame.draw.line(scr, (214, 140, 50), (cx, y + 1), (cx, y + 14), 2)
        label = "Stamina %d" % p.stamina
        if p.running:
            label += "  running"
        elif p.exhausted:
            label += "  exhausted"
        elif not getattr(p, "run_ok", True):
            label += "  catching breath"                   # (walking until there's enough back to run)
        elif tired:
            label += "  tired"
        if cap < 100:
            label += "  (hungry: max %d)" % cap
        self.text(label, (x + 6, y - 1), self.small)

    def health_bar(self, x, y, w):
        """Health fill, plus the wounded part of the bar (lost max health) hatched in dark red."""
        p = self.player
        scr = self.screen
        pygame.draw.rect(scr, (15, 12, 9), (x, y, w, 16), border_radius=4)
        inner = w - 4
        pygame.draw.rect(scr, RED, (x + 2, y + 2, max(0, inner * p.health / 100), 12), border_radius=3)
        if p.wound > 0:
            wx = x + 2 + inner * p.max_health / 100
            ww = x + 2 + inner - wx
            pygame.draw.rect(scr, (72, 18, 16), (wx, y + 2, ww, 12))
            clip = scr.get_clip()
            scr.set_clip((wx, y + 2, ww, 12))
            for k in range(int(wx) - 12, int(wx + ww) + 12, 6):
                pygame.draw.line(scr, (120, 34, 28), (k, y + 14), (k + 10, y + 2), 2)
            scr.set_clip(clip)
            pygame.draw.line(scr, (240, 200, 180), (wx, y + 1), (wx, y + 14), 2)
            label = "Health %d / %d   wounded" % (p.health, p.max_health)
        else:
            label = "Health %d" % p.health
        self.text(label, (x + 6, y - 1), self.small)

    def draw_hud(self):
        scr = self.screen
        locs = self.local_players
        guide_top = self.draw_guide() if self.prefs.get("hud_guide", True) else HEIGHT
        compact = self.compact_hud()
        for idx, q in enumerate(locs):
            with self.as_player(q):
                if compact:
                    self.draw_player_card(idx, len(locs), guide_top)
                else:
                    self.draw_player_hud(idx, len(locs), guide_top)

        # minimap, rotated with the camera (north up in split screen); every tribe member is a dot
        shared_cam = self.cam
        if self.split_views:
            self.cam = self.north_cam()
        if self.cam.turning:
            mm = pygame.transform.rotate(self.minimaps[0], -math.degrees(self.cam.angle))
        else:
            mm = self.minimaps[self.cam.step]
        cx, cy = (WIDTH / 2, 120 if self.networked else 100) if compact else (WIDTH - 100, 100)
        clip = pygame.Surface((170, 170), pygame.SRCALPHA)
        clip.blit(mm, (85 - mm.get_width() / 2, 85 - mm.get_height() / 2))
        circle = pygame.Surface((170, 170), pygame.SRCALPHA)
        pygame.draw.circle(circle, (255, 255, 255, 255), (85, 85), 80)
        clip.blit(circle, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        pygame.draw.circle(scr, PANEL, (cx, cy), 84)
        scr.blit(clip, (cx - 85, cy - 85))
        k = 170 / MAP
        flick = 0.5 + 0.5 * math.sin(self.time * 7)
        for f in self.fires:                                       # campfires: little flames
            rx, ry = self.cam.rot(f.x - MAP / 2, f.y - MAP / 2)
            if rx * rx + ry * ry > (78 / k) ** 2:
                continue
            fx, fy = cx + rx * k, cy + ry * k
            pygame.draw.polygon(scr, (40, 20, 10), [(fx - 5, fy + 4), (fx + 5, fy + 4), (fx, fy - 8)])
            pygame.draw.polygon(scr, (255, 110 + int(70 * flick), 30), [(fx - 4, fy + 3), (fx + 4, fy + 3), (fx, fy - 7)])
            pygame.draw.polygon(scr, (255, 230, 120), [(fx - 2, fy + 3), (fx + 2, fy + 3), (fx, fy - 2)])
        self.draw_feature_minimap(cx, cy, k)
        for q in self.players:
            if q.dead:
                continue
            rx, ry = self.cam.rot(q.x - MAP / 2, q.y - MAP / 2)
            pygame.draw.circle(scr, (255, 255, 255), (cx + rx * k, cy + ry * k), 4)
            pygame.draw.circle(scr, RED if len(self.players) == 1 else PLAYER_COLORS[q.slot % 4], (cx + rx * k, cy + ry * k), 3)
        self.cam = shared_cam
        if self.host is not None or self.client is not None:
            net = self.host or self.client
            self.text(net.status_line(self), (WIDTH / 2, 10), self.small, GREY, center=True)
        self.boss_y = 34
        if compact:                                    # what everyone shares, under the map
            night = self.is_night()
            y = cy + 90
            self.text("Island %d  Day %d%s" % (self.level, self.day(), "  -  Kids mode" if self.mode == "kids" else ""), (cx, y), self.small,
                      (170, 190, 255) if night else GOLD, center=True, plate=True)
            if self.quirk:
                y += 22
                self.text(QUIRKS[self.quirk][0], (cx, y), self.small, (230, 170, 120), center=True, plate=True)
            self.boss_y = y + 22
        if locs:
            with self.as_player(locs[0]):
                self.draw_boss_bar()

        if self.intro_t > 0 and locs:
            a = min(1, self.intro_t / 1.5)
            names = " & ".join(q.name for q in locs)
            rows = [(names, self.huge, GOLD, 4),
                    (("wake%s up on a strange island." % ("" if len(locs) > 1 else "s")) if self.level == 1 else
                     ("wash%s up on Island %d. It looks wilder here..." % ("" if len(locs) > 1 else "es", self.level)),
                     self.big, WHITE, 10),
                    ((QUIRKS[self.quirk][0] + ": " + QUIRKS[self.quirk][1]) if self.quirk else
                     "Gather, craft, survive the beasts... and build a Wooden Raft to escape.", self.font, WHITE, 14)]
            if self.mode == "kids":
                rows.append(("Kids mode: tiredness, hunger and thirst build up ten times slower.", self.font, GREEN, 10))
            for q in locs:                                  # each caveman's personality on its own line
                if q.trait:
                    rows.append(("%s the %s: %s" % (q.name, q.trait, TRAITS.get(q.trait, "")), self.font, (240, 215, 150), 4))
            imgs = [(text_surface(s, f, c), gap) for s, f, c, gap in rows]
            w = max(i.get_width() for i, _ in imgs) + 70
            h = sum(i.get_height() + gap for i, gap in imgs) + 36
            card = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(card, (22, 17, 12, 200), (0, 0, w, h), border_radius=14)
            pygame.draw.rect(card, (*GOLD, 120), (0, 0, w, h), 2, border_radius=14)
            y = 18
            for img, gap in imgs:
                card.blit(img, ((w - img.get_width()) / 2, y))
                y += img.get_height() + gap
            card.set_alpha(int(255 * a))
            scr.blit(card, card.get_rect(center=(WIDTH / 2, HEIGHT * 0.33)))

    def draw_player_hud(self, idx, n, guide_top):
        """One local player's panels: player 1 on the left, player 2 on the right."""
        scr = self.screen
        p = self.player
        right = idx == 1
        sx, sy = (WIDTH - 452, 12) if right else (12, 12)
        panel = pygame.Surface((250, 122), pygame.SRCALPHA)
        panel.fill((*PANEL, 200))
        scr.blit(panel, (sx, sy))
        self.text(p.name.upper(), (sx + 12, sy + 4), self.big, PLAYER_COLORS[p.slot % 4] if n > 1 else GOLD)
        night = self.is_night()
        self.text("Island %d  Day %d" % (self.level, self.day()), (sx + 138, sy + 10), self.small,
                  (170, 190, 255) if night else GOLD)
        if self.quirk:
            self.text(QUIRKS[self.quirk][0], (sx + 138, sy + 27), self.small, (230, 170, 120))
        if p.trait:
            self.text(p.trait, (sx + 12, sy + 31), self.small, GREY)
        if self.mode == "kids":
            self.text("Kids mode", (sx + 18 + (self.small.size(p.trait)[0] if p.trait else 0), sy + 31), self.small, GREEN)
        self.health_bar(sx + 12, sy + 48, 225)
        self.stamina_bar(sx + 12, sy + 70, 225)
        starve = self.hunger_damage()
        self.bar(sx + 12, sy + 92, 110, p.hunger / 100, (214, 140, 50) if not starve else (200, 90, 40),
                 "Hunger %d" % p.hunger + (("  weak!" if p.health <= 1 else " -%d/s" % starve) if starve else ""))
        if starve and int(self.time * 3) % 2:                  # blink the bar's outline while it hurts
            pygame.draw.rect(scr, RED, (sx + 12, sy + 92, 110, 16), 2, border_radius=4)
        thirst = getattr(p, "thirst", 100.0)
        self.bar(sx + 127, sy + 92, 110, thirst / 100, (80, 150, 230) if thirst > 20 else (200, 90, 40),
                 "Thirst %d" % thirst)
        if thirst <= 0 and int(self.time * 3) % 2:
            pygame.draw.rect(scr, RED, (sx + 127, sy + 92, 110, 16), 2, border_radius=4)
        below = sy + 122
        if p.torch_time > 0 or p.count("Torch"):
            lit = self.torch_lit() if self.client is None else getattr(p, "net_torch", False)
            spare = p.count("Torch")
            if p.torch_time > 0:
                label = "Torch %d:%02d%s%s" % (p.torch_time // 60, p.torch_time % 60, "  lit" if lit else "",
                                                "  +%d spare" % spare if spare else "")
            else:
                label = "Torch x%d  - lights at dusk" % spare
            panel2 = pygame.Surface((250, 26), pygame.SRCALPHA)
            panel2.fill((*PANEL, 200))
            scr.blit(panel2, (sx, below))
            self.bar(sx + 12, below + 5, 225, p.torch_time / TORCH_BURN, (255, 160, 40) if lit else (150, 110, 60), label)
            below += 28
        if right:
            self.draw_weather_panel(sx, below + 6)
        else:
            self.draw_weather_panel()

        eq_x = WIDTH - 12 - 322 if right else 12
        eq_top = self.draw_equipped(eq_x, guide_top - 8)

        # inventory strip (beside the equipped panel; halves of the screen in local co-op)
        items = [i for i in ITEMS if p.count(i)]
        strip_top = guide_top - 8
        if n == 1:
            left, right_edge = 346, WIDTH - 12
        elif not right:
            left, right_edge = 346, WIDTH / 2 - 4
        else:
            left, right_edge = WIDTH / 2 + 4, WIDTH - 346
        if items and self.prefs.get("hud_items", True):
            size = max(18, min(46, int((right_edge - left - 8) / len(items)) - 4))
            w = len(items) * (size + 4) + 8
            x0 = (left + right_edge) / 2 - w / 2
            strip_top = guide_top - 8 - (size + 12)
            strip = pygame.Surface((w, size + 12), pygame.SRCALPHA)
            strip.fill((*PANEL, 200))
            scr.blit(strip, (x0, strip_top))
            mx, my = pygame.mouse.get_pos()
            for k, it in enumerate(items):
                x = x0 + 6 + k * (size + 4)
                y = strip_top + 6
                pygame.draw.rect(scr, (60, 48, 36), (x, y, size, size), border_radius=6)
                if it == p.equipped:
                    pygame.draw.rect(scr, GOLD, (x, y, size, size), 2, border_radius=6)
                elif it == p.food:
                    pygame.draw.rect(scr, GREEN, (x, y, size, size), 2, border_radius=6)
                ic = self.sprites.icon(ITEMS[it]["sprite"], size - 8)
                scr.blit(ic, ic.get_rect(center=(x + size / 2, y + size / 2)))
                self.text(str(p.count(it)), (x + size - 14, y + size - 18), self.small, WHITE)
                if x < mx < x + size and y < my < y + size and not self.pad.active and idx == 0:
                    self.text(it, (x + size / 2, y - 14), self.small, GOLD, center=True)

        # messages
        mx_ = WIDTH / 2 + 140 if n == 1 else (WIDTH * 0.68 if right else WIDTH * 0.32)
        y = min(strip_top, eq_top + 40) - 24
        for text, t, color in (reversed(p.messages) if self.state == "play" else ()):   # (not over the end screen)
            self.text(text, (mx_, y), self.font, color, center=True, plate=True)
            y -= 28
        if p.dead and self.state == "play":
            self.text("%s is down - back in %d" % (p.name, max(0, p.respawn_t) + 1), (mx_, HEIGHT * 0.45), self.big, RED, center=True,
                      plate=True)

    def compact_hud(self):
        return self.prefs.get("hud_compact") == "always" or len(self.local_players) >= 3 or bool(self.split_views)

    CARD_W = 300

    def draw_player_card(self, idx, n, guide_top):
        """The compact HUD: one small card per player, in their own corner (1 and 2 at the top, 3 and 4 below)."""
        scr = self.screen
        p = self.player
        w = self.CARD_W
        right, bottom = idx % 2 == 1, idx >= 2
        torch = p.torch_time > 0 or p.count("Torch")
        lines = self.weather_lines()[:2] if self.expo else []
        h = 128 + (20 if torch else 0) + 17 * len(lines)
        x = WIDTH - 12 - w if right else 12
        y = guide_top - 8 - h if bottom else 12
        panel = pygame.Surface((w, h), pygame.SRCALPHA)
        panel.fill((*PANEL, 205))
        scr.blit(panel, (x, y))
        col = PLAYER_COLORS[p.slot % 4] if n > 1 else GOLD
        self.text(p.name.upper(), (x + 12, y + 4), self.font, col)
        if p.trait:
            self.text(p.trait, (x + 18 + self.font.size(p.name.upper())[0], y + 9), self.small, GREY)
        if self.expo:                                   # the weather where this player stands
            label = WEATHER_LABEL[self.expo["weather"]]
            lw = self.small.size(label)[0]
            self.text(label, (x + w - 12 - lw, y + 9), self.small, WHITE)
            self.weather_icon(self.expo["weather"], x + w - 26 - lw, y + 17)
        bw = w - 24
        self.health_bar(x + 12, y + 32, bw)
        self.stamina_bar(x + 12, y + 52, bw)
        half = (bw - 6) // 2
        starve = self.hunger_damage()
        self.bar(x + 12, y + 72, half, p.hunger / 100, (214, 140, 50) if not starve else (200, 90, 40),
                 "Hunger %d" % p.hunger + (" -%d/s" % starve if starve else ""))
        if starve and int(self.time * 3) % 2:
            pygame.draw.rect(scr, RED, (x + 12, y + 72, half, 16), 2, border_radius=4)
        thirst = getattr(p, "thirst", 100.0)
        self.bar(x + 18 + half, y + 72, half, thirst / 100, (80, 150, 230) if thirst > 20 else (200, 90, 40),
                 "Thirst %d" % thirst)
        if thirst <= 0 and int(self.time * 3) % 2:
            pygame.draw.rect(scr, RED, (x + 18 + half, y + 72, half, 16), 2, border_radius=4)
        # what's in hand and the chosen food, side by side
        food = p.food if self.food_ok(p.food) else None
        for k, (item, flash, edge) in enumerate(((p.equipped, self.slot_flash["weapon"], GOLD),
                                                 (food, self.slot_flash["food"], GREEN))):
            bx = x + 12 + k * (half + 6)
            box = pygame.Rect(bx, y + 94, 30, 30)
            pygame.draw.rect(scr, (130, 102, 48) if flash else (70, 56, 40), box, border_radius=5)
            pygame.draw.rect(scr, edge if item else (100, 86, 66), box, 2, border_radius=5)
            if item:
                ic = self.sprites.icon(ITEMS[item]["sprite"], 24)
                scr.blit(ic, ic.get_rect(center=box.center))
                name = item
                cnt = p.count(item)
                if item == "Torch" and p.torch_time > 0:
                    cnt += 1
            else:
                name, cnt = ("Bare fists" if k == 0 else "No food"), 0
            tw = half - 38
            while self.small.size(name)[0] > tw and len(name) > 4:
                name = name[:-2].rstrip() + "."
            self.text(name, (bx + 36, y + 95), self.small, WHITE if item else GREY)
            if cnt:
                self.text("x%d" % cnt, (bx + 36, y + 110), self.small, (200, 190, 170))
        yy = y + 130
        if torch:
            lit = self.torch_lit() if self.client is None else getattr(p, "net_torch", False)
            label = ("Torch %d:%02d%s" % (p.torch_time // 60, p.torch_time % 60, "  lit" if lit else "")
                     if p.torch_time > 0 else "Torch x%d - lights at dusk" % p.count("Torch"))
            self.bar(x + 12, yy, bw, p.torch_time / TORCH_BURN, (255, 160, 40) if lit else (150, 110, 60), label)
            yy += 20
        for t, c in lines:
            self.text(t, (x + 12, yy - 2), self.small, c)
            yy += 17
        # this player's messages beside their card (alone, they stay at the bottom middle as usual)
        msgs = list(reversed(p.messages)) if self.state == "play" else []
        if n == 1:
            mx_, my, step = WIDTH / 2, guide_top - 30, -28
        else:
            mx_ = x + w / 2
            my, step = (y - 20, -28) if bottom else (y + h + 18, 28)
        lo, hi = (0, WIDTH) if n == 1 else ((WIDTH // 2, WIDTH) if right else (0, WIDTH // 2))
        room = hi - lo - 40                             # keep each line inside this player's half of the screen
        for text, t, color in msgs:
            parts = [text]
            if self.small.size(text)[0] > room:         # too long: break it in two at a space near the middle
                cut = [i for i, ch in enumerate(text) if ch == " "]
                if cut:
                    c = min(cut, key=lambda i: abs(i - len(text) / 2))
                    parts = [text[:c], text[c + 1:]]
            if step < 0:
                parts.reverse()
            for j, line in enumerate(parts):
                half_w = self.small.size(line)[0] / 2 + 14
                cx = max(lo + half_w + 4, min(hi - half_w - 4, mx_))
                self.text(line, (cx, my), self.small, color, center=True, plate=True)
                my += step * 0.85 if j < len(parts) - 1 else step
        if p.dead and self.state == "play":
            qx = WIDTH * (0.75 if right else 0.25) if n > 1 else WIDTH / 2
            qy = HEIGHT * (0.58 if bottom else 0.42)
            self.text("%s is down - back in %d" % (p.name, max(0, p.respawn_t) + 1), (qx, qy), self.big, RED,
                      center=True, plate=True)

    def draw_craft(self):
        scr = self.screen
        p = self.player
        rh = 36
        locs = self.local_players
        idx = locs.index(p) if p in locs else 0
        if len(locs) > 2:                               # 3-4 players: each menu gets that player's quarter
            w, h = WIDTH // 2 - 9, (HEIGHT - 30) // 2 - 9
            x0 = 6 if idx % 2 == 0 else WIDTH - w - 6
            y0 = 6 if idx < 2 else HEIGHT - 30 - h - 3
        elif len(locs) > 1:                             # co-op: the menu opens on the crafting player's half
            w, y0 = WIDTH // 2 - 12, 34
            x0 = 6 if idx % 2 == 0 else WIDTH - w - 6
            h = HEIGHT - y0 - 40
        else:
            x0, y0 = 280, 34
            w = WIDTH - 2 * x0
            h = HEIGHT - y0 - 40                        # fills the screen; long lists scroll
        panel = pygame.Surface((w, h), pygame.SRCALPHA)
        panel.fill((*PANEL, 238))
        scr.blit(panel, (x0, y0))
        pygame.draw.rect(scr, GOLD, (x0, y0, w, h), 2, border_radius=6)
        self.text("CRAFTING", (x0 + 16, y0 + 8), self.big, GOLD)
        ready_all = sum(1 for rc in self.recipes if self.can_craft(rc))
        self.text("%d ready to craft" % ready_all if ready_all else "Nothing ready yet - gather more",
                  (x0 + w - 16 - self.font.size("%d ready to craft" % ready_all if ready_all else
                                                 "Nothing ready yet - gather more")[0], y0 + 16),
                  self.font, GREEN if ready_all else GREY)

        # category tabs: shrink to the small font if they don't fit, and wrap onto more rows if still too wide
        hits = {"tabs": [], "rows": []}                 # clickable spots (only player 1's menu has the mouse)
        if p.pad_slot == 0:
            self.craft_hit = hits
        cats = self.craft_categories()
        ready = [sum(1 for rc in self.craft_list(i) if self.can_craft(rc)) for i in range(len(cats))]
        labels = [self.CAT_SHORT.get(c, c) for c in cats]
        room = w - 20

        def widths(font, pad, badge):
            return [font.size(lb)[0] + pad + (badge if n else 0) for lb, n in zip(labels, ready)]
        tfont, pad, badge, gap = self.font, 20, 24, 4
        tws = widths(tfont, pad, badge)
        if sum(tws) + gap * (len(tws) - 1) > room:
            tfont, pad, badge, gap = self.small, 14, 20, 3
            tws = widths(tfont, pad, badge)
        th = 30 if tfont is self.font else 26
        tx, ty = x0 + 10, y0 + 48
        for i, (label, n, tw) in enumerate(zip(labels, ready, tws)):
            if tx > x0 + 10 and tx + tw > x0 + 10 + room:     # next row
                tx, ty = x0 + 10, ty + th + 4
            r = pygame.Rect(tx, ty, tw, th)
            sel = i == self.craft_tab
            pygame.draw.rect(scr, (92, 72, 42) if sel else (52, 42, 32), r, border_top_left_radius=7, border_top_right_radius=7)
            if sel:
                pygame.draw.line(scr, GOLD, (r.x + 2, r.bottom - 2), (r.right - 3, r.bottom - 2), 3)
            self.text(label, (r.x + pad // 2, r.centery - tfont.get_height() // 2), tfont, WHITE if sel else GREY, shadow=False)
            if n:
                c = (r.right - badge // 2 - 4, r.centery)
                pygame.draw.circle(scr, (70, 150, 56), c, 10 if tfont is self.font else 9)
                self.text(str(n), c, self.small, WHITE, center=True, shadow=False)
            hits["tabs"].append((r, i))
            tx += tw + gap
        ty += th - 30                                   # rows below are laid out from the last tab row
        pygame.draw.line(scr, (110, 88, 56), (x0 + 6, ty + 30), (x0 + w - 6, ty + 30), 1)

        # recipe rows: ready ones first, under their own heading; the list scrolls to keep the selection in view
        sel_rc = self.craft_selected()
        lst = self.craft_list()
        groups = [("READY TO CRAFT", [rc for rc in lst if self.can_craft(rc)], GREEN),
                  ("NEED MORE", [rc for rc in lst if not self.can_craft(rc)], GREY)]
        entries = []                                   # (kind, payload, y offset within the list)
        off = 0
        for title, rcs, col in groups:
            if rcs:
                entries.append(("head", (title, col), off))
                off += 20
                for rc in rcs:
                    entries.append(("row", rc, off))
                    off += rh
        top = ty + 38 + 18                             # room for the column headings
        view_h = y0 + h - 34 - top                     # visible list height
        sel_off = next((o for k, v, o in entries if k == "row" and v is sel_rc), 0)
        scroll = getattr(self, "craft_scroll", 0)
        if sel_off - 20 < scroll:
            scroll = max(0, sel_off - 20)
        elif sel_off + rh > scroll + view_h:
            scroll = sel_off + rh - view_h
        scroll = max(0, min(scroll, max(0, off - view_h)))
        self.craft_scroll = scroll
        # column headings
        hx = x0 + 8
        self.text("Have", (hx + 222, top - 18), self.small, GREY, shadow=False)
        self.text("Needs  (you have / needed)", (hx + 272, top - 18), self.small, GREY, shadow=False)
        clip = scr.get_clip()
        scr.set_clip(pygame.Rect(x0 + 4, top, w - 8, view_h))
        for kind, val, o in entries:
            y = top + o - scroll
            if y + rh < top or y > top + view_h:
                continue
            if kind == "head":
                title, col = val
                self.text(title, (x0 + 14, y + 2), self.small, col, shadow=False)
                continue
            rc = val
            ok = self.can_craft(rc)
            r = pygame.Rect(x0 + 8, y, w - 16, rh - 3)
            if ok:
                pygame.draw.rect(scr, (44, 72, 36), r, border_radius=5)
                pygame.draw.rect(scr, GREEN, (r.x, r.y, 5, r.h), border_top_left_radius=5, border_bottom_left_radius=5)
            if rc is sel_rc:
                if not ok:
                    pygame.draw.rect(scr, (74, 58, 38), r, border_radius=5)
                pygame.draw.rect(scr, GOLD, r, 2, border_radius=5)
            ic = self.sprites.icon(ITEMS[rc.result]["sprite"], 30)
            scr.blit(ic, ic.get_rect(center=(r.x + 28, r.centery)))
            self.text(rc.result, (r.x + 52, r.y + 6), self.font, GREEN if ok else (205, 195, 178))
            # how many you already have (or, for buildings, how many stand on the island)
            place = ITEMS[rc.result].get("place")
            owned = len(self.props_of(place)) if place else p.count(rc.result)
            label = ("%d built" % owned if place else "x%d" % owned) if owned else "-"
            self.text(label, (r.x + 222, r.y + 8), self.small, WHITE if owned else (120, 110, 95), shadow=False)
            x = r.x + 272
            for n, c in rc.ingredients:
                have = p.count(n)
                ic = self.sprites.icon(ITEMS[n]["sprite"], 24)
                scr.blit(ic, ic.get_rect(center=(x + 12, r.centery)))
                self.text("%d/%d" % (min(have, c), c), (x + 27, r.y + 8), self.small,
                          GREEN if have >= c else RED, shadow=False)
                x += 76
            for need in rc.needs:                       # tools you must carry (not used up) / a fire nearby
                ok_need = self.need_met(need)
                lab = self.need_label(need)
                self.chip(x, r.y + 7, lab, 20)
                self.text("ok" if ok_need else "need", (x + self.small.size(lab)[0] + 18, r.y + 8), self.small,
                          GREEN if ok_need else RED, shadow=False)
                x += self.small.size(lab)[0] + 56
            if top <= r.centery <= top + view_h:
                hits["rows"].append((r.clip(pygame.Rect(x0, top, w, view_h)), rc))
        scr.set_clip(clip)
        if scroll > 0:
            self.text("more above", (x0 + w - 110, top - 18), self.small, GOLD, shadow=False)
        if scroll + view_h < off:
            self.text("more below", (x0 + w - 110, top + view_h + 2), self.small, GOLD, shadow=False)
        if sel_rc:
            info = ", ".join("%d %s" % (c, n) for n, c in sel_rc.ingredients)
            note = (" - " + sel_rc.notes) if sel_rc.notes else ""
            self.text("%s: %s%s" % (sel_rc.result, info, note), (x0 + w / 2, y0 + h - 16), self.small, GOLD, center=True)

    def draw_end(self):
        scr = self.screen
        p = self.player
        a = min(1.0, self.end_t / 1.2)
        ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        ov.fill((10, 6, 4, int(170 * a)) if self.state == "dead" else (250, 220, 150, int(110 * a)))
        scr.blit(ov, (0, 0))
        days = self.day()
        if self.state == "dead":
            title = "%s IS NO MORE" % p.name.upper()
            sub = "Made it to Island %d, and survived %d day%s there." % (self.level, days, "s" if days > 1 else "")
            cause = self.death_cause(p)
            if cause:
                self.text("Killed by %s." % cause, (WIDTH / 2, HEIGHT * 0.38 - 56), self.big, (240, 170, 120), center=True,
                          plate=True)
            col = RED
        else:
            title, sub = "%s SAILS AWAY!" % p.name.upper(), "Escaped Island %d on day %d. Next stop: Island %d." % (
                self.level, days, self.level + 1)
            col = GOLD
        self.text(title, (WIDTH / 2, HEIGHT * 0.38), self.huge, col, center=True, plate=True)
        self.text(sub, (WIDTH / 2, HEIGHT * 0.38 + 64), self.big, WHITE, center=True, plate=True)
        if self.end_t > 1.0:
            key = "A" if self.pad.active else "R"
            line = ("Press %s to paddle on to Island %d (it'll be harder)" % (key, self.level + 1) if self.state == "won"
                    else "Press %s for a new caveman, back on Island 1" % key)
            if self.client is not None:
                line = "Waiting for the host..."
            self.text(line, (WIDTH / 2, HEIGHT * 0.38 + 116), self.font, WHITE, center=True, plate=True)
        if self.state == "won":
            self.draw_voyage(HEIGHT * 0.38 + 160)

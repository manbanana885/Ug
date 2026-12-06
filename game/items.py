"""Item definitions (names follow spreadsheets.ods) and recipe loading from data/recipes.csv."""
import csv
import os
import random
from .config import DATA

# name: properties. sprite defaults to "item_<snake_case>".
#   food: hunger restored    heal: health restored (never above the wounded max)
#   mend: wounds healed (raises max health back up)    sick: chance of losing health when eaten
#   dmg / reach: weapon      tool: "chop" / "mine"     armor: fraction of damage blocked
#   place: sprite of the structure it becomes          held: caveman sprite variant when equipped
#   throw: damage when thrown   missile: "rock" / "spear" (a Sling / Atlatl boosts that kind)
#   heavy: full damage against armoured animals    stealth: animals notice you from this fraction of the distance
#   warmth: fraction of cold kept out (fur)          shade: fraction of heat kept off
#   power: how much work each swing of a tool does (stone 1, bone 1.5, copper 2, iron 3)
#   tier: what a pick can mine (iron ore needs tier 3: a Copper Pick or better)   bow_power: arrow damage multiplier
ITEMS = {
    "Sharp Rock": {"dmg": 7, "reach": 1.1, "held": "caveman_rock", "throw": 10, "missile": "rock"},
    "Flat Rock": {"dmg": 6, "reach": 1.1, "held": "caveman_rock", "throw": 8, "missile": "rock"},
    "Hard Rock": {"dmg": 8, "reach": 1.1, "held": "caveman_rock", "throw": 12, "missile": "rock"},
    "Long Stick": {}, "Short Stick": {}, "Strong Stick": {}, "Bendy Stick": {},
    # a sharpened stick: held and used like a spear (and throwable), but much weaker
    "Pointy Stick": {"dmg": 8, "reach": 1.9, "held": "caveman_spear", "throw": 10, "missile": "spear"},
    "Vine": {}, "Dry Grass": {}, "Big Leaf": {}, "Spiral Shell": {},
    "Red Fruit": {"food": 16, "heal": 10}, "Red Berry": {"food": 7, "heal": 4},
    "Raw Meat": {"food": 12, "heal": 8, "sick": 0.4}, "Cooked Meat": {"food": 45, "heal": 20, "mend": 35},
    "Small Hide": {}, "Sharp Bone": {}, "Small Bone": {}, "Sharp Tooth": {}, "Tree Resin": {}, "Big Log": {},
    "Club": {"dmg": 14, "reach": 1.4, "held": "caveman_club"},
    "Spiked Club": {"dmg": 24, "reach": 1.4, "held": "caveman_club", "heavy": True},
    "Wooden Spear": {"dmg": 18, "reach": 2.1, "held": "caveman_spear", "throw": 22, "missile": "spear"},
    "Sling": {"boosts": "rock"}, "Atlatl": {"boosts": "spear"},
    "Bone Knife": {"dmg": 12, "reach": 1.1, "held": "caveman_knife", "knife": True},
    "Stone Knife": {"dmg": 10, "reach": 1.1, "held": "caveman_knife", "knife": True},
    "Stone Axe": {"dmg": 15, "reach": 1.3, "held": "caveman_axe", "tool": "chop", "power": 1, "tier": 1},
    "Stone Pick": {"dmg": 11, "reach": 1.3, "held": "caveman_axe", "tool": "mine", "power": 1, "tier": 1},
    "Stone Hammer": {"dmg": 12, "reach": 1.2, "held": "caveman_axe", "tool": "smash", "power": 1, "tier": 1},   # walls and boulders
    "Boomerang": {"dmg": 8, "reach": 1.2, "held": "caveman_boomerang", "throw": 14, "missile": "boomerang"},
    "Torch": {"light": True, "dmg": 4, "reach": 1.2, "held": "caveman", "torch_weapon": True},   # in hand, throw it burning
    "Hide Wrap": {"armor": 0.25, "warmth": 0.25}, "Hide Armor": {"armor": 0.5, "warmth": 0.5},
    "Fur Cloak": {"warmth": 0.7}, "Leaf Hat": {"shade": 0.5},
    # animal drops (names from spreadsheets.ods: Dinosaur Parts, Hide, Bones, Feathers)
    "Claw": {}, "Big Claw": {}, "Scale": {}, "Thick Scale": {}, "Dinosaur Hide": {}, "Big Hide": {}, "Thick Hide": {},
    "Big Bone": {}, "Horn": {}, "Tusk": {}, "Bone Plate": {}, "Giant Tooth": {}, "Long Feather": {}, "Colorful Feather": {},
    # gear made from them ("heavy" weapons crack armoured animals' shells)
    "Bone Club": {"dmg": 20, "reach": 1.4, "held": "caveman_club"},
    "Claw Club": {"dmg": 26, "reach": 1.4, "held": "caveman_club", "heavy": True},
    "Tusk Club": {"dmg": 32, "reach": 1.5, "held": "caveman_club", "heavy": True},
    "Bone Spear": {"dmg": 24, "reach": 2.1, "held": "caveman_spear", "throw": 28, "missile": "spear"},
    "Horn Spear": {"dmg": 28, "reach": 2.1, "held": "caveman_spear", "throw": 34, "missile": "spear"},
    "Tooth Knife": {"dmg": 22, "reach": 1.15, "held": "caveman_knife", "knife": True},
    "Claw Knife": {"dmg": 15, "reach": 1.1, "held": "caveman_knife", "knife": True},
    "Scale Wrap": {"armor": 0.3, "warmth": 0.1}, "Hide Shirt": {"armor": 0.35, "warmth": 0.45},
    "Scale Armor": {"armor": 0.6, "warmth": 0.2}, "Bone Plate Armor": {"armor": 0.65, "warmth": 0.3},
    "Feather Hat": {"stealth": 0.7},
    "Grass Skirt": {"shade": 0.3, "warmth": 0.05},   # breezy: keeps you cooler
    "Campfire": {"place": "campfire"}, "Lean-To": {"place": "lean_to"}, "Wooden Raft": {"place": "wooden_raft"},
    "Wall": {"place": "wall"}, "Spike Pit": {"place": "spike_pit"}, "Grass Hut": {"place": "grass_hut"},
    # survival extras
    "Water Skin": {}, "Full Water Skin": {"drink": 50, "empty": "Water Skin"},
    "Rotten Meat": {"food": 4, "sick": 0.9}, "Smoked Meat": {"food": 35, "heal": 15, "mend": 20},
    "Bola": {"dmg": 3, "reach": 1.1, "held": "caveman_rock", "throw": 3, "missile": "bola"},
    "Tar": {}, "Tar Spear": {"dmg": 18, "reach": 2.1, "held": "caveman_spear", "throw": 20, "missile": "spear", "sticky": True},
    "Bow": {"dmg": 4, "reach": 1.2, "held": "caveman_bow", "bow": True},
    "Arrow": {"throw": 16, "missile": "arrow"}, "Fire Arrow": {"throw": 12, "missile": "arrow", "fire": True},
    # not a real item: the weapon slot for throwing meat (shown while you carry any meat; uses it up)
    "Meat Bait": {"dmg": 3, "reach": 1.1, "held": "caveman_meat", "bait": True},
    "Fang Necklace": {"trophy": "fang"}, "Claw Necklace": {"trophy": "claw"}, "Tusk Charm": {"trophy": "tusk"},
    "Alpha Trophy": {"trophy": "alpha"},
    "Drying Rack": {"place": "drying_rack"}, "Gate": {"place": "gate"}, "Spike Wall": {"place": "spike_wall"}, "Painting Rock": {"place": "paint_rock"},
    "Big Raft": {"place": "big_raft", "sprite": "wooden_raft"},
    # bone upgrades: a regular tool or weapon lashed up with bone - stronger, and tools work faster
    "Bone Axe": {"dmg": 19, "reach": 1.3, "held": "caveman_axe", "tool": "chop", "power": 1.5, "tier": 2},
    "Bone Pick": {"dmg": 14, "reach": 1.3, "held": "caveman_axe", "tool": "mine", "power": 1.5, "tier": 2},
    "Bone Hammer": {"dmg": 16, "reach": 1.2, "held": "caveman_axe", "tool": "smash", "power": 1.5, "tier": 2},
    "Serrated Knife": {"dmg": 16, "reach": 1.1, "held": "caveman_knife", "knife": True},
    "Studded Club": {"dmg": 19, "reach": 1.4, "held": "caveman_club"},
    "Bone-Tipped Spear": {"dmg": 22, "reach": 2.1, "held": "caveman_spear", "throw": 26, "missile": "spear"},
    "Bone Bow": {"dmg": 5, "reach": 1.2, "held": "caveman_bow", "bow": True, "bow_power": 1.35},
    "Bone Boomerang": {"dmg": 10, "reach": 1.2, "held": "caveman_boomerang", "throw": 21, "missile": "boomerang"},
    # metal: ore mined from rocks in volcanic regions, worked at a fire
    "Copper Ore": {}, "Iron Ore": {}, "Hollow Log": {},
    "Smelter": {"place": "smelter"},       # built onto a campfire: metal is worked here
    "Copper Knife": {"dmg": 20, "reach": 1.15, "held": "caveman_knife", "knife": True},
    "Copper Axe": {"dmg": 24, "reach": 1.3, "held": "caveman_axe", "tool": "chop", "power": 2, "tier": 3},
    "Copper Pick": {"dmg": 18, "reach": 1.3, "held": "caveman_axe", "tool": "mine", "power": 2, "tier": 3},
    "Copper Hammer": {"dmg": 20, "reach": 1.2, "held": "caveman_axe", "tool": "smash", "power": 2, "tier": 3},
    "Copper Spear": {"dmg": 30, "reach": 2.2, "held": "caveman_spear", "throw": 34, "missile": "spear"},
    "Copper Mace": {"dmg": 34, "reach": 1.4, "held": "caveman_club", "heavy": True},
    "Copper Arrow": {"throw": 24, "missile": "arrow"},
    "Iron Knife": {"dmg": 26, "reach": 1.2, "held": "caveman_knife", "knife": True},
    "Iron Axe": {"dmg": 30, "reach": 1.3, "held": "caveman_axe", "tool": "chop", "power": 3, "tier": 4},
    "Iron Pick": {"dmg": 24, "reach": 1.3, "held": "caveman_axe", "tool": "mine", "power": 3, "tier": 4},
    "Iron Hammer": {"dmg": 26, "reach": 1.2, "held": "caveman_axe", "tool": "smash", "power": 3, "tier": 4},
    "Iron Spear": {"dmg": 38, "reach": 2.2, "held": "caveman_spear", "throw": 42, "missile": "spear"},
    "Iron Mace": {"dmg": 44, "reach": 1.45, "held": "caveman_club", "heavy": True},
    "Iron Arrow": {"throw": 32, "missile": "arrow"},
    # fishing, eggs, pottery
    "Raw Fish": {"food": 10, "heal": 6, "sick": 0.2}, "Cooked Fish": {"food": 30, "heal": 18, "mend": 15},
    "Fishing Spear": {"dmg": 12, "reach": 2.1, "held": "caveman_spear", "throw": 14, "missile": "spear", "fishing": True},
    "Bone Hook": {},
    "Clay": {}, "Clay Pot": {},
    "Pot of Water": {"drink": 100, "empty": "Clay Pot"},
    "Stew": {"food": 70, "heal": 35, "mend": 45, "empty": "Clay Pot"},
    "Sling Turret": {"place": "sling_turret"},
    # tropical fruit: coconut palms on the beaches, banana trees in the jungle
    "Coconut": {"food": 10, "heal": 5, "empty": "Coconut Shell",        # milk and flesh: food and a good drink
                "dmg": 5, "reach": 1.1, "held": "caveman_rock", "throw": 6, "missile": "coconut"},   # ...or a bonk
    "Coconut Shell": {}, "Coconut Armor": {"armor": 0.4, "warmth": 0.05},
    "Coconut Helmet": {"helmet": 0.12},                                   # worn with any body armour: adds to it
    "Banana": {"food": 14, "heal": 6, "empty": "Banana Peel",
               "dmg": 1, "reach": 1.1, "held": "caveman", "peel_weapon": True,    # in hand, throw throws a peel...
               "throw": 1, "missile": "banana"},                                 # ...or, with no peels, the banana
    # thrown down, beasts slip on it. With no bananas left you can hold the peels themselves and throw them
    "Banana Peel": {"dmg": 1, "reach": 1.1, "held": "caveman", "peel_weapon": True},
    # sea shells. fragile: chance of breaking each time it's used (and thrown ones usually break on landing)
    "Shell Knife": {"dmg": 8, "reach": 1.1, "held": "caveman_knife", "knife": True, "fragile": 0.15},
    "Shell Horn": {"horn": True},                                         # blown from the consumable slot
    "Shell Necklace": {"trophy": "shell", "stealth": 0.85},
}
# dinosaur eggs: one kind per egg-laying species (eat it, or warm it by a campfire to hatch a baby that follows you)
EGG_LAYERS = {"raptor": "Raptor Egg", "galli": "Gallimimus Egg", "para": "Parasaur Egg", "pachy": "Pachy Egg",
              "trike": "Triceratops Egg", "stego": "Stegosaurus Egg", "ankylo": "Ankylosaur Egg", "dilo": "Dilophosaur Egg"}
for _sp, _n in EGG_LAYERS.items():
    ITEMS[_n] = {"food": 25, "heal": 12, "egg": _sp, "sprite": "item_dino_egg"}
# Tarred varieties: a weapon smeared with tar - same as the original, but whatever it hits gets stuck (slowed).
# Made from the weapon + Tar (recipes are generated in load_recipes). The Tar Spear is the tarred Wooden Spear.
TARRABLE = ["Club", "Spiked Club", "Bone Club", "Studded Club", "Claw Club", "Tusk Club", "Copper Mace", "Iron Mace",
            "Bone Spear", "Horn Spear", "Bone-Tipped Spear", "Copper Spear", "Iron Spear",
            "Stone Knife", "Bone Knife", "Serrated Knife", "Claw Knife", "Tooth Knife", "Copper Knife", "Iron Knife"]
for _n in TARRABLE:
    ITEMS["Tarred " + _n] = dict(ITEMS[_n], sticky=True, tar_of=_n)
ITEMS["Tar Arrow"] = {"throw": 16, "missile": "arrow", "sticky": True, "tar_of": "Arrow"}

# Whatever weapon you hold is what you throw. Weapons not made for throwing fly shorter: a spear goes furthest,
# then rocks, knives, axes (and picks and hammers), and clubs the least far.
for _n, _p in ITEMS.items():
    if "dmg" not in _p or "missile" in _p or _p.get("bow") or _p.get("bait"):
        continue
    if _p.get("knife"):
        _p["missile"], _p["throw"] = "knife", round(_p["dmg"] * 0.9)
    elif _p.get("held") == "caveman_axe":
        _p["missile"], _p["throw"] = "axe", _p["dmg"]
    elif _p.get("held") == "caveman_club":
        _p["missile"], _p["throw"] = "club", _p["dmg"]

for _n, _p in ITEMS.items():
    _p.setdefault("sprite", _p.get("place") or "item_" + _n.lower().replace(" ", "_").replace("-", "_"))

FIST = {"dmg": 5, "reach": 1.1, "held": "caveman"}

# Throwing. range in metres, speed in m/s, cooldown in seconds; "boosted" = carrying a Sling (rocks) / Atlatl (spears)
MISSILE = {
    "rock": {"range": 9, "speed": 13, "cooldown": 0.8,
             "boosted": {"range": 15, "speed": 22, "cooldown": 0.45, "dmg": 1.8}, "launcher": "Sling",
             "held": "caveman_rock"},
    "spear": {"range": 10, "speed": 15, "cooldown": 0.9,
              "boosted": {"range": 17, "speed": 24, "cooldown": 0.5, "dmg": 1.6}, "launcher": "Atlatl",
              "held": "caveman_spear"},
}
MISSILE["boomerang"] = {"range": 11, "speed": 12, "cooldown": 0.7, "launcher": None, "held": "caveman_boomerang",
                        "boosted": {"range": 11, "speed": 12, "cooldown": 0.7, "dmg": 1.0}}
LURE_MEAT = ("Raw Meat", "Cooked Meat", "Rotten Meat", "Smoked Meat")          # tossed meat draws predators off you
MISSILE["bola"] = {"range": 12, "speed": 15, "cooldown": 0.8, "launcher": None, "held": "caveman_rock",
                   "boosted": {"range": 12, "speed": 15, "cooldown": 0.8, "dmg": 1.0}}
MISSILE["torch"] = {"range": 8, "speed": 12, "cooldown": 0.7, "launcher": None, "held": "caveman_rock",
                    "boosted": {"range": 8, "speed": 12, "cooldown": 0.7, "dmg": 1.0}}
MISSILE["arrow"] = {"range": 20, "speed": 30, "cooldown": 0.6, "launcher": None, "held": "caveman_bow",
                    "boosted": {"range": 20, "speed": 30, "cooldown": 0.6, "dmg": 1.0}}
MISSILE["coconut"] = {"range": 8, "speed": 13, "cooldown": 0.8, "launcher": None, "held": "caveman_rock",
                      "boosted": {"range": 8, "speed": 13, "cooldown": 0.8, "dmg": 1.0}}
MISSILE["banana"] = {"range": 8, "speed": 12, "cooldown": 0.6, "launcher": None, "held": "caveman_rock",
                     "boosted": {"range": 8, "speed": 12, "cooldown": 0.6, "dmg": 1.0}}
MISSILE["knife"] = {"range": 8, "speed": 15, "cooldown": 0.7, "launcher": None, "held": "caveman_knife",
                    "boosted": {"range": 8, "speed": 15, "cooldown": 0.7, "dmg": 1.0}}
MISSILE["axe"] = {"range": 7, "speed": 13, "cooldown": 0.95, "launcher": None, "held": "caveman_axe",
                  "boosted": {"range": 7, "speed": 13, "cooldown": 0.95, "dmg": 1.0}}
MISSILE["club"] = {"range": 5, "speed": 11, "cooldown": 1.0, "launcher": None, "held": "caveman_club",
                   "boosted": {"range": 5, "speed": 11, "cooldown": 1.0, "dmg": 1.0}}
LURE_FRUIT = ("Red Fruit", "Red Berry", "Banana")          # tossed fruit draws in timid herbivores
ROCK_ORDER = ["Hard Rock", "Sharp Rock", "Flat Rock"]   # which rock gets thrown when you're not holding one


class Recipe:
    def __init__(self, category, result, qty, ingredients, notes, needs=()):
        self.category = category
        self.result = result
        self.qty = qty
        self.ingredients = ingredients     # list of (name, count)
        self.needs = list(needs)           # tool kinds you must carry but don't use up, e.g. "knife"
        self.notes = notes


def has_need(inv, need):
    """Does this inventory hold a tool of that kind (any item flagged need=True, e.g. every knife)?"""
    return any(ITEMS.get(i, {}).get(need) and n > 0 for i, n in inv.items())


def load_recipes():
    recipes = []
    path = os.path.join(DATA, "recipes.csv")
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(line for line in fh if not line.startswith("#")):
            if not row.get("result"):
                continue
            ing, needs = [], []
            for part in row["ingredients"].split(";"):
                part = part.strip()
                if part.startswith("@"):                    # "@knife": needs a knife of any kind, not used up
                    needs.append(part[1:])
                elif part:
                    name, _, cnt = part.partition(":")
                    ing.append((name.strip(), int(cnt or 1)))
            bad = [n for n, _ in ing if n not in ITEMS] + ([row["result"]] if row["result"] not in ITEMS else [])
            if bad:
                print("!! recipes.csv: unknown item(s)", bad, "- skipping", row["result"])
                continue
            recipes.append(Recipe(row["category"], row["result"], int(row.get("qty") or 1), ing, row.get("notes") or "", needs))
    have = {r.result for r in recipes}
    for name in TARRABLE:                                   # one tarred variety per weapon, in their own tab
        if "Tarred " + name not in have:
            recipes.append(Recipe("Tar", "Tarred " + name, 1, [(name, 1), ("Tar", 1)],
                                  "sticky: whatever it hits is slowed for a while"))
    return recipes


def load_names():
    path = os.path.join(DATA, "names.txt")
    with open(path, encoding="utf-8") as fh:
        names = [l.strip() for l in fh if l.strip() and not l.startswith("#")]
    return names or ["Ug"]


def random_name():
    return random.choice(load_names())

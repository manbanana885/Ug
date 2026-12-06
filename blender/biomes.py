# Ug - props for the extra biomes (desert, volcano, tar pits, elephant graveyard) and weather gear.
# exec'd by build_assets.py (shares its helpers).

def build_mammoth_skull():
    root = empty("root")
    bone = colour("old_bone", "#d8ccb0")
    dark = colour("old_bone_d", "#9a8c70")
    sphere("cranium", 0.55, (0, 0, 0.45), bone, root, scale=(1.1, 0.95, 0.85), segs=10, rings=7)
    sphere("brow", 0.35, (0.35, 0, 0.6), bone, root, scale=(0.8, 1.2, 0.7))
    for sy in (0.28, -0.28):
        sphere("socket", 0.12, (0.5, sy, 0.62), M["black"], root, scale=(0.6, 1, 1))
        tp = [Vector((0.55, sy, 0.3)), Vector((1.1, sy * 1.3, 0.15)), Vector((1.7, sy * 1.7, 0.35)), Vector((1.95, sy * 1.2, 0.8))]
        for k in range(3):
            limb("tusk%d" % k, tp[k], tp[k + 1], 0.11 - k * 0.025, 0.08 - k * 0.025, colour("ivory", "#efe6cc"), root, segs=7)
    sphere("jaw", 0.3, (0.25, 0, 0.12), dark, root, scale=(1.3, 1.1, 0.5))
    return root, None


def build_ribcage():
    root = empty("root")
    bone = colour("old_bone", "#d8ccb0")
    limb("spine", (-1.0, 0, 0.75), (1.0, 0, 0.7), 0.08, 0.07, bone, root, segs=6)
    for k in range(7):
        x = -0.85 + k * 0.28
        for sy in (1, -1):
            pts = [Vector((x, 0, 0.72)), Vector((x, sy * 0.45, 0.55)), Vector((x + 0.05, sy * 0.6, 0.2)), Vector((x + 0.1, sy * 0.45, 0.02))]
            for i in range(3):
                limb("rib%d" % i, pts[i], pts[i + 1], 0.045, 0.04, bone, root, segs=5)
    sphere("pelvis", 0.25, (-1.1, 0, 0.5), bone, root, scale=(1, 1.4, 0.7))
    return root, None


def build_bone_pile():
    root = empty("root")
    bone = colour("old_bone", "#d8ccb0")
    for k in range(9):
        a = RNG.uniform(0, 2 * PI)
        r = RNG.uniform(0, 0.4)
        x, y = math.cos(a) * r, math.sin(a) * r
        b = RNG.uniform(0, 2 * PI)
        L = RNG.uniform(0.25, 0.5)
        p0 = Vector((x - math.cos(b) * L / 2, y - math.sin(b) * L / 2, 0.05 + k * 0.012))
        p1 = Vector((x + math.cos(b) * L / 2, y + math.sin(b) * L / 2, 0.05 + k * 0.012))
        limb("b%d" % k, p0, p1, 0.035, 0.035, bone, root, segs=5)
        sphere("k", 0.05, p0, bone, root)
    sphere("skull", 0.13, (0.1, 0.05, 0.12), bone, root, scale=(1.2, 0.9, 0.9))
    sphere("eye", 0.03, (0.22, 0.09, 0.15), M["black"], root)
    return root, None


def build_dead_tree():
    root = empty("root")
    wood = colour("dead_wood", "#8a7a66")
    h = RNG.uniform(2.0, 2.8)
    limb("trunk", (0, 0, -0.1), (0.1, 0, h), 0.2, 0.08, wood, root, segs=7)
    for k in range(4):
        a = RNG.uniform(0, 2 * PI)
        z = h * RNG.uniform(0.45, 0.85)
        p0 = Vector((0.05, 0, z))
        p1 = p0 + Vector((math.cos(a) * 0.8, math.sin(a) * 0.8, 0.5))
        limb("br%d" % k, p0, p1, 0.07, 0.02, wood, root, segs=5)
        limb("tw%d" % k, p1, p1 + Vector((math.cos(a + 0.6) * 0.35, math.sin(a + 0.6) * 0.35, 0.3)), 0.025, 0.008, wood, root, segs=4)
    for k in range(3):
        a = k * 2.1
        limb("root%d" % k, (0, 0, 0.25), (math.cos(a) * 0.45, math.sin(a) * 0.45, 0), 0.08, 0.03, wood, root, segs=5)
    return root, None


def build_desert_shrub():
    root = empty("root")
    for k in range(8):
        a = RNG.uniform(0, 2 * PI)
        tip = Vector((math.cos(a) * 0.35, math.sin(a) * 0.35, RNG.uniform(0.3, 0.55)))
        limb("tw%d" % k, (0, 0, 0), tip, 0.035, 0.008, colour("dry_twig", "#8a6a44"), root, segs=4)
        sphere("lf%d" % k, 0.07, tip, colour("sage", "#8a9a5a"), root, scale=(1, 1, 0.7))
    return root, None


def build_basalt():
    root = empty("root")
    s = RNG.uniform(0.9, 1.15)
    bas = colour("basalt", "#34302e", 0.6)
    rock("main", 0.6 * s, (0, 0, 0.35), bas, root, scale=(1.2, 1.0, 0.95), jag=0.28, subdiv=2)
    rock("shard", 0.3, (0.5, -0.3, 0.2), colour("obsidian", "#18141c", 0.2), root, scale=(0.7, 0.7, 1.4), jag=0.3)
    rock("pebble", 0.18, (-0.55, 0.3, 0.08), bas, root, jag=0.25)
    return root, None


def it_fur_cloak(r):
    fur = colour("bhide", "#8a6038")
    rock("cloak", 0.34, (0, 0, 0.05), fur, r, scale=(1.1, 1.0, 0.18), jag=0.2)
    for k in range(10):
        a = k * 2 * PI / 10
        limb("tuft", (math.cos(a) * 0.3, math.sin(a) * 0.3, 0.05), (math.cos(a) * 0.4, math.sin(a) * 0.4, 0.07), 0.05, 0.01, colour("fur_dark", "#5e3a1c"), r, segs=4)
    limb("tie", (-0.1, 0.32, 0.08), (0.1, 0.32, 0.08), 0.02, 0.02, M["vine"], r, segs=4)


def it_leaf_hat(r):
    for k in range(6):
        a = k * PI / 3
        p = empty("lf%d" % k, (0, 0, 0.12), r, (0, 0.5, a))
        sphere("leaf", 0.16, (0.14, 0, 0), M["leaf_light"] if k % 2 else M["leaf"], p, scale=(1.6, 0.6, 0.08))
    cyl("band", 0.13, 0.08, (0, 0, 0.1), M["vine"], r, segs=10)


def build_wall():
    """A palisade section: sharpened upright logs lashed to two cross-rails (runs along Y, faces +X)."""
    root = empty("root")
    for k in range(5):
        y = -0.68 + k * 0.34
        h = 1.55 + RNG.uniform(-0.12, 0.12)
        limb("post%d" % k, (0, y, -0.05), (0, y, h), 0.16, 0.15, M["bark"], root, segs=7)
        limb("point%d" % k, (0, y, h - 0.02), (0, y, h + 0.28), 0.15, 0.01, M["wood_light"], root, segs=7)
    for z in (0.45, 1.15):
        limb("rail", (0.14, -0.85, z), (0.14, 0.85, z), 0.06, 0.06, M["wood_dark"], root, segs=6)
        for k in range(5):
            y = -0.68 + k * 0.34
            limb("lash", (0.1, y - 0.06, z), (0.1, y + 0.06, z), 0.07, 0.07, M["vine"], root, segs=5)
    for sy in (-0.6, 0.6):                                    # props holding it up behind
        limb("brace", (-0.05, sy, 1.0), (-0.75, sy, -0.05), 0.06, 0.05, M["wood_dark"], root, segs=5)
    return root, None


def build_spike_pit():
    """A dark square pit bristling with sharpened stakes, half hidden under leaves."""
    root = empty("root")
    box("hole", (1.5, 1.5, 0.04), (0, 0, 0.0), colour("pit_dark", "#1c140e"), root)
    for sx, sy, w, d in ((0.82, 0, 0.18, 1.8), (-0.82, 0, 0.18, 1.8), (0, 0.82, 1.8, 0.18), (0, -0.82, 1.8, 0.18)):
        box("rim", (w, d, 0.1), (sx, sy, 0.03), colour("pit_dirt", "#6a5034"), root)
    for i in range(3):
        for j in range(3):
            x, y = (i - 1) * 0.42 + RNG.uniform(-0.05, 0.05), (j - 1) * 0.42 + RNG.uniform(-0.05, 0.05)
            tip = Vector((x + RNG.uniform(-0.08, 0.08), y + RNG.uniform(-0.08, 0.08), 0.55 + RNG.uniform(-0.05, 0.08)))
            limb("stake", (x, y, -0.1), tip, 0.05, 0.004, M["wood_light"], root, segs=5)
    for k in range(6):
        box("cover%d" % k, (0.4, 0.25, 0.02), (RNG.uniform(-0.6, 0.6), RNG.uniform(-0.6, 0.6), 0.1),
            M["leaf"] if k % 2 else M["leaf_dark"], root, (RNG.uniform(-0.2, 0.2), RNG.uniform(-0.2, 0.2), RNG.uniform(0, 3)))
    return root, None


def build_grass_hut():
    """A round hut: woven grass walls on a ring of posts, a shaggy conical thatch roof, a dark doorway."""
    root = empty("root")
    straw = M["grass_dry"]
    straw2 = colour("straw_dark", "#a8904a")
    cyl("walls", 1.25, 1.3, (0, 0, 0.62), straw2, root, r2=1.18, segs=14)
    for k in range(14):                                   # vertical bundles so the walls read as woven grass
        a = k * 2 * PI / 14
        limb("bundle%d" % k, (math.cos(a) * 1.26, math.sin(a) * 1.26, 0.0), (math.cos(a) * 1.2, math.sin(a) * 1.2, 1.3),
             0.07, 0.06, straw if k % 2 else straw2, root, segs=4)
    box("door", (0.12, 0.62, 1.0), (1.2, 0, 0.5), colour("pit_dark", "#1c140e"), root)
    limb("lintel", (1.27, -0.36, 1.02), (1.27, 0.36, 1.02), 0.05, 0.05, M["wood"], root, segs=5)
    cyl("roof", 1.75, 1.5, (0, 0, 2.0), straw, root, r2=0.08, segs=14)
    for k in range(20):                                   # shaggy fringe hanging off the eaves
        a = k * 2 * PI / 20 + 0.15
        limb("fringe%d" % k, (math.cos(a) * 1.62, math.sin(a) * 1.62, 1.32),
             (math.cos(a) * 1.72, math.sin(a) * 1.72, 1.1), 0.09, 0.02, straw2 if k % 2 else straw, root, segs=4)
    limb("topknot", (0, 0, 2.7), (0, 0.05, 3.05), 0.1, 0.02, straw2, root, segs=5)
    for z in (1.6, 2.15):                                 # vine bands round the thatch
        cyl("band", 1.75 - (z - 1.25) * 1.13 + 0.03, 0.06, (0, 0, z), M["vine"], root, segs=14)
    return root, None


ASSETS["grass_hut"] = (build_grass_hut, {"idle": 1}, (256, 272), 1.2)
ASSETS["spike_pit"] = (build_spike_pit, {"idle": 1}, (160, 128), 0.2)
ASSETS["wall"] = (build_wall, {"idle": 1}, (176, 208), 0.9)
ASSETS["mammoth_skull"] = (build_mammoth_skull, {"idle": 1}, (208, 160), 0.5)
ASSETS["ribcage"] = (build_ribcage, {"idle": 1}, (192, 144), 0.4)
ASSETS["bone_pile"] = (build_bone_pile, {"idle": 1}, (96, 80), 0.1)
ASSETS["dead_tree_0"] = (build_dead_tree, {"idle": 1}, (192, 224), 1.3)
ASSETS["dead_tree_1"] = (build_dead_tree, {"idle": 1}, (192, 224), 1.3)
ASSETS["desert_shrub"] = (build_desert_shrub, {"idle": 1}, (80, 72), 0.2)
ASSETS["basalt_0"] = (build_basalt, {"idle": 1}, (176, 144), 0.4)
ASSETS["basalt_1"] = (build_basalt, {"idle": 1}, (176, 144), 0.4)
for _it in ("fur_cloak", "leaf_hat"):
    ASSETS["item_" + _it] = (item_builder(globals()["it_" + _it]), {"idle": 1}, (128, 128), 0.08, 2)


# ---------------------------------------------------------------- evergreen forest
def build_pine():
    """A tall conifer: a straight trunk under stacked, drooping low-poly cone tiers."""
    root = empty("root")
    h = RNG.uniform(4.4, 5.2)
    needles = [colour("pine_dark", "#2e5a3a", 0.85), colour("pine", "#3c6e44", 0.85), colour("pine_light", "#4e8250", 0.85)]
    limb("ptrunk", (0, 0, -0.1), (0, 0, h * 0.75), 0.22, 0.1, M["bark"], root, segs=7)
    for k in range(3):
        a = k * 2 * PI / 3 + 0.3
        limb("proot%d" % k, (0, 0, 0.3), (math.cos(a) * 0.4, math.sin(a) * 0.4, 0.0), 0.1, 0.04, M["bark"], root, segs=5)
    tiers = 6
    for k in range(tiers):
        t = k / (tiers - 1)
        z0 = 1.15 + t * (h - 1.7)
        r = 1.0 * (1 - t * 0.75) * RNG.uniform(0.92, 1.08)
        depth = 1.1 - t * 0.35
        cyl("tier%d" % k, r, depth, (RNG.uniform(-0.04, 0.04), RNG.uniform(-0.04, 0.04), z0 + depth / 2), needles[k % 3], root,
            rot=(0, 0, RNG.uniform(0, PI)), segs=7, r2=0.06)
    cyl("ptop", 0.25, 0.6, (0, 0, h + 0.15), needles[2], root, segs=6, r2=0.01)
    return root, None


ASSETS["pine_0"] = (build_pine, {"idle": 1}, (240, 416), 3.0)
ASSETS["pine_1"] = (build_pine, {"idle": 1}, (240, 416), 3.0)

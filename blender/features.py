# Ug - art for the newer mechanics (exec'd by build_assets.py after metals.py):
# cave bats, dino nests, the sling turret, the spirit totem, and icons for fish, eggs, clay and pottery.

mat("clay", "#b0643e", 0.85)
mat("clay_fired", "#c4744a", 0.7)
mat("clay_dark", "#7a3e24", 0.8)
mat("fish", "#7c98a8", 0.35)
mat("fish_belly", "#d8dccc", 0.4)
mat("fish_cooked", "#b8743a", 0.6)
mat("egg", "#e8dcc0", 0.5)
mat("egg_spot", "#8a6a48", 0.6)
mat("twig", "#6a4a2c", 0.9)
mat("water_c", "#4aa0d8", 0.05)
mat("stew", "#7a4a26", 0.3)


# ---------------------------------------------------------------- cave bat (flies like the pteranodon)
def build_bat():
    root = empty("root")
    body = empty("body", (0, 0, 0), root)
    fur = colour("bat_fur", "#4a3a34", 0.9)
    wing = colour("bat_wing", "#2e2422", 0.7)
    sphere("body", 0.13, (0, 0, 0), fur, body, scale=(1.3, 0.85, 0.8))
    hd = empty("head", (0.16, 0, 0.03), body)
    sphere("skull", 0.08, (0, 0, 0), fur, hd, scale=(1.1, 1, 0.95))
    limb("snout", (0.05, 0, -0.01), (0.12, 0, -0.02), 0.035, 0.02, colour("bat_snout", "#6a4a44", 0.8), hd, segs=5)
    for sy in (1, -1):
        limb("ear", (0.0, sy * 0.04, 0.05), (-0.01, sy * 0.08, 0.16), 0.035, 0.005, fur, hd, segs=4)
        sphere("eye", 0.016, (0.07, sy * 0.035, 0.03), M["eye_yellow"], hd)
    wings = []
    for sy in (1, -1):
        sh = empty("wing", (0.02, sy * 0.1, 0.02), body)
        for k in range(3):                                   # scalloped membrane between finger bones
            span0 = k * 0.17
            box("memb%d" % k, (0.24 - k * 0.05, 0.18, 0.012), (-0.05 + k * 0.02, sy * (span0 + 0.09), 0), wing, sh)
            limb("finger%d" % k, (0.02, sy * span0, 0.01), (-0.12 + k * 0.05, sy * (span0 + 0.18), 0.01), 0.012, 0.005,
                 fur, sh, segs=3)
        wings.append((sh, sy))
    for sy in (0.04, -0.04):
        limb("foot", (-0.12, sy, -0.04), (-0.2, sy, -0.06), 0.015, 0.01, fur, body, segs=3)

    def pose(anim, t):
        body.rotation_euler = (0, 0, 0)
        hd.rotation_euler = (0, 0, 0)
        for sh, sy in wings:
            sh.rotation_euler = (0, 0, 0)
        if anim == "walk":                                    # fast, fluttering flaps
            a = 0.9 * math.sin(2 * PI * t)
            for sh, sy in wings:
                sh.rotation_euler.x = -a * sy
        elif anim == "attack":
            q = min(2, int(t * 3 + 0.01))
            body.rotation_euler.y = [0.3, 0.6, 0.2][q]
            hd.rotation_euler.y = [0.0, 0.4, 0.1][q]
            for sh, sy in wings:
                sh.rotation_euler.x = sy * [-0.8, 0.5, -0.3][q]
        else:
            for sh, sy in wings:
                sh.rotation_euler.x = -0.4 * sy
    return root, pose


_rx = int((max(1.0, 1.4) * 1.15 * PPU + 40)) // 8 * 8
_ry = int(((0.4 * 0.75 + 1.0 * 0.62) * 1.15 * PPU + 48)) // 8 * 8
ASSETS["animal_bat"] = (lambda: build_bat()[:2], CHAR_ANIMS, (_rx, _ry), 0.0)


# ---------------------------------------------------------------- dino nest: a ring of twigs and mud with speckled eggs
def build_nest():
    root = empty("root")
    rock("mound", 0.62, (0, 0, 0.0), colour("nest_mud", "#6e5a40", 0.95), root, scale=(1.1, 1.0, 0.22), jag=0.12)
    for k in range(22):
        a = k * 2 * PI / 22 + RNG.uniform(-0.1, 0.1)
        r0, r1 = 0.5, 0.72
        z = 0.13 + RNG.uniform(-0.03, 0.04)
        limb("twig%d" % k, (math.cos(a) * r0, math.sin(a) * r0, z),
             (math.cos(a + 0.5) * r1, math.sin(a + 0.5) * r1, z + RNG.uniform(-0.04, 0.06)), 0.03, 0.02,
             M["twig"] if k % 3 else M["grass_dry"], root, segs=4)
    cyl("hollow", 0.42, 0.04, (0, 0, 0.12), colour("nest_in", "#4e3e2a", 0.95), root, segs=12)
    eggs = []
    for k, (x, y) in enumerate(((0.0, 0.0), (0.18, 0.12), (-0.15, 0.14), (0.05, -0.19))):
        e = sphere("egg%d" % k, 0.14, (x, y, 0.25), M["egg"], root, scale=(0.85, 0.85, 1.15), segs=10, rings=8, smooth=True)
        e.rotation_euler = (RNG.uniform(-0.3, 0.3), RNG.uniform(-0.3, 0.3), 0)
        for s in range(3):
            a = RNG.uniform(0, 2 * PI)
            sp_ = sphere("spot", 0.025, (x + math.cos(a) * 0.1, y + math.sin(a) * 0.1, 0.27 + RNG.uniform(-0.05, 0.08)),
                         M["egg_spot"], root, scale=(1, 1, 0.5))
            eggs.append(sp_)
        eggs.append(e)

    def pose(anim, t):
        for e in eggs:
            e.hide_render = anim == "empty"
    return root, pose


ASSETS["nest"] = (build_nest, {"full": 1, "empty": 1}, (160, 128), 0.2)


# ---------------------------------------------------------------- sling turret: a lashed frame with a bendy throwing arm
def build_sling_turret():
    root = empty("root")
    for sx, sy in ((0.45, 0.45), (0.45, -0.45), (-0.45, 0.45), (-0.45, -0.45)):
        limb("leg", (sx, sy, 0.0), (sx * 0.35, sy * 0.35, 1.0), 0.06, 0.05, M["wood"], root, segs=6)
    for z in (0.35, 0.9):
        rr = 0.45 - z * 0.33
        for a in range(4):
            x0, y0 = math.cos(a * PI / 2 + PI / 4) * rr * 1.414, math.sin(a * PI / 2 + PI / 4) * rr * 1.414
            x1, y1 = math.cos((a + 1) * PI / 2 + PI / 4) * rr * 1.414, math.sin((a + 1) * PI / 2 + PI / 4) * rr * 1.414
            limb("rail", (x0, y0, z), (x1, y1, z), 0.035, 0.035, M["wood_dark"], root, segs=5)
    for sy in (0.16, -0.16):
        cyl("lash", 0.07, 0.08, (0, sy, 1.02), M["vine"], root, (PI / 2, 0, 0), segs=8)
    pivot = empty("pivot", (0, 0, 1.05), root)
    limb("arm", (-0.15, 0, 0), (0.95, 0, 0), 0.05, 0.035, M["wood_light"], pivot, segs=6)
    cyl("axle", 0.05, 0.4, (0, 0, 0), M["wood_dark"], pivot, (PI / 2, 0, 0), segs=8)
    pouch = rock("pouch", 0.13, (1.0, 0, 0.0), M["hide"], pivot, scale=(1.2, 1.2, 0.6), jag=0.15)
    stone = rock("stone", 0.09, (1.0, 0, 0.07), M["stone_dark"], pivot, jag=0.2)
    limb("counter", (-0.15, 0, 0), (-0.25, 0, -0.35), 0.03, 0.03, M["vine"], pivot, segs=4)
    rock("weight", 0.17, (-0.25, 0, -0.45), M["stone"], pivot, jag=0.2)
    pile = []
    for k in range(5):                                        # a pile of ammo at its feet
        pile.append(rock("ammo%d" % k, 0.09, (-0.2 + RNG.uniform(-0.12, 0.12), 0.5 + RNG.uniform(-0.1, 0.1), 0.07),
                         M["stone_dark"] if k % 2 else M["stone"], root, jag=0.25))

    def pose(anim, t):
        if anim == "shoot":
            q = min(2, int(t * 3 + 0.01))
            pivot.rotation_euler = (0, [0.3, -1.1, -0.6][q], 0)
            stone.hide_render = q > 0
        else:
            pivot.rotation_euler = (0, 0.35, 0)              # cocked back, a stone in the pouch
            stone.hide_render = False
    return root, pose


ASSETS["sling_turret"] = (build_sling_turret, {"idle": 1, "shoot": 3}, (176, 224), 0.8)


# ---------------------------------------------------------------- spirit totem: the island shaman's pole
def build_spirit_totem():
    root = empty("root")
    wood = colour("spirit_wood", "#5a4a3a", 0.85)
    paint = colour("spirit_paint", "#e8e0c8", 0.8)
    blue = colour("spirit_blue", "#3a7ad0", 0.6)
    rock("base", 0.45, (0, 0, 0.1), M["stone_dark"], root, scale=(1, 1, 0.45), jag=0.2)
    cyl("pole", 0.17, 2.4, (0, 0, 1.3), wood, root, segs=9, r2=0.13)
    for k, z in enumerate((0.8, 1.45, 2.1)):
        cyl("ring%d" % k, 0.19 - k * 0.015, 0.06, (0, 0, z), paint if k % 2 else blue, root, segs=9)
        for sy in (0.06, -0.06):
            sphere("eye", 0.035, (0.16 - k * 0.01, sy, z + 0.15), paint, root, scale=(0.5, 1, 1))
    # an antlered skull crowning it, with feathers and dangling bones
    sphere("skull", 0.2, (0.03, 0, 2.62), M["bone"], root, scale=(1.2, 0.9, 0.85))
    for sy in (0.07, -0.07):
        sphere("sock", 0.045, (0.2, sy, 2.66), M["black"], root)
    for sy in (1, -1):
        limb("antler", (0, sy * 0.12, 2.72), (-0.05, sy * 0.45, 3.1), 0.035, 0.02, M["bone"], root, segs=4)
        limb("tine", (-0.03, sy * 0.3, 2.92), (0.12, sy * 0.4, 3.1), 0.02, 0.01, M["bone"], root, segs=3)
    for k in range(5):
        a = k * 2 * PI / 5
        limb("string%d" % k, (math.cos(a) * 0.16, math.sin(a) * 0.16, 2.3),
             (math.cos(a) * 0.22, math.sin(a) * 0.22, 1.95), 0.008, 0.008, M["vine"], root, segs=3)
        (sphere if k % 2 else limb)(*(("bead%d" % k, 0.045, (math.cos(a) * 0.22, math.sin(a) * 0.22, 1.92), blue, root)
                                      if k % 2 else
                                      ("fth%d" % k, (math.cos(a) * 0.22, math.sin(a) * 0.22, 1.95),
                                       (math.cos(a) * 0.3, math.sin(a) * 0.3, 1.7), 0.03, 0.008,
                                       colour("spirit_feather", "#c04a2a"), root)))
    return root, None


ASSETS["spirit_totem"] = (build_spirit_totem, {"idle": 1}, (128, 288), 1.4)


# ---------------------------------------------------------------- icons
def fish_body(r, m, belly):
    sphere("fbody", 0.13, (0, 0, 0.08), m, r, scale=(1.9, 0.55, 0.75), segs=10, smooth=True)
    sphere("fbelly", 0.1, (0.02, 0, 0.05), belly, r, scale=(1.9, 0.5, 0.5))
    limb("ftail", (-0.22, 0, 0.08), (-0.36, 0, 0.08), 0.05, 0.11, m, r, segs=4)
    for sy in (0.05, -0.05):
        sphere("feye", 0.02, (0.17, sy, 0.11), M["black"], r)
    limb("fin", (0.02, 0, 0.16), (-0.08, 0, 0.21), 0.04, 0.01, m, r, segs=3)


def it_raw_fish(r): fish_body(r, M["fish"], M["fish_belly"])
def it_cooked_fish(r): fish_body(r, M["fish_cooked"], M["meat_cooked"])


def it_fishing_spear(r):
    limb("shaft", (-0.42, 0, 0.04), (0.3, 0, 0.04), 0.025, 0.022, M["wood"], r, segs=6)
    for sy in (-0.05, 0.0, 0.05):                             # three barbed bone prongs
        limb("prong", (0.28, 0, 0.04), (0.45, sy, 0.04), 0.018, 0.004, M["bone"], r, segs=4)
        limb("barb", (0.4, sy, 0.04), (0.37, sy + (0.025 if sy >= 0 else -0.025), 0.04), 0.008, 0.003, M["bone"], r, segs=3)
    limb("wrap", (0.22, 0, 0.04), (0.3, 0, 0.04), 0.035, 0.035, M["vine"], r, segs=6)


def it_bone_hook(r):
    pts = [(0.0, 0.12), (0.0, -0.04), (0.04, -0.1), (0.1, -0.08), (0.11, -0.02)]
    for k in range(len(pts) - 1):
        limb("hook%d" % k, (pts[k][0], pts[k][1], 0.04), (pts[k + 1][0], pts[k + 1][1], 0.04), 0.018, 0.015,
             M["bone"], r, segs=4)
    limb("barb", (0.11, -0.02, 0.04), (0.08, 0.0, 0.04), 0.012, 0.004, M["bone"], r, segs=3)
    for k in range(6):                                        # a coil of vine line
        a = k * PI / 3
        limb("line%d" % k, (-0.12 + math.cos(a) * 0.09, 0.08 + math.sin(a) * 0.09, 0.03),
             (-0.12 + math.cos(a + PI / 3) * 0.09, 0.08 + math.sin(a + PI / 3) * 0.09, 0.03), 0.012, 0.012, M["vine"], r,
             segs=3)
    limb("tie", (0.0, 0.12, 0.04), (-0.05, 0.13, 0.035), 0.012, 0.012, M["vine"], r, segs=3)


def it_dino_egg(r):
    sphere("egg", 0.15, (0, 0, 0.17), M["egg"], r, scale=(0.85, 0.85, 1.15), segs=12, rings=8, smooth=True)
    for k in range(7):
        a, z = RNG.uniform(0, 2 * PI), RNG.uniform(0.1, 0.28)
        sphere("spot%d" % k, 0.025, (math.cos(a) * 0.12, math.sin(a) * 0.12, z), M["egg_spot"], r, scale=(1, 1, 0.5))


def it_clay(r):
    rock("clay", 0.16, (0, 0, 0.08), M["clay"], r, scale=(1.2, 1, 0.6), jag=0.1)
    rock("clay2", 0.09, (0.14, 0.08, 0.05), M["clay_dark"], r, scale=(1, 1, 0.6), jag=0.1)


def pot(r, fill=None):
    sphere("belly", 0.17, (0, 0, 0.17), M["clay_fired"], r, scale=(1, 1, 0.9), segs=12, smooth=True)
    cyl("neck", 0.1, 0.1, (0, 0, 0.33), M["clay_fired"], r, segs=12)
    cyl("lip", 0.12, 0.03, (0, 0, 0.38), M["clay_dark"], r, segs=12)
    cyl("band", 0.172, 0.03, (0, 0, 0.2), M["clay_dark"], r, segs=12)
    if fill is not None:
        cyl("fill", 0.095, 0.02, (0, 0, 0.385), fill, r, segs=12)
    else:
        cyl("hole", 0.085, 0.02, (0, 0, 0.385), colour("soot", "#141010", 0.9), r, segs=12)


def it_clay_pot(r): pot(r)
def it_pot_of_water(r): pot(r, M["water_c"])


def it_stew(r):
    pot(r, M["stew"])
    for k in range(3):
        sphere("chunk%d" % k, 0.03, (math.cos(k * 2.1) * 0.05, math.sin(k * 2.1) * 0.05, 0.4),
               M["meat_cooked"] if k != 1 else M["berry"], r)


for _it in ("raw_fish", "cooked_fish", "fishing_spear", "bone_hook", "dino_egg", "clay", "clay_pot", "pot_of_water", "stew"):
    ASSETS["item_" + _it] = (item_builder(globals()["it_" + _it]), {"idle": 1}, (128, 128), 0.08, 2)

# Ug - ore rocks, bone-upgraded gear, and copper / iron tools and weapons (exec'd by build_assets.py).

mat("copper", "#c4703c", 0.35, metal=0.85)
mat("copper_ore_vein", "#d07a3a", 0.4, metal=0.6)
mat("patina", "#4fa58c", 0.6)
mat("iron", "#7a7e86", 0.32, metal=0.9)
mat("iron_ore_vein", "#8a3c22", 0.7)
mat("rust", "#a4562c", 0.8)


# ---------------------------------------------------------------- ore rocks (volcanic regions)
def ore_rock(vein, vein2, base_col="#3e3936"):
    root = empty("root")
    s = RNG.uniform(0.9, 1.1)
    base = colour("ore_rock_" + base_col, base_col, 0.7)
    rock("main", 0.6 * s, (0, 0, 0.35), base, root, scale=(1.2, 1.05, 0.9), jag=0.24, subdiv=2)
    rock("side", 0.32 * s, (0.5, -0.35, 0.16), base, root, jag=0.25)
    for k in range(9):                                   # glinting lumps of ore poking out of the rock
        a = RNG.uniform(0, 2 * PI)
        z = RNG.uniform(0.2, 0.75)
        rr = 0.62 * s * math.sqrt(max(0.05, 1 - ((z - 0.35) / 0.6) ** 2))
        rock("vein%d" % k, RNG.uniform(0.09, 0.15), (math.cos(a) * rr * 1.1, math.sin(a) * rr, z),
             vein if k % 3 else vein2, root, jag=0.3)
    rock("nugget", 0.12, (-0.6, 0.3, 0.07), vein, root, jag=0.3)
    return root, None


def build_copper_ore(): return ore_rock(M["copper_ore_vein"], M["patina"])
def build_iron_ore(): return ore_rock(M["iron_ore_vein"], M["rust"], "#35302e")


ASSETS["copper_ore"] = (build_copper_ore, {"idle": 1}, (176, 144), 0.4)
ASSETS["iron_ore"] = (build_iron_ore, {"idle": 1}, (176, 144), 0.4)


# ---------------------------------------------------------------- icons: ore
def it_copper_ore(r):
    for k, (x, y) in enumerate(((-0.08, 0), (0.1, 0.05), (0.02, -0.1))):
        rock("cu%d" % k, 0.1, (x, y, 0.08), M["copper"] if k != 2 else M["patina"], r, jag=0.3)


def it_iron_ore(r):
    for k, (x, y) in enumerate(((-0.08, 0), (0.1, 0.05), (0.02, -0.1))):
        rock("fe%d" % k, 0.1, (x, y, 0.08), M["iron_ore_vein"] if k != 1 else M["rust"], r, jag=0.3)


# ---------------------------------------------------------------- icons: generic tool shapes with a given head
def g_axe(r, head, shaft=None, bone_wrap=False):
    limb("shaft", (-0.32, 0, 0.05), (0.26, 0, 0.05), 0.03, 0.03, shaft or M["wood"], r, segs=6)
    box("head", (0.14, 0.05, 0.22), (0.28, 0, 0.13), head, r, (0, 0.15, 0))
    box("edge", (0.03, 0.03, 0.26), (0.34, 0, 0.13), head, r, (0, 0.15, 0))
    limb("wrap", (0.18, 0, 0.05), (0.3, 0, 0.05), 0.045, 0.045, M["bone"] if bone_wrap else M["vine"], r, segs=6)


def g_pick(r, head, shaft=None, bone_wrap=False):
    limb("shaft", (-0.32, 0, 0.05), (0.26, 0, 0.05), 0.03, 0.03, shaft or M["wood"], r, segs=6)
    limb("pa", (0.27, 0, 0.06), (0.24, 0.3, 0.06), 0.05, 0.008, head, r, segs=5)
    limb("pb", (0.27, 0, 0.06), (0.24, -0.26, 0.06), 0.05, 0.012, head, r, segs=5)
    limb("wrap", (0.18, 0, 0.05), (0.3, 0, 0.05), 0.045, 0.045, M["bone"] if bone_wrap else M["vine"], r, segs=6)


def g_hammer(r, head, shaft=None, bone_wrap=False):
    limb("shaft", (-0.3, 0, 0.05), (0.25, 0, 0.05), 0.03, 0.03, shaft or M["wood"], r, segs=6)
    box("head", (0.14, 0.3, 0.14), (0.3, 0, 0.08), head, r)
    limb("wrap", (0.18, 0, 0.05), (0.3, 0, 0.05), 0.045, 0.045, M["bone"] if bone_wrap else M["vine"], r, segs=6)


def g_knife(r, blade, handle=None):
    limb("h", (-0.2, 0, 0.04), (-0.04, 0, 0.04), 0.03, 0.03, handle or M["wood"], r, segs=6)
    limb("b", (-0.05, 0, 0.04), (0.26, 0, 0.04), 0.055, 0.004, blade, r, segs=5)
    limb("g", (-0.05, -0.06, 0.04), (-0.05, 0.06, 0.04), 0.02, 0.02, blade, r, segs=4)


def g_mace(r, head):
    limb("shaft", (-0.32, 0, 0.06), (0.22, 0, 0.06), 0.03, 0.04, M["wood_dark"], r, segs=6)
    sphere("ball", 0.1, (0.3, 0, 0.08), head, r)
    for k in range(6):
        a = k * PI / 3
        limb("fl%d" % k, (0.3, 0, 0.08), (0.3, math.cos(a) * 0.15, 0.08 + math.sin(a) * 0.15), 0.035, 0.01, head, r, segs=4)


def g_arrow(r, head):
    limb("ashaft", (-0.38, 0, 0.03), (0.3, 0, 0.03), 0.012, 0.012, M["wood_light"], r, segs=4)
    limb("ahead", (0.3, 0, 0.03), (0.43, 0, 0.03), 0.035, 0.003, head, r, segs=4)
    for sy in (0.03, -0.03):
        limb("fletch", (-0.36, 0, 0.03), (-0.26, sy, 0.03), 0.02, 0.005, M["white"], r, segs=3)


# ---------------------------------------------------------------- icons: bone-upgraded gear
def it_bone_axe(r): g_axe(r, M["flint"], M["bone"], True)
def it_bone_pick(r): g_pick(r, M["flint"], M["bone"], True)
def it_bone_hammer(r): g_hammer(r, M["stone_dark"], M["bone"], True)
def it_serrated_knife(r):
    g_knife(r, M["flint"], M["bone"])
    for k in range(4):
        limb("tooth%d" % k, (0.0 + k * 0.06, 0.03, 0.04), (0.02 + k * 0.06, 0.07, 0.04), 0.015, 0.002, M["bone"], r, segs=3)


def it_studded_club(r):
    p = empty("p", (-0.35, 0, 0.09), r)
    prop_club(p)
    for k in range(6):
        a = k * 2 * PI / 6
        sphere("stud%d" % k, 0.035, (0.62 + 0.06 * (k % 2), math.cos(a) * 0.09, math.sin(a) * 0.09), M["bone"], p)


def it_bone_tipped_spear(r): spear_with(r, M["bone"], 0.32, 0.065)


def it_bone_bow(r):
    pts = [Vector((-0.17 * (z / 0.5) ** 2 + 0.05, z, 0.04)) for z in (-0.5, -0.33, -0.16, 0.0, 0.16, 0.33, 0.5)]
    for i in range(6):
        limb("bl%d" % i, pts[i], pts[i + 1], 0.028, 0.026, M["wood_dark"], r, segs=5)
    for z in (-0.25, 0.25):                                # bone strips lashed along the limbs
        limb("bs", (0.035 - 0.17 * (z / 0.5) ** 2 + 0.02, z - 0.12, 0.06), (0.035 - 0.17 * (z / 0.5) ** 2 + 0.02, z + 0.12, 0.06),
             0.022, 0.022, M["bone"], r, segs=4)
    limb("str", (pts[0].x, -0.5, 0.04), (pts[-1].x, 0.5, 0.04), 0.006, 0.006, M["white"], r, segs=3)


def it_bone_boomerang(r):
    for k, a in enumerate((0.5, -0.5)):
        p = empty("arm%d" % k, (0, 0, 0.03), r, (0, 0, a))
        box("blade", (0.36, 0.08, 0.03), (0.18, 0, 0), M["bone"], p)
        box("stripe", (0.1, 0.082, 0.032), (0.26, 0, 0), M["wood_dark"], p)
    sphere("elbow", 0.05, (0, 0, 0.03), M["bone"], r, scale=(1, 1, 0.5))


# ---------------------------------------------------------------- icons: copper and iron
def it_copper_knife(r): g_knife(r, M["copper"])
def it_copper_axe(r): g_axe(r, M["copper"])
def it_copper_pick(r): g_pick(r, M["copper"])
def it_copper_hammer(r): g_hammer(r, M["copper"])
def it_copper_spear(r): spear_with(r, M["copper"], 0.32, 0.065)
def it_copper_mace(r): g_mace(r, M["copper"])
def it_copper_arrow(r): g_arrow(r, M["copper"])
def it_iron_knife(r): g_knife(r, M["iron"])
def it_iron_axe(r): g_axe(r, M["iron"])
def it_iron_pick(r): g_pick(r, M["iron"])
def it_iron_hammer(r): g_hammer(r, M["iron"])
def it_iron_spear(r): spear_with(r, M["iron"], 0.36, 0.07)
def it_iron_mace(r): g_mace(r, M["iron"])
def it_iron_arrow(r): g_arrow(r, M["iron"])


METAL_ITEMS = ["copper_ore", "iron_ore", "bone_axe", "bone_pick", "bone_hammer", "serrated_knife", "studded_club",
               "bone_tipped_spear", "bone_bow", "bone_boomerang",
               "copper_knife", "copper_axe", "copper_pick", "copper_hammer", "copper_spear", "copper_mace", "copper_arrow",
               "iron_knife", "iron_axe", "iron_pick", "iron_hammer", "iron_spear", "iron_mace", "iron_arrow"]
for _it in METAL_ITEMS:
    ASSETS["item_" + _it] = (item_builder(globals()["it_" + _it]), {"idle": 1}, (128, 128), 0.08, 2)


# ---------------------------------------------------------------- smelter: a rock chimney stack built onto a campfire
def build_smelter():
    """A squat rock furnace over the fire with a glowing mouth, a tapering chimney of stacked stones,
    and the hollow log on top as the flue (the mouth faces +X)."""
    root = empty("root")
    stones = [M["stone"], M["stone_dark"], M["stone_light"]]
    for ring in range(9):                                       # stacked stone courses, tapering upward
        z = 0.1 + ring * 0.2
        rr = 0.62 - ring * 0.045
        n = max(7, 12 - ring)
        for k in range(n):
            a = k * 2 * PI / n + (ring % 2) * PI / n
            if ring < 2 and abs(math.atan2(math.sin(a), math.cos(a))) < 0.55:
                continue                                        # the fire mouth at the front
            rock("st%d_%d" % (ring, k), 0.15 - ring * 0.006, (math.cos(a) * rr, math.sin(a) * rr, z),
                 stones[(ring + k) % 3], root, scale=(1.0, 1.25, 0.75), jag=0.2)
    cyl("core", 0.5, 1.7, (0, 0, 0.9), colour("smelter_core", "#4a4440", 0.9), root, r2=0.3, segs=10)
    # the hollow log flue
    limb("flue", (0, 0, 1.75), (0, 0, 2.35), 0.24, 0.22, M["bark"], root, segs=9)
    cyl("flue_hole", 0.17, 0.03, (0, 0, 2.36), colour("soot", "#141010", 0.9), root, segs=9)
    for z in (1.85, 2.2):
        cyl("band", 0.255, 0.05, (0, 0, z), M["vine"], root, segs=9)
    # glowing mouth and flames inside
    box("mouth", (0.08, 0.5, 0.36), (0.5, 0, 0.2), M["ember"], root)
    flames = []
    for k in range(3):
        f = limb("sflame%d" % k, (0.52, -0.14 + k * 0.14, 0.06), (0.56, -0.14 + k * 0.14, 0.36), 0.08, 0.01,
                 M["flame_o"] if k != 1 else M["flame_y"], root, segs=5)
        flames.append(f)
    for k in range(3):
        rock("coal%d" % k, 0.06, (0.62, -0.15 + k * 0.15, 0.04), M["ember"], root)

    def pose(anim, t):
        r = random.Random(int(t * 100) + 7)
        for f in flames:
            f.scale = (1.0, 1.0, r.uniform(0.6, 1.3))
    return root, pose


def it_hollow_log(r):
    limb("hlog", (-0.42, 0, 0.18), (0.42, 0, 0.18), 0.18, 0.17, M["bark"], r, segs=8)
    for x in (-0.43, 0.43):
        cyl("hring", 0.15, 0.02, (x, 0, 0.18), M["wood_light"], r, (0, PI / 2, 0))
        cyl("hhole", 0.1, 0.025, (x, 0, 0.18), colour("soot", "#141010", 0.9), r, (0, PI / 2, 0))


ASSETS["smelter"] = (build_smelter, {"idle": 3}, (176, 288), 1.1)
ASSETS["item_hollow_log"] = (item_builder(it_hollow_log), {"idle": 1}, (128, 128), 0.08, 2)


# ---------------------------------------------------------------- tarred varieties: the weapon's icon with tar daubed on its business end
mat("tar_coat", "#120e0e", 0.12)


def tarred(fn):
    def build(r):
        before = set(COLL.objects)
        fn(r)
        bpy.context.view_layer.update()
        made = [o for o in COLL.objects if o not in before and o.type == "MESH"]
        pts = [o.matrix_world @ Vector(c) for o in made for c in o.bound_box]
        if not pts:
            return
        x0, x1 = min(p.x for p in pts), max(p.x for p in pts)
        head = [p for p in pts if p.x > x1 - (x1 - x0) * 0.3]
        zt = max(p.z for p in head)                           # the top of the business end, so the tar sits on it
        yw = max(abs(p.y) for p in head)
        for k in range(5):                                    # glossy black blobs and drips near the far end
            x = x1 - (x1 - x0) * RNG.uniform(0.08, 0.3)
            sphere("tar%d" % k, RNG.uniform(0.035, 0.055), (x, RNG.uniform(-0.6, 0.6) * min(yw, 0.08), zt - 0.01),
                   M["tar_coat"], r, scale=(1.4, 1.0, 0.7))
        for k in range(2):
            x = x1 - (x1 - x0) * RNG.uniform(0.12, 0.25)
            limb("drip%d" % k, (x, 0.0, 0.08), (x + 0.01, 0.0, 0.0), 0.02, 0.012, M["tar_coat"], r, segs=4)
    return build


TARRED = ["club", "spiked_club", "bone_club", "studded_club", "claw_club", "tusk_club", "copper_mace", "iron_mace",
          "bone_spear", "horn_spear", "bone_tipped_spear", "copper_spear", "iron_spear",
          "stone_knife", "bone_knife", "serrated_knife", "claw_knife", "tooth_knife", "copper_knife", "iron_knife"]
for _it in TARRED:
    ASSETS["item_tarred_" + _it] = (item_builder(tarred(globals()["it_" + _it])), {"idle": 1}, (128, 128), 0.08, 2)
ASSETS["item_tar_arrow"] = (item_builder(tarred(globals()["it_arrow"])), {"idle": 1}, (128, 128), 0.08, 2)

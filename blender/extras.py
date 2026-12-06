# Ug - survival extras: drying rack, gate, painting rock, rival totem, and their items (exec'd by build_assets.py).

def build_drying_rack():
    """Two forked posts and a cross-pole; strips of meat hang from it when it's in use (anim 'full')."""
    root = empty("root")
    for sy in (-0.7, 0.7):
        limb("post", (0, sy, -0.05), (0, sy, 1.35), 0.06, 0.05, M["wood"], root, segs=6)
        limb("fork_a", (0, sy, 1.2), (0.12, sy, 1.45), 0.035, 0.02, M["wood"], root, segs=5)
        limb("fork_b", (0, sy, 1.2), (-0.12, sy, 1.45), 0.035, 0.02, M["wood"], root, segs=5)
    limb("pole", (0, -0.85, 1.32), (0, 0.85, 1.32), 0.045, 0.045, M["wood_light"], root, segs=6)
    for sy in (-0.7, 0.7):
        limb("lash", (0, sy - 0.07, 1.3), (0, sy + 0.07, 1.3), 0.06, 0.06, M["vine"], root, segs=5)
    # a little smoky fire pit underneath
    for k in range(6):
        a = k * PI / 3
        rock("pit%d" % k, 0.09, (math.cos(a) * 0.3, math.sin(a) * 0.3, 0.04), M["stone_dark"], root, jag=0.2)
    sphere("embers", 0.18, (0, 0, 0.02), M["ember"], root, scale=(1, 1, 0.3))
    meat = []
    for k in range(5):
        y = -0.5 + k * 0.25
        m = sphere("strip%d" % k, 0.07, (0, y, 1.05), M["meat_cooked"] if k % 2 else M["meat"], root,
                   scale=(0.5, 0.9, 3.0))
        meat.append(m)

    def pose(anim, t):
        for m in meat:
            m.hide_render = anim == "empty"
    return root, pose


def build_gate():
    """A lashed-pole gate between two posts (runs along Y like the wall); 'open' swings the leaf back."""
    root = empty("root")
    for sy in (-0.85, 0.85):
        limb("gpost", (0, sy, -0.05), (0, sy, 1.75), 0.13, 0.12, M["bark"], root, segs=7)
        limb("gpoint", (0, sy, 1.73), (0, sy, 2.0), 0.12, 0.01, M["wood_light"], root, segs=7)
    hinge = empty("hinge", (0, -0.72, 0), root)
    for k in range(5):
        y = 0.12 + k * 0.28
        limb("slat%d" % k, (0.0, y, 0.1), (0.0, y, 1.35), 0.05, 0.05, M["wood_light"], hinge, segs=6)
    for z in (0.35, 1.1):
        limb("bar", (0.07, 0.0, z), (0.07, 1.42, z), 0.045, 0.045, M["wood_dark"], hinge, segs=6)
    limb("brace", (0.08, 0.05, 0.3), (0.08, 1.35, 1.15), 0.04, 0.04, M["wood_dark"], hinge, segs=6)
    for z in (0.35, 1.1):
        limb("hlash", (0.04, -0.08, z), (0.04, 0.08, z), 0.06, 0.06, M["vine"], hinge, segs=5)

    def pose(anim, t):
        hinge.rotation_euler.z = -1.35 if anim == "open" else 0.0
    return root, pose


def build_paint_rock():
    """A tall flat slab of pale rock daubed with ochre beasts, hunters and handprints."""
    root = empty("root")
    pale = colour("slab", "#cdbb9c", 0.9)
    rock("slab", 0.85, (0, 0, 0.85), pale, root, scale=(0.32, 1.0, 1.05), jag=0.08, subdiv=2)
    rock("foot", 0.45, (0.05, 0.3, 0.12), M["stone_dark"], root, jag=0.2)
    ochre = colour("ochre", "#b0461e", 0.95)
    dark = colour("charcoal", "#2a2018", 0.95)
    # paintings on the +X face
    for (y, z, s) in ((-0.35, 1.25, 1.0), (0.3, 0.95, 0.8), (-0.1, 0.55, 0.7)):
        sphere("beast", 0.13 * s, (0.3, y, z), ochre, root, scale=(0.25, 1.6, 0.8))
        for dy in (-0.12, 0.12):
            limb("leg", (0.3, y + dy * s, z - 0.05), (0.3, y + dy * s, z - 0.2 * s), 0.02, 0.02, ochre, root, segs=4)
        limb("horn", (0.3, y + 0.2 * s, z + 0.05), (0.3, y + 0.28 * s, z + 0.18 * s), 0.018, 0.01, ochre, root, segs=4)
    for (y, z) in ((0.45, 1.45), (0.55, 0.45)):
        sphere("hand", 0.07, (0.31, y, z), dark, root, scale=(0.2, 1, 1.2))
        for f in range(4):
            limb("finger", (0.31, y - 0.05 + f * 0.035, z + 0.06), (0.31, y - 0.06 + f * 0.04, z + 0.14), 0.012, 0.01,
                 dark, root, segs=3)
    for k in range(3):
        y = -0.55 + k * 0.12
        limb("hunter", (0.31, y, 0.85), (0.31, y, 1.0), 0.015, 0.012, dark, root, segs=3)
        sphere("head", 0.025, (0.31, y, 1.03), dark, root)
    return root, None


def build_totem():
    """The rival tribe's totem: a carved pole of stacked faces with a horned top."""
    root = empty("root")
    wood = colour("totem_wood", "#7a5232", 0.8)
    paint = colour("totem_paint", "#c03a22", 0.8)
    for k, z in enumerate((0.35, 0.95, 1.55)):
        cyl("seg%d" % k, 0.26 - k * 0.02, 0.6, (0, 0, z), wood, root, segs=10)
        sphere("eyeL", 0.06, (0.22, -0.09, z + 0.1), M["white"], root, scale=(0.5, 1, 1))
        sphere("eyeR", 0.06, (0.22, 0.09, z + 0.1), M["white"], root, scale=(0.5, 1, 1))
        box("mouth", (0.05, 0.2, 0.06), (0.24, 0, z - 0.12), paint, root)
        cyl("band%d" % k, 0.27 - k * 0.02, 0.05, (0, 0, z + 0.3), paint, root, segs=10)
    for sy in (1, -1):
        limb("thorn", (0, sy * 0.15, 1.9), (0.05, sy * 0.5, 2.3), 0.06, 0.01, M["bone"], root, segs=5)
    sphere("skull", 0.17, (0.05, 0, 2.0), M["bone"], root, scale=(1.1, 0.9, 0.8))
    for sy in (0.06, -0.06):
        sphere("sock", 0.04, (0.2, sy, 2.03), M["black"], root)
    for k in range(4):
        a = k * PI / 2 + 0.4
        limb("feather%d" % k, (math.cos(a) * 0.2, math.sin(a) * 0.2, 1.6),
             (math.cos(a) * 0.45, math.sin(a) * 0.45, 1.3), 0.04, 0.01, colour("feather_c", "#3a8ac0"), root, segs=3)
    return root, None


def build_spring():
    """A little ring of mossy stones round a pool of clear water."""
    root = empty("root")
    water = colour("spring_water", "#4aa0d8", 0.05)
    cyl("pool", 0.62, 0.04, (0, 0, 0.03), water, root, segs=16)
    for k in range(11):
        a = k * 2 * PI / 11
        rock("stone%d" % k, RNG.uniform(0.13, 0.2), (math.cos(a) * 0.72, math.sin(a) * 0.72, 0.06),
             M["stone"] if k % 3 else M["stone_dark"], root, jag=0.2)
    for k in range(4):
        a = k * 1.7 + 0.3
        limb("reed%d" % k, (math.cos(a) * 0.8, math.sin(a) * 0.8, 0), (math.cos(a) * 0.85, math.sin(a) * 0.85, 0.5),
             0.03, 0.005, M["grass_green"], root, segs=3)
    sphere("ripple", 0.12, (0.1, -0.1, 0.05), colour("spring_hi", "#bfe6ff", 0.05), root, scale=(1, 1, 0.05))
    return root, None


# ---------------------------------------------------------------- items
def skin_bag(r, full):
    hide = M["hide"]
    sphere("bag", 0.17, (0, 0, 0.12 if full else 0.06), hide, r, scale=(1.3, 0.9, 0.85 if full else 0.35))
    limb("neck", (0.2, 0, 0.12 if full else 0.05), (0.32, 0, 0.18 if full else 0.06), 0.05, 0.035, M["hide_dark"], r, segs=6)
    cyl("cord", 0.05, 0.03, (0.3, 0, 0.17 if full else 0.06), M["vine"], r, rot=(0, PI / 2, 0), segs=8)
    if full:
        sphere("drop", 0.035, (0.36, 0, 0.12), colour("water_drop", "#5aa0e0", 0.1), r)


def it_water_skin(r): skin_bag(r, False)
def it_full_water_skin(r): skin_bag(r, True)


def it_rotten_meat(r):
    drumstick(r, colour("rotten", "#6a7a3a", 0.9))
    for k in range(3):
        sphere("fly%d" % k, 0.025, (0.05 + k * 0.08, -0.06 + k * 0.06, 0.32 + k * 0.05), M["black"], r)


def it_smoked_meat(r):
    for k in range(3):
        sphere("strip%d" % k, 0.07, (-0.12 + k * 0.12, (k - 1) * 0.04, 0.04), colour("smoked", "#5a2a18", 0.6), r,
               scale=(0.8, 2.6, 0.45))
    limb("tie", (-0.2, 0, 0.07), (0.2, 0, 0.07), 0.02, 0.02, M["vine"], r, segs=4)


def it_bola(r):
    pts = [(0.22, 0.0), (-0.12, 0.2), (-0.12, -0.2)]
    for k, (x, y) in enumerate(pts):
        rock("ball%d" % k, 0.07, (x, y, 0.07), M["stone_dark"], r, jag=0.1)
        cyl("wrap%d" % k, 0.075, 0.03, (x, y, 0.07), M["hide"], r, segs=8)
        limb("cord%d" % k, (x, y, 0.05), (0, 0, 0.03), 0.012, 0.012, M["vine"], r, segs=3)
    sphere("knot", 0.03, (0, 0, 0.03), M["vine"], r)


def it_tar(r):
    tar = colour("tar_lump", "#141010", 0.15)
    sphere("lump", 0.13, (0, 0, 0.06), tar, r, scale=(1.3, 1.0, 0.55))
    sphere("blob", 0.07, (0.12, 0.06, 0.05), tar, r)
    sphere("shine", 0.03, (-0.04, -0.04, 0.12), colour("tar_shine", "#5a5a60", 0.1), r)


def it_tar_spear(r):
    limb("shaft", (-0.42, 0, 0.04), (0.3, 0, 0.04), 0.022, 0.02, M["wood_light"], r, segs=6)
    limb("tip", (0.3, 0, 0.04), (0.45, 0, 0.04), 0.035, 0.004, M["flint"], r, segs=5)
    sphere("targlob", 0.06, (0.28, 0, 0.04), colour("tar_lump", "#141010", 0.15), r, scale=(1.6, 1, 1))


def necklace(r, charm):
    for k in range(12):
        a = k * 2 * PI / 12
        sphere("bead%d" % k, 0.025, (math.cos(a) * 0.2, math.sin(a) * 0.2, 0.02),
               M["vine"] if k % 3 else M["bone"], r)
    charm(r)


def it_fang_necklace(r):
    def charm(r):
        for k in range(3):
            limb("fang%d" % k, (-0.2, -0.08 + k * 0.08, 0.02), (-0.34, -0.1 + k * 0.1, 0.02), 0.03, 0.004, M["white"], r, segs=4)
    necklace(r, charm)


def it_claw_necklace(r):
    def charm(r):
        for k in range(2):
            limb("nclaw%d" % k, (-0.2, -0.05 + k * 0.1, 0.02), (-0.36, -0.08 + k * 0.16, 0.05), 0.04, 0.005,
                 colour("claw", "#2e2a26", 0.4), r, segs=5)
    necklace(r, charm)


def it_tusk_charm(r):
    def charm(r):
        limb("tc", (-0.2, 0, 0.03), (-0.42, 0.08, 0.04), 0.045, 0.01, colour("ivory", "#efe6cc"), r, segs=6)
    necklace(r, charm)


def it_alpha_trophy(r):
    gold = mat_alpha
    sphere("skull", 0.17, (0, 0, 0.14), M["bone"], r, scale=(1.3, 0.9, 0.8))
    for sy in (0.07, -0.07):
        sphere("eye", 0.04, (0.16, sy, 0.17), M["black"], r)
        limb("ahorn", (0, sy * 1.5, 0.22), (-0.12, sy * 4, 0.42), 0.05, 0.008, gold, r, segs=6)
    for k in range(3):
        limb("atooth%d" % k, (0.18, -0.05 + k * 0.05, 0.06), (0.2, -0.05 + k * 0.05, -0.02), 0.015, 0.003, M["white"], r, segs=3)
    cyl("plinth", 0.22, 0.05, (0, 0, 0.02), gold, r, segs=12)


def it_bow(r):
    pts = [Vector((math.sin(t) * 0.12, -0.42 + 0.84 * (k / 6), 0.03)) for k, t in
           enumerate([0.0, 0.9, 1.3, 1.5, 1.3, 0.9, 0.0])]
    for k in range(6):
        limb("limb%d" % k, pts[k], pts[k + 1], 0.025, 0.025, M["wood"], r, segs=5)
    limb("string", pts[0], pts[6], 0.006, 0.006, M["vine"], r, segs=3)
    limb("grip", (0.11, -0.06, 0.03), (0.11, 0.06, 0.03), 0.035, 0.035, M["hide"], r, segs=5)


def arrow(r, fire):
    limb("ashaft", (-0.38, 0, 0.03), (0.3, 0, 0.03), 0.012, 0.012, M["wood_light"], r, segs=4)
    limb("ahead", (0.3, 0, 0.03), (0.42, 0, 0.03), 0.03, 0.003, M["flint"], r, segs=4)
    for sy in (0.03, -0.03):
        limb("fletch", (-0.36, 0, 0.03), (-0.26, sy, 0.03), 0.02, 0.005, M["white"], r, segs=3)
    if fire:
        sphere("rag", 0.045, (0.25, 0, 0.03), M["resin"], r, scale=(1.6, 1, 1))
        sphere("flame", 0.04, (0.25, 0, 0.09), M["flame_o"], r, scale=(1, 1, 1.6))


def it_meat_bait(r):
    limb("bb_bone", (-0.36, 0, 0.08), (0.3, 0, 0.08), 0.035, 0.035, M["bone"], r, segs=6)
    for x in (-0.38, 0.33):
        for y in (-0.04, 0.04):
            sphere("bb_knob", 0.04, (x, y, 0.08), M["bone"], r)
    sphere("bb_meat", 0.2, (0.02, 0, 0.14), M["meat"], r, scale=(1.4, 1.0, 0.85))
    sphere("bb_fat", 0.09, (0.08, 0.12, 0.24), M["white"], r, scale=(1.2, 0.6, 0.4))


def it_arrow(r): arrow(r, False)
def it_fire_arrow(r): arrow(r, True)


def build_spike_wall():
    """A low barricade of sharpened stakes (runs along Y like the wall): stakes jut out and up toward +X,
    lashed to a log rail on two crossed trestles; a couple of back stakes brace it on the builder's side."""
    root = empty("root")
    limb("swrail", (0.0, -0.9, 0.55), (0.0, 0.9, 0.55), 0.12, 0.12, M["bark"], root, segs=7)
    for sy in (-0.72, 0.72):                                   # X-shaped trestles at each end
        limb("trest", (-0.35, sy, -0.05), (0.3, sy, 0.95), 0.06, 0.05, M["wood_dark"], root, segs=5)
        limb("trest", (0.35, sy, -0.05), (-0.3, sy, 0.95), 0.06, 0.05, M["wood_dark"], root, segs=5)
        limb("tlash", (0.0, sy - 0.08, 0.5), (0.0, sy + 0.08, 0.5), 0.08, 0.08, M["vine"], root, segs=5)
    for k in range(7):                                         # the business end: stakes pointing outward
        y = -0.72 + k * 0.24 + RNG.uniform(-0.03, 0.03)
        up = 0.45 if k % 2 else 0.9                            # alternate low and high stakes
        tip = (0.95 + RNG.uniform(-0.06, 0.06), y + RNG.uniform(-0.05, 0.05), 0.55 + up)
        limb("stake%d" % k, (-0.45, y, 0.55 - up * 0.45), (0.62, y, 0.55 + up * 0.62), 0.075, 0.065, M["wood_light"], root, segs=6)
        limb("tip%d" % k, (0.6, y, 0.55 + up * 0.6), tip, 0.065, 0.005, colour("stake_tip", "#e8d4a8"), root, segs=6)
        limb("slash", (0.0, y - 0.06, 0.55), (0.0, y + 0.06, 0.55), 0.1, 0.1, M["vine"], root, segs=5)
    for sy in (-0.45, 0.45):                                   # back braces into the ground
        limb("sbrace", (0.0, sy, 0.55), (-0.7, sy, -0.05), 0.045, 0.04, M["wood_dark"], root, segs=5)
    return root, None


mat_alpha = colour("alpha_gold", "#e0b040", 0.35)

ASSETS["drying_rack"] = (build_drying_rack, {"empty": 1, "full": 1}, (144, 176), 0.8)
ASSETS["gate"] = (build_gate, {"shut": 1, "open": 1}, (176, 224), 1.0)
ASSETS["spike_wall"] = (build_spike_wall, {"idle": 1}, (176, 192), 0.8)
ASSETS["paint_rock"] = (build_paint_rock, {"idle": 1}, (144, 208), 0.9)
ASSETS["spring"] = (build_spring, {"idle": 1}, (128, 96), 0.1)
ASSETS["totem"] = (build_totem, {"idle": 1}, (112, 240), 1.2)
EXTRA_ITEMS = ["water_skin", "full_water_skin", "rotten_meat", "smoked_meat", "bola", "tar", "tar_spear",
               "fang_necklace", "claw_necklace", "tusk_charm", "alpha_trophy", "bow", "arrow", "fire_arrow", "meat_bait"]
for _it in EXTRA_ITEMS:
    ASSETS["item_" + _it] = (item_builder(globals()["it_" + _it]), {"idle": 1}, (128, 128), 0.08, 2)

# Ug - animal drops and the gear crafted from them (exec'd by build_assets.py).

def it_claw(r):
    pts = [Vector((-0.1 + 0.07 * i, 0, 0.03 + 0.05 * math.sin(i * 0.6))) for i in range(4)]
    for i in range(3):
        limb("claw%d" % i, pts[i], pts[i + 1], 0.035 - i * 0.01, 0.025 - i * 0.008, colour("claw", "#2e2a26", 0.4), r, segs=5)


def it_big_claw(r):
    pts = [Vector((-0.2 + 0.12 * i, 0, 0.05 + 0.1 * math.sin(i * 0.55))) for i in range(4)]
    for i in range(3):
        limb("bclaw%d" % i, pts[i], pts[i + 1], 0.06 - i * 0.018, 0.045 - i * 0.014, colour("claw", "#2e2a26", 0.4), r, segs=6)


def it_scale(r):
    for k in range(3):
        sphere("sc%d" % k, 0.09, (-0.08 + k * 0.08, (k % 2) * 0.05, 0.02 + k * 0.01), colour("scale_g", "#5a7a4a", 0.4), r, scale=(1, 0.8, 0.2))


def it_thick_scale(r):
    rock("tsc", 0.16, (0, 0, 0.04), colour("tscale", "#4a5a5a", 0.35), r, scale=(1.2, 1, 0.3), jag=0.1)
    horn("tsk", (0, 0, 0.06), (0.04, 0, 0.16), 0.06, r, colour("tscale", "#4a5a5a"), segs=4)


def hide_sheet(r, col, spots=None, size=0.32):
    rock("hide", size, (0, 0, 0.03), col, r, scale=(1.2, 0.85, 0.08), jag=0.25)
    if spots:
        for k in range(5):
            sphere("hs%d" % k, 0.05, (RNG.uniform(-0.2, 0.2), RNG.uniform(-0.12, 0.12), 0.05), spots, r, scale=(1, 1, 0.3))


def it_dinosaur_hide(r): hide_sheet(r, colour("dhide", "#6a7a4a"), colour("dhide_s", "#3e4a2c"), 0.36)
def it_big_hide(r): hide_sheet(r, colour("bhide", "#8a6038"), colour("bhide_s", "#5a3a1e"), 0.4)
def it_thick_hide(r): hide_sheet(r, colour("thide", "#5a4a3a"), None, 0.34)


def it_big_bone(r):
    limb("bb", (-0.32, 0, 0.06), (0.32, 0, 0.06), 0.05, 0.05, M["bone"], r, segs=7)
    for x in (-0.35, 0.35):
        for y in (-0.05, 0.05):
            sphere("bk", 0.065, (x, y, 0.07), M["bone"], r)


def it_horn(r):
    pts = [Vector((-0.2 + 0.13 * i, 0, 0.07 + 0.08 * math.sin(i * 0.5))) for i in range(4)]
    for i in range(3):
        limb("horn%d" % i, pts[i], pts[i + 1], 0.08 - i * 0.025, 0.055 - i * 0.022, colour("horn_c", "#bfae88", 0.5), r, segs=7)


def it_tusk(r):
    pts = [Vector((-0.3 + 0.18 * i, 0.05 * math.sin(i), 0.06 + 0.06 * math.sin(i * 0.7))) for i in range(5)]
    for i in range(4):
        limb("tusk%d" % i, pts[i], pts[i + 1], 0.07 - i * 0.015, 0.055 - i * 0.015, colour("ivory", "#efe6cc", 0.4), r, segs=7)


def it_bone_plate(r):
    box("plate", (0.32, 0.05, 0.3), (0, 0, 0.04), colour("stego_plate", "#b4623a"), r, (PI / 2, 0, 0.3))


def it_giant_tooth(r):
    horn("gt", (-0.12, 0, 0.06), (0.2, 0, 0.1), 0.09, r, M["white"], segs=6)
    sphere("root", 0.07, (-0.13, 0, 0.06), colour("toothroot", "#c8a880"), r)


def feather(r, col, tip):
    limb("quill", (-0.25, 0, 0.02), (0.28, 0, 0.03), 0.01, 0.004, M["white"], r, segs=4)
    sphere("vane", 0.13, (0.04, 0, 0.03), col, r, scale=(2.0, 0.55, 0.12))
    sphere("tip", 0.06, (0.24, 0, 0.035), tip, r, scale=(1.2, 0.6, 0.12))


def it_long_feather(r): feather(r, colour("feather_b", "#6a5040"), colour("feather_d", "#3a2a20"))
def it_colorful_feather(r): feather(r, colour("feather_c", "#3a8ac0"), colour("feather_r", "#d84030"))


def it_bone_club(r):
    limb("bc", (-0.4, 0, 0.07), (0.3, 0, 0.07), 0.04, 0.07, M["bone"], r, segs=7)
    sphere("bk1", 0.1, (0.33, 0.04, 0.08), M["bone"], r)
    sphere("bk2", 0.1, (0.33, -0.04, 0.08), M["bone"], r)
    limb("grip", (-0.42, 0, 0.07), (-0.25, 0, 0.07), 0.05, 0.05, M["vine"], r, segs=6)


def it_tusk_club(r):
    limb("tc", (-0.45, 0, 0.06), (0.1, 0, 0.06), 0.035, 0.035, M["wood_dark"], r, segs=6)
    pts = [Vector((0.05, 0, 0.07)), Vector((0.25, 0.04, 0.1)), Vector((0.45, 0.1, 0.12))]
    for i in range(2):
        limb("tusk%d" % i, pts[i], pts[i + 1], 0.07 - i * 0.02, 0.05 - i * 0.02, colour("ivory", "#efe6cc"), r, segs=6)
    limb("wrap", (0.0, 0, 0.06), (0.1, 0, 0.06), 0.05, 0.05, M["vine"], r, segs=6)


def it_claw_club(r):
    limb("cc", (-0.45, 0, 0.06), (0.3, 0, 0.06), 0.035, 0.06, M["wood_dark"], r, segs=6)
    for k in range(4):
        a = k * PI / 2
        horn("cl", (0.2, math.cos(a) * 0.05, 0.06 + math.sin(a) * 0.05), (0.26, math.cos(a) * 0.17, 0.06 + math.sin(a) * 0.17), 0.04, r, colour("claw", "#2e2a26"), segs=5)


def spear_with(r, tip_mat, tip_len=0.28, tip_r=0.06):
    p = empty("p", (-0.3, 0, 0.05), r)
    p.scale = (0.7, 0.7, 0.7)
    limb("shaft", (-0.6, 0, 0), (1.0, 0, 0), 0.025, 0.022, M["wood_light"], p, segs=6)
    limb("tip", (0.98, 0, 0), (0.98 + tip_len, 0, 0), tip_r, 0.004, tip_mat, p, segs=5)
    limb("wrap", (0.92, 0, 0), (1.02, 0, 0), 0.035, 0.035, M["vine"], p, segs=6)


def it_bone_spear(r): spear_with(r, M["bone"])
def it_horn_spear(r): spear_with(r, colour("horn_c", "#bfae88"), 0.36, 0.075)


def knife_with(r, blade_mat, curve=False):
    limb("h", (-0.2, 0, 0.04), (-0.04, 0, 0.04), 0.03, 0.03, M["wood"], r, segs=6)
    limb("b", (-0.05, 0, 0.04), (0.24, 0, 0.06 if curve else 0.04), 0.055, 0.004, blade_mat, r, segs=5)
    limb("w", (-0.08, 0, 0.04), (-0.01, 0, 0.04), 0.04, 0.04, M["vine"], r, segs=6)


def it_tooth_knife(r): knife_with(r, M["white"], True)
def it_claw_knife(r): knife_with(r, colour("claw", "#2e2a26"), True)


def it_scale_wrap(r):
    cyl("wrap", 0.2, 0.3, (0, 0, 0.15), colour("scale_g", "#5a7a4a"), r, r2=0.17, segs=7)
    for k in range(8):
        a = k * PI / 4
        sphere("s", 0.06, (math.cos(a) * 0.19, math.sin(a) * 0.19, 0.12 + (k % 2) * 0.08), colour("scale_g", "#5a7a4a"), r, scale=(0.4, 1, 1))


def it_hide_shirt(r):
    cyl("shirt", 0.22, 0.42, (0, 0, 0.21), colour("bhide", "#8a6038"), r, r2=0.21, segs=7)
    for sy in (1, -1):
        limb("sleeve", (0, sy * 0.2, 0.38), (0, sy * 0.36, 0.22), 0.08, 0.06, colour("bhide", "#8a6038"), r, segs=6)
    box("lace", (0.03, 0.03, 0.3), (0.22, 0, 0.25), M["vine"], r)


def it_scale_armor(r):
    cyl("arm", 0.23, 0.44, (0, 0, 0.22), colour("dhide", "#6a7a4a"), r, r2=0.21, segs=8)
    for i in range(4):
        for k in range(8):
            a = k * PI / 4 + i * 0.4
            sphere("ts", 0.065, (math.cos(a) * 0.225, math.sin(a) * 0.225, 0.08 + i * 0.1), colour("tscale", "#4a5a5a"), r, scale=(0.35, 1, 1))


def it_bone_plate_armor(r):
    cyl("arm", 0.23, 0.44, (0, 0, 0.22), colour("thide", "#5a4a3a"), r, r2=0.21, segs=8)
    for k in range(5):
        box("pl%d" % k, (0.05, 0.2, 0.22), (0.21 if k % 2 else -0.21, -0.2 + k * 0.1, 0.3), colour("stego_plate", "#b4623a"), r, (0, 0, 0.3))
    for sy in (1, -1):
        box("shoulder", (0.18, 0.16, 0.05), (0, sy * 0.2, 0.46), colour("stego_plate", "#b4623a"), r, (sy * 0.3, 0, 0))


def it_feather_hat(r):
    cyl("band", 0.18, 0.1, (0, 0, 0.06), M["vine"], r, segs=10)
    for k in range(6):
        a = -0.9 + k * 0.36
        col = colour("feather_c", "#3a8ac0") if k % 2 else colour("feather_b", "#6a5040")
        p = empty("f%d" % k, (-0.05, math.sin(a) * 0.16, 0.08), r, (0, -1.2, a * 0.6))
        sphere("vane", 0.1, (0.18, 0, 0), col, p, scale=(2.0, 0.45, 0.12))


def it_boomerang(r):
    w = M["wood_light"]
    for k, a in enumerate((0.5, -0.5)):
        p = empty("arm%d" % k, (0, 0, 0.03), r, (0, 0, a))
        box("blade", (0.36, 0.08, 0.03), (0.18, 0, 0), w, p)
        box("stripe", (0.1, 0.082, 0.032), (0.26, 0, 0), M["wood_dark"], p)
    sphere("elbow", 0.05, (0, 0, 0.03), w, r, scale=(1, 1, 0.5))


def it_stone_hammer(r):
    limb("hshaft", (-0.3, 0, 0.05), (0.25, 0, 0.05), 0.03, 0.03, M["wood"], r, segs=6)
    rock("hhead", 0.12, (0.3, 0, 0.09), M["stone_dark"], r, scale=(0.9, 1.5, 0.9), jag=0.1)
    limb("hwrap", (0.2, 0, 0.05), (0.32, 0, 0.05), 0.045, 0.045, M["vine"], r, segs=6)


def it_grass_skirt(r):
    cyl("band", 0.2, 0.06, (0, 0, 0.32), M["vine"], r, segs=12)
    for k in range(18):
        a = k * 2 * PI / 18
        limb("strand%d" % k, (math.cos(a) * 0.19, math.sin(a) * 0.19, 0.32),
             (math.cos(a) * 0.27, math.sin(a) * 0.27, 0.02), 0.03, 0.008,
             M["grass_dry"] if k % 3 else M["grass_green"], r, segs=3)


ITEMS2 = ["grass_skirt", "stone_hammer", "boomerang", "claw", "big_claw", "scale", "thick_scale", "dinosaur_hide", "big_hide", "thick_hide", "big_bone", "horn",
          "tusk", "bone_plate", "giant_tooth", "long_feather", "colorful_feather", "bone_club", "tusk_club",
          "claw_club", "bone_spear", "horn_spear", "tooth_knife", "claw_knife", "scale_wrap", "hide_shirt",
          "scale_armor", "bone_plate_armor", "feather_hat"]
for _it in ITEMS2:
    ASSETS["item_" + _it] = (item_builder(globals()["it_" + _it]), {"idle": 1}, (128, 128), 0.08, 2)

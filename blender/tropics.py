# Ug - tropical fruit (exec'd by build_assets.py after features.py):
# coconut palms for the beaches, banana trees for the jungle, and icons for coconuts, bananas and what's made of them.

mat("coconut_green", "#8fae2e", 0.5)
mat("coconut_ripe", "#9a6a2e", 0.7)
mat("coconut_hair", "#7a5228", 0.95)
mat("coconut_meat", "#f2ecdc", 0.5)
mat("banana", "#f0d040", 0.45)
mat("banana_green", "#a8c040", 0.5)
mat("banana_tip", "#4a3418", 0.8)
mat("banana_stem", "#7a9a3a", 0.7)
mat("banana_trunk", "#6e8a3a", 0.8)
mat("banana_sheath", "#8a7a3e", 0.85)
mat("banana_leaf", "#58a838", 0.6)
mat("banana_leaf2", "#3e8a2e", 0.6)
mat("banana_flower", "#7a2a4a", 0.55)


# ---------------------------------------------------------------- coconut palm (beaches)
def build_coconut_palm():
    root = empty("root")
    n = 8
    h = RNG.uniform(4.2, 5.0)
    lean = RNG.uniform(0.7, 1.3)
    pts = [Vector((lean * (i / n) ** 2, 0, h * i / n)) for i in range(n + 1)]
    for i in range(n):
        limb("trunk%d" % i, pts[i], pts[i + 1] + Vector((0, 0, 0.05)), 0.21 - 0.09 * i / n, 0.18 - 0.09 * i / n,
             M["palm_bark"] if i % 2 == 0 else M["palm_bark2"], root, segs=7)
    top = pts[-1]
    nf = 9
    for k in range(nf):
        yaw = k * 2 * PI / nf + RNG.uniform(-0.2, 0.2)
        base = top + Vector((math.cos(yaw) * 0.38, math.sin(yaw) * 0.38, 0.2))      # a bare stalk first: the nuts show
        limb("stalk%d" % k, top, base, 0.035, 0.025, M["palm_bark"], root, segs=4)
        leaf_chain("frond%d" % k, base, yaw, 5, 0.42, 0.4, RNG.uniform(0.35, 0.6), 0.34,
                   M["palm_leaf"] if k % 2 else M["leaf_dark"], root)
    nuts = []                                     # a heavy cluster hanging under the fronds
    for k in range(10):
        a = k * 2 * PI / 6 + (0.5 if k >= 6 else 0)
        rr = 0.26 if k < 6 else 0.12
        z = -0.08 if k < 6 else -0.3
        m = M["coconut_green"] if k % 3 else M["coconut_ripe"]
        nuts.append(sphere("coco%d" % k, 0.2, top + Vector((math.cos(a) * rr, math.sin(a) * rr, z)), m, root,
                           scale=(1, 1, 1.1), segs=10, rings=7))

    def pose(anim, t):
        for o in nuts:
            o.hide_render = anim == "empty"
    return root, pose


# ---------------------------------------------------------------- banana tree (jungle)
def build_banana_tree():
    root = empty("root")
    h = RNG.uniform(1.9, 2.2)
    limb("stem", (0, 0, -0.1), (0.08, 0, h), 0.24, 0.15, M["banana_trunk"], root, segs=9)
    for k in range(5):                                       # old leaf sheaths wrapped round the stem
        a = k * 2 * PI / 5
        z = 0.2 + k * 0.32
        limb("sheath%d" % k, (math.cos(a) * 0.15, math.sin(a) * 0.15, z), (math.cos(a) * 0.13, math.sin(a) * 0.13, z + 0.6),
             0.07, 0.03, M["banana_sheath"], root, segs=5)
    top = Vector((0.08, 0, h))
    for k in range(7):                                       # big paddle leaves, arching out and drooping
        yaw = k * 2 * PI / 7 + RNG.uniform(-0.15, 0.15)
        tip = leaf_chain("leaf%d" % k, top, yaw, 7, 0.3, 0.62, RNG.uniform(1.05, 1.3), 0.26,
                         M["banana_leaf"] if k % 2 else M["banana_leaf2"], root, thick=0.025)
        limb("rib%d" % k, top, top + (tip - top) * 0.55 + Vector((0, 0, 0.12)), 0.025, 0.01, M["banana_stem"], root, segs=4)
    # the bunch: a stalk bending out and down, rings of bananas pointing up, a purple flower at the end
    s0 = top + Vector((0.1, 0, -0.15))
    s1 = s0 + Vector((0.55, -0.3, -0.3))
    s2 = s1 + Vector((0.08, -0.04, -0.75))
    limb("stalk0", s0, s1, 0.035, 0.03, M["banana_stem"], root, segs=5)
    limb("stalk1", s1, s2, 0.03, 0.025, M["banana_stem"], root, segs=5)
    bunch = []
    for ring in range(4):
        z = s1.z - 0.1 - ring * 0.14
        c = s1 + (s2 - s1) * ((s1.z - z) / (s1.z - s2.z))
        for k in range(8):
            a = k * 2 * PI / 8 + ring * 0.4
            base = c + Vector((math.cos(a) * 0.05, math.sin(a) * 0.05, 0))
            mid = base + Vector((math.cos(a) * 0.13, math.sin(a) * 0.13, 0.02))
            tip = mid + Vector((math.cos(a) * 0.05, math.sin(a) * 0.05, 0.14))
            m = M["banana"] if (ring + k) % 4 else M["banana_green"]
            bunch.append(limb("ban%d_%d" % (ring, k), base, mid, 0.03, 0.04, m, root, segs=5))
            bunch.append(limb("bant%d_%d" % (ring, k), mid, tip, 0.04, 0.015, m, root, segs=5))
    bunch.append(sphere("flower", 0.08, s2 + Vector((0, 0, -0.06)), M["banana_flower"], root, scale=(0.8, 0.8, 1.4)))

    def pose(anim, t):
        for o in bunch:
            o.hide_render = anim == "empty"
    return root, pose


# ---------------------------------------------------------------- item icons
def it_coconut(r):
    sphere("nut", 0.14, (0, 0, 0.14), M["coconut"], r, scale=(1, 1, 1.08), segs=10, rings=7)
    for k in range(10):                                      # hairy fibres
        a = k * 2 * PI / 10
        limb("hair%d" % k, (math.cos(a) * 0.12, math.sin(a) * 0.12, 0.2), (math.cos(a) * 0.15, math.sin(a) * 0.15, 0.12),
             0.012, 0.004, M["coconut_hair"], r, segs=3)
    for k in range(3):                                       # the three "eyes"
        a = k * 2 * PI / 3
        sphere("eye%d" % k, 0.022, (math.cos(a) * 0.035, math.sin(a) * 0.035, 0.29), colour("nut_eye", "#2a1a0c", 0.9), r)


def it_coconut_shell(r):
    sphere("half", 0.14, (0, 0, 0.0), M["coconut"], r, scale=(1, 1, 0.75), segs=10, rings=7)
    cyl("meat", 0.125, 0.02, (0, 0, 0.1), M["coconut_meat"], r, segs=12)
    cyl("rim", 0.14, 0.012, (0, 0, 0.105), M["coconut_hair"], r, segs=12)


def it_coconut_armor(r):
    # a vest of half-shells laced onto a hide band: shells all round, so it reads from every side
    cyl("band", 0.19, 0.38, (0, 0, 0.19), M["hide"], r, r2=0.17, segs=10)
    for ring, z in enumerate((0.11, 0.27)):
        for k in range(6):
            a = k * 2 * PI / 6 + ring * 0.5
            sphere("shell%d_%d" % (ring, k), 0.085, (math.cos(a) * 0.17, math.sin(a) * 0.17, z), M["coconut"], r,
                   scale=(0.5, 1, 1), rot=(0, 0, a), segs=10, rings=7)
    for k in range(3):
        cyl("lace%d" % k, 0.2, 0.02, (0, 0, 0.03 + k * 0.16), M["vine"], r, segs=10)


def it_coconut_helmet(r):
    sphere("dome", 0.18, (0, 0, 0.0), M["coconut"], r, scale=(1, 1, 0.62), segs=12, rings=8)
    cyl("band", 0.185, 0.05, (0, 0, 0.02), M["hide"], r, segs=12)           # hide padding round the edge
    for sy in (1, -1):                                       # chin straps hanging down either side
        box("strap", (0.05, 0.03, 0.16), (0.0, sy * 0.19, -0.04), M["hide_dark"], r)
    sphere("knot", 0.03, (0.0, 0.0, 0.12), M["vine"], r, scale=(1.4, 1.4, 0.6))


def banana(r, name, off, yaw, mat_=None):
    pts = []
    for i in range(6):                                       # a curved finger
        a = -0.9 + i * 0.36
        pts.append(Vector((math.sin(a) * 0.2, 0, 0.2 - math.cos(a) * 0.17 + 0.04)))
    rot = Matrix.Rotation(yaw, 3, "Z")
    pts = [rot @ p + Vector(off) for p in pts]
    for i in range(5):
        rad = 0.045 - 0.02 * abs(i - 2) / 2
        limb("%s%d" % (name, i), pts[i], pts[i + 1], rad, max(0.015, rad - 0.006), mat_ or M["banana"], r, segs=6)
    sphere(name + "tip", 0.014, pts[-1], M["banana_tip"], r)
    limb(name + "stem", pts[0], pts[0] + (pts[0] - pts[1]).normalized() * 0.05, 0.016, 0.014, M["banana_stem"], r, segs=4)


def it_banana(r):
    banana(r, "b0", (0, 0, 0), 0.0)
    banana(r, "b1", (0, 0.07, 0.01), 0.35)


def it_banana_peel(r):
    sphere("knob", 0.035, (0, 0, 0.05), M["banana_tip"], r)
    for k in range(4):                                       # four flaps flopped out flat
        a = k * PI / 2 + 0.3
        leaf_chain("flap%d" % k, (0, 0, 0.05), a, 4, 0.065, 0.07, 0.6, 0.55, M["banana"], r, thick=0.018)
    limb("top", (0, 0, 0.05), (0, 0, 0.13), 0.03, 0.02, M["banana"], r, segs=6)
    sphere("stub", 0.015, (0, 0, 0.14), M["banana_tip"], r)


ASSETS["coconut_palm"] = (build_coconut_palm, {"full": 1, "empty": 1}, (320, 384), 2.9)
ASSETS["banana_tree"] = (build_banana_tree, {"full": 1, "empty": 1}, (256, 288), 1.6)
for _it in ("coconut", "coconut_shell", "coconut_armor", "coconut_helmet", "banana", "banana_peel"):
    ASSETS["item_" + _it] = (item_builder(globals()["it_" + _it]), {"idle": 1}, (128, 128), 0.08, 2)


# ---------------------------------------------------------------- sea shells: knife, horn, necklace, hermit crab
mat("shell_pink", "#f0b8a8", 0.35)
mat("crab", "#d0582e", 0.5)
mat("crab_dark", "#8a3018", 0.6)


def spiral(r, name, loc, size, yaw=0.0, mat_a=None, mat_b=None):
    """A spiral sea shell: a tapering cone with ridges, lying along local +X (rotated by yaw)."""
    rot = Matrix.Rotation(yaw, 3, "Z")
    o = Vector(loc)
    limb(name, o + rot @ Vector((-0.15 * size, 0, 0.09 * size)), o + rot @ Vector((0.18 * size, 0, 0.06 * size)),
         0.11 * size, 0.005, mat_a or M["shell"], r, segs=7)
    for k in range(3):
        sphere("%s_r%d" % (name, k), (0.1 - k * 0.025) * size, o + rot @ Vector(((-0.08 + k * 0.08) * size, 0, 0.09 * size)),
               mat_b or M["shell_dark"], r, scale=(0.3, 1, 1), rot=(0, 0, yaw))


def it_shell_knife(r):
    limb("handle", (-0.28, 0, 0.04), (0.02, 0, 0.04), 0.03, 0.03, M["wood"], r, segs=6)
    limb("wrap", (-0.02, 0, 0.04), (0.06, 0, 0.04), 0.042, 0.042, M["vine"], r, segs=6)
    # a broken shell edge for a blade: a flat pale shard
    rock("blade", 0.12, (0.17, 0, 0.04), M["shell"], r, scale=(1.4, 0.55, 0.18), jag=0.15)
    rock("blade_in", 0.08, (0.15, 0, 0.055), M["shell_pink"], r, scale=(1.3, 0.45, 0.12), jag=0.1)


def it_shell_horn(r):
    spiral(r, "horn", (0, 0, 0.02), 1.5, mat_a=M["shell"], mat_b=M["shell_pink"])
    cyl("mouth", 0.03, 0.04, (0.27, 0, 0.09), colour("soot", "#141010", 0.9), r, rot=(0, PI / 2, 0), segs=8)
    limb("cord", (-0.2, 0, 0.12), (0.1, 0.12, 0.03), 0.012, 0.012, M["vine"], r, segs=4)


def it_shell_necklace(r):
    for k in range(14):
        a = k * 2 * PI / 14
        sphere("bead%d" % k, 0.022, (math.cos(a) * 0.2, math.sin(a) * 0.2, 0.02), M["vine"], r)
    for k in range(5):                                       # little shells hung round the front
        a = PI + (k - 2) * 0.42
        spiral(r, "ns%d" % k, (math.cos(a) * 0.21, math.sin(a) * 0.21, 0.0), 0.45, yaw=a,
               mat_a=M["shell"] if k % 2 else M["shell_pink"])


def build_hermit_crab():
    """Tucked in, it's just a shell on the sand. Walking, legs, claws and eye stalks come out."""
    root = empty("root")
    body = empty("body", (0, 0, 0), root)
    spiral(body, "home", (-0.03, 0, 0.0), 1.25, mat_a=M["shell"], mat_b=M["shell_dark"])
    crab = []
    before = set(COLL.objects)
    sphere("face", 0.07, (0.15, 0, 0.07), M["crab"], body, scale=(0.9, 1.1, 0.8))
    for sy in (1, -1):
        limb("stalk", (0.18, sy * 0.03, 0.1), (0.2, sy * 0.05, 0.19), 0.01, 0.008, M["crab"], body, segs=4)
        sphere("eye", 0.018, (0.2, sy * 0.05, 0.2), M["black"], body)
    claws = []
    for sy in (1, -1):
        c = empty("claw", (0.17, sy * 0.07, 0.06), body)
        big = 1.3 if sy > 0 else 0.9                         # one big pincer, one small
        limb("arm", (0, 0, 0), (0.08, sy * 0.03, 0.0), 0.022, 0.02, M["crab"], c, segs=4)
        sphere("pincer", 0.04 * big, (0.11, sy * 0.035, 0.0), M["crab_dark"], c, scale=(1.3, 0.8, 0.7))
        claws.append(c)
    legs = []
    for i in range(3):
        for sy in (1, -1):
            hp = empty("leg", (0.11 - i * 0.04, sy * 0.06, 0.05), body)
            limb("thigh", (0, 0, 0), (0.0, sy * 0.1, 0.02), 0.014, 0.012, M["crab"], hp, segs=4)
            limb("shin", (0.0, sy * 0.1, 0.02), (0.02, sy * 0.14, -0.05), 0.012, 0.006, M["crab_dark"], hp, segs=4)
            legs.append((hp, i, sy))
    crab = [o for o in COLL.objects if o not in before]

    def pose(anim, t):
        out = anim != "idle"
        for o in crab:
            o.hide_render = not out
        body.location = (0, 0, 0.0 if out else -0.03)        # tucked: sits down on the sand
        body.rotation_euler = (0, 0, 0)
        for c in claws:
            c.rotation_euler = (0, 0, 0)
        for hp, i, sy in legs:
            hp.rotation_euler = (0, 0, 0)
        if anim == "walk":                                   # scuttle: legs ripple, shell rocks
            for hp, i, sy in legs:
                ph = 2 * PI * t + i * 2.1 + (0 if sy > 0 else PI)
                hp.rotation_euler.z = 0.45 * math.sin(ph)
                hp.rotation_euler.x = 0.2 * max(0.0, math.cos(ph)) * sy
            body.rotation_euler.x = 0.08 * math.sin(4 * PI * t)
            body.location.z = 0.01 * abs(math.sin(4 * PI * t))
        elif anim == "attack":
            k = min(2, int(t * 3 + 0.01))
            for c in claws:
                c.rotation_euler.y = [-0.5, 0.35, 0.1][k]
            body.rotation_euler.y = [-0.1, 0.12, 0.05][k]
    return root, pose


ASSETS["animal_hermit_crab"] = (lambda: build_hermit_crab()[:2], CHAR_ANIMS, (96, 96), 0.0)
for _it in ("shell_knife", "shell_horn", "shell_necklace"):
    ASSETS["item_" + _it] = (item_builder(globals()["it_" + _it]), {"idle": 1}, (128, 128), 0.08, 2)

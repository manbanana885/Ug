# Ug - animal models (exec'd by build_assets.py, shares its helpers: empty, sphere, limb, box, cyl, rock, M, mat ...)
# Two parametric bodies (biped dinosaur, quadruped) plus per-species decorations. Every animal faces +X,
# origin on the ground under its hips; anims: idle 1, walk 4, attack 3 (CHAR_ANIMS).


def mats(key, main, dark, belly):
    for suffix, col in (("", main), ("_d", dark), ("_b", belly)):
        if key + suffix not in M:
            mat(key + suffix, col)
    return M[key], M[key + "_d"], M[key + "_b"]


def colour(key, hexcol, rough=0.8):
    if key not in M:
        mat(key, hexcol, rough)
    return M[key]


# ---------------------------------------------------------------- biped dinosaur
def biped(m, d, b, s=1.0, hip=0.95, blen=1.0, bw=1.0, neck=(0.3, 0.4), nr=1.0, head=1.0, snout=0.42,
          tail=1.0, arms=1.0, legs=1.0, jaw_open=0.55):
    """Generalised version of the raptor. s scales everything; hip is hip height before scaling."""
    root = empty("root")
    body = empty("body", (0, 0, 0), root)
    H = hip * s
    k = H / 0.95                                   # leg geometry follows hip height
    sphere("torso", 0.4 * s, (0, 0, H), m, body, scale=(1.5 * blen, 0.72 * bw, 0.78), segs=10, rings=7)
    sphere("belly", 0.36 * s, (0.05 * s, 0, H - 0.09 * s), b, body, scale=(1.35 * blen, 0.62 * bw, 0.6), segs=10, rings=6)
    sphere("back", 0.36 * s, (-0.05 * s, 0, H + 0.08 * s), d, body, scale=(1.5 * blen, 0.6 * bw, 0.6), segs=10, rings=7)
    tail_e = empty("tail", (-0.5 * s * blen, 0, H + 0.05 * s), body)
    limb("tail1", (0, 0, 0), (-0.7 * s * tail, 0, 0.08 * s), 0.24 * s * bw, 0.13 * s * bw, m, tail_e, segs=8)
    limb("tail2", (-0.68 * s * tail, 0, 0.08 * s), (-1.4 * s * tail, 0, 0.12 * s), 0.13 * s * bw, 0.02 * s, m, tail_e, segs=7)
    limb("tback", (0, 0, 0.06 * s), (-0.9 * s * tail, 0, 0.13 * s), 0.17 * s * bw, 0.06 * s, d, tail_e, segs=8)
    neck_e = empty("neck", (0.48 * s * blen, 0, H + 0.13 * s), body)
    nx, nz = neck[0] * s, neck[1] * s
    limb("neckm", (0, 0, 0), (nx, 0, nz), 0.17 * s * nr, 0.11 * s * nr, m, neck_e, segs=8)
    head_e = empty("head", (nx + 0.04 * s, 0, nz + 0.07 * s), neck_e)
    hs = s * head
    sphere("cranium", 0.15 * hs, (0, 0, 0), m, head_e, scale=(1.3, 0.85, 0.85))
    limb("snout", (0.1 * hs, 0, 0.0), (snout * hs, 0, -0.03 * hs), 0.11 * hs, 0.05 * hs, m, head_e, segs=7)
    jaw = empty("jaw", (0.04 * hs, 0, -0.07 * hs), head_e)
    limb("jawm", (0, 0, 0), ((snout - 0.08) * hs, 0, -0.02 * hs), 0.07 * hs, 0.03 * hs, b, jaw, segs=6)
    for sy in (0.09, -0.09):
        sphere("eye", 0.04 * hs, (0.07 * hs, sy * hs, 0.05 * hs), M["eye_yellow"], head_e)
        sphere("pupil", 0.022 * hs, (0.1 * hs, sy * 1.15 * hs, 0.055 * hs), M["black"], head_e)
    leg = {}
    for side, sy in (("L", 0.2), ("R", -0.2)):
        hp = empty("hip" + side, (0.05 * s, sy * s * bw, H - 0.03 * s), body)
        limb("thigh", (0, 0, 0), (0.18 * k, 0, -0.38 * k), 0.15 * s * legs, 0.09 * s * legs, m, hp)
        limb("shin", (0.18 * k, 0, -0.38 * k), (-0.08 * k, 0, -0.7 * k), 0.08 * s * legs, 0.05 * s * legs, m, hp)
        limb("meta", (-0.08 * k, 0, -0.7 * k), (0.0, 0, -0.9 * k), 0.045 * s * legs, 0.04 * s * legs, d, hp)
        box("foot", (0.24 * k, 0.1 * s * legs, 0.05 * k), (0.08 * k, 0, -0.9 * k), d, hp)
        leg[side] = hp
    if arms:
        for side, sy in (("L", 0.16), ("R", -0.16)):
            a0 = (0.45 * s * blen, sy * s * bw, H)
            a1 = (a0[0] + 0.15 * s * arms, sy * s * bw * 1.1, H - 0.2 * s * arms)
            limb("arm", a0, a1, 0.045 * s, 0.03 * s, m, body, segs=5)
    parts = {"root": root, "body": body, "head": head_e, "neck": neck_e, "tail": tail_e, "jaw": jaw, "hs": hs, "s": s, "H": H}

    def pose(anim, t):
        for ob in (leg["L"], leg["R"], tail_e, neck_e, head_e, jaw, body):
            ob.rotation_euler = (0, 0, 0)
        body.location = (0, 0, 0)
        if anim == "walk":
            w = math.sin(2 * PI * t)
            leg["L"].rotation_euler.y = 0.55 * w
            leg["R"].rotation_euler.y = -0.55 * w
            tail_e.rotation_euler.z = 0.15 * w
            neck_e.rotation_euler.y = 0.08 * math.cos(4 * PI * t)
            body.location.z = 0.04 * s * abs(math.cos(2 * PI * t))
        elif anim == "attack":
            q = min(2, int(t * 3 + 0.01))
            neck_e.rotation_euler.y = [-0.25, 0.45, 0.25][q]
            jaw.rotation_euler.y = [0.0, jaw_open, 0.2][q]
            body.rotation_euler.y = [-0.08, 0.1, 0.05][q]
            tail_e.rotation_euler.y = [0.1, -0.15, -0.05][q]
        else:
            jaw.rotation_euler.y = 0.08
    return root, pose, parts


# ---------------------------------------------------------------- quadruped
def quad(m, d, b, L=2.0, H=1.0, W=0.6, D=0.7, leg_r=0.12, neck=(0.4, 0.3), nr=None, head_r=0.25, snout=0.3,
         tail=0.6, tail_r=None, front=0.0, sprawl=0.0, jaw=True):
    """L/W/D body size, H belly height, front = extra front-leg length (hyena slope), sprawl = lizard legs."""
    root = empty("root")
    body = empty("body", (0, 0, 0), root)
    zc = H + D * 0.42 + front * 0.5
    tilt = math.atan2(front, L * 0.66)
    torso = empty("torso", (0, 0, zc), body, (0, -tilt, 0))
    sphere("torso_m", 0.5, (0, 0, 0), m, torso, scale=(L, W, D), segs=12, rings=8)
    sphere("torso_b", 0.45, (0.05 * L, 0, -0.12 * D), b, torso, scale=(L * 0.85, W * 0.8, D * 0.7), segs=10, rings=6)
    sphere("torso_d", 0.45, (-0.02 * L, 0, 0.16 * D), d, torso, scale=(L * 0.9, W * 0.75, D * 0.6), segs=10, rings=6)
    legs = {}
    for name, lx, sy in (("FL", 0.32, 1), ("FR", 0.32, -1), ("BL", -0.32, 1), ("BR", -0.32, -1)):
        extra = front if lx > 0 else 0.0
        hz = H + D * 0.2 + extra
        hp = empty("leg" + name, (lx * L, sy * W * 0.3, hz), body)
        r = leg_r * (1.1 if lx < 0 else 1.0)
        limb("upper", (0, 0, 0), (0.03 * L * (1 if lx > 0 else -1), 0, -hz * 0.55), r * 1.3, r, m, hp, segs=7)
        limb("lower", (0.03 * L * (1 if lx > 0 else -1), 0, -hz * 0.55), (0, 0, -hz + r * 0.5), r, r * 0.85, m, hp, segs=7)
        cyl("foot", r * 1.05, r * 0.7, (0.02 * L, 0, -hz + r * 0.35), d, hp, segs=7)
        legs[name] = (hp, sy)
    nk = empty("neck", (0.42 * L, 0, zc + D * 0.12 + front * 0.3), body)
    nx, nz = neck
    nr = nr or head_r * 0.8
    limb("neckm", (0, 0, 0), (nx, 0, nz), nr * 1.25, nr, m, nk, segs=8)
    hd = empty("head", (nx, 0, nz), nk)
    sphere("skull", head_r, (0, 0, 0), m, hd, scale=(1.25, 0.9, 0.9), segs=10, rings=7)
    if snout:
        limb("snout", (head_r * 0.6, 0, -head_r * 0.1), (head_r * 0.6 + snout, 0, -head_r * 0.35), head_r * 0.62,
             head_r * 0.42, m, hd, segs=8)
    jw = None
    if jaw and snout:
        jw = empty("jaw", (head_r * 0.5, 0, -head_r * 0.45), hd)
        limb("jawm", (0, 0, 0), (snout * 0.9, 0, -head_r * 0.05), head_r * 0.35, head_r * 0.22, b, jw, segs=6)
    for sy in (0.55, -0.55):
        sphere("eye", head_r * 0.13, (head_r * 0.75, sy * head_r, head_r * 0.25), M["black"], hd)
    tl = empty("tail", (-0.48 * L, 0, zc + D * 0.1 - front * 0.3), body)
    tr = tail_r or max(0.03, W * 0.12)
    if tail:
        limb("tailm", (0, 0, 0), (-tail, 0, -tail * 0.25), tr, tr * 0.25, m, tl, segs=7)
    parts = {"root": root, "body": body, "torso": torso, "head": hd, "neck": nk, "tail": tl, "jaw": jw,
             "legs": legs, "zc": zc, "L": L, "W": W, "D": D, "H": H, "head_r": head_r, "tail_len": tail}

    def pose(anim, t):
        for hp, sy in legs.values():
            hp.rotation_euler = (sprawl * sy, 0, 0)
        for ob in (nk, hd, tl, body):
            ob.rotation_euler = (0, 0, 0)
        if jw:
            jw.rotation_euler = (0, 0, 0)
        body.location = (0, 0, 0)
        if anim == "walk":
            w = math.sin(2 * PI * t)
            for name, (hp, sy) in legs.items():
                diag = 1 if name in ("FL", "BR") else -1
                hp.rotation_euler.y = 0.42 * w * diag
            nk.rotation_euler.y = 0.06 * math.cos(4 * PI * t)
            tl.rotation_euler.z = 0.2 * w
            body.location.z = 0.03 * max(0.3, H) * abs(math.cos(2 * PI * t))
        elif anim == "attack":
            q = min(2, int(t * 3 + 0.01))
            nk.rotation_euler.y = [-0.3, 0.45, 0.2][q]                 # rear back, then lunge / gore
            body.rotation_euler.y = [-0.1, 0.08, 0.03][q]
            legs["FL"][0].rotation_euler.y = [-0.5, 0.3, 0.0][q]
            legs["FR"][0].rotation_euler.y = [-0.4, 0.25, 0.0][q]
            if jw:
                jw.rotation_euler.y = [0.0, 0.5, 0.15][q]
        else:
            if jw:
                jw.rotation_euler.y = 0.05
    return root, pose, parts


def tail_swing(pose, p, lift=0.0):
    """Swap a quadruped's head-butt for a tail swing: wind up, whip the tail round (the body turns into it, the
    head looks back along it), follow through. 6 attack frames; the hit lands on frame 3."""
    body, tl, nk = p["body"], p["tail"], p["neck"]
    BODY = [-0.25, -0.4, 0.15, 0.5, 0.35, 0.1]           # the body turns with the tail: the tip sweeps a wide arc
    TAIL = [-0.5, -0.75, 0.45, 0.95, 0.6, 0.15]
    LIFT = [0.05, 0.1, 0.2, 0.25, 0.15, 0.05]

    def swing_pose(anim, t):
        pose("idle" if anim == "attack" else anim, t)
        if anim == "attack":
            q = min(5, int(t * 6 + 0.01))
            body.rotation_euler.z = BODY[q]
            body.rotation_euler.x = -0.06 * BODY[q]                  # leans into the swing
            tl.rotation_euler.y = lift * LIFT[q] * 4
            tl.rotation_euler.z = TAIL[q]
            nk.rotation_euler.z = -0.7 * BODY[q]                       # watching what it's hitting
            for name, (hp, sy) in p["legs"].items():                   # feet braced wide
                hp.rotation_euler.x = 0.12 * sy
    return swing_pose


def horn(name, p0, p1, r, parent, m=None, segs=6):
    return limb(name, p0, p1, r, r * 0.08, m or M["bone"], parent, segs=segs)


def ears(hd, r, m, pointy=True, spread=0.55, up=0.75):
    for sy in (spread, -spread):
        if pointy:
            limb("ear", (0, sy * r, up * r), (-0.1 * r, sy * r * 1.2, up * r + r * 0.6), r * 0.28, r * 0.03, m, hd, segs=4)
        else:
            sphere("ear", r * 0.28, (-0.05 * r, sy * r, up * r), m, hd, scale=(0.5, 1, 1))


# ---------------------------------------------------------------- species: carnivores
def build_compy():
    m, d, b = mats("compy", "#7a9a40", "#4a6a2a", "#d0c890")
    root, pose, p = biped(m, d, b, s=0.4, neck=(0.33, 0.42), head=1.1)
    return root, pose


def build_dilo():
    m, d, b = mats("dilo", "#b8a040", "#6e5a28", "#e4d498")
    root, pose, p = biped(m, d, b, s=1.45, neck=(0.32, 0.45), head=1.05, snout=0.48)
    hs, hd = p["hs"], p["head"]
    crest = colour("dilo_crest", "#c4402c")
    for sy in (0.045, -0.045):
        box("crest", (0.34 * hs, 0.02 * hs, 0.13 * hs), (0.12 * hs, sy * hs, 0.14 * hs), crest, hd, (0, 0.15, 0))
    for k in range(5):
        a = -0.9 + k * 0.45
        limb("frill", (-0.1 * hs, 0, 0), (-0.14 * hs, math.sin(a) * 0.32 * hs, math.cos(a) * 0.22 * hs), 0.05 * hs, 0.01 * hs, crest, hd, segs=4)
    return root, pose


def build_utah():
    m, d, b = mats("utah", "#80603e", "#4a3220", "#cdb68e")
    root, pose, p = biped(m, d, b, s=1.9, neck=(0.3, 0.42), head=1.0, arms=1.3)
    s, body = p["s"], p["body"]
    feather = colour("utah_f", "#3a2a1c")
    for k in range(7):
        limb("quill", (0.2 * s - 0.15 * s * k, 0, p["H"] + 0.25 * s), (0.1 * s - 0.15 * s * k, 0, p["H"] + 0.42 * s),
             0.06 * s, 0.01 * s, feather, body, segs=4)
    for sy in (0.17, -0.17):
        limb("wingf", (0.5 * s, sy * s, p["H"] - 0.05 * s), (0.35 * s, sy * s * 1.5, p["H"] - 0.35 * s), 0.08 * s, 0.01 * s, feather, body, segs=4)
    return root, pose


def build_trex():
    m, d, b = mats("trex", "#6e6c44", "#3c3a24", "#aaa274")
    root, pose, p = biped(m, d, b, s=3.3, neck=(0.24, 0.3), nr=1.3, head=1.7, snout=0.5, arms=0.35, bw=1.1, jaw_open=0.7)
    return root, pose


def build_ptera():
    root = empty("root")
    body = empty("body", (0, 0, 0), root)
    m, d, b = mats("ptera", "#8a7058", "#4e3a2a", "#d8c8a8")
    sphere("body", 0.32, (0, 0, 0), m, body, scale=(1.4, 0.7, 0.6))
    sphere("chest", 0.28, (0.12, 0, -0.05), b, body, scale=(1.2, 0.6, 0.5))
    nk = empty("neck", (0.38, 0, 0.05), body)
    limb("neckm", (0, 0, 0), (0.35, 0, 0.15), 0.1, 0.07, m, nk, segs=6)
    hd = empty("head", (0.38, 0, 0.17), nk)
    sphere("skull", 0.12, (0, 0, 0), m, hd, scale=(1.4, 0.8, 0.9))
    limb("beak", (0.1, 0, -0.01), (0.85, 0, -0.08), 0.07, 0.006, colour("ptera_beak", "#d8b040"), hd, segs=5)
    limb("crest", (-0.05, 0, 0.06), (-0.7, 0, 0.32), 0.08, 0.01, colour("ptera_crest", "#c04a2a"), hd, segs=4)
    for sy in (0.06, -0.06):
        sphere("eye", 0.025, (0.08, sy, 0.04), M["black"], hd)
    wings = {}
    for side, sy in (("L", 1), ("R", -1)):
        sh = empty("wing" + side, (0.15, sy * 0.18, 0.05), body)
        for k in range(5):
            span0, span1 = k * 0.42, (k + 1) * 0.42
            chord = 0.75 * (1 - k / 5.5)
            box("memb%d" % k, (chord, 0.44, 0.025), (-0.15 - chord * 0.3 + k * 0.05, sy * (span0 + span1) / 2, 0), d if k % 2 else m, sh)
        limb("bone", (0, 0, 0.02), (0.1, sy * 2.1, 0.02), 0.045, 0.012, b, sh, segs=4)
        wings[side] = (sh, sy)
    limb("tail", (-0.4, 0, 0), (-0.75, 0, -0.05), 0.05, 0.01, m, body, segs=4)
    for sy in (0.1, -0.1):
        limb("leg", (-0.25, sy, -0.12), (-0.45, sy * 1.4, -0.3), 0.04, 0.02, m, body, segs=4)

    def pose(anim, t):
        nk.rotation_euler = (0, 0, 0)
        body.rotation_euler = (0, 0, 0)
        for sh, sy in wings.values():
            sh.rotation_euler = (0, 0, 0)
        if anim == "walk":                     # flapping
            a = 0.55 * math.sin(2 * PI * t)
            for sh, sy in wings.values():
                sh.rotation_euler.x = -a * sy
        elif anim == "attack":                 # dive: wings swept back, beak forward
            q = min(2, int(t * 3 + 0.01))
            body.rotation_euler.y = [0.2, 0.45, 0.2][q]
            for sh, sy in wings.values():
                sh.rotation_euler = (-0.35 * sy * [0.5, 1, 0.3][q], 0, sy * [0.3, 0.6, 0.2][q])
        else:
            for sh, sy in wings.values():
                sh.rotation_euler.x = 0.08 * sy            # gliding
    return root, pose


def build_spino():
    m, d, b = mats("spino", "#3e5c6a", "#24384a", "#a8b8a0")
    root, pose, p = biped(m, d, b, s=3.0, neck=(0.3, 0.32), head=1.15, snout=0.8, arms=0.8, tail=1.2)
    s, body, H = p["s"], p["body"], p["H"]
    sail = colour("spino_sail", "#a8583a")
    for k in range(9):
        x = 0.55 * s - k * 0.14 * s
        h = 0.65 * s * math.sin(PI * (k + 0.7) / 9.5)
        box("sail%d" % k, (0.16 * s, 0.03 * s, h), (x, 0, H + 0.25 * s + h / 2), sail if k % 2 else d, body)
    return root, pose


def build_direwolf():
    m, d, b = mats("wolf", "#7c7c78", "#4a4a4a", "#bab6aa")
    root, pose, p = quad(m, d, b, L=1.4, H=0.45, W=0.5, D=0.55, leg_r=0.065, neck=(0.25, 0.25), head_r=0.17,
                         snout=0.26, tail=0.6, tail_r=0.1)
    ears(p["head"], 0.17, d)
    sphere("nose", 0.04, (0.17 * 0.6 + 0.27, 0, -0.06), M["black"], p["head"])
    return root, pose


def build_smilodon():
    m, d, b = mats("smilo", "#c29a5a", "#7a5a30", "#e2d2aa")
    root, pose, p = quad(m, d, b, L=1.8, H=0.45, W=0.62, D=0.72, leg_r=0.11, neck=(0.25, 0.2), head_r=0.22,
                         snout=0.18, tail=0.28, tail_r=0.07)
    hd, r = p["head"], 0.22
    ears(hd, r, d, pointy=False)
    for sy in (0.07, -0.07):
        horn("sabre", (0.3, sy, -0.12), (0.34, sy, -0.42), 0.035, hd, M["white"], segs=5)
    return root, pose


def build_cavebear():
    m, d, b = mats("bear", "#5c4029", "#3a2818", "#6c4c32")
    root, pose, p = quad(m, d, b, L=2.2, H=0.5, W=1.1, D=1.15, leg_r=0.2, neck=(0.3, 0.18), head_r=0.32,
                         snout=0.24, tail=0.12, tail_r=0.08)
    ears(p["head"], 0.32, d, pointy=False)
    sphere("nose", 0.06, (0.32 * 0.6 + 0.25, 0, -0.1), M["black"], p["head"])
    sphere("hump", 0.45, (0.35, 0, p["zc"] + 0.4), m, p["body"], scale=(1.2, 1.1, 0.7))
    return root, pose


def build_hyena():
    m, d, b = mats("hyena", "#a8906a", "#4a3a28", "#c8b48e")
    root, pose, p = quad(m, d, b, L=1.4, H=0.42, W=0.5, D=0.62, leg_r=0.07, front=0.22, neck=(0.25, 0.25),
                         head_r=0.18, snout=0.2, tail=0.35, tail_r=0.06)
    ears(p["head"], 0.18, d, pointy=False)
    for k in range(9):
        x = random.Random(k).uniform(-0.55, 0.55)
        sphere("spot", 0.07, (x, (k % 3 - 1) * 0.22, 0.05 * (k % 2)), d, p["torso"], scale=(1, 0.5, 1))
    for k in range(5):
        limb("mane", (0.3 - k * 0.12, 0, 0.3), (0.28 - k * 0.12, 0, 0.42), 0.05, 0.01, d, p["torso"], segs=4)
    return root, pose


def build_megalania():
    m, d, b = mats("mega", "#6c6650", "#3e3a2e", "#a29c82")
    root, pose, p = quad(m, d, b, L=2.4, H=0.15, W=0.75, D=0.42, leg_r=0.09, neck=(0.3, 0.05), head_r=0.2,
                         snout=0.35, tail=2.0, tail_r=0.2, sprawl=0.6)
    for k in range(14):
        rr = random.Random(k + 50)
        sphere("speck", 0.05, (rr.uniform(-1.0, 1.0), rr.uniform(-0.3, 0.3), 0.15), colour("mega_s", "#c8b878"), p["torso"], scale=(1, 1, 0.4))
    tongue = colour("tongue", "#c03040")
    for sy in (0.03, -0.03):
        limb("tongue", (0.62, 0, -0.1), (0.8, sy * 3, -0.1), 0.015, 0.004, tongue, p["head"], segs=3)
    return root, pose


# ---------------------------------------------------------------- species: dinosaur herbivores
def build_galli():
    m, d, b = mats("galli", "#c8a868", "#8a6a40", "#ece0c0")
    root, pose, p = biped(m, d, b, s=1.0, hip=1.2, neck=(0.32, 0.78), nr=0.55, head=0.7, snout=0.5, bw=0.8,
                          tail=0.9, arms=0.9, legs=0.85, jaw_open=0.3)
    return root, pose


def build_para():
    m, d, b = mats("para", "#5a8a6a", "#3a5a48", "#d8d0a0")
    root, pose, p = biped(m, d, b, s=2.2, neck=(0.32, 0.5), head=1.0, snout=0.5, arms=1.2, bw=1.1, jaw_open=0.3)
    hs, hd = p["hs"], p["head"]
    limb("crest", (0.0, 0, 0.1 * hs), (-0.65 * hs, 0, 0.4 * hs), 0.065 * hs, 0.045 * hs, d, hd, segs=6)
    for k in range(5):
        box("stripe%d" % k, (0.08 * p["s"], 0.65 * p["s"], 0.04 * p["s"]), (0.25 * p["s"] - k * 0.17 * p["s"], 0, p["H"] + 0.3 * p["s"]), d, p["body"])
    return root, pose


def build_pachy():
    m, d, b = mats("pachy", "#8a7a5a", "#5a4a34", "#d2c294")
    root, pose, p = biped(m, d, b, s=1.25, neck=(0.3, 0.38), head=1.25, snout=0.32, jaw_open=0.25)
    hs, hd = p["hs"], p["head"]
    dome = colour("pachy_dome", "#cbbb92")
    sphere("dome", 0.15 * hs, (-0.01 * hs, 0, 0.1 * hs), dome, hd, scale=(1.1, 0.95, 0.85))
    for k in range(7):
        a = PI * 0.35 + k * PI * 0.3 / 6 + PI
        sphere("knob", 0.03 * hs, (math.cos(a) * 0.14 * hs, math.sin(a + 0.6) * 0.12 * hs, 0.04 * hs), d, hd)
    return root, pose


def build_trike():
    m, d, b = mats("trike", "#7a8a5a", "#4a5a38", "#c2c292")
    root, pose, p = quad(m, d, b, L=3.6, H=0.75, W=1.45, D=1.45, leg_r=0.24, neck=(0.4, 0.05), head_r=0.45,
                         snout=0.45, tail=1.4, tail_r=0.25)
    hd = p["head"]
    frill = colour("trike_frill", "#a86a40")
    cyl("frill", 0.85, 0.08, (-0.25, 0, 0.35), frill, hd, (0, math.radians(-65), 0), segs=12)
    cyl("frill_rim", 0.9, 0.05, (-0.27, 0, 0.36), d, hd, (0, math.radians(-65), 0), segs=12)
    for sy in (0.22, -0.22):
        horn("brow", (0.25, sy, 0.3), (0.95, sy * 1.3, 0.75), 0.09, hd)
    horn("nose", (0.85, 0, -0.05), (1.05, 0, 0.25), 0.07, hd)
    limb("beak", (0.85, 0, -0.2), (1.1, 0, -0.35), 0.12, 0.02, colour("beak_dark", "#3a3428"), hd, segs=5)
    return root, pose


def build_stego():
    m, d, b = mats("stego", "#6a7a4a", "#3a4a2a", "#c2ba82")
    root, pose, p = quad(m, d, b, L=4.0, H=0.7, W=1.15, D=1.45, leg_r=0.2, neck=(0.4, -0.25), head_r=0.22,
                         snout=0.3, tail=1.9, tail_r=0.22)
    plate = colour("stego_plate", "#b4623a")
    for k in range(9):
        x = 1.3 - k * 0.33
        h = 0.75 * math.sin(PI * (k + 1) / 10) + 0.2
        for sy in ((0.1,) if k % 2 else (-0.1,)):
            box("plate%d" % k, (0.45 * h + 0.1, 0.06, h), (x, sy, p["zc"] + 0.62 + h / 2 - 0.1), plate, p["body"], (0, 0.25, 0))
    for sy in (0.15, -0.15):
        for k in (0, 1):
            horn("spike", (-1.4 - k * 0.3, 0, -0.35 - k * 0.08), (-1.55 - k * 0.3, sy * 4, -0.15 - k * 0.08), 0.07, p["tail"])
    return root, tail_swing(pose, p, lift=0.15)


def build_ankylo():
    m, d, b = mats("ankylo", "#8a7a5a", "#5a4a34", "#cab892")
    root, pose, p = quad(m, d, b, L=3.2, H=0.4, W=1.75, D=0.95, leg_r=0.2, neck=(0.25, 0.0), head_r=0.32,
                         snout=0.2, tail=1.7, tail_r=0.24)
    for i in range(6):
        for j in range(4):
            x = -1.2 + i * 0.48
            y = (-0.6 + j * 0.4) * (1 - abs(x) / 2.4)
            horn("knob", (x, y, 0.3), (x, y * 1.15, 0.5), 0.12, p["torso"], d, segs=5)
    for sy in (1, -1):
        for k in range(4):
            horn("sidespike", (0.9 - k * 0.6, sy * 0.75, 0.0), (0.9 - k * 0.6, sy * 1.05, 0.05), 0.1, p["torso"], M["bone"], segs=5)
    rock("club", 0.32, (-1.75, 0, -0.42), d, p["tail"], scale=(1.1, 1.3, 0.8), jag=0.15)
    return root, tail_swing(pose, p, lift=0.3)


def build_bronto():
    m, d, b = mats("bronto", "#7c8292", "#4c5262", "#b2b6ba")
    root, pose, p = quad(m, d, b, L=5.0, H=1.8, W=1.9, D=2.1, leg_r=0.38, neck=(1.7, 3.4), nr=0.32, head_r=0.34,
                         snout=0.32, tail=4.0, tail_r=0.5)
    return root, pose


# ---------------------------------------------------------------- species: paleolithic herbivores
def build_mammoth():
    m, d, b = mats("mammoth", "#7a4a2a", "#4a2a14", "#5c3620")
    root, pose, p = quad(m, d, b, L=3.2, H=1.2, W=1.75, D=2.0, leg_r=0.36, neck=(0.35, 0.35), head_r=0.62,
                         snout=0, tail=0.5, tail_r=0.07, jaw=False)
    hd = p["head"]
    sphere("hump", 0.7, (0.6, 0, p["zc"] + 0.85), m, p["body"], scale=(1.1, 1.0, 0.75))
    sphere("crown", 0.42, (0.0, 0, 0.45), m, hd)
    for sy in (0.6, -0.6):
        sphere("ear", 0.25, (-0.1, sy, 0.2), d, hd, scale=(0.4, 1, 1.2))
    pts = [Vector((0.65, 0, -0.1)), Vector((0.85, 0, -0.6)), Vector((0.9, 0, -1.1)), Vector((0.85, 0, -1.5)), Vector((0.98, 0, -1.7))]
    for k in range(4):
        limb("trunk%d" % k, pts[k], pts[k + 1], 0.2 - k * 0.04, 0.17 - k * 0.04, m, hd, segs=7)
    for sy in (0.28, -0.28):
        tp = [Vector((0.6, sy, -0.35)), Vector((1.1, sy * 1.2, -0.85)), Vector((1.6, sy * 1.6, -0.6)), Vector((1.75, sy * 1.2, -0.1))]
        for k in range(3):
            limb("tusk%d" % k, tp[k], tp[k + 1], 0.09 - k * 0.025, 0.065 - k * 0.025, M["bone"], hd, segs=6)
    return root, pose


def build_rhino():
    m, d, b = mats("rhino", "#6c5c4a", "#3e3428", "#8a7a64")
    root, pose, p = quad(m, d, b, L=3.0, H=0.65, W=1.3, D=1.4, leg_r=0.24, neck=(0.35, -0.05), head_r=0.42,
                         snout=0.45, tail=0.4, tail_r=0.05)
    hd = p["head"]
    horn("horn1", (0.85, 0, -0.05), (1.25, 0, 0.75), 0.17, hd, colour("horn_dark", "#5a4a38"))
    horn("horn2", (0.45, 0, 0.25), (0.6, 0, 0.6), 0.12, hd, colour("horn_dark", "#5a4a38"))
    ears(hd, 0.42, d, spread=0.45, up=0.7)
    return root, pose


def build_sloth():
    m, d, b = mats("sloth", "#6a5038", "#4a3624", "#8a7050")
    root, pose, p = quad(m, d, b, L=2.6, H=0.7, W=1.4, D=1.65, leg_r=0.3, front=0.25, neck=(0.25, 0.4), head_r=0.32,
                         snout=0.22, tail=0.9, tail_r=0.25)
    for name in ("FL", "FR"):
        hp, sy = p["legs"][name]
        for k in range(3):
            horn("claw", (0.1, (k - 1) * 0.08, -p["H"] - 0.2), (0.38, (k - 1) * 0.1, -p["H"] - 0.38), 0.05, hp, M["bone"])
    return root, pose


def build_glypto():
    """A giant armadillo-cousin: a high domed shell tiled with plates, an armoured cap, a ringed club tail."""
    m, d, b = mats("glypto", "#8a6a48", "#5a4430", "#a88a68")
    root, pose, p = quad(m, d, b, L=1.6, H=0.25, W=1.2, D=0.8, leg_r=0.14, neck=(0.5, 0.05), head_r=0.24,
                         snout=0.14, tail=1.0, tail_r=0.2)
    shell = colour("glypto_shell", "#9a7a52")
    plate = colour("glypto_plate", "#6e5234")
    boss = colour("glypto_boss", "#c0a070")
    tor = p["torso"]
    ax, ay, az = 1.1, 0.83, 0.68                       # the dome's semi-axes
    cz = 0.12
    sphere("shell", 0.5, (0, 0, cz), shell, tor, scale=(2.2, 1.66, 1.36), segs=16, rings=10)
    # plates tiled over the dome, each lying flat on the surface
    for i in range(9):
        for j in range(7):
            u = (i - 4) / 4.0 * 1.15 + (0.07 if j % 2 else 0.0)
            v = (j - 3) / 3.0 * 1.25
            dx, dy, dz = math.tan(u * 0.85), math.tan(v * 0.8), 1.0
            k = 1.0 / math.sqrt((dx / ax) ** 2 + (dy / ay) ** 2 + (dz / az) ** 2)
            px, py, pz = dx * k, dy * k, dz * k
            if pz < 0.12:
                continue
            nx, ny, nz = px / ax ** 2, py / ay ** 2, pz / az ** 2
            nl = math.sqrt(nx * nx + ny * ny + nz * nz)
            nx, ny, nz = nx / nl, ny / nl, nz / nl
            rot = (-math.asin(max(-1, min(1, ny))), math.atan2(nx, nz), 0)
            sphere("plate", 0.1, (px + nx * 0.01, py + ny * 0.01, cz + pz + nz * 0.01), plate, tor,
                   scale=(1.0, 1.0, 0.28), rot=rot, segs=6, rings=3)
            sphere("boss", 0.045, (px + nx * 0.035, py + ny * 0.035, cz + pz + nz * 0.035), boss, tor,
                   scale=(1.0, 1.0, 0.4), rot=rot, segs=6, rings=3)
    # a skirt of armour round the rim
    for k in range(22):
        a = k * 2 * PI / 22
        rock("rim%d" % k, 0.11, (math.cos(a) * ax * 0.98, math.sin(a) * ay * 0.98, cz + 0.02), plate, tor,
             scale=(1.2, 1.2, 0.7), jag=0.1)
    # armoured head cap
    hd = p["head"]
    sphere("cap", 0.2, (0.02, 0, 0.12), plate, hd, scale=(1.2, 1.05, 0.45), segs=8, rings=5)
    for sy in (0.12, -0.12):
        sphere("eye", 0.035, (0.14, sy, 0.05), colour("black", "#0c0a08"), hd)
    # ringed tail ending in a spiked club
    for k in range(5):
        cyl("ring%d" % k, 0.21 - k * 0.03, 0.09, (-0.12 - k * 0.2, 0, -0.03 - k * 0.05), d, p["tail"],
            (0, PI / 2 - 0.25, 0), segs=8)
    sphere("club", 0.13, (-1.1, 0, -0.29), plate, p["tail"], scale=(1.3, 1, 1))
    for k in range(6):
        a = k * PI / 3
        horn("spike%d" % k, (-1.1, math.cos(a) * 0.1, -0.29 + math.sin(a) * 0.1),
             (-1.12, math.cos(a) * 0.22, -0.29 + math.sin(a) * 0.22), 0.04, p["tail"], boss, segs=4)
    return root, pose


def build_elk():
    m, d, b = mats("elk", "#8a5a34", "#5a3820", "#c8a878")
    root, pose, p = quad(m, d, b, L=2.0, H=0.85, W=0.62, D=0.85, leg_r=0.07, neck=(0.45, 0.6), nr=0.15, head_r=0.18,
                         snout=0.33, tail=0.2, tail_r=0.06)
    hd = p["head"]
    ears(hd, 0.18, d, spread=0.7, up=0.4)
    ant = colour("antler", "#d8c49a")
    for sy in (1, -1):
        base = Vector((-0.02, sy * 0.08, 0.12))
        mid = Vector((-0.12, sy * 0.33, 0.38))
        limb("beam", base, mid, 0.035, 0.03, ant, hd, segs=5)
        box("palm", (0.34, 0.04, 0.24), (-0.2, sy * 0.47, 0.47), ant, hd, (sy * 0.45, -0.3, sy * 0.3))
        for k in range(4):
            horn("tine", (-0.08 - k * 0.08, sy * (0.45 + k * 0.03), 0.55), (-0.05 - k * 0.08, sy * (0.52 + k * 0.04), 0.74), 0.028, hd, ant, segs=4)
        horn("brow", (-0.03, sy * 0.16, 0.2), (0.15, sy * 0.24, 0.3), 0.025, hd, ant, segs=4)
    return root, pose


def build_boar():
    m, d, b = mats("boar", "#4c3c30", "#2a2018", "#6a5444")
    root, pose, p = quad(m, d, b, L=1.3, H=0.32, W=0.62, D=0.72, leg_r=0.08, neck=(0.18, 0.0), head_r=0.24,
                         snout=0.3, tail=0.2, tail_r=0.03)
    hd = p["head"]
    cyl("disc", 0.1, 0.05, (0.15 + 0.3 + 0.02, 0, -0.1), colour("snout_pink", "#9a6a5a"), hd, (0, PI / 2, 0), segs=8)
    for sy in (0.09, -0.09):
        horn("tusk", (0.4, sy, -0.15), (0.45, sy * 1.6, 0.05), 0.03, hd, M["white"], segs=4)
    ears(hd, 0.24, d, spread=0.5, up=0.65)
    for k in range(7):
        limb("bristle", (0.4 - k * 0.12, 0, 0.32), (0.35 - k * 0.12, 0, 0.45), 0.05, 0.01, d, p["torso"], segs=4)
    return root, pose


def build_beaver():
    m, d, b = mats("beaver", "#6a4a2a", "#4a3018", "#8a6a48")
    root, pose, p = quad(m, d, b, L=1.1, H=0.12, W=0.62, D=0.55, leg_r=0.07, neck=(0.12, 0.05), head_r=0.2,
                         snout=0.14, tail=0.0, sprawl=0.3)
    tail_mat = colour("beaver_tail", "#3a2c24")
    scale_mat = colour("beaver_scale", "#2a201a")
    tl = p["tail"]
    # a short fleshy root growing out of the rump, then the flat rounded paddle drooping to the ground
    limb("tail_root", (0.12, 0, 0.0), (-0.22, 0, -0.12), 0.14, 0.09, tail_mat, tl, segs=8)
    sphere("paddle", 0.3, (-0.48, 0, -0.2), tail_mat, tl, scale=(1.25, 0.72, 0.13), rot=(0, 0.22, 0), segs=12, rings=6)
    for k in range(5):                                   # scaly cross-hatching on top
        box("hatch%d" % k, (0.02, 0.36 - abs(k - 2) * 0.07, 0.012), (-0.28 - k * 0.1, 0, -0.14 - k * 0.022),
            scale_mat, tl, (0, 0.22, 0))
    for sy in (0.028, -0.028):                           # buck teeth on the end of the snout
        box("tooth", (0.03, 0.045, 0.085), (0.25, sy, -0.15), colour("beaver_tooth", "#e8b060"), p["head"])
    ears(p["head"], 0.2, d, pointy=False, spread=0.6, up=0.55)
    return root, pose


def build_dodo():
    root = empty("root")
    body = empty("body", (0, 0, 0), root)
    m, d, b = mats("dodo", "#7c8494", "#4e5464", "#c8c4b8")
    sphere("body", 0.32, (0, 0, 0.5), m, body, scale=(1.15, 1.0, 1.0), segs=10, rings=7)
    sphere("belly", 0.28, (0.06, 0, 0.42), b, body, scale=(1.0, 0.9, 0.9))
    for sy in (1, -1):
        sphere("wing", 0.12, (0.0, sy * 0.3, 0.55), d, body, scale=(1.3, 0.4, 0.8))
    for k in range(4):
        limb("tuft", (-0.32, 0, 0.62), (-0.45, (k - 1.5) * 0.06, 0.82 + k % 2 * 0.06), 0.04, 0.01, colour("dodo_tail", "#e8e0d0"), body, segs=4)
    nk = empty("neck", (0.25, 0, 0.7), body)
    limb("neckm", (0, 0, 0), (0.08, 0, 0.22), 0.12, 0.1, m, nk, segs=7)
    hd = empty("head", (0.1, 0, 0.3), nk)
    sphere("skull", 0.14, (0, 0, 0), M["white"], hd, scale=(1.1, 0.9, 0.95))
    beak = colour("dodo_beak", "#e0b830")
    limb("beak", (0.08, 0, -0.02), (0.32, 0, -0.06), 0.08, 0.05, beak, hd, segs=6)
    limb("hook", (0.3, 0, -0.04), (0.36, 0, -0.12), 0.05, 0.01, beak, hd, segs=5)
    for sy in (0.07, -0.07):
        sphere("eye", 0.022, (0.07, sy, 0.04), M["black"], hd)
    legs = {}
    for side, sy in (("L", 0.12), ("R", -0.12)):
        hp = empty("hip" + side, (0, sy, 0.32), body)
        limb("leg", (0, 0, 0), (0.02, 0, -0.3), 0.04, 0.035, beak, hp, segs=5)
        box("foot", (0.14, 0.08, 0.03), (0.05, 0, -0.31), beak, hp)
        legs[side] = hp

    def pose(anim, t):
        body.rotation_euler = (0, 0, 0)
        nk.rotation_euler = (0, 0, 0)
        for hp in legs.values():
            hp.rotation_euler = (0, 0, 0)
        if anim == "walk":                    # waddle
            w = math.sin(2 * PI * t)
            legs["L"].rotation_euler.y = 0.5 * w
            legs["R"].rotation_euler.y = -0.5 * w
            body.rotation_euler.x = 0.12 * w
            nk.rotation_euler.y = 0.15 * math.cos(4 * PI * t)
        elif anim == "attack":
            q = min(2, int(t * 3 + 0.01))
            nk.rotation_euler.y = [-0.3, 0.6, 0.2][q]
    return root, pose


ANIMALS = {
    # id: (builder, length m, height m[, flying])
    "compy": (build_compy, 1.3, 0.6), "dilo": (build_dilo, 4.4, 2.2), "utah": (build_utah, 5.8, 2.6),
    "trex": (build_trex, 10.5, 4.8), "ptera": (build_ptera, 4.6, 1.2), "spino": (build_spino, 10.5, 5.2),
    "direwolf": (build_direwolf, 2.4, 1.3), "smilodon": (build_smilodon, 2.6, 1.4), "cavebear": (build_cavebear, 2.9, 2.0),
    "hyena": (build_hyena, 2.2, 1.4), "megalania": (build_megalania, 5.6, 0.9), "galli": (build_galli, 3.8, 2.4),
    "para": (build_para, 6.5, 3.4), "pachy": (build_pachy, 3.9, 2.0), "trike": (build_trike, 6.6, 3.0),
    "stego": (build_stego, 7.6, 3.8), "ankylo": (build_ankylo, 6.0, 1.8), "bronto": (build_bronto, 12.5, 8.0),
    "mammoth": (build_mammoth, 5.6, 4.2), "rhino": (build_rhino, 4.3, 2.3), "sloth": (build_sloth, 4.0, 2.9),
    "glypto": (build_glypto, 3.4, 1.5), "elk": (build_elk, 3.0, 3.3), "boar": (build_boar, 1.9, 1.0),
    "beaver": (build_beaver, 1.8, 0.8), "dodo": (build_dodo, 1.0, 1.0),
}
for _id, (_fn, _len, _ht) in ANIMALS.items():
    big = _len >= 6.0
    dens = 0.5 if big else 1.0                     # big animals render at half density (game scales them up)
    flying = _id == "ptera"
    rx = int((max(_len, 1.4) * 1.15 * PPU + 40) * dens) // 8 * 8
    ry = int(((_ht * 0.75 + _len * 0.62) * 1.15 * PPU + 48) * dens) // 8 * 8
    tz = 0.0 if flying else _ht * 0.42

    def _wrap(fn=_fn):
        def build():
            return fn()[:2]
        return build
    anims = dict(CHAR_ANIMS, attack=6) if _id in ("stego", "ankylo") else CHAR_ANIMS     # (the long tail swing)
    ASSETS["animal_" + _id] = (_wrap(), anims, (rx, ry), tz, dens)

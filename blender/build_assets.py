"""
Ug - procedural asset builder.

Builds every model from code and renders pre-rendered sprites for the game.

    blender -b -P blender/build_assets.py -- [asset names ...] [--quick]

Asset names may end in * as a prefix match (e.g. item_*).
--quick renders only a couple of directions / one frame (for previews).

Camera: orthographic, 45 degrees down from horizontal (true 45 degree elevation, not 2:1 isometric).
Every asset is rendered from 8 yaw directions so the game camera can rotate in 45 degree steps.
Direction d means the model faces d*45 degrees from screen-right, turning toward the viewer
(0 = facing right, 2 = facing the viewer, 4 = left, 6 = away). The game picks d from
(object facing + camera yaw).

Output: assets/sprites/<asset>/<anim>_<dir>_<frame>.png + assets/sprites/manifest.json
"""
import bpy
import bmesh
import math
import os
import sys
import json
import random
import zlib
from mathutils import Vector, Euler, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "assets", "sprites")

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
QUICK = "--quick" in argv
ONLY = [a for a in argv if not a.startswith("--")]

PI = math.pi
PPU = 48                          # pixels per metre on the camera plane (game reads this from the manifest)
ELEV = math.radians(45)           # camera elevation
ZPIX = PPU * math.cos(ELEV)       # pixels per metre of height
DIRS = 8

# ---------------------------------------------------------------- scene setup
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        scene.render.engine = eng
        break
    except TypeError:
        continue
print("Render engine:", scene.render.engine)

scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.resolution_percentage = 100
scene.render.filter_size = 1.0
try:
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
except Exception:
    pass
try:
    scene.eevee.taa_render_samples = 16
except Exception:
    pass

world = bpy.data.worlds.new("World")
scene.world = world
try:
    world.use_nodes = True
except Exception:
    pass
if world.node_tree:
    bg = world.node_tree.nodes.get("Background")
    if bg is None:
        bg = world.node_tree.nodes.new("ShaderNodeBackground")
        out = world.node_tree.nodes.get("World Output") or world.node_tree.nodes.new("ShaderNodeOutputWorld")
        world.node_tree.links.new(bg.outputs[0], out.inputs[0])
    bg.inputs[0].default_value = (0.55, 0.62, 0.75, 1.0)
    bg.inputs[1].default_value = 0.55

cam_data = bpy.data.cameras.new("Cam")
cam_data.type = "ORTHO"
cam_data.clip_start = 0.1
cam_data.clip_end = 200
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
# Camera sits on the -Y side looking toward +Y, tilted 45 degrees down. Screen right = +X.
CAM_ROT = Euler((PI / 2 - ELEV, 0, 0))
cam.rotation_euler = CAM_ROT
CAM_FWD = CAM_ROT.to_matrix() @ Vector((0, 0, -1))


def aim_camera(res, target_z, ppu=PPU):
    rx, ry = res
    scene.render.resolution_x = rx
    scene.render.resolution_y = ry
    cam_data.ortho_scale = max(rx, ry) / ppu
    cam.location = Vector((0, 0, target_z)) - CAM_FWD * 40


def add_sun(name, direction, energy, color):
    ld = bpy.data.lights.new(name, "SUN")
    ld.energy = energy
    ld.color = color
    try:
        ld.angle = math.radians(4)
    except Exception:
        pass
    ob = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(ob)
    ob.rotation_euler = Vector(direction).normalized().to_track_quat("-Z", "Y").to_euler()
    return ob


# Lights are fixed relative to the camera (the game shades its terrain with the same key light):
# key from front-left-above, cool fill from the right, soft rim from behind.
KEY_DIR = (0.7, 0.5, -1.0)        # direction the key light travels (Blender axes)
add_sun("Key", KEY_DIR, 3.6, (1.0, 0.95, 0.85))
add_sun("Fill", (-1.0, -0.3, -0.5), 0.8, (0.6, 0.72, 1.0))
add_sun("Rim", (0.2, -1.0, -0.35), 1.0, (1.0, 0.95, 0.85))

# ---------------------------------------------------------------- materials
M = {}


def srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def mat(name, hexcol, rough=0.85, emit=None, strength=0.0, metal=0.0):
    """Colours are given as sRGB hex (what you'd pick in a paint program)."""
    h = hexcol.lstrip("#")
    color = tuple(srgb_to_lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    m.diffuse_color = (*color, 1.0)
    p = m.node_tree.nodes.get("Principled BSDF") if m.node_tree else None
    if p is None and m.node_tree:
        p = m.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
        o = m.node_tree.nodes.get("Material Output") or m.node_tree.nodes.new("ShaderNodeOutputMaterial")
        m.node_tree.links.new(p.outputs[0], o.inputs[0])
    if p:
        p.inputs["Base Color"].default_value = (*color, 1.0)
        p.inputs["Roughness"].default_value = rough
        p.inputs["Metallic"].default_value = metal
        if emit:
            e = emit.lstrip("#")
            ec = tuple(srgb_to_lin(int(e[i:i + 2], 16) / 255) for i in (0, 2, 4))
            p.inputs["Emission Color"].default_value = (*ec, 1.0)
            p.inputs["Emission Strength"].default_value = strength
    M[name] = m
    return m


mat("skin", "#c98a5e")
mat("skin_dark", "#9a6040")
mat("hair", "#2a1d16")
mat("fur", "#8a5a30")
mat("fur_dark", "#5e3a1c")
mat("fur_spot", "#3c2414")
mat("black", "#0c0a08", 0.4)
mat("white", "#efe9da", 0.5)
mat("eye_yellow", "#e8c030", 0.3)
mat("wood", "#7a5232")
mat("wood_dark", "#4e321e")
mat("wood_light", "#b08a5c")
mat("bark", "#5a4030")
mat("palm_bark", "#8a6a48")
mat("palm_bark2", "#6e5236")
mat("stone", "#8c8a84")
mat("stone_dark", "#5e5c58")
mat("stone_light", "#b4b0a4")
mat("flint", "#4a4a52", 0.45)
mat("leaf", "#3f8a32")
mat("leaf_dark", "#2c6a28")
mat("leaf_light", "#6aa83e")
mat("palm_leaf", "#4c9a38")
mat("grass_dry", "#c8b060")
mat("grass_green", "#7aa040")
mat("vine", "#3a7a2a")
mat("berry", "#c0202e", 0.35)
mat("fruit", "#d8402a", 0.4)
mat("coconut", "#5a3a1e")
mat("raptor", "#5e8a3a")
mat("raptor_dark", "#3a5a26")
mat("raptor_belly", "#c8c08a")
mat("meat", "#c04a48", 0.5)
mat("meat_cooked", "#7a3e1e", 0.6)
mat("bone", "#e6dcc2", 0.6)
mat("hide", "#b08050")
mat("hide_dark", "#7a5230")
mat("shell", "#e8c8b0", 0.4)
mat("shell_dark", "#c08a70", 0.4)
mat("resin", "#e09020", 0.15, "#c06010", 0.6)
mat("flame_o", "#ff7a10", 0.5, "#ff6a00", 9.0)
mat("flame_y", "#ffd040", 0.5, "#ffc020", 12.0)
mat("ember", "#ff4000", 0.5, "#ff3000", 4.0)
mat("ash", "#3a3430")
mat("sand", "#d8c48a")

# ---------------------------------------------------------------- geometry helpers
COLL = None
RNG = random.Random(7)


def new_collection(name):
    global COLL
    COLL = bpy.data.collections.new(name)
    scene.collection.children.link(COLL)
    return COLL


def finish(name, bm, material, parent, loc, rot=(0, 0, 0), scale=(1, 1, 1), smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    if material is not None:
        me.materials.append(material)
    ob = bpy.data.objects.new(name, me)
    COLL.objects.link(ob)
    ob.parent = parent
    ob.location = loc
    ob.rotation_euler = rot
    ob.scale = scale
    return ob


def empty(name, loc=(0, 0, 0), parent=None, rot=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    COLL.objects.link(e)
    e.parent = parent
    e.location = loc
    e.rotation_euler = rot
    return e


def box(name, size, loc, material, parent=None, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    return finish(name, bm, material, parent, loc, rot)


def cyl(name, r, depth, loc, material, parent=None, rot=(0, 0, 0), segs=8, r2=None, scale=(1, 1, 1)):
    """Cone/cylinder along local Z. r = radius at the bottom (-Z), r2 = radius at the top."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r,
                          radius2=r if r2 is None else r2, depth=depth)
    return finish(name, bm, material, parent, loc, rot, scale)


def sphere(name, r, loc, material, parent=None, scale=(1, 1, 1), segs=8, rings=6, rot=(0, 0, 0), smooth=False):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r)
    return finish(name, bm, material, parent, loc, rot, scale, smooth)


def rock(name, r, loc, material, parent=None, scale=(1, 1, 1), jag=0.25, subdiv=1, rot=(0, 0, 0)):
    """Lumpy icosphere."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=r)
    for v in bm.verts:
        v.co *= 1.0 + RNG.uniform(-jag, jag)
    return finish(name, bm, material, parent, loc, rot, scale)


def limb(name, p1, p2, r1, r2, material, parent=None, segs=7):
    """Tapered cylinder from p1 (radius r1) to p2 (radius r2), in the parent's space."""
    p1, p2 = Vector(p1), Vector(p2)
    d = p2 - p1
    rot = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_euler()
    return cyl(name, r1, d.length, (p1 + p2) / 2, material, parent, rot, segs, r2)


def leaf_chain(name, origin, yaw, n, seg_len, width, pitch0, droop, material, parent, thick=0.03):
    """A drooping strip of flat boxes (palm frond / leaf). Returns the tip position."""
    pos = Vector(origin)
    pitch = pitch0
    for k in range(n):
        w = width * (1.0 - 0.6 * k / n)
        d = Vector((math.cos(pitch) * math.cos(yaw), math.cos(pitch) * math.sin(yaw), math.sin(pitch)))
        box("%s_%d" % (name, k), (seg_len * 1.08, w, thick), pos + d * seg_len / 2, material, parent,
            (0, -pitch, yaw))
        pos = pos + d * seg_len
        pitch -= droop
    return pos


# ---------------------------------------------------------------- held / item props
# Each prop builder draws the object along local +X starting at the grip point.

def prop_club(p, spiked=False):
    limb("club_shaft", (0, 0, 0), (0.72, 0, 0), 0.035, 0.085, M["wood"], p)
    sphere("club_knob", 0.1, (0.72, 0, 0), M["wood"], p, scale=(1.2, 1, 1))
    if spiked:
        for k in range(7):
            a = k * 2 * PI / 7
            base = Vector((0.6 + 0.05 * (k % 3), math.cos(a) * 0.08, math.sin(a) * 0.08))
            tip = base + Vector((0.02, math.cos(a) * 0.1, math.sin(a) * 0.1))
            limb("spike%d" % k, base, tip, 0.03, 0.004, M["flint"], p, segs=4)


def prop_spear(p):
    limb("spear_shaft", (-0.6, 0, 0), (1.0, 0, 0), 0.025, 0.022, M["wood_light"], p, segs=6)
    limb("spear_tip", (0.98, 0, 0), (1.22, 0, 0), 0.055, 0.003, M["flint"], p, segs=4)
    limb("spear_wrap", (0.92, 0, 0), (1.02, 0, 0), 0.035, 0.035, M["vine"], p, segs=6)


def prop_axe(p, pick=False):
    limb("axe_shaft", (-0.05, 0, 0), (0.66, 0, 0), 0.03, 0.03, M["wood"], p, segs=6)
    if pick:
        limb("pick_a", (0.58, 0, 0), (0.58, 0, 0.24), 0.05, 0.008, M["flint"], p, segs=5)
        limb("pick_b", (0.58, 0, 0), (0.58, 0, -0.2), 0.05, 0.012, M["flint"], p, segs=5)
        limb("axe_wrap", (0.5, 0, 0), (0.64, 0, 0), 0.045, 0.045, M["vine"], p, segs=6)
    else:
        # the stone sits square across the top of the haft, the haft poking through it, lashed just below
        rock("axe_head", 0.11, (0.58, 0, 0.0), M["flint"], p, scale=(0.55, 0.38, 1.25), jag=0.1)
        limb("axe_wrap", (0.45, 0, 0), (0.52, 0, 0), 0.042, 0.042, M["vine"], p, segs=6)


def prop_knife(p, bone=False):
    limb("knife_handle", (0, 0, 0), (0.16, 0, 0), 0.03, 0.03, M["wood"], p, segs=6)
    limb("knife_blade", (0.15, 0, 0), (0.42, 0, 0), 0.05, 0.004, M["bone"] if bone else M["flint"], p, segs=4)
    limb("knife_wrap", (0.12, 0, 0), (0.19, 0, 0), 0.04, 0.04, M["vine"], p, segs=6)


def prop_boomerang(p):
    """A carved V of hard wood, held by one arm, the other sticking out forward."""
    w = M["wood_light"]
    box("boom_a", (0.34, 0.07, 0.025), (0.12, 0.0, 0.0), w, p, (0, 0, 0.45))
    box("boom_b", (0.34, 0.07, 0.025), (0.12, 0.0, 0.0), w, p, (0, 0, -0.45))
    box("boom_tip", (0.06, 0.08, 0.03), (0.0, 0.0, 0.0), M["wood_dark"], p)


def prop_bow(p):
    """A self bow held at the grip: limbs run up and down (local Z), bulging forward; string behind."""
    pts = [Vector((-0.17 * (z / 0.55) ** 2, 0, z)) for z in (-0.55, -0.37, -0.18, 0.0, 0.18, 0.37, 0.55)]
    for k in range(6):
        limb("bow_limb%d" % k, pts[k], pts[k + 1], 0.03 if k in (2, 3) else 0.022, 0.03 if k in (2, 3) else 0.022,
             M["wood"], p, segs=5)
    limb("bow_grip", (0.0, 0, -0.08), (0.0, 0, 0.08), 0.04, 0.04, M["hide"], p, segs=6)
    limb("bow_string", pts[0], pts[6], 0.007, 0.007, M["vine"], p, segs=3)
    nock = Vector((-0.44, 0, 0.0))                      # at full draw the string comes back to the hand
    limb("draw_string_a", pts[0], nock, 0.007, 0.007, M["vine"], p, segs=3)
    limb("draw_string_b", nock, pts[6], 0.007, 0.007, M["vine"], p, segs=3)
    # a nocked arrow (shown while drawing)
    limb("nock_shaft", (-0.42, 0, 0.0), (0.22, 0, 0.0), 0.012, 0.012, M["wood_light"], p, segs=4)
    limb("nock_head", (0.22, 0, 0.0), (0.32, 0, 0.0), 0.03, 0.003, M["flint"], p, segs=4)
    for sy in (0.03, -0.03):
        limb("nock_fletch", (-0.42, 0, 0.0), (-0.33, sy, 0.0), 0.02, 0.005, M["white"], p, segs=3)


def prop_meat(p):
    """A big hunk of meat on a bone, held by the bone end."""
    limb("bait_bone", (-0.05, 0, 0), (0.42, 0, 0), 0.03, 0.03, M["bone"], p, segs=6)
    sphere("bait_knob", 0.05, (-0.07, 0, 0), M["bone"], p)
    sphere("bait_knob2", 0.045, (0.45, 0.03, 0), M["bone"], p)
    sphere("bait_meat", 0.16, (0.25, 0, 0), M["meat"], p, scale=(1.5, 1.1, 1.05))
    sphere("bait_fat", 0.08, (0.3, 0.1, 0.08), M["white"], p, scale=(1.2, 0.6, 0.5))


def prop_rock(p):
    rock("held_rock", 0.1, (0.06, 0, 0.0), M["stone"], p, scale=(1.1, 1, 0.9), jag=0.2)


def prop_torch(p, lit=True):
    limb("torch_shaft", (0, 0, 0), (0.55, 0, 0), 0.03, 0.04, M["wood"], p, segs=6)
    sphere("torch_head", 0.07, (0.58, 0, 0), M["grass_dry"], p, scale=(1.4, 1, 1))
    if lit:
        sphere("torch_flame", 0.07, (0.7, 0, 0), M["flame_o"], p, scale=(1.6, 1, 1))
        sphere("torch_flame2", 0.045, (0.72, 0, 0), M["flame_y"], p, scale=(1.5, 1, 1))


# ---------------------------------------------------------------- characters
# Caveman looks: one is picked per run (cavewoman for the women's names). Colours are sRGB hex.
LOOKS = {
    "classic": dict(skin="#c98a5e", skin_dark="#9a6040", hair="#2a1d16", fur="#8a5a30", fur_dark="#5e3a1c",
                    fur_spot="#3c2414", hair_style="shaggy", beard="full", outfit="tunic", pattern="spots", scale=1.0),
    "redbeard": dict(skin="#e0a27a", skin_dark="#b07050", hair="#b8471c", fur="#d0a050", fur_dark="#7a5a24",
                     fur_spot="#3a2410", hair_style="shaggy", beard="big", outfit="tunic", pattern="leopard", scale=1.06),
    "elder": dict(skin="#b8835e", skin_dark="#8a5a3c", hair="#d8d4cc", fur="#5a4a3a", fur_dark="#3a2e22",
                  fur_spot="#2a2018", hair_style="bald", beard="long", outfit="tunic", pattern="plain", scale=0.97,
                  necklace=True),
    "cavewoman": dict(skin="#d49a72", skin_dark="#a8704c", hair="#3a2414", fur="#9a6a3a", fur_dark="#6a4420",
                      fur_spot="#3c2414", hair_style="long", beard="none", outfit="twopiece", pattern="spots", scale=0.95,
                      necklace=True),
    "brute": dict(skin="#7a4e34", skin_dark="#5a3620", hair="#141010", fur="#c8902e", fur_dark="#7a5418",
                  fur_spot="#1e140c", hair_style="mohawk", beard="stubble", outfit="tunic", pattern="stripes", scale=1.12,
                  paint=True),
    "youngster": dict(skin="#e8b896", skin_dark="#c08868", hair="#d8b048", fur="#4c8a36", fur_dark="#2c6a28",
                      fur_spot="#2c6a28", hair_style="messy", beard="none", outfit="leaf", pattern="plain", scale=0.88),
}


def look_mats(look):
    L = LOOKS[look]
    out = {}
    for key in ("skin", "skin_dark", "hair", "fur", "fur_dark", "fur_spot"):
        name = "%s_%s" % (key, look)
        if name not in M:
            mat(name, L[key])
        out[key] = M[name]
    return out


def build_caveman(prop=None, look="classic"):
    L = LOOKS[look]
    C = look_mats(look)
    root = empty("root")
    body = empty("body", (0, 0, 0), root)
    legs = {}
    for side, sy in (("L", 0.11), ("R", -0.11)):
        hip = empty("hip" + side, (0, sy, 0.72), body)
        limb("thigh" + side, (0, 0, 0), (0, 0, -0.38), 0.085, 0.07, C["skin"], hip)
        limb("shin" + side, (0, 0, -0.36), (0, 0, -0.66), 0.068, 0.058, C["skin"], hip)
        box("foot" + side, (0.24, 0.12, 0.08), (0.05, 0, -0.68), C["skin_dark"], hip)
        legs[side] = hip
    if L["outfit"] == "tunic":
        cyl("tunic", 0.28, 0.62, (0, 0, 0.92), C["fur"], body, r2=0.22, segs=7)
        for k in range(7):
            a = k * 2 * PI / 7 + 0.3
            limb("hem%d" % k, (math.cos(a) * 0.24, math.sin(a) * 0.24, 0.66),
                 (math.cos(a) * 0.29, math.sin(a) * 0.29, 0.55), 0.07, 0.01, C["fur"], body, segs=4)
        box("strap", (0.1, 0.08, 0.42), (0.05, 0.12, 1.24), C["fur_dark"], body, (0.5, 0, 0))
        sphere("shoulders", 0.2, (0, 0, 1.2), C["skin"], body, scale=(0.95, 1.5, 0.55))
    elif L["outfit"] == "twopiece":
        cyl("skirt", 0.28, 0.3, (0, 0, 0.75), C["fur"], body, r2=0.23, segs=8)
        for k in range(8):
            a = k * 2 * PI / 8
            limb("hem%d" % k, (math.cos(a) * 0.25, math.sin(a) * 0.25, 0.62),
                 (math.cos(a) * 0.29, math.sin(a) * 0.29, 0.54), 0.06, 0.01, C["fur"], body, segs=4)
        cyl("waist", 0.2, 0.32, (0, 0, 1.02), C["skin"], body, r2=0.19, segs=8)
        cyl("top", 0.21, 0.14, (0, 0, 1.13), C["fur"], body, r2=0.2, segs=8)
        sphere("shoulders", 0.19, (0, 0, 1.2), C["skin"], body, scale=(0.9, 1.4, 0.5))
    else:   # leaf skirt, bare chest
        cyl("chest", 0.22, 0.5, (0, 0, 0.98), C["skin"], body, r2=0.2, segs=8)
        for k in range(10):
            a = k * 2 * PI / 10
            box("leaf%d" % k, (0.1, 0.03, 0.26), (math.cos(a) * 0.23, math.sin(a) * 0.23, 0.68), C["fur"] if k % 2 else C["fur_dark"],
                body, (0.25 * math.sin(a), -0.25 * math.cos(a), a))
        box("strap", (0.08, 0.06, 0.4), (0.05, 0.11, 1.0), M["vine"], body, (0.5, 0, 0))
        sphere("shoulders", 0.19, (0, 0, 1.2), C["skin"], body, scale=(0.9, 1.4, 0.5))
    # fur markings
    if L["pattern"] in ("spots", "leopard") and L["outfit"] != "leaf":
        for k in range(6 if L["pattern"] == "spots" else 12):
            a = RNG.uniform(0, 2 * PI)
            z = RNG.uniform(0.7, 1.15) if L["outfit"] == "tunic" else RNG.uniform(0.68, 0.86)
            rr = 0.27 - (z - 0.62) * 0.1
            sphere("spot%d" % k, 0.05 if L["pattern"] == "spots" else 0.035, (math.cos(a) * rr, math.sin(a) * rr, z),
                   C["fur_spot"], body, scale=(1, 1, 0.6))
    elif L["pattern"] == "stripes":
        for k in range(5):
            z = 0.7 + k * 0.1
            cyl("stripe%d" % k, 0.275 - k * 0.012, 0.035, (0, 0, z), C["fur_spot"], body, segs=7)
    if L.get("necklace"):
        for k in range(7):
            a = -1.1 + k * 0.37
            limb("tooth%d" % k, (0.16 * math.cos(a) + 0.02, 0.17 * math.sin(a), 1.27),
                 (0.2 * math.cos(a) + 0.03, 0.19 * math.sin(a), 1.18), 0.02, 0.003, M["white"], body, segs=4)
    arms = {}
    for side, sy in (("L", 0.31), ("R", -0.31)):
        sh = empty("sh" + side, (0, sy, 1.21), body)
        sphere("delt" + side, 0.095, (0, 0, 0), C["skin"], sh)
        limb("arm" + side, (0, 0, 0), (0, 0, -0.5), 0.075, 0.065, C["skin"], sh)
        sphere("hand" + side, 0.078, (0, 0, -0.54), C["skin"], sh)
        arms[side] = sh
    head = empty("head", (0.03, 0, 1.45), body)
    sphere("skull", 0.21, (0, 0, 0), C["skin"], head, scale=(1, 0.95, 1.05), segs=10, rings=7)
    box("brow", (0.08, 0.34, 0.07), (0.17, 0, 0.06), C["skin_dark"], head)
    for sy in (0.075, -0.075):
        sphere("eye", 0.028, (0.185, sy, 0.0), M["black"], head)
    sphere("nose", 0.055, (0.22, 0, -0.04), C["skin"], head, scale=(1, 1.1, 0.9))
    if L.get("paint"):
        for sy in (0.12, -0.12):
            box("paint", (0.02, 0.06, 0.03), (0.19, sy, -0.04), colour("warpaint", "#c02a1e"), head)
            box("paint2", (0.02, 0.06, 0.03), (0.19, sy, -0.09), colour("warpaint", "#c02a1e"), head)
    hs = L["hair_style"]
    if hs in ("shaggy", "messy", "long"):
        sphere("hairball", 0.23, (-0.05, 0, 0.07), C["hair"], head, scale=(1, 1.04, 0.95))
        n = 10 if hs == "messy" else 6
        for k in range(n):
            a = -PI * 0.6 + k * PI * 1.2 / (n - 1)
            limb("tuft%d" % k, (-0.02 + 0.12 * math.cos(a) * 0.3, 0.18 * math.sin(a), 0.18),
                 (-0.02 + 0.1 * math.cos(a) + (RNG.uniform(-0.08, 0.08) if hs == "messy" else 0), 0.28 * math.sin(a),
                  0.32 + RNG.uniform(0, 0.08)), 0.06, 0.005, C["hair"], head, segs=4)
    if hs == "long":                   # long hair down the back and a topknot with a bone through it
        for k in range(5):
            sy = (k - 2) * 0.07
            limb("lock%d" % k, (-0.12, sy, 0.05), (-0.2, sy * 1.3, -0.32), 0.06, 0.03, C["hair"], head, segs=5)
        sphere("knot", 0.09, (-0.06, 0, 0.27), C["hair"], head)
        limb("hairbone", (-0.06, -0.14, 0.29), (-0.06, 0.14, 0.29), 0.018, 0.018, M["bone"], head, segs=4)
    elif hs == "bald":                 # a ring of thin grey hair round the back
        sphere("ring", 0.22, (-0.08, 0, -0.01), C["hair"], head, scale=(0.9, 1.08, 0.7))
    elif hs == "mohawk":
        for k in range(7):
            x = 0.12 - k * 0.05
            limb("hawk%d" % k, (x, 0, 0.16), (x - 0.03, 0, 0.36 - abs(k - 3) * 0.02), 0.05, 0.008, C["hair"], head, segs=4)
    bd = L["beard"]
    if bd == "full":
        limb("beard", (0.13, 0, -0.06), (0.17, 0, -0.33), 0.14, 0.02, C["hair"], head, segs=6)
    elif bd == "big":
        limb("beard", (0.12, 0, -0.04), (0.2, 0, -0.42), 0.18, 0.04, C["hair"], head, segs=7)
        for sy in (0.07, -0.07):
            limb("braid", (0.2, sy, -0.38), (0.22, sy, -0.55), 0.035, 0.02, C["hair"], head, segs=4)
    elif bd == "long":
        limb("beard", (0.13, 0, -0.05), (0.19, 0, -0.55), 0.15, 0.02, C["hair"], head, segs=7)
        for sy in (0.09, -0.09):
            limb("moustache", (0.21, 0, -0.07), (0.2, sy * 1.6, -0.14), 0.03, 0.01, C["hair"], head, segs=4)
    elif bd == "stubble":
        sphere("stubble", 0.17, (0.08, 0, -0.1), C["hair"], head, scale=(0.9, 1.1, 0.6))
    root.scale = (L["scale"],) * 3
    # prop in the right hand
    hold = None
    held = []
    HOLD_Y = PI / 2 - 1.3          # prop ~75 deg forward of the arm
    if prop:
        hold = empty("hold", (0, 0, -0.54), arms["R"], (0, HOLD_Y, 0))
        before = set(COLL.objects)
        {"club": prop_club, "spear": prop_spear, "axe": prop_axe, "rock": prop_rock, "boomerang": prop_boomerang,
         "bow": prop_bow, "meat": prop_meat, "knife": prop_knife}[prop](hold)
        if prop == "knife":
            hold.scale = (1.4, 1.4, 1.4)          # a bit bigger than life, so the blade reads at game scale
        held = [o for o in COLL.objects if o not in before]

    def pose(anim, t):
        for ob in (legs["L"], legs["R"], arms["L"], arms["R"], body, head):
            ob.rotation_euler = (0, 0, 0)
        body.location = (0, 0, 0)
        rest_r = -0.35 if prop else 0.0
        if hold:
            hold.rotation_euler = (0, HOLD_Y, 0)
        for o in held:
            o.hide_render = False
        if anim == "throw":
            # wind up behind the head, release forward-high, follow through
            k = min(2, int(t * 3 + 0.01))
            ang = [2.3, -1.9, -0.9][k]
            arms["R"].rotation_euler.y = ang
            arms["L"].rotation_euler.y = [-1.3, -0.4, 0.3][k]
            body.rotation_euler.y = [-0.16, 0.12, 0.26][k]
            body.rotation_euler.z = [0.35, -0.1, -0.25][k]            # twist into the throw
            legs["L"].rotation_euler.y = -0.35
            legs["R"].rotation_euler.y = 0.3
            if hold and prop == "spear":
                # keep the spear level and pointing forward while winding up
                hold.rotation_euler = (0, PI / 2 - (1.75 + ang), 0)
            if k >= 1:                                                  # released: hand is empty
                for o in held:
                    o.hide_render = True
        elif anim == "walk":
            s = math.sin(2 * PI * t)
            legs["L"].rotation_euler.y = 0.55 * s
            legs["R"].rotation_euler.y = -0.55 * s
            arms["L"].rotation_euler.y = -0.45 * s
            arms["R"].rotation_euler.y = rest_r + (0.2 if prop else 0.45) * s
            body.location.z = 0.035 * abs(math.cos(2 * PI * t))
        elif anim == "attack":
            ang = [-2.6, -1.3, -0.15][min(2, int(t * 3 + 0.01))]
            lean = [-0.1, 0.12, 0.25][min(2, int(t * 3 + 0.01))]
            arms["R"].rotation_euler.y = ang
            arms["L"].rotation_euler.y = -0.3
            body.rotation_euler.y = lean
            legs["L"].rotation_euler.y = -0.3
            legs["R"].rotation_euler.y = 0.2
        else:
            arms["R"].rotation_euler.y = rest_r
        if prop == "knife":
            k = min(2, int(t * 3 + 0.01))
            if anim == "attack":
                # a stab, not a swing: pull the blade back by the hip, lunge and thrust it straight out, recover
                arms["R"].rotation_euler = (0, [0.45, -1.5, -1.05][k], [0.0, 0.12, 0.05][k])
                arms["L"].rotation_euler = (0, [-0.5, 0.35, 0.1][k], 0)          # off hand swings back for balance
                body.rotation_euler = (0, [-0.08, 0.22, 0.12][k], [0.35, -0.28, -0.1][k])
                legs["L"].rotation_euler = (0, [-0.15, -0.55, -0.35][k], 0)
                legs["R"].rotation_euler = (0, [0.1, 0.4, 0.25][k], 0)
                body.location.z = [0.0, -0.05, -0.02][k]
            # blade always points forward, level (a touch up when held back)
            hold.rotation_euler = (0, -arms["R"].rotation_euler.y - (0.25 if anim == "attack" and k == 0 else 0.05), 0)
        if prop == "bow":
            k = min(2, int(t * 3 + 0.01))
            shooting = anim in ("throw", "attack")          # a bow is never swung: both are a shot
            drawn = shooting and k == 0
            for o in held:                                  # full draw: arrow nocked, string bent back to the hand
                n = o.name
                if n.startswith("nock") or n.startswith("draw_string"):
                    o.hide_render = not drawn
                elif n.startswith("bow_string"):
                    o.hide_render = drawn
                else:
                    o.hide_render = False
            if shooting:
                # bow arm straight out; the string hand pulled in to the cheek, then flung back on the loose
                arms["R"].rotation_euler = (0, [-1.52, -1.5, -1.35][k], 0)
                arms["L"].rotation_euler = (0, [-1.5, -1.45, -1.1][k], [-1.25, -1.75, -1.5][k])
                body.rotation_euler = (0, 0.0, [0.3, 0.26, 0.15][k])          # side-on to the target
                legs["L"].rotation_euler = (0, -0.25, 0)
                legs["R"].rotation_euler = (0, 0.25, 0)
                hold.rotation_euler = (0, -arms["R"].rotation_euler.y, 0)   # bow upright
            else:                                           # carried slanting forward, top out front
                hold.rotation_euler = (0, -arms["R"].rotation_euler.y + 0.75, 0)
    return root, pose


def build_raptor():
    root = empty("root")
    body = empty("body", (0, 0, 0), root)
    sphere("torso", 0.4, (0, 0, 0.95), M["raptor"], body, scale=(1.5, 0.72, 0.78), segs=10, rings=7)
    sphere("belly", 0.36, (0.05, 0, 0.86), M["raptor_belly"], body, scale=(1.35, 0.62, 0.6), segs=10, rings=6)
    sphere("back", 0.36, (-0.05, 0, 1.03), M["raptor_dark"], body, scale=(1.5, 0.6, 0.6), segs=10, rings=7)
    tail = empty("tail", (-0.5, 0, 1.0), body)
    limb("tail1", (0, 0, 0), (-0.7, 0, 0.08), 0.24, 0.13, M["raptor"], tail, segs=8)
    limb("tail2", (-0.68, 0, 0.08), (-1.4, 0, 0.12), 0.13, 0.02, M["raptor"], tail, segs=7)
    limb("tback", (0, 0, 0.06), (-0.9, 0, 0.13), 0.17, 0.06, M["raptor_dark"], tail, segs=8)
    neck = empty("neck", (0.48, 0, 1.08), body)
    limb("neckm", (0, 0, 0), (0.3, 0, 0.4), 0.17, 0.11, M["raptor"], neck, segs=8)
    head = empty("head", (0.34, 0, 0.47), neck)
    sphere("cranium", 0.15, (0, 0, 0), M["raptor"], head, scale=(1.3, 0.85, 0.85))
    limb("snout", (0.1, 0, 0.0), (0.42, 0, -0.03), 0.11, 0.05, M["raptor"], head, segs=7)
    jaw = empty("jaw", (0.04, 0, -0.07), head)
    limb("jawm", (0, 0, 0), (0.34, 0, -0.02), 0.07, 0.03, M["raptor_belly"], jaw, segs=6)
    for k in range(4):
        x = 0.14 + k * 0.07
        for sy in (0.045, -0.045):
            limb("tooth", (x, sy * (1 - k * 0.12), -0.05), (x + 0.01, sy * (1 - k * 0.12), -0.1),
                 0.014, 0.002, M["white"], head, segs=4)
    for sy in (0.09, -0.09):
        sphere("eye", 0.04, (0.07, sy, 0.05), M["eye_yellow"], head)
        sphere("pupil", 0.022, (0.1, sy * 1.15, 0.055), M["black"], head)
    limb("crest", (-0.05, 0, 0.1), (-0.2, 0, 0.18), 0.05, 0.01, M["raptor_dark"], head, segs=5)
    legs = {}
    for side, sy in (("L", 0.2), ("R", -0.2)):
        hip = empty("hip" + side, (0.05, sy, 0.92), body)
        limb("thigh" + side, (0, 0, 0), (0.18, 0, -0.38), 0.15, 0.09, M["raptor"], hip)
        limb("shin" + side, (0.18, 0, -0.38), (-0.08, 0, -0.7), 0.08, 0.05, M["raptor"], hip)
        limb("meta" + side, (-0.08, 0, -0.7), (0.0, 0, -0.9), 0.045, 0.04, M["raptor_dark"], hip)
        box("foot" + side, (0.24, 0.1, 0.05), (0.08, 0, -0.9), M["raptor_dark"], hip)
        limb("claw" + side, (0.04, 0, -0.86), (0.1, 0, -0.74), 0.025, 0.003, M["white"], hip, segs=4)
        legs[side] = hip
    for side, sy in (("L", 0.16), ("R", -0.16)):
        limb("arm" + side, (0.45, sy, 0.95), (0.6, sy * 1.1, 0.75), 0.045, 0.03, M["raptor"], body, segs=5)
        limb("hclaw" + side, (0.6, sy * 1.1, 0.75), (0.68, sy * 1.1, 0.72), 0.02, 0.003, M["white"], body, segs=4)

    def pose(anim, t):
        for ob in (legs["L"], legs["R"], tail, neck, head, jaw, body):
            ob.rotation_euler = (0, 0, 0)
        body.location = (0, 0, 0)
        if anim == "walk":
            s = math.sin(2 * PI * t)
            legs["L"].rotation_euler.y = 0.55 * s
            legs["R"].rotation_euler.y = -0.55 * s
            tail.rotation_euler.z = 0.15 * s
            neck.rotation_euler.y = 0.08 * math.cos(4 * PI * t)
            body.location.z = 0.04 * abs(math.cos(2 * PI * t))
        elif anim == "attack":
            k = min(2, int(t * 3 + 0.01))
            neck.rotation_euler.y = [-0.25, 0.45, 0.25][k]
            jaw.rotation_euler.y = [0.0, 0.55, 0.2][k]
            body.rotation_euler.y = [-0.08, 0.1, 0.05][k]
            tail.rotation_euler.y = [0.1, -0.15, -0.05][k]
        else:
            jaw.rotation_euler.y = 0.08
    return root, pose


# ---------------------------------------------------------------- vegetation & terrain props
def build_palm():
    root = empty("root")
    n = 8
    h = RNG.uniform(4.0, 5.0)
    lean = RNG.uniform(0.6, 1.2)
    pts = [Vector((lean * (i / n) ** 2, 0, h * i / n)) for i in range(n + 1)]
    for i in range(n):
        limb("trunk%d" % i, pts[i], pts[i + 1] + Vector((0, 0, 0.05)), 0.2 - 0.09 * i / n, 0.17 - 0.09 * i / n,
             M["palm_bark"] if i % 2 == 0 else M["palm_bark2"], root, segs=7)
    top = pts[-1]
    nf = 8
    for k in range(nf):
        yaw = k * 2 * PI / nf + RNG.uniform(-0.2, 0.2)
        leaf_chain("frond%d" % k, top, yaw, 5, 0.42, 0.42, RNG.uniform(0.25, 0.55), 0.32,
                   M["palm_leaf"] if k % 2 else M["leaf_dark"], root)
    for k in range(3):
        a = k * 2 * PI / 3
        sphere("coco%d" % k, 0.12, top + Vector((math.cos(a) * 0.14, math.sin(a) * 0.14, -0.15)), M["coconut"], root)
    return root, None


def build_tree():
    root = empty("root")
    h = RNG.uniform(2.4, 3.0)
    limb("trunk", (0, 0, -0.1), (0.05, 0, h), 0.3, 0.16, M["bark"], root, segs=8)
    for k in range(2):
        a = RNG.uniform(0, 2 * PI)
        limb("branch%d" % k, (0, 0, h * 0.7), (math.cos(a) * 0.8, math.sin(a) * 0.8, h + 0.3), 0.1, 0.05,
             M["bark"], root, segs=6)
    for k in range(4):
        a = k * PI / 2 + 0.4
        limb("root%d" % k, (0, 0, 0.35), (math.cos(a) * 0.5, math.sin(a) * 0.5, 0.0), 0.12, 0.04, M["bark"], root, segs=5)
    blobs = [(0, 0, h + 0.9, 1.15)]
    for k in range(6):
        a = k * 2 * PI / 6 + RNG.uniform(-0.3, 0.3)
        r = RNG.uniform(0.6, 0.95)
        blobs.append((math.cos(a) * r, math.sin(a) * r, h + RNG.uniform(0.3, 1.1), RNG.uniform(0.6, 0.85)))
    blobs.append((0, 0, h + 1.7, 0.75))
    for k, (x, y, z, r) in enumerate(blobs):
        m = [M["leaf"], M["leaf_dark"], M["leaf_light"]][k % 3]
        rock("canopy%d" % k, r, (x, y, z), m, root, jag=0.12)
    return root, None


def build_bush(berries=False):
    root = empty("root")
    for k in range(5):
        a = k * 2 * PI / 5
        r = 0.3 if k else 0
        rock("b%d" % k, RNG.uniform(0.32, 0.42), (math.cos(a) * r, math.sin(a) * r, 0.35 + RNG.uniform(0, 0.15)),
             M["leaf_dark"] if k % 2 else M["leaf"], root, jag=0.15)
    fruit = []
    if berries:
        for k in range(14):
            a = RNG.uniform(0, 2 * PI)
            z = RNG.uniform(0.3, 0.75)
            r = 0.5 - abs(z - 0.45) * 0.6
            fruit.append(sphere("berry%d" % k, 0.06, (math.cos(a) * r, math.sin(a) * r, z), M["berry"], root))

    def pose(anim, t):
        for f in fruit:
            f.hide_render = (anim == "empty")
    return root, pose if berries else None


def build_grass():
    root = empty("root")
    for k in range(11):
        a = RNG.uniform(0, 2 * PI)
        r = RNG.uniform(0, 0.18)
        b = Vector((math.cos(a) * r, math.sin(a) * r, 0))
        tip = b + Vector((math.cos(a) * 0.2, math.sin(a) * 0.2, RNG.uniform(0.4, 0.65)))
        limb("blade%d" % k, b, tip, 0.04, 0.003, M["grass_green"] if k % 3 else M["grass_dry"], root, segs=3)
    return root, None


def build_boulder():
    root = empty("root")
    s = RNG.uniform(0.9, 1.1)
    rock("main", 0.6 * s, (0, 0, 0.35), M["stone"], root, scale=(1.25, 1.0, 0.85), jag=0.18, subdiv=2)
    rock("side", 0.35 * s, (0.55, 0.3, 0.15), M["stone_dark"], root, jag=0.2)
    rock("pebble", 0.18, (-0.6, -0.35, 0.08), M["stone_light"], root, jag=0.2)
    return root, None


def build_stump():
    root = empty("root")
    cyl("stump", 0.3, 0.4, (0, 0, 0.15), M["bark"], root, r2=0.26)
    cyl("top", 0.24, 0.02, (0, 0, 0.36), M["wood_light"], root)
    return root, None


def build_campfire():
    root = empty("root")
    for k in range(9):
        a = k * 2 * PI / 9
        rock("ring%d" % k, 0.13, (math.cos(a) * 0.45, math.sin(a) * 0.45, 0.07), M["stone"], root, jag=0.2)
    cyl("ash", 0.36, 0.03, (0, 0, 0.02), M["ash"], root)
    for k in range(4):
        a = k * PI / 2 + 0.4
        limb("log%d" % k, (math.cos(a) * 0.38, math.sin(a) * 0.38, 0.05), (0, 0, 0.35), 0.06, 0.04, M["wood_dark"], root)
    flames = []
    for k in range(5):
        a = k * 2 * PI / 5
        f = limb("flame%d" % k, (math.cos(a) * 0.1, math.sin(a) * 0.1, 0.1),
                 (math.cos(a) * 0.05, math.sin(a) * 0.05, 0.6), 0.13, 0.01, M["flame_o"], root, segs=5)
        flames.append(f)
    inner = limb("flame_in", (0, 0, 0.08), (0, 0, 0.45), 0.1, 0.01, M["flame_y"], root, segs=5)
    flames.append(inner)
    for k in range(4):
        rock("ember%d" % k, 0.05, (RNG.uniform(-0.2, 0.2), RNG.uniform(-0.2, 0.2), 0.05), M["ember"], root)

    def pose(anim, t):
        r = random.Random(int(t * 100) + 3)
        for f in flames:
            f.scale = (1.0, 1.0, r.uniform(0.65, 1.25))
    return root, pose


def build_lean_to():
    root = empty("root")
    for sy in (0.8, -0.8):
        limb("post", (0.5, sy, 0), (0.5, sy, 1.3), 0.06, 0.05, M["wood"], root)
        limb("fork", (0.5, sy, 1.15), (0.58, sy, 1.42), 0.03, 0.02, M["wood"], root)
    limb("ridge", (0.5, -1.0, 1.3), (0.5, 1.0, 1.3), 0.05, 0.05, M["wood"], root)
    for k in range(5):
        y = -0.8 + k * 0.4
        limb("rafter%d" % k, (0.52, y, 1.3), (-0.75, y, 0.0), 0.035, 0.03, M["wood_dark"], root)
    for row in range(5):
        for k in range(7):
            t = (row + 0.5) / 5
            x = 0.5 - 1.25 * t
            z = 1.3 * (1 - t)
            y = -0.9 + k * 0.3 + (0.15 if row % 2 else 0)
            box("thatch%d_%d" % (row, k), (0.36, 0.34, 0.04), (x, y, z + 0.05),
                [M["leaf"], M["leaf_dark"], M["palm_leaf"]][(row + k) % 3], root,
                (RNG.uniform(-0.1, 0.1), -math.atan2(1.3, 1.25), RNG.uniform(-0.15, 0.15)))
    for k in range(4):
        box("bed%d" % k, (0.7, 0.18, 0.06), (0.0, -0.45 + k * 0.3, 0.04), M["grass_dry"], root, (0, 0, 0.1 * (k - 1.5)))
    return root, None


def build_raft():
    root = empty("root")
    for k in range(5):
        y = -0.6 + k * 0.3
        limb("log%d" % k, (-1.2, y, 0.15), (1.2 + RNG.uniform(-0.1, 0.1), y, 0.15), 0.15, 0.14, M["wood"], root)
        cyl("cap%d" % k, 0.12, 0.02, (1.22, y, 0.15), M["wood_light"], root, (0, PI / 2, 0))
    for x in (-0.8, 0.8):
        limb("bar", (x, -0.8, 0.32), (x, 0.8, 0.32), 0.05, 0.05, M["wood_dark"], root)
        for k in range(5):
            limb("lash", (x - 0.06, -0.6 + k * 0.3, 0.33), (x + 0.06, -0.6 + k * 0.3, 0.33), 0.06, 0.06, M["vine"], root, segs=5)
    limb("mast", (0.2, 0, 0.3), (0.2, 0, 2.3), 0.05, 0.04, M["wood"], root)
    limb("boom", (0.2, 0, 0.8), (-0.7, 0, 0.8), 0.03, 0.03, M["wood"], root)
    box("sail", (0.85, 0.03, 1.3), (-0.25, 0, 1.5), M["hide"], root)
    for k in range(3):
        sphere("patch%d" % k, 0.1, (-0.4 + k * 0.25, -0.03, 1.2 + k * 0.3), M["hide_dark"], root, scale=(1, 0.2, 1))
    return root, None


# ---------------------------------------------------------------- ground items
def lying(name, loc=(0, 0, 0.05)):
    """Parent for a prop lying on the ground, centred on the origin."""
    return empty(name, loc)


def item_builder(fn):
    def build():
        root = empty("root")
        fn(root)
        return root, None
    return build


def it_sharp_rock(r):
    limb("shard", (-0.12, 0, 0.0), (0.18, 0.02, 0.06), 0.12, 0.01, M["flint"], r, segs=4)
    rock("base", 0.09, (-0.1, 0, 0.04), M["flint"], r, scale=(1, 1, 0.7))


def it_flat_rock(r):
    rock("flat", 0.2, (0, 0, 0.04), M["stone_light"], r, scale=(1.2, 1, 0.3), jag=0.12)


def it_hard_rock(r):
    rock("hard", 0.15, (0, 0, 0.12), M["stone_dark"], r, jag=0.15)


def stick(r, length, rad, m, bend=0.0, twig=True):
    n = 3
    pts = [Vector((-length / 2 + length * i / n, bend * math.sin(PI * i / n), rad)) for i in range(n + 1)]
    for i in range(n):
        limb("stick%d" % i, pts[i], pts[i + 1], rad, rad * 0.92, m, r, segs=6)
    if twig:
        limb("twig", pts[1], pts[1] + Vector((0.12, 0.1, 0.02)), rad * 0.5, rad * 0.2, m, r, segs=4)


def it_long_stick(r): stick(r, 0.95, 0.035, M["wood"])
def it_short_stick(r): stick(r, 0.45, 0.03, M["wood"])
def it_strong_stick(r): stick(r, 0.75, 0.06, M["wood_dark"], twig=False)
def it_bendy_stick(r): stick(r, 0.8, 0.03, M["wood_light"], bend=0.15)


def it_pointy_stick(r):
    stick(r, 0.7, 0.035, M["wood"], twig=False)
    limb("point", (0.35, 0, 0.035), (0.5, 0, 0.035), 0.035, 0.003, M["wood_light"], r, segs=6)


def it_vine(r):
    for k in range(14):
        a1, a2 = k * 0.75, (k + 1) * 0.75
        rr1, rr2 = 0.12 + k * 0.006, 0.12 + (k + 1) * 0.006
        limb("v%d" % k, (math.cos(a1) * rr1, math.sin(a1) * rr1, 0.03 + k * 0.004),
             (math.cos(a2) * rr2, math.sin(a2) * rr2, 0.03 + (k + 1) * 0.004), 0.025, 0.025, M["vine"], r, segs=5)
    sphere("vleaf", 0.06, (0.2, 0.05, 0.05), M["leaf_light"], r, scale=(1.4, 0.8, 0.25))


def it_dry_grass(r):
    for k in range(12):
        y = RNG.uniform(-0.08, 0.08)
        z = RNG.uniform(0.02, 0.1)
        limb("g%d" % k, (-0.3, y, z), (0.3, y * 1.6, z + RNG.uniform(-0.02, 0.04)), 0.015, 0.006, M["grass_dry"], r, segs=3)
    limb("tie", (0, 0, 0.06), (0.04, 0, 0.06), 0.1, 0.1, M["vine"], r, segs=6)


def it_big_leaf(r):
    sphere("leaf", 0.3, (0, 0, 0.03), M["leaf_light"], r, scale=(1.0, 0.45, 0.06))
    limb("rib", (-0.35, 0, 0.05), (0.3, 0, 0.05), 0.012, 0.004, M["leaf_dark"], r, segs=4)


def it_red_fruit(r):
    sphere("fruit", 0.13, (0, 0, 0.13), M["fruit"], r, segs=10, rings=7)
    limb("stem", (0, 0, 0.24), (0.02, 0, 0.31), 0.012, 0.01, M["wood"], r, segs=4)
    sphere("fleaf", 0.05, (0.05, 0, 0.29), M["leaf"], r, scale=(1.5, 0.7, 0.3))


def it_red_berry(r):
    for k, (x, y) in enumerate(((0, 0), (0.09, 0.03), (0.03, 0.09), (-0.06, 0.06))):
        sphere("berry%d" % k, 0.065, (x, y, 0.065), M["berry"], r)
    sphere("bleaf", 0.07, (-0.05, -0.06, 0.03), M["leaf"], r, scale=(1.5, 0.8, 0.25))


def it_spiral_shell(r):
    limb("shell", (-0.15, 0, 0.09), (0.18, 0, 0.06), 0.11, 0.005, M["shell"], r, segs=7)
    for k in range(3):
        sphere("ridge%d" % k, 0.1 - k * 0.025, (-0.08 + k * 0.08, 0, 0.09), M["shell_dark"], r, scale=(0.3, 1, 1))


def drumstick(r, m):
    limb("bone", (-0.25, 0, 0.06), (0.05, 0, 0.06), 0.03, 0.03, M["bone"], r, segs=6)
    sphere("knob", 0.045, (-0.27, 0, 0.06), M["bone"], r)
    sphere("meat", 0.15, (0.12, 0, 0.11), m, r, scale=(1.4, 1, 0.8))


def it_raw_meat(r): drumstick(r, M["meat"])
def it_cooked_meat(r): drumstick(r, M["meat_cooked"])


def it_small_hide(r):
    rock("hide", 0.3, (0, 0, 0.03), M["hide"], r, scale=(1.1, 0.8, 0.08), jag=0.25)
    for k in range(4):
        sphere("hspot%d" % k, 0.05, (RNG.uniform(-0.15, 0.15), RNG.uniform(-0.1, 0.1), 0.05), M["hide_dark"], r,
               scale=(1, 1, 0.3))


def it_sharp_bone(r):
    limb("sbone", (-0.25, 0, 0.04), (0.25, 0, 0.04), 0.035, 0.004, M["bone"], r, segs=6)
    sphere("sknob", 0.05, (-0.27, 0, 0.05), M["bone"], r)


def it_small_bone(r):
    limb("bone", (-0.18, 0, 0.04), (0.18, 0, 0.04), 0.03, 0.03, M["bone"], r, segs=6)
    for x in (-0.2, 0.2):
        for y in (-0.03, 0.03):
            sphere("bk", 0.04, (x, y, 0.05), M["bone"], r)


def it_sharp_tooth(r):
    pts = [Vector((-0.12 + 0.08 * i, 0, 0.04 + 0.06 * math.sin(i * 0.5))) for i in range(4)]
    for i in range(3):
        limb("tooth%d" % i, pts[i], pts[i + 1], 0.05 - i * 0.016, 0.034 - i * 0.016 + 0.004, M["white"], r, segs=6)


def it_tree_resin(r):
    rock("resin", 0.1, (0, 0, 0.07), M["resin"], r, scale=(1.2, 1, 0.8), jag=0.2)
    rock("resin2", 0.06, (0.1, 0.05, 0.04), M["resin"], r, jag=0.2)


def it_big_log(r):
    limb("log", (-0.45, 0, 0.18), (0.45, 0, 0.18), 0.18, 0.17, M["bark"], r, segs=8)
    for x in (-0.46, 0.46):
        cyl("ring", 0.15, 0.02, (x, 0, 0.18), M["wood_light"], r, (0, PI / 2, 0))


def it_club(r):
    p = lying("p", (-0.35, 0, 0.09)); p.parent = r; prop_club(p)
def it_spiked_club(r):
    p = lying("p", (-0.35, 0, 0.09)); p.parent = r; prop_club(p, True)
def it_wooden_spear(r):
    p = lying("p", (-0.3, 0, 0.05)); p.parent = r; p.scale = (0.7, 0.7, 0.7); prop_spear(p)
def it_stone_axe(r):
    p = lying("p", (-0.3, 0, 0.12), ); p.parent = r; p.rotation_euler = (PI / 2, 0, 0); prop_axe(p)
def it_stone_pick(r):
    p = lying("p", (-0.3, 0, 0.12)); p.parent = r; p.rotation_euler = (PI / 2, 0, 0); prop_axe(p, True)
def it_stone_knife(r):
    p = lying("p", (-0.2, 0, 0.04)); p.parent = r; prop_knife(p)
def it_bone_knife(r):
    p = lying("p", (-0.2, 0, 0.04)); p.parent = r; prop_knife(p, True)
def it_torch(r):
    p = lying("p", (-0.3, 0, 0.05)); p.parent = r; prop_torch(p, lit=False)


def it_sling(r):
    rock("pouch", 0.11, (0, 0, 0.04), M["hide"], r, scale=(1.2, 1, 0.45), jag=0.15)
    for sy in (0.06, -0.06):
        pts = [Vector((0.08 + 0.1 * i, sy * (1 + i * 0.6) + 0.04 * math.sin(i * 1.3), 0.03)) for i in range(5)]
        for i in range(4):
            limb("cord%d" % i, pts[i], pts[i + 1], 0.012, 0.012, M["vine"], r, segs=4)
    sphere("knot", 0.03, (0.5, -0.1, 0.03), M["vine"], r)


def it_atlatl(r):
    limb("atl_shaft", (-0.35, 0, 0.04), (0.35, 0, 0.04), 0.03, 0.025, M["wood_light"], r, segs=6)
    limb("atl_hook", (0.33, 0, 0.04), (0.36, 0, 0.13), 0.025, 0.012, M["wood_dark"], r, segs=5)
    limb("atl_grip", (-0.36, 0, 0.04), (-0.2, 0, 0.04), 0.045, 0.045, M["hide"], r, segs=6)
    for sy in (0.05, -0.05):
        limb("atl_loop", (-0.28, sy, 0.04), (-0.22, sy * 1.6, 0.06), 0.012, 0.012, M["vine"], r, segs=4)


def it_hide_wrap(r):
    cyl("wrap", 0.2, 0.3, (0, 0, 0.15), M["hide"], r, r2=0.17, segs=7)
    box("belt", (0.42, 0.42, 0.04), (0, 0, 0.26), M["vine"], r, (0, 0, PI / 4))


def it_hide_armor(r):
    cyl("armor", 0.22, 0.42, (0, 0, 0.21), M["hide_dark"], r, r2=0.2, segs=7)
    for k in range(3):
        box("strap%d" % k, (0.46, 0.46, 0.03), (0, 0, 0.1 + k * 0.12), M["vine"], r, (0, 0, PI / 4))
    sphere("pad", 0.12, (0, 0.16, 0.4), M["hide"], r, scale=(1, 1, 0.5))
    sphere("pad2", 0.12, (0, -0.16, 0.4), M["hide"], r, scale=(1, 1, 0.5))


ITEMS = ["sharp_rock", "flat_rock", "hard_rock", "long_stick", "short_stick", "strong_stick", "bendy_stick",
         "pointy_stick", "vine", "dry_grass", "big_leaf", "red_fruit", "red_berry", "spiral_shell", "raw_meat",
         "cooked_meat", "small_hide", "sharp_bone", "small_bone", "sharp_tooth", "tree_resin", "big_log",
         "club", "spiked_club", "wooden_spear", "stone_axe", "stone_pick", "stone_knife", "bone_knife", "torch",
         "hide_wrap", "hide_armor", "sling", "atlatl"]

# ---------------------------------------------------------------- registry
# name: (builder, anims {name: frames}, resolution, camera target height[, pixel density])
CHAR_ANIMS = {"idle": 1, "walk": 4, "attack": 3}
THROW_ANIMS = {"idle": 1, "walk": 4, "attack": 3, "throw": 3}   # the variants that can throw what they hold
ASSETS = {
    "caveman": (lambda: build_caveman(None), CHAR_ANIMS, (128, 160), 0.8),
    "caveman_club": (lambda: build_caveman("club"), THROW_ANIMS, (160, 176), 0.9),
    "caveman_spear": (lambda: build_caveman("spear"), THROW_ANIMS, (192, 192), 0.9),
    "caveman_rock": (lambda: build_caveman("rock"), THROW_ANIMS, (160, 176), 0.9),
    "caveman_axe": (lambda: build_caveman("axe"), THROW_ANIMS, (160, 176), 0.9),
    "caveman_knife": (lambda: build_caveman("knife"), THROW_ANIMS, (160, 176), 0.9),
    "caveman_boomerang": (lambda: build_caveman("boomerang"), THROW_ANIMS, (160, 176), 0.9),
    "caveman_bow": (lambda: build_caveman("bow"), THROW_ANIMS, (176, 192), 0.9),
    "caveman_meat": (lambda: build_caveman("meat"), THROW_ANIMS, (160, 176), 0.9),
    "raptor": (build_raptor, CHAR_ANIMS, (224, 176), 0.7),
    "palm_0": (build_palm, {"idle": 1}, (320, 384), 2.9),
    "palm_1": (build_palm, {"idle": 1}, (320, 384), 2.9),
    "tree_0": (build_tree, {"idle": 1}, (288, 320), 2.3),
    "tree_1": (build_tree, {"idle": 1}, (288, 320), 2.3),
    "bush": (lambda: build_bush(False), {"idle": 1}, (128, 112), 0.4),
    "berry_bush": (lambda: build_bush(True), {"full": 1, "empty": 1}, (128, 112), 0.4),
    "grass": (build_grass, {"idle": 1}, (80, 64), 0.25),
    "boulder_0": (build_boulder, {"idle": 1}, (176, 144), 0.4),
    "boulder_1": (build_boulder, {"idle": 1}, (176, 144), 0.4),
    "stump": (build_stump, {"idle": 1}, (80, 72), 0.2),
    "campfire": (build_campfire, {"idle": 3}, (112, 112), 0.3),
    "lean_to": (build_lean_to, {"idle": 1}, (224, 192), 0.6),
    "wooden_raft": (build_raft, {"idle": 1}, (256, 224), 0.9),
}
for _look in LOOKS:
    if _look == "classic":
        continue
    _res = 1.1 if LOOKS[_look]["scale"] > 1.05 else 1.0
    ASSETS["caveman_" + _look] = ((lambda l=_look: build_caveman(None, l)), CHAR_ANIMS,
                                  (int(128 * _res) // 8 * 8, int(160 * _res) // 8 * 8), 0.8)
    for _prop, _anims, _r in (("club", THROW_ANIMS, (160, 176)), ("spear", THROW_ANIMS, (192, 192)),
                              ("rock", THROW_ANIMS, (160, 176)), ("axe", THROW_ANIMS, (160, 176)),
                              ("boomerang", THROW_ANIMS, (160, 176)), ("bow", THROW_ANIMS, (176, 192)),
                              ("meat", THROW_ANIMS, (160, 176)), ("knife", THROW_ANIMS, (160, 176))):
        ASSETS["caveman_%s_%s" % (_look, _prop)] = ((lambda l=_look, pr=_prop: build_caveman(pr, l)), _anims,
                                                     (int(_r[0] * _res) // 8 * 8, int(_r[1] * _res) // 8 * 8), 0.9)
for _it in ITEMS:
    # items render at 2x pixel density: crisp inventory icons; the game scales them down in the world
    ASSETS["item_" + _it] = (item_builder(globals()["it_" + _it]), {"idle": 1}, (128, 128), 0.08, 2)


# ---------------------------------------------------------------- rendering
def render_asset(name, only_anim=None):
    builder, anims, res, tz = ASSETS[name][:4]
    if only_anim:                                    # "name:anim" on the command line: just that animation
        anims = {only_anim: anims[only_anim]}
    density = ASSETS[name][4] if len(ASSETS[name]) > 4 else 1
    RNG.seed(zlib.crc32(name.encode()))
    for c in scene.collection.children:
        c.hide_render = True
    coll = new_collection(name)
    root, pose = builder()
    coll.hide_render = False
    aim_camera(res, tz, PPU * density)
    outdir = os.path.join(OUT, name)
    os.makedirs(outdir, exist_ok=True)
    for anim, nframes in anims.items():
        dlist = [0, 1, 2, 5] if QUICK else range(DIRS)
        flist = [0] if QUICK else range(nframes)
        for d in dlist:
            # direction d faces d*45 deg from screen-right toward the viewer; the viewer is on the -Y side
            root.rotation_euler.z = -2 * PI * d / DIRS
            for f in flist:
                if pose:
                    pose(anim, f / nframes)
                scene.render.filepath = os.path.join(outdir, "%s_%02d_%02d.png" % (anim, d, f))
                bpy.ops.render.render(write_still=True)
    coll.hide_render = True
    for ob in list(coll.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.collections.remove(coll)
    return {"dirs": DIRS, "anims": anims, "size": list(res), "anchor": [res[0] / 2, res[1] / 2 + tz * ZPIX * density],
            "density": density}


def main():
    os.makedirs(OUT, exist_ok=True)
    mpath = os.path.join(OUT, "manifest.json")
    names = []
    for a in (ONLY or list(ASSETS.keys())):
        a, _, only = a.partition(":")                # e.g. caveman_axe*:throw renders only the throw frames
        if a.endswith("*"):
            names += [(n, only) for n in ASSETS if n.startswith(a[:-1])]
        elif a in ASSETS:
            names.append((a, only))
        else:
            print("!! unknown asset", a)
    for n, only in names:
        print("=== rendering", n, only or "")
        entry = render_asset(n, only or None)
        manifest = {}
        try:   # re-read before writing so parallel Blender runs don't clobber each other
            with open(mpath) as fh:
                manifest = json.load(fh)
        except Exception:
            pass
        if manifest.get("_meta", {}).get("ppu") != PPU:
            manifest = {}
        manifest["_meta"] = {"ppu": PPU, "elevation": 45, "dirs": DIRS}
        if only and n in manifest:                   # keep the other animations already rendered
            entry["anims"] = dict(manifest[n]["anims"], **entry["anims"])
        manifest[n] = entry
        with open(mpath, "w") as fh:
            json.dump(manifest, fh, indent=1)
    print("DONE", len(names), "assets")


exec(open(os.path.join(HERE, "animals.py"), encoding="utf-8").read())
exec(open(os.path.join(HERE, "items2.py"), encoding="utf-8").read())
exec(open(os.path.join(HERE, "biomes.py"), encoding="utf-8").read())
exec(open(os.path.join(HERE, "extras.py"), encoding="utf-8").read())
exec(open(os.path.join(HERE, "metals.py"), encoding="utf-8").read())
exec(open(os.path.join(HERE, "features.py"), encoding="utf-8").read())
exec(open(os.path.join(HERE, "tropics.py"), encoding="utf-8").read())
main()

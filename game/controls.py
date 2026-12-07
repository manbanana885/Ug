"""Rebindable controls: which keys / mouse buttons and which controller buttons do what.

Bindings are short strings, so they save cleanly in settings.json:
    keyboard & mouse   "k:<keycode>"   "m:<mouse button>"   "w:up" / "w:down" (mouse wheel)
    controller         "b:<SDL button>"   "t:lt" / "t:rt" (triggers)   "s:left" / "s:right" (right stick flick)

Every action has up to two bindings per device (SLOTS). A binding belongs to one action only: binding it to
something new takes it off whatever had it. A few inputs are fixed and can't be rebound (RESERVED_*):
Esc / Start open the menu, F11 toggles fullscreen, and the left stick always moves.

Controller buttons are read by POSITION (main.py asks SDL for that), so "b:3" is the top face button whatever
it's called: Y on an Xbox pad, X on a Nintendo one, Triangle on a PlayStation one. The names shown follow the
"pad_style" setting (auto picks from the connected controller's name).
"""
import time

import pygame

SLOTS = 2

KEY_ACTIONS = [
    ("up", "Move up"), ("down", "Move down"), ("left", "Move left"), ("right", "Move right"),
    ("act", "Act / attack / pick up"), ("throw", "Throw what's in your hand"), ("drop", "Drop what's in your hand"),
    ("toss", "Toss your consumable"), ("use", "Eat / use consumable"),
    ("weapon_prev", "Previous weapon"), ("weapon_next", "Next weapon"),
    ("food_prev", "Previous consumable"), ("food_next", "Next consumable"),
    ("cam_left", "Turn camera left"), ("cam_right", "Turn camera right"),
    ("craft", "Crafting"), ("music", "Music on / off"),
]
PAD_ACTIONS = [a for a in KEY_ACTIONS if a[0] not in ("up", "down", "left", "right", "music")]
ACTIONS = {"keys": KEY_ACTIONS, "pad": PAD_ACTIONS}
LABELS = dict(KEY_ACTIONS)

B = pygame


def _k(*codes):
    return ["k:%d" % c for c in codes]


def _b(*buttons):
    return ["b:%d" % c for c in buttons]


DEFAULTS = {
    "keys": {
        "up": _k(B.K_w, B.K_UP), "down": _k(B.K_s, B.K_DOWN), "left": _k(B.K_a, B.K_LEFT), "right": _k(B.K_d, B.K_RIGHT),
        "act": _k(B.K_SPACE), "throw": _k(B.K_r) + ["m:3"], "drop": _k(B.K_x), "toss": _k(B.K_g), "use": _k(B.K_f),
        "weapon_prev": _k(B.K_1) + ["w:up"], "weapon_next": _k(B.K_2) + ["w:down"],
        "food_prev": _k(B.K_3), "food_next": _k(B.K_4),
        "cam_left": _k(B.K_q), "cam_right": _k(B.K_e), "craft": _k(B.K_c, B.K_TAB), "music": _k(B.K_m),
    },
    "pad": {
        "act": _b(B.CONTROLLER_BUTTON_A) + ["t:rt"], "throw": _b(B.CONTROLLER_BUTTON_B) + ["t:lt"],
        "drop": _b(B.CONTROLLER_BUTTON_Y), "toss": [], "use": _b(B.CONTROLLER_BUTTON_X),
        "weapon_prev": _b(B.CONTROLLER_BUTTON_DPAD_UP), "weapon_next": _b(B.CONTROLLER_BUTTON_DPAD_DOWN),
        "food_prev": _b(B.CONTROLLER_BUTTON_DPAD_LEFT), "food_next": _b(B.CONTROLLER_BUTTON_DPAD_RIGHT),
        "cam_left": _b(B.CONTROLLER_BUTTON_LEFTSHOULDER) + ["s:left"],
        "cam_right": _b(B.CONTROLLER_BUTTON_RIGHTSHOULDER) + ["s:right"],
        "craft": _b(B.CONTROLLER_BUTTON_BACK),
    },
}
PREF_KEY = {"keys": "binds_keys", "pad": "binds_pad"}
RESERVED_KEYS = {B.K_ESCAPE, B.K_F11}
RESERVED_BUTTONS = {B.CONTROLLER_BUTTON_START}

# A controller press during play reaches the game as one of these (the keyboard's own keys are looked up directly)
ACTION = pygame.event.custom_type()


def action_event(name):
    return pygame.event.Event(ACTION, action=name)


# --- reading and changing bindings --------------------------------------------------------------
def binds(prefs, device):
    """{action: [binding, ...]} for "keys" or "pad": the defaults, with the player's changes over them."""
    out = {a: list(v) for a, v in DEFAULTS[device].items()}
    saved = prefs.get(PREF_KEY[device])
    if isinstance(saved, dict):
        for a, v in saved.items():
            if a in out and isinstance(v, list):
                out[a] = [b for b in v if isinstance(b, str)][:SLOTS]
    return out


def slots(prefs, device, action):
    """The action's bindings padded with None to SLOTS entries (an empty slot keeps its place)."""
    v = binds(prefs, device).get(action, [])
    return (v + [None] * SLOTS)[:SLOTS]


def _store(prefs, device, table):
    prefs[PREF_KEY[device]] = {a: [b for b in v if b] for a, v in table.items()}


def set_bind(prefs, device, action, slot, binding):
    """Put binding in the action's slot. Returns the action it was taken from, if another one had it."""
    table = {a: slots(prefs, device, a) for a, _ in ACTIONS[device]}
    taken = None
    for a, v in table.items():
        for i, b in enumerate(v):
            if b == binding and (a, i) != (action, slot):
                v[i] = None
                if a != action:
                    taken = a
    table[action][slot] = binding
    _store(prefs, device, table)
    return taken


def clear_bind(prefs, device, action, slot):
    table = {a: slots(prefs, device, a) for a, _ in ACTIONS[device]}
    table[action][slot] = None
    _store(prefs, device, table)


def reset(prefs, device):
    prefs.pop(PREF_KEY[device], None)


def actions_for(prefs, device, binding):
    if not binding:
        return []
    return [a for a, v in binds(prefs, device).items() if binding in v]


def event_binding(ev):
    """The keyboard / mouse binding a pygame event is, or None."""
    if ev.type == pygame.KEYDOWN:
        return "k:%d" % ev.key
    if ev.type == pygame.MOUSEBUTTONDOWN and ev.button not in (4, 5):   # (4 / 5 are the wheel's old-style clicks)
        return "m:%d" % ev.button
    if ev.type == pygame.MOUSEWHEEL and ev.y:
        return "w:up" if ev.y > 0 else "w:down"
    return None


_MOUSE_INDEX = {1: 0, 2: 1, 3: 2, 6: 3, 7: 4}      # event button -> pygame.mouse.get_pressed(5) index


def held(prefs, action, keys, mouse):
    """Is any key / mouse button bound to action down right now? (keys, mouse: the get_pressed() results)"""
    for b in binds(prefs, "keys").get(action, []):
        kind, _, v = b.partition(":")
        try:
            if kind == "k" and keys[int(v)]:
                return True
            if kind == "m" and int(v) in _MOUSE_INDEX and mouse[_MOUSE_INDEX[int(v)]]:
                return True
        except (ValueError, IndexError):
            pass
    return False


# --- names -------------------------------------------------------------------------------------------
STYLES = ("auto", "xbox", "nintendo", "playstation")
STYLE_NAMES = {"auto": "Auto", "xbox": "Xbox", "nintendo": "Nintendo", "playstation": "PlayStation"}
# face buttons by position: south, east, west, north
FACE = {"xbox": ("A", "B", "X", "Y"), "nintendo": ("B", "A", "Y", "X"),
        "playstation": ("Cross", "Circle", "Square", "Triangle")}
_FACE_POS = {B.CONTROLLER_BUTTON_A: 0, B.CONTROLLER_BUTTON_B: 1, B.CONTROLLER_BUTTON_X: 2, B.CONTROLLER_BUTTON_Y: 3}
_OTHER = {
    B.CONTROLLER_BUTTON_BACK: ("View", "-", "Share"), B.CONTROLLER_BUTTON_START: ("Menu", "+", "Options"),
    B.CONTROLLER_BUTTON_GUIDE: ("Guide", "Home", "PS"),
    B.CONTROLLER_BUTTON_LEFTSTICK: ("LS", "LS", "L3"), B.CONTROLLER_BUTTON_RIGHTSTICK: ("RS", "RS", "R3"),
    B.CONTROLLER_BUTTON_LEFTSHOULDER: ("LB", "L", "L1"), B.CONTROLLER_BUTTON_RIGHTSHOULDER: ("RB", "R", "R1"),
    B.CONTROLLER_BUTTON_DPAD_UP: ("D-pad up",) * 3, B.CONTROLLER_BUTTON_DPAD_DOWN: ("D-pad down",) * 3,
    B.CONTROLLER_BUTTON_DPAD_LEFT: ("D-pad left",) * 3, B.CONTROLLER_BUTTON_DPAD_RIGHT: ("D-pad right",) * 3,
    15: ("Share", "Capture", "Mic"), 16: ("P1",) * 3, 17: ("P2",) * 3, 18: ("P3",) * 3, 19: ("P4",) * 3,
    20: ("Touchpad",) * 3,
}
_TRIG = {"lt": ("LT", "ZL", "L2"), "rt": ("RT", "ZR", "R2")}
_COL = {"xbox": 0, "nintendo": 1, "playstation": 2}
_MOUSE = {1: "Mouse L", 2: "Mouse M", 3: "Mouse R", 6: "Mouse 4", 7: "Mouse 5"}
_KEY_NAMES = {"return": "Enter", "space": "Space", "escape": "Esc", "backspace": "Backspace",
              "left shift": "L-Shift", "right shift": "R-Shift", "left ctrl": "L-Ctrl", "right ctrl": "R-Ctrl",
              "left alt": "L-Alt", "right alt": "R-Alt"}


def style_from_name(name):
    n = (name or "").lower()
    if any(w in n for w in ("nintendo", "switch", "joy-con", "joycon", "pro controller")):
        return "nintendo"
    if any(w in n for w in ("ps3", "ps4", "ps5", "dualshock", "dualsense", "playstation", "sony")):
        return "playstation"
    return "xbox"


_detected = {"t": -99.0, "style": "xbox"}


def detected_style():
    """Guess the button names from the first connected controller's name (checked every couple of seconds)."""
    now = time.monotonic()
    if now - _detected["t"] > 2.0:
        _detected["t"] = now
        style = "xbox"
        try:
            from pygame._sdl2 import controller
            for i in range(controller.get_count()):
                if controller.is_controller(i):
                    style = style_from_name(controller.name_forindex(i))
                    break
        except Exception:
            pass
        _detected["style"] = style
    return _detected["style"]


def style(prefs):
    s = prefs.get("pad_style", "auto")
    return detected_style() if s not in _COL else s


def label(binding, device="keys", pad_style="xbox"):
    """What to call a binding on screen: 'R', 'Mouse R', 'Wheel up', 'Y', 'Triangle', 'ZL', 'D-pad up'..."""
    if not binding:
        return None
    kind, _, v = binding.partition(":")
    try:
        if kind == "k":
            name = pygame.key.name(int(v))
            if not name:
                return "Key %s" % v
            return name.upper() if len(name) == 1 else _KEY_NAMES.get(name, name[:1].upper() + name[1:])
        if kind == "m":
            return _MOUSE.get(int(v), "Mouse %s" % v)
        if kind == "w":
            return "Wheel " + v
        col = _COL.get(pad_style, 0)
        if kind == "b":
            n = int(v)
            if n in _FACE_POS:
                return FACE[pad_style if pad_style in FACE else "xbox"][_FACE_POS[n]]
            return _OTHER[n][col] if n in _OTHER else "Button %d" % n
        if kind == "t":
            return _TRIG[v][col]
        if kind == "s":
            return "R-stick " + v
    except (ValueError, KeyError, pygame.error):
        pass
    return binding


def start_label(pad_style):
    return _OTHER[B.CONTROLLER_BUTTON_START][_COL.get(pad_style, 0)]


# --- key caps ----------------------------------------------------------------------------------------
# Face buttons in their makers' colours, so a guide reads at a glance
FACE_COLORS = {
    "xbox": {"A": (84, 170, 60), "B": (196, 58, 46), "X": (52, 110, 205), "Y": (214, 172, 34)},
    "nintendo": {k: (92, 94, 104) for k in "ABXY"},
    "playstation": {"Cross": (120, 160, 235), "Circle": (232, 92, 92), "Square": (226, 132, 204),
                    "Triangle": (80, 204, 172)},
}


def chip_width(font, text, h=22, pad=False, pad_style="xbox"):
    if pad and pad_style == "playstation" and text in FACE_COLORS["playstation"]:
        return h
    return max(h, font.size(text)[0] + 12)


def draw_chip(scr, font, x, y, text, h=22, pad=False, pad_style="xbox"):
    """A key / button cap. Returns its width."""
    w = chip_width(font, text, h, pad, pad_style)
    col = FACE_COLORS.get(pad_style, {}).get(text) if pad else None
    if col and pad_style == "playstation":
        cx, cy, r = x + h / 2, y + h / 2, h * 0.26
        pygame.draw.ellipse(scr, (38, 38, 46), (x, y, h, h))
        if text == "Cross":
            pygame.draw.line(scr, col, (cx - r, cy - r), (cx + r, cy + r), 2)
            pygame.draw.line(scr, col, (cx - r, cy + r), (cx + r, cy - r), 2)
        elif text == "Circle":
            pygame.draw.circle(scr, col, (cx, cy), r + 1, 2)
        elif text == "Square":
            pygame.draw.rect(scr, col, (cx - r, cy - r, r * 2 + 1, r * 2 + 1), 2)
        else:
            pygame.draw.polygon(scr, col, ((cx, cy - r - 1), (cx + r + 1, cy + r), (cx - r - 1, cy + r)), 2)
        return w
    if col:
        if w == h:
            pygame.draw.ellipse(scr, col, (x, y, w, h))
        else:
            pygame.draw.rect(scr, col, (x, y, w, h), border_radius=h // 2)
    else:
        pygame.draw.rect(scr, (78, 66, 52), (x, y, w, h), border_radius=5)
        pygame.draw.rect(scr, (150, 132, 108), (x, y, w, h), 1, border_radius=5)
    img = font.render(text, True, (245, 240, 225))
    scr.blit(img, img.get_rect(center=(x + w / 2, y + h / 2)))
    return w

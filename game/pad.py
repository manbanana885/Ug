"""Xbox (and any SDL-recognised) controller support.

Uses SDL's GameController API, so buttons are named by the Xbox layout regardless of driver.
Button presses are turned into the same key events the keyboard sends, so every menu and action
works on both without duplicate logic. The left stick is read every frame for analog movement.

    Left stick   move                    A / RT   act, attack, confirm
    LB / RB      turn camera             B        back (close crafting / menu)
    Right stick  flick left/right turns  X        use the selected consumable
    B / LT       throw the held spear or rock (or a rock from the bag)
    D-pad        up/down: weapon (menus: move), left/right: consumable
    Y / View     crafting                Start    menu (quit?)
    L-stick click  toggle running (stops when you let go of the stick)

`active` says which device the player is using right now, so the HUD can show the right guide.
"""
import pygame

try:
    from pygame._sdl2 import controller as sdl_controller
except ImportError:          # very old pygame: no controller support, keyboard still works
    sdl_controller = None

DEADZONE = 0.25
AXIS_MAX = 32767.0


class Pad:
    def __init__(self):
        self.pads = {}            # instance id -> Controller
        self.owner = {}           # instance id -> player slot (unassigned controllers can press START to join)
        self.active = False       # True once the controller was the last thing used (HUD shows pad hints)
        self.trig = {}            # slot -> trigger / right-stick edge state
        self.runs = {}            # slot -> running (left-stick click toggles; letting go of the stick stops it)
        self.navs = {}            # slot -> (held direction, repeat timer) for menu scrolling
        if sdl_controller:
            sdl_controller.init()
            for i in range(sdl_controller.get_count()):
                self._open(i)
        self.active = bool(self.pads)     # a controller plugged in at launch: assume it's being used

    def _open(self, index):
        try:
            if sdl_controller.is_controller(index):
                c = sdl_controller.Controller(index)
                iid = c.as_joystick().get_instance_id()
                if iid in self.pads:      # SDL also announces pads that were plugged in at startup
                    return
                self.pads[iid] = c
                if 0 not in self.owner.values():
                    self.owner[iid] = 0                  # the first controller drives player 1
                print("Controller connected:", c.name)
        except Exception as e:      # an odd device shouldn't crash the game
            print("!! couldn't open controller", index, e)

    # --- helpers ------------------------------------------------------------------------
    @property
    def run(self):
        return self.runs.get(0, False)

    @run.setter
    def run(self, v):
        self.runs[0] = v

    def axis(self, axis, slot=0):
        best = 0.0
        for iid, c in self.pads.items():
            if self.owner.get(iid) != slot:
                continue
            v = c.get_axis(axis) / AXIS_MAX
            if abs(v) > abs(best):
                best = v
        return best

    def move(self, slot=0):
        """Left stick of this slot's controller as a screen-space direction (dx, dy), or (0, 0) in the deadzone."""
        if not self.pads:
            return 0.0, 0.0
        x = self.axis(pygame.CONTROLLER_AXIS_LEFTX, slot)
        y = self.axis(pygame.CONTROLLER_AXIS_LEFTY, slot)
        if (x * x + y * y) ** 0.5 < DEADZONE:
            self.runs[slot] = False
            return 0.0, 0.0
        if slot == 0:
            self.active = True
        return x, y

    def rumble(self, strength=0.6, ms=180, slot=0):
        for iid, c in self.pads.items():
            if self.owner.get(iid) != slot:
                continue
            try:
                c.rumble(strength * 0.6, strength, ms)
            except Exception:
                pass

    @staticmethod
    def key(k):
        return pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="", scancode=0)

    # --- events ---------------------------------------------------------------------------
    def translate(self, ev, game):
        """Turn a controller event into [(slot, key event)] for the game, or [("join", instance id)]."""
        if ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN, pygame.MOUSEWHEEL):
            self.active = False
            return []
        if ev.type == pygame.MOUSEMOTION:
            if abs(ev.rel[0]) + abs(ev.rel[1]) > 4:     # a real mouse move, not jitter
                self.active = False
            return []
        if not sdl_controller:
            return []
        if ev.type == pygame.CONTROLLERDEVICEADDED:
            n = len(self.pads)
            self._open(ev.device_index)
            if len(self.pads) > n:
                self.active = True
            return []
        if ev.type == pygame.CONTROLLERDEVICEREMOVED:
            c = self.pads.pop(ev.instance_id, None)
            self.owner.pop(ev.instance_id, None)
            if c:
                print("Controller disconnected")
            if not self.pads:
                self.active = False
            return []
        iid = getattr(ev, "instance_id", None)
        slot = self.owner.get(iid)
        if ev.type == pygame.CONTROLLERBUTTONDOWN:
            if slot is None:
                if ev.button in (pygame.CONTROLLER_BUTTON_START, pygame.CONTROLLER_BUTTON_BACK):
                    return [("join", iid)]               # a spare controller: drop in as the next player
                return []
            if slot == 0:
                self.active = True
            pl = game.player_for_slot(slot)
            if ev.button == pygame.CONTROLLER_BUTTON_LEFTSTICK and game.menu is None and game.state == "play":
                self.runs[slot] = not self.runs.get(slot, False)
                return []
            return [(slot, self.key(k)) for k in self.button(ev.button, game, pl)]
        if ev.type == pygame.CONTROLLERAXISMOTION and slot is not None:
            v = ev.value / AXIS_MAX
            st = self.trig.setdefault(slot, {"lt": False, "rt": False, "rs": 0})
            pl = game.player_for_slot(slot)
            if ev.axis == pygame.CONTROLLER_AXIS_TRIGGERLEFT:          # LT throws too
                if v > 0.5 and not st["lt"]:
                    st["lt"] = True
                    if game.menu is None and game.state == "play" and not (pl and pl.crafting):
                        return [(slot, self.key(pygame.K_r))]
                if v < 0.3:
                    st["lt"] = False
            elif ev.axis == pygame.CONTROLLER_AXIS_TRIGGERRIGHT:
                if v > 0.5 and not st["rt"]:
                    st["rt"] = True
                    return [(slot, self.key(k)) for k in self.button(pygame.CONTROLLER_BUTTON_A, game, pl)]
                if v < 0.3:
                    st["rt"] = False
            elif ev.axis == pygame.CONTROLLER_AXIS_RIGHTX:
                flick = 1 if v > 0.7 else -1 if v < -0.7 else 0 if abs(v) < 0.4 else st["rs"]
                if flick != st["rs"]:
                    st["rs"] = flick
                    if flick and game.menu is None:
                        return [(slot, self.key(pygame.K_q if flick < 0 else pygame.K_e))]
        return []

    def button(self, b, game, pl=None):
        """Keyboard keys a controller button stands for, given what's on screen (for player pl)."""
        if game.menu is not None:                       # Esc menu
            return {pygame.CONTROLLER_BUTTON_A: [pygame.K_RETURN],
                    pygame.CONTROLLER_BUTTON_B: [pygame.K_ESCAPE],
                    pygame.CONTROLLER_BUTTON_START: [pygame.K_ESCAPE],
                    pygame.CONTROLLER_BUTTON_DPAD_UP: [pygame.K_UP],
                    pygame.CONTROLLER_BUTTON_DPAD_DOWN: [pygame.K_DOWN]}.get(b, [])
        if b == pygame.CONTROLLER_BUTTON_START:
            return [pygame.K_ESCAPE]
        if game.state in ("dead", "won"):
            return {pygame.CONTROLLER_BUTTON_A: [pygame.K_r], pygame.CONTROLLER_BUTTON_DPAD_LEFT: [pygame.K_LEFT],
                    pygame.CONTROLLER_BUTTON_DPAD_RIGHT: [pygame.K_RIGHT]}.get(b, [])
        if pl is not None and pl.crafting:
            return {pygame.CONTROLLER_BUTTON_A: [pygame.K_RETURN],
                    pygame.CONTROLLER_BUTTON_B: [pygame.K_c],
                    pygame.CONTROLLER_BUTTON_Y: [pygame.K_c],
                    pygame.CONTROLLER_BUTTON_BACK: [pygame.K_c],
                    pygame.CONTROLLER_BUTTON_DPAD_UP: [pygame.K_UP],
                    pygame.CONTROLLER_BUTTON_DPAD_DOWN: [pygame.K_DOWN],
                    pygame.CONTROLLER_BUTTON_DPAD_LEFT: [pygame.K_LEFT],     # previous category
                    pygame.CONTROLLER_BUTTON_DPAD_RIGHT: [pygame.K_RIGHT],   # next category
                    pygame.CONTROLLER_BUTTON_LEFTSHOULDER: [pygame.K_q],
                    pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: [pygame.K_e]}.get(b, [])
        return {pygame.CONTROLLER_BUTTON_A: [pygame.K_SPACE],
                pygame.CONTROLLER_BUTTON_B: [pygame.K_r],               # throw
                pygame.CONTROLLER_BUTTON_RIGHTSTICK: [pygame.K_g],      # toss your selected food (a lure)
                pygame.CONTROLLER_BUTTON_X: [pygame.K_f],               # use consumable
                pygame.CONTROLLER_BUTTON_Y: [pygame.K_c],
                pygame.CONTROLLER_BUTTON_BACK: [pygame.K_c],
                pygame.CONTROLLER_BUTTON_LEFTSHOULDER: [pygame.K_q],
                pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: [pygame.K_e],
                pygame.CONTROLLER_BUTTON_DPAD_UP: [pygame.K_1],         # previous weapon
                pygame.CONTROLLER_BUTTON_DPAD_DOWN: [pygame.K_2],       # next weapon
                pygame.CONTROLLER_BUTTON_DPAD_LEFT: [pygame.K_3],       # previous consumable
                pygame.CONTROLLER_BUTTON_DPAD_RIGHT: [pygame.K_4]}.get(b, [])

    def update(self, dt, game):
        """Left stick scrolls the crafting list / pause menu, with key-repeat. Returns [(slot, key event)]."""
        out = []
        for slot in set(self.owner.values()):
            pl = game.player_for_slot(slot)
            in_menu = game.menu is not None if slot == 0 else False
            if not (in_menu or (pl is not None and pl.crafting)):
                self.navs.pop(slot, None)
                continue
            y = self.axis(pygame.CONTROLLER_AXIS_LEFTY, slot)
            nav = 1 if y > 0.6 else -1 if y < -0.6 else 0
            prev, t = self.navs.get(slot, (0, 0.0))
            if nav != prev:
                t = 0.35
                if nav:
                    out.append((slot, self.key(pygame.K_DOWN if nav > 0 else pygame.K_UP)))
            elif nav:
                t -= dt
                if t <= 0:
                    t = 0.12
                    out.append((slot, self.key(pygame.K_DOWN if nav > 0 else pygame.K_UP)))
            self.navs[slot] = (nav, t)
        if out and any(s_ == 0 for s_, _ in out):
            self.active = True
        return out

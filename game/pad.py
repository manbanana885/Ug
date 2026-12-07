"""Xbox (and any SDL-recognised) controller support.

Uses SDL's GameController API, with buttons read by position (see main.py), so "Y" below means the top face
button whatever it's labelled. In play, a press becomes a controls.ACTION event for whatever the player bound
it to (controls.py; defaults below); in menus and crafting, buttons stand in for fixed keyboard keys so every
menu works on both. The left stick is read every frame for analog movement.

    Left stick   move (running is automatic)   A / RT   act, attack, confirm
    LB / RB      turn camera             B / LT   throw what's in your hand
    Right stick  flick left/right turns  Y        drop what's in your hand
    X            use the selected consumable     View     crafting
    D-pad        up/down: weapon (menus: move), left/right: consumable
    Start        menu (quit?)

`active` says which device the player is using right now, so the HUD can show the right guide.
"""
import pygame

from . import controls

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
        """Left stick of this slot's controller as a screen-space vector (dx, dy): its length (up to 1) is how far
        the stick is pushed, which sets the pace. (0, 0) in the deadzone."""
        if not self.pads:
            return 0.0, 0.0
        x = self.axis(pygame.CONTROLLER_AXIS_LEFTX, slot)
        y = self.axis(pygame.CONTROLLER_AXIS_LEFTY, slot)
        if (x * x + y * y) ** 0.5 < DEADZONE:
            return 0.0, 0.0
        if slot == 0:
            self.active = True
        n = (x * x + y * y) ** 0.5
        if n > 1.0:                                     # (square-ish stick gates reach past 1 on the diagonals)
            x, y = x / n, y / n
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
        # pad=True: a stand-in key from a controller, not to be looked up in the keyboard's bindings
        return pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="", scancode=0, pad=True)

    @staticmethod
    def playing(game, pl):
        """Is this player in normal play (not a menu, crafting or the end screen)? Then presses are actions."""
        return game.menu is None and game.state == "play" and not (pl and pl.crafting)

    def bound(self, binding, game):
        return [controls.action_event(a) for a in controls.actions_for(game.prefs, "pad", binding)]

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
            return [(slot, e) for e in self.button(ev.button, game, pl)]
        if ev.type == pygame.CONTROLLERAXISMOTION and slot is not None:
            v = ev.value / AXIS_MAX
            st = self.trig.setdefault(slot, {"lt": False, "rt": False, "rs": 0})
            pl = game.player_for_slot(slot)
            play = self.playing(game, pl)
            for name, axis in (("lt", pygame.CONTROLLER_AXIS_TRIGGERLEFT), ("rt", pygame.CONTROLLER_AXIS_TRIGGERRIGHT)):
                if ev.axis != axis:
                    continue
                if v > 0.5 and not st[name]:
                    st[name] = True
                    if play:
                        return [(slot, e) for e in self.bound("t:" + name, game)]
                    if name == "rt":                                      # in menus RT confirms, like A
                        return [(slot, e) for e in self.button(pygame.CONTROLLER_BUTTON_A, game, pl)]
                if v < 0.3:
                    st[name] = False
            if ev.axis == pygame.CONTROLLER_AXIS_RIGHTX:
                flick = 1 if v > 0.7 else -1 if v < -0.7 else 0 if abs(v) < 0.4 else st["rs"]
                if flick != st["rs"]:
                    st["rs"] = flick
                    if flick and play:
                        return [(slot, e) for e in self.bound("s:right" if flick > 0 else "s:left", game)]
                    if flick and game.menu is None and pl is not None and pl.crafting:
                        return [(slot, self.key(pygame.K_q if flick < 0 else pygame.K_e))]   # crafting category
        return []

    def button(self, b, game, pl=None):
        """The events a controller button stands for, given what's on screen (for player pl): fixed keys in menus,
        crafting and the end screen, the player's bound actions in play."""
        keys = []
        if game.menu is not None:                       # Esc menu
            keys = {pygame.CONTROLLER_BUTTON_A: [pygame.K_RETURN],
                    pygame.CONTROLLER_BUTTON_B: [pygame.K_ESCAPE],
                    pygame.CONTROLLER_BUTTON_START: [pygame.K_ESCAPE],
                    pygame.CONTROLLER_BUTTON_DPAD_UP: [pygame.K_UP],
                    pygame.CONTROLLER_BUTTON_DPAD_DOWN: [pygame.K_DOWN]}.get(b, [])
        elif b == pygame.CONTROLLER_BUTTON_START:
            keys = [pygame.K_ESCAPE]
        elif game.state in ("dead", "won"):
            keys = {pygame.CONTROLLER_BUTTON_A: [pygame.K_r], pygame.CONTROLLER_BUTTON_DPAD_LEFT: [pygame.K_LEFT],
                    pygame.CONTROLLER_BUTTON_DPAD_RIGHT: [pygame.K_RIGHT]}.get(b, [])
        elif pl is not None and pl.crafting:
            keys = {pygame.CONTROLLER_BUTTON_A: [pygame.K_RETURN],
                    pygame.CONTROLLER_BUTTON_B: [pygame.K_ESCAPE],                # close
                    pygame.CONTROLLER_BUTTON_DPAD_UP: [pygame.K_UP],
                    pygame.CONTROLLER_BUTTON_DPAD_DOWN: [pygame.K_DOWN],
                    pygame.CONTROLLER_BUTTON_DPAD_LEFT: [pygame.K_LEFT],      # previous category
                    pygame.CONTROLLER_BUTTON_DPAD_RIGHT: [pygame.K_RIGHT],    # next category
                    pygame.CONTROLLER_BUTTON_LEFTSHOULDER: [pygame.K_q],
                    pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: [pygame.K_e]}.get(b)
            if keys is None:                                                  # the crafting button closes it again
                return [e for e in self.bound("b:%d" % b, game) if e.action == "craft"]
        else:
            return self.bound("b:%d" % b, game)
        return [self.key(k) for k in keys]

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

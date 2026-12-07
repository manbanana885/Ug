"""The controls editor: two pages (keyboard & mouse, gamepad), each a list of actions with two slots.

It doesn't run a loop of its own - give it raw pygame events with handle() and call draw() each frame - so the
title screen can show it, and so can the in-game menu without stopping a net game. `done` turns True on Back.
"""
import pygame

from . import controls
from . import settings as prefs_io
from .config import WIDTH, HEIGHT
from .ui import text_surface

GOLD = (236, 196, 92)
WHITE = (245, 240, 225)
GREY = (150, 140, 125)
RED = (205, 62, 48)
GREEN = (120, 200, 90)
PANEL = (34, 27, 20)
PAGES = (("keys", "Keyboard & Mouse"), ("pad", "Gamepad"))
ROW_H = 26


class ControlsEditor:
    def __init__(self, prefs, page="keys", sfx=None):
        self.prefs = prefs
        self.page = page
        self.sfx = sfx
        self.row, self.col = 0, 0
        self.capture = None          # (action, slot) waiting for an input
        self.done = False
        self.msg, self.msg_col = "", GREY
        self.stick = {"x": 0, "y": 0}
        self.axes = {"lt": False, "rt": False, "rs": 0}
        self.hits = []               # (rect, what, data) from the last draw, for the mouse
        self.t = 0.0
        self.big = pygame.font.SysFont("trebuchetms,arial", 30, bold=True)
        self.font = pygame.font.SysFont("trebuchetms,arial", 20)
        self.small = pygame.font.SysFont("trebuchetms,arial", 15)

    # --- model --------------------------------------------------------------------------------------
    def actions(self):
        return controls.ACTIONS[self.page]

    def buttons(self):
        out = []
        if self.page == "pad":
            s = self.prefs.get("pad_style", "auto")
            name = controls.STYLE_NAMES.get(s, "Auto")
            if s not in controls.FACE:
                name += " (%s)" % controls.STYLE_NAMES[controls.detected_style()]
            out.append(("style", "Button names: " + name))
        return out + [("reset", "Reset this page"), ("back", "Back")]

    def on_buttons(self):
        return self.row >= len(self.actions())

    def save(self):
        prefs_io.save(self.prefs)

    def play(self, name, vol=0.5):
        if self.sfx is not None:
            self.sfx.play(name, vol)

    def say(self, s, col=GREY):
        self.msg, self.msg_col = s, col

    def set_page(self, page):
        if page != self.page:
            self.page = page
            self.row = min(self.row, len(self.actions()))
            self.col = 0
            self.say("")
            self.play("ui_move")

    def bind(self, binding):
        action, slot = self.capture
        self.capture = None
        taken = controls.set_bind(self.prefs, self.page, action, slot, binding)
        self.save()
        name = controls.label(binding, self.page, controls.style(self.prefs))
        if taken:
            self.say("%s moved from \"%s\" to \"%s\"." % (name, controls.LABELS[taken], controls.LABELS[action]), GOLD)
        else:
            self.say("\"%s\" is now %s." % (controls.LABELS[action], name), GREEN)
        self.play("ui_select", 0.6)

    def clear(self):
        if self.on_buttons():
            return
        action = self.actions()[self.row][0]
        controls.clear_bind(self.prefs, self.page, action, self.col)
        self.save()
        left = [b for b in controls.slots(self.prefs, self.page, action) if b]
        self.say("Cleared." + ("" if left else "  \"%s\" has nothing now." % controls.LABELS[action]),
                 GREY if left else RED)
        self.play("ui_move")

    def activate(self):
        if not self.on_buttons():
            self.capture = (self.actions()[self.row][0], self.col)
            self.say("")
            self.play("ui_move")
            return
        what = self.buttons()[min(self.col, len(self.buttons()) - 1)][0]
        self.play("ui_select", 0.6)
        if what == "back":
            self.done = True
        elif what == "reset":
            controls.reset(self.prefs, self.page)
            self.save()
            self.say("%s controls are back to the defaults." % dict(PAGES)[self.page], GOLD)
        elif what == "style":
            s = self.prefs.get("pad_style", "auto")
            self.prefs["pad_style"] = controls.STYLES[(controls.STYLES.index(s) + 1) % len(controls.STYLES)
                                                      if s in controls.STYLES else 1]
            self.save()

    def move(self, dr, dc):
        n = len(self.actions())
        if dr:
            was_buttons = self.on_buttons()
            self.row = (self.row + dr) % (n + 1)
            if self.on_buttons() != was_buttons:
                self.col = 0 if not self.on_buttons() else min(self.col, len(self.buttons()) - 1)
        if dc:
            width = len(self.buttons()) if self.on_buttons() else controls.SLOTS
            self.col = (self.col + dc) % width
        self.play("ui_move", 0.4)

    # --- input -------------------------------------------------------------------------------------
    def stick_nav(self, ev):
        """Left stick: one step per push, like the D-pad."""
        if ev.axis not in (pygame.CONTROLLER_AXIS_LEFTX, pygame.CONTROLLER_AXIS_LEFTY):
            return None
        k = "x" if ev.axis == pygame.CONTROLLER_AXIS_LEFTX else "y"
        v = ev.value / 32767.0
        held = 1 if v > 0.6 else -1 if v < -0.6 else 0 if abs(v) < 0.35 else self.stick[k]
        if held == self.stick[k]:
            return None
        self.stick[k] = held
        if not held:
            return None
        return {("x", 1): "right", ("x", -1): "left", ("y", 1): "down", ("y", -1): "up"}[(k, held)]

    def axis_input(self, ev):
        """Triggers and right-stick flicks as bindings (edges only), for capturing."""
        v = ev.value / 32767.0
        for name, axis in (("lt", pygame.CONTROLLER_AXIS_TRIGGERLEFT), ("rt", pygame.CONTROLLER_AXIS_TRIGGERRIGHT)):
            if ev.axis == axis:
                if v > 0.6 and not self.axes[name]:
                    self.axes[name] = True
                    return "t:" + name
                if v < 0.3:
                    self.axes[name] = False
        if ev.axis == pygame.CONTROLLER_AXIS_RIGHTX:
            flick = 1 if v > 0.7 else -1 if v < -0.7 else 0 if abs(v) < 0.4 else self.axes["rs"]
            if flick != self.axes["rs"]:
                self.axes["rs"] = flick
                if flick:
                    return "s:right" if flick > 0 else "s:left"
        return None

    def handle(self, ev):
        if ev.type == pygame.CONTROLLERDEVICEADDED:
            from .menus import open_controllers
            open_controllers()                       # (so a controller plugged in now sends events)
            return
        axis_b = self.axis_input(ev) if ev.type == pygame.CONTROLLERAXISMOTION else None
        if self.capture:
            self.handle_capture(ev, axis_b)
            return
        nav = None
        if ev.type == pygame.KEYDOWN:
            k = ev.key
            if k == pygame.K_TAB:
                nav = "prev_page" if ev.mod & pygame.KMOD_SHIFT else "next_page"
            else:
                nav = {pygame.K_UP: "up", pygame.K_w: "up", pygame.K_DOWN: "down", pygame.K_s: "down",
                       pygame.K_LEFT: "left", pygame.K_a: "left", pygame.K_RIGHT: "right", pygame.K_d: "right",
                       pygame.K_RETURN: "ok", pygame.K_KP_ENTER: "ok", pygame.K_SPACE: "ok",
                       pygame.K_ESCAPE: "back", pygame.K_DELETE: "clear", pygame.K_BACKSPACE: "clear",
                       pygame.K_PAGEUP: "prev_page", pygame.K_PAGEDOWN: "next_page"}.get(k)
        elif ev.type == pygame.CONTROLLERBUTTONDOWN:
            nav = {pygame.CONTROLLER_BUTTON_DPAD_UP: "up", pygame.CONTROLLER_BUTTON_DPAD_DOWN: "down",
                   pygame.CONTROLLER_BUTTON_DPAD_LEFT: "left", pygame.CONTROLLER_BUTTON_DPAD_RIGHT: "right",
                   pygame.CONTROLLER_BUTTON_A: "ok", pygame.CONTROLLER_BUTTON_B: "back",
                   pygame.CONTROLLER_BUTTON_START: "back", pygame.CONTROLLER_BUTTON_X: "clear",
                   pygame.CONTROLLER_BUTTON_LEFTSHOULDER: "prev_page",
                   pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: "next_page"}.get(ev.button)
        elif ev.type == pygame.CONTROLLERAXISMOTION:
            nav = self.stick_nav(ev)
        elif ev.type == pygame.MOUSEMOTION:
            hit = self.hit_at(ev.pos)
            if hit and hit[0] == "slot":
                self.row, self.col = hit[1]
            elif hit and hit[0] == "button":
                self.row, self.col = len(self.actions()), hit[1]
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button in (1, 3):
            hit = self.hit_at(ev.pos)
            if hit and hit[0] == "tab" and ev.button == 1:
                self.set_page(hit[1])
            elif hit and hit[0] == "slot":
                self.row, self.col = hit[1]
                self.clear() if ev.button == 3 else self.activate()     # right-click clears a slot
            elif hit and hit[0] == "button" and ev.button == 1:
                self.row, self.col = len(self.actions()), hit[1]
                self.activate()
        if nav == "up":
            self.move(-1, 0)
        elif nav == "down":
            self.move(1, 0)
        elif nav == "left":
            self.move(0, -1)
        elif nav == "right":
            self.move(0, 1)
        elif nav == "ok":
            self.activate()
        elif nav == "clear":
            self.clear()
        elif nav == "back":
            self.play("ui_select", 0.6)
            self.done = True
        elif nav in ("prev_page", "next_page"):
            i = [p for p, _ in PAGES].index(self.page)
            self.set_page(PAGES[(i + (1 if nav == "next_page" else -1)) % len(PAGES)][0])

    def handle_capture(self, ev, axis_b):
        cancel = False
        if self.page == "keys":
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    cancel = True
                elif ev.key in controls.RESERVED_KEYS:
                    self.say("%s is kept for the game itself - pick another key." % controls.label("k:%d" % ev.key), RED)
                else:
                    self.bind("k:%d" % ev.key)
            elif ev.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEWHEEL):
                b = controls.event_binding(ev)
                if b:
                    self.bind(b)
            elif ev.type == pygame.CONTROLLERBUTTONDOWN:
                cancel = True                         # (a controller button doesn't go on this page)
        else:
            if ev.type == pygame.CONTROLLERBUTTONDOWN:
                if ev.button in controls.RESERVED_BUTTONS:
                    cancel = True
                else:
                    self.bind("b:%d" % ev.button)
            elif axis_b:
                self.bind(axis_b)
            elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                cancel = True
            elif ev.type == pygame.MOUSEBUTTONDOWN:
                cancel = True
        if cancel:
            self.capture = None
            self.say("Left as it was.")
            self.play("ui_move")

    def hit_at(self, pos):
        for r, what, data in self.hits:
            if r.collidepoint(pos):
                return what, data
        return None

    # --- drawing ------------------------------------------------------------------------------------
    def text(self, scr, s, pos, font, color=WHITE, center=False):
        img = text_surface(s, font, color)
        r = img.get_rect(center=pos) if center else img.get_rect(topleft=(pos[0] - 2, pos[1] - 2))
        scr.blit(img, r)

    def draw(self, scr, dt=1 / 60):
        self.t += dt
        self.hits = []
        ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        ov.fill((10, 6, 4, 150))
        scr.blit(ov, (0, 0))
        box = pygame.Rect(WIDTH / 2 - 400, 14, 800, HEIGHT - 28)
        panel = pygame.Surface(box.size, pygame.SRCALPHA)
        pygame.draw.rect(panel, (*PANEL, 240), panel.get_rect(), border_radius=10)
        scr.blit(panel, box)
        pygame.draw.rect(scr, GOLD, box, 2, border_radius=10)
        self.text(scr, "CONTROLS", (WIDTH / 2, box.y + 24), self.big, GOLD, center=True)
        # tabs
        tw = 230
        for i, (page, name) in enumerate(PAGES):
            r = pygame.Rect(WIDTH / 2 - tw - 6 + i * (tw + 12), box.y + 46, tw, 32)
            on = page == self.page
            pygame.draw.rect(scr, (110, 86, 40) if on else (52, 42, 32), r, border_radius=7)
            if on:
                pygame.draw.rect(scr, GOLD, r, 2, border_radius=7)
            self.text(scr, name, r.center, self.font, WHITE if on else GREY, center=True)
            self.hits.append((r, "tab", page))
        style = controls.style(self.prefs)
        fixed = ("Esc: menu    F11: fullscreen    (these stay put)" if self.page == "keys" else
                 "Left stick: move    %s: menu    (these stay put)" % controls.start_label(style))
        self.text(scr, fixed, (WIDTH / 2, box.y + 94), self.small, GREY, center=True)
        # rows
        lx, sx, sw = box.x + 34, box.x + 360, 200
        y = box.y + 112
        self.text(scr, "Action", (lx, y), self.small, GOLD)
        for s in range(controls.SLOTS):
            self.text(scr, ("Main", "Other")[s], (sx + s * (sw + 14) + 8, y), self.small, GOLD)
        y += 22
        pad = self.page == "pad"
        for i, (action, name) in enumerate(self.actions()):
            ry = y + i * ROW_H
            if i == self.row:
                hl = pygame.Surface((box.w - 40, ROW_H - 2), pygame.SRCALPHA)
                hl.fill((255, 230, 160, 18))
                scr.blit(hl, (box.x + 20, ry))
            self.text(scr, name, (lx, ry + 3), self.small, WHITE if i == self.row else GREY)
            for s, b in enumerate(controls.slots(self.prefs, self.page, action)):
                r = pygame.Rect(sx + s * (sw + 14), ry, sw, ROW_H - 3)
                on = i == self.row and s == self.col
                pygame.draw.rect(scr, (24, 19, 14), r, border_radius=5)
                pygame.draw.rect(scr, GOLD if on else (80, 64, 46), r, 2 if on else 1, border_radius=5)
                self.hits.append((r, "slot", (i, s)))
                if self.capture == (action, s):
                    if int(self.t * 3) % 2 == 0:
                        self.text(scr, "press..." if not pad else "press a button...", (r.x + 10, r.y + 3),
                                  self.small, GOLD)
                elif b:
                    controls.draw_chip(scr, self.small, r.x + 6, r.y + 2, controls.label(b, self.page, style),
                                       ROW_H - 7, pad, style)
                else:
                    self.text(scr, "-", (r.x + 12, r.y + 2), self.small, (110, 98, 82))
        # buttons along the bottom
        by = y + len(self.actions()) * ROW_H + 10
        labels = self.buttons()
        widths = [self.font.size(l)[0] + 40 for _, l in labels]
        x = WIDTH / 2 - (sum(widths) + 14 * (len(widths) - 1)) / 2
        for k, ((what, l), w) in enumerate(zip(labels, widths)):
            r = pygame.Rect(x, by, w, 36)
            on = self.on_buttons() and self.col == k
            pygame.draw.rect(scr, (110, 86, 40) if on else (60, 48, 36), r, border_radius=7)
            if on:
                pygame.draw.rect(scr, GOLD, r, 2, border_radius=7)
            self.text(scr, l, r.center, self.font, WHITE if on else GREY, center=True)
            self.hits.append((r, "button", k))
            x += w + 14
        # message and hint
        if self.capture:
            act = controls.LABELS[self.capture[0]]
            msg = ("Press a key or mouse button for \"%s\"    (Esc cancels)" % act if not pad else
                   "Press a button or trigger, or flick the right stick, for \"%s\"    (%s or Esc cancels)"
                   % (act, controls.start_label(style)))
            self.text(scr, msg, (WIDTH / 2, box.bottom - 46), self.small, GOLD, center=True)
        elif self.msg:
            self.text(scr, self.msg, (WIDTH / 2, box.bottom - 46), self.small, self.msg_col, center=True)
        face = controls.FACE[style]
        lb = controls.label("b:%d" % pygame.CONTROLLER_BUTTON_LEFTSHOULDER, "pad", style)
        rb = controls.label("b:%d" % pygame.CONTROLLER_BUTTON_RIGHTSHOULDER, "pad", style)
        hint = ("Enter / %s change    Del / %s clear    right-click clear    Tab / %s %s switch page    Esc / %s back"
                % (face[0], face[2], lb, rb, face[1]))
        self.text(scr, hint, (WIDTH / 2, box.bottom - 20), self.small, GREY, center=True)

"""The Performance screen: settings that trade looks for speed (for slower machines like a Raspberry Pi 4).

Like the controls editor it has no loop of its own: feed it raw events with handle(), call draw() each frame,
and it sets `done` on Back. The game applies a changed render scale when it closes (Game.apply_perf).
"""
import pygame

from . import settings as prefs_io
from .config import WIDTH, HEIGHT
from .ui import text_surface, wrap

GOLD = (236, 196, 92)
WHITE = (245, 240, 225)
GREY = (150, 140, 125)
PANEL = (34, 27, 20)

# (setting, label, [(value, shown as)], what it does)
OPTIONS = [
    ("fps", "Frame rate", [(60, "60 fps"), (30, "30 fps")],
     "30 fps does half the work every second - the biggest saving. The game plays the same, just less smoothly."),
    ("far_ai", "Far-away animals", [("full", "Every frame"), ("throttled", "Every 3rd frame")],
     "Animals out of sight think less often (their time is saved up, so they still move at the right speed)."),
    ("effects", "Effects", [("full", "Full"), ("light", "Light")],
     "Light: no sparkles on the water, under half the rain and snow, fewer smoke puffs and lava glows."),
    ("render_scale", "Render resolution", [(1.0, "100%  (1280 x 720)"), (0.75, "75%  (960 x 540)"),
                                           (0.5, "50%  (640 x 360)")],
     "Draws the world smaller and stretches it to fill the screen - softer, but much less to draw. "
     "The HUD stays sharp."),
    ("show_fps", "FPS counter", [(False, "Off"), (True, "On")],
     "Shows the frame rate at the top of the screen, to see what the other settings buy you."),
]
BUTTONS = [("high", "High preset"), ("low", "Low preset (Pi)"), ("back", "Back")]


class PerfScreen:
    def __init__(self, prefs, sfx=None):
        self.prefs = prefs
        self.sfx = sfx
        self.row, self.col = 0, 0
        self.done = False
        self.stick = {"x": 0, "y": 0}
        self.hits = []
        self.big = pygame.font.SysFont("trebuchetms,arial", 30, bold=True)
        self.font = pygame.font.SysFont("trebuchetms,arial", 20)
        self.small = pygame.font.SysFont("trebuchetms,arial", 15)

    def play(self, name, vol=0.5):
        if self.sfx is not None:
            self.sfx.play(name, vol)

    def value_index(self, opt):
        key, _, values, _ = opt
        cur = self.prefs.get(key, prefs_io.DEFAULTS.get(key))
        return next((i for i, (v, _) in enumerate(values) if v == cur), 0)

    def cycle(self, d):
        opt = OPTIONS[self.row]
        i = (self.value_index(opt) + d) % len(opt[2])
        self.prefs[opt[0]] = opt[2][i][0]
        prefs_io.save(self.prefs)
        self.play("ui_move")

    def on_buttons(self):
        return self.row >= len(OPTIONS)

    def activate(self):
        if not self.on_buttons():
            self.cycle(1)
            return
        what = BUTTONS[self.col][0]
        self.play("ui_select", 0.6)
        if what == "back":
            self.done = True
        else:
            self.prefs.update(prefs_io.PRESETS[what])
            prefs_io.save(self.prefs)

    def move(self, dr, dc):
        if dr:
            self.row = (self.row + dr) % (len(OPTIONS) + 1)
            self.play("ui_move", 0.4)
        elif self.on_buttons():
            self.col = (self.col + dc) % len(BUTTONS)
            self.play("ui_move", 0.4)
        else:
            self.cycle(dc)

    def stick_nav(self, ev):
        if ev.axis not in (pygame.CONTROLLER_AXIS_LEFTX, pygame.CONTROLLER_AXIS_LEFTY):
            return None
        k = "x" if ev.axis == pygame.CONTROLLER_AXIS_LEFTX else "y"
        v = ev.value / 32767.0
        held = 1 if v > 0.6 else -1 if v < -0.6 else 0 if abs(v) < 0.35 else self.stick[k]
        if held == self.stick[k]:
            return None
        self.stick[k] = held
        return {("x", 1): "right", ("x", -1): "left", ("y", 1): "down", ("y", -1): "up"}.get((k, held))

    def handle(self, ev):
        if ev.type == pygame.CONTROLLERDEVICEADDED:
            from .menus import open_controllers
            open_controllers()
            return
        nav = None
        if ev.type == pygame.KEYDOWN:
            nav = {pygame.K_UP: "up", pygame.K_w: "up", pygame.K_DOWN: "down", pygame.K_s: "down",
                   pygame.K_LEFT: "left", pygame.K_a: "left", pygame.K_RIGHT: "right", pygame.K_d: "right",
                   pygame.K_RETURN: "ok", pygame.K_KP_ENTER: "ok", pygame.K_SPACE: "ok",
                   pygame.K_ESCAPE: "back"}.get(ev.key)
        elif ev.type == pygame.CONTROLLERBUTTONDOWN:
            nav = {pygame.CONTROLLER_BUTTON_DPAD_UP: "up", pygame.CONTROLLER_BUTTON_DPAD_DOWN: "down",
                   pygame.CONTROLLER_BUTTON_DPAD_LEFT: "left", pygame.CONTROLLER_BUTTON_DPAD_RIGHT: "right",
                   pygame.CONTROLLER_BUTTON_A: "ok", pygame.CONTROLLER_BUTTON_B: "back",
                   pygame.CONTROLLER_BUTTON_START: "back"}.get(ev.button)
        elif ev.type == pygame.CONTROLLERAXISMOTION:
            nav = self.stick_nav(ev)
        elif ev.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
            for r, what, data in self.hits:
                if r.collidepoint(ev.pos):
                    if what == "row":
                        self.row = data
                    else:
                        self.row, self.col = len(OPTIONS), data
                    if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                        self.activate()
                    elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 3 and what == "row":
                        self.cycle(-1)
                    break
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
        elif nav == "back":
            self.play("ui_select", 0.6)
            self.done = True

    def text(self, scr, s, pos, font, color=WHITE, center=False):
        img = text_surface(s, font, color)
        r = img.get_rect(center=pos) if center else img.get_rect(topleft=(pos[0] - 2, pos[1] - 2))
        scr.blit(img, r)

    def draw(self, scr, dt=1 / 60):
        self.hits = []
        ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        ov.fill((10, 6, 4, 150))
        scr.blit(ov, (0, 0))
        box = pygame.Rect(WIDTH / 2 - 380, 90, 760, 540)
        panel = pygame.Surface(box.size, pygame.SRCALPHA)
        pygame.draw.rect(panel, (*PANEL, 240), panel.get_rect(), border_radius=10)
        scr.blit(panel, box)
        pygame.draw.rect(scr, GOLD, box, 2, border_radius=10)
        self.text(scr, "PERFORMANCE", (WIDTH / 2, box.y + 30), self.big, GOLD, center=True)
        self.text(scr, "Lower settings run smoother on slower machines, like a Raspberry Pi 4.",
                  (WIDTH / 2, box.y + 62), self.small, GREY, center=True)
        y = box.y + 92
        for i, opt in enumerate(OPTIONS):
            key, label, values, _ = opt
            r = pygame.Rect(box.x + 30, y + i * 50, box.w - 60, 42)
            on = i == self.row
            pygame.draw.rect(scr, (110, 86, 40) if on else (52, 42, 32), r, border_radius=7)
            if on:
                pygame.draw.rect(scr, GOLD, r, 2, border_radius=7)
            self.text(scr, label, (r.x + 16, r.y + 10), self.font, WHITE if on else GREY)
            shown = values[self.value_index(opt)][1]
            self.text(scr, "<  %s  >" % shown if on else shown, (r.right - 160, r.centery), self.font,
                      GOLD if on else WHITE, center=True)
            self.hits.append((r, "row", i))
        # what the highlighted setting does
        if not self.on_buttons():
            for k, line in enumerate(wrap(OPTIONS[self.row][3], self.small, box.w - 80)[:2]):
                self.text(scr, line, (WIDTH / 2, y + len(OPTIONS) * 50 + 8 + k * 20), self.small, (215, 205, 185),
                          center=True)
        by = box.bottom - 80
        widths = [self.font.size(l)[0] + 40 for _, l in BUTTONS]
        x = WIDTH / 2 - (sum(widths) + 14 * (len(widths) - 1)) / 2
        for k, ((_, l), w) in enumerate(zip(BUTTONS, widths)):
            r = pygame.Rect(x, by, w, 38)
            on = self.on_buttons() and self.col == k
            pygame.draw.rect(scr, (110, 86, 40) if on else (60, 48, 36), r, border_radius=7)
            if on:
                pygame.draw.rect(scr, GOLD, r, 2, border_radius=7)
            self.text(scr, l, r.center, self.font, WHITE if on else GREY, center=True)
            self.hits.append((r, "button", k))
            x += w + 14
        self.text(scr, "Up / Down choose    Left / Right change    Enter / A select    Esc / B back",
                  (WIDTH / 2, box.bottom - 22), self.small, GREY, center=True)

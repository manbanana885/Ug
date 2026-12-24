"""Title screen and the join-a-net-game screen. Each runs its own little loop and returns a choice."""
import math
import sys

import pygame

from . import net
from . import settings as prefs
from .config import WIDTH, HEIGHT, FPS

GOLD = (236, 196, 92)
WHITE = (245, 240, 225)
GREY = (150, 140, 125)
RED = (205, 62, 48)
PANEL = (34, 27, 20)
LOOKS = ("classic", "redbeard", "elder", "cavewoman", "brute", "youngster")


class Fonts:
    def __init__(self):
        self.huge = pygame.font.SysFont("georgia,trebuchetms,arial", 96, bold=True)
        self.big = pygame.font.SysFont("trebuchetms,arial", 30, bold=True)
        self.font = pygame.font.SysFont("trebuchetms,arial", 20)
        self.small = pygame.font.SysFont("trebuchetms,arial", 15)


def text(scr, s, pos, font, color=WHITE, center=False):
    from .ui import text_surface
    img = text_surface(s, font, color)
    r = img.get_rect(center=pos) if center else img.get_rect(topleft=(pos[0] - 2, pos[1] - 2))
    scr.blit(img, r)
    return r.inflate(-4, -4)


def common_events(ev):
    """Quit, and F11 / Alt+Enter fullscreen, work on every screen."""
    if ev.type == pygame.QUIT:
        pygame.quit()
        sys.exit()
    if ev.type == pygame.KEYDOWN and (ev.key == pygame.K_F11 or (ev.key == pygame.K_RETURN and ev.mod & pygame.KMOD_ALT)):
        try:
            pygame.display.toggle_fullscreen()
            p = prefs.load()
            p["fullscreen"] = not p["fullscreen"]
            prefs.save(p)
        except pygame.error:
            pass
        return True
    return False


# Controllers only send events once they're opened; the game's Pad does that in-game, this does it on the menus.
_PADS = {}
_STICK = {"held": 0}


def open_controllers():
    try:
        from pygame._sdl2 import controller
        controller.init()
        for i in range(controller.get_count()):
            if controller.is_controller(i):
                c = controller.Controller(i)
                _PADS[c.as_joystick().get_instance_id()] = c
    except Exception:
        pass


def nav_key(ev):
    """Keyboard and controller -> 'up' / 'down' / 'ok' / 'back' / None."""
    if ev.type == pygame.CONTROLLERDEVICEADDED:
        open_controllers()                              # plugged in while on a menu
        return None
    if ev.type == pygame.CONTROLLERAXISMOTION and ev.axis == pygame.CONTROLLER_AXIS_LEFTY:
        v = ev.value / 32767.0                          # the left stick works too (one step per push)
        held = 1 if v > 0.6 else -1 if v < -0.6 else 0 if abs(v) < 0.35 else _STICK["held"]
        if held != _STICK["held"]:
            _STICK["held"] = held
            return {1: "down", -1: "up"}.get(held)
        return None
    if ev.type == pygame.KEYDOWN:
        return {pygame.K_UP: "up", pygame.K_w: "up", pygame.K_DOWN: "down", pygame.K_s: "down", pygame.K_RETURN: "ok",
                pygame.K_KP_ENTER: "ok", pygame.K_SPACE: "ok", pygame.K_ESCAPE: "back"}.get(ev.key)
    if ev.type == pygame.CONTROLLERBUTTONDOWN:
        return {pygame.CONTROLLER_BUTTON_DPAD_UP: "up", pygame.CONTROLLER_BUTTON_DPAD_DOWN: "down",
                pygame.CONTROLLER_BUTTON_A: "ok", pygame.CONTROLLER_BUTTON_START: "ok",
                pygame.CONTROLLER_BUTTON_B: "back"}.get(ev.button)
    return None


class SpinningIsland:
    """A miniature of a freshly generated island, turning slowly behind the menus.

    The real island is 384 x 384 tiles - far too many to redraw every frame - so this samples it down to a
    coarse grid and draws it with the game's own 45-degree view and flat-shaded low-poly look."""
    GRID = 64

    def __init__(self, sprites, seed=None):
        import numpy as np
        import random
        from .world import Island, JUNGLE, GRASS, SAND, WATER, RAINFOREST, PINES
        from .config import MAP
        self.np = np
        isl = Island(seed if seed is not None else random.randrange(1 << 30))
        step = MAP // self.GRID
        n = self.GRID
        self.step = step
        self.z = isl.zdraw[:n * step + 1:step, :n * step + 1:step] * 2.6          # exaggerate the hills for drama
        self.col = isl.color[step // 2:n * step:step, step // 2:n * step:step].astype(float)
        self.deep = isl.tile_h[step // 2:n * step:step, step // 2:n * step:step] < -2.6
        self.ppu = 2.35                                                          # pixels per metre at this size
        # tree markers: a scattering of the game's own tree sprites over forest, grass and beach
        rng = random.Random(isl.seed)
        self.trees = []
        for _ in range(900):
            i, j = rng.randrange(MAP - 1), rng.randrange(MAP - 1)
            b = int(isl.biome[i, j])
            chance = {JUNGLE: 0.75, RAINFOREST: 0.8, PINES: 0.7, GRASS: 0.06, SAND: 0.35}.get(b, 0)
            if rng.random() < chance and isl.tile_h[i, j] > 0.3:
                kind = ("palm_%d" if b in (SAND, RAINFOREST) and (b == SAND or rng.random() < 0.5) else
                        "pine_%d" if b == PINES else "tree_%d") % rng.randrange(2)
                self.trees.append((i + 0.5, j + 0.5, isl.zdraw[i, j] * 2.6, kind, rng.uniform(0, 6.28)))
        self.sprites = sprites
        self.tree_imgs = {}
        self.map = MAP

    def tree_img(self, kind, d):
        key = (kind, d)
        img = self.tree_imgs.get(key)
        if img is None:
            fr = self.sprites.get(kind, "idle", d, 0, 1 / self.sprites.view_scale)   # (full size, whatever the game uses)
            k = self.ppu / 48.0 * 1.6                                            # trees a touch oversized: readable
            w, h = max(2, int(fr.img.get_width() * k)), max(2, int(fr.img.get_height() * k))
            img = (pygame.transform.smoothscale(fr.img, (w, h)), fr.ax * k, fr.ay * k)
            self.tree_imgs[key] = img
        return img

    def draw(self, scr, angle, cx, cy):
        from .config import LIGHT, SIN_E, COS_E
        np = self.np
        n, step, ppu = self.GRID, self.step, self.ppu
        c, s = math.cos(angle), math.sin(angle)
        half = n * step / 2
        idx = (np.arange(n + 1) * step - half)
        X, Y = np.meshgrid(idx, idx, indexing="ij")
        Z = self.z
        SX = cx + (X * c - Y * s) * ppu
        SY = cy + (X * s + Y * c) * ppu * SIN_E - Z * ppu * COS_E
        # flat shading with the game's camera-fixed light
        z00, z10, z01, z11 = Z[:-1, :-1], Z[1:, :-1], Z[:-1, 1:], Z[1:, 1:]
        lx, ly, lz = LIGHT

        def shade(nx, ny):
            nx, ny = nx / step, ny / step
            rx, ry = nx * c - ny * s, nx * s + ny * c
            dot = (rx * lx + ry * ly + lz) / np.sqrt(nx * nx + ny * ny + 1)
            return 0.55 + 0.6 * np.clip(dot, 0, None)
        ca = np.clip(self.col * shade(-(z10 - z00), -(z01 - z00))[..., None], 0, 255).astype(int).tolist()
        cb = np.clip(self.col * shade(-(z11 - z01), -(z11 - z10))[..., None], 0, 255).astype(int).tolist()
        ti, tj = np.nonzero(~self.deep)
        depth = (ti * step - half) * s + (tj * step - half) * c
        order = np.argsort(depth, kind="stable")
        ti, tj = ti[order].tolist(), tj[order].tolist()
        SXl, SYl = SX.tolist(), SY.tolist()
        poly = pygame.draw.polygon
        for a, b in zip(ti, tj):
            p00 = (SXl[a][b], SYl[a][b])
            p10 = (SXl[a + 1][b], SYl[a + 1][b])
            p01 = (SXl[a][b + 1], SYl[a][b + 1])
            p11 = (SXl[a + 1][b + 1], SYl[a + 1][b + 1])
            poly(scr, ca[a][b], (p00, p10, p01))
            poly(scr, cb[a][b], (p10, p11, p01))
        # trees, back to front
        d_off = angle / (math.pi / 4)
        trees = []
        for x, y, z, kind, face in self.trees:
            wx, wy = x - self.map / 2, y - self.map / 2
            rx, ry = wx * c - wy * s, wx * s + wy * c
            trees.append((ry, cx + rx * ppu, cy + ry * ppu * SIN_E - z * ppu * COS_E, kind,
                          int(round(face / (math.pi / 4) + d_off)) % 8))
        trees.sort()
        for _, sx, sy, kind, d in trees:
            img, ax, ay = self.tree_img(kind, d)
            scr.blit(img, (sx - ax, sy - ay))


_ISLAND = {}


def backdrop(scr, sprites, fonts, t):
    """The ocean, a slowly turning island, the title, and the six cavemen bobbing along the bottom."""
    from .config import OCEAN_DEEP
    scr.fill(OCEAN_DEEP)
    isl = _ISLAND.get("isl")
    if isl is None:
        isl = _ISLAND["isl"] = SpinningIsland(sprites)
    isl.draw(scr, t * 0.12, WIDTH / 2, HEIGHT / 2 + 60)
    shade = _ISLAND.get("shade")
    if shade is None:                                  # darken the top so the title reads, and the bottom for the cavemen
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        for y in range(0, HEIGHT, 4):
            k = max(0.0, 1 - y / 260) ** 1.5 * 0.75 + max(0.0, (y - HEIGHT + 200) / 200) ** 1.5 * 0.55
            pygame.draw.rect(shade, (10, 14, 26, int(255 * min(1, k))), (0, y, WIDTH, 4))
        _ISLAND["shade"] = shade
    scr.blit(shade, (0, 0))
    text(scr, "UG", (WIDTH / 2, 120), fonts.huge, GOLD, center=True)
    text(scr, "caveman island", (WIDTH / 2, 190), fonts.big, WHITE, center=True)
    for i, look in enumerate(LOOKS):
        asset = "caveman" if look == "classic" else "caveman_" + look
        fr = sprites.get(asset, "walk", 2, int(t * 8 + i), 1 / sprites.view_scale)
        img = pygame.transform.scale(fr.img, (fr.img.get_width() * 2, fr.img.get_height() * 2))
        x = WIDTH / 2 + (i - 2.5) * 150
        y = HEIGHT - 40 - abs(math.sin(t * 4 + i)) * 6
        scr.blit(img, (x - fr.ax * 2, y - fr.ay * 2))


def menu_list(scr, fonts, items, sel, y0, step=None):
    rects = []
    w = max([340] + [fonts.font.size(l)[0] + 48 for l in items])      # buttons grow to fit their text
    for i, label in enumerate(items):
        step = step or (50 if len(items) > 7 else 58)              # (a long list packs a little tighter)
        r = pygame.Rect(WIDTH / 2 - w / 2, y0 + i * step, w, step - 10)
        on = i == sel
        btn = pygame.Surface(r.size, pygame.SRCALPHA)                    # see-through: the island shows behind
        pygame.draw.rect(btn, (110, 86, 40, 230) if on else (40, 32, 24, 175), btn.get_rect(), border_radius=8)
        scr.blit(btn, r)
        if on:
            pygame.draw.rect(scr, GOLD, r, 2, border_radius=8)
        text(scr, label, r.center, fonts.font, WHITE if on else GREY, center=True)
        rects.append(r)
    return rects


_title_music = None
Y0 = 232            # top of the title screen's buttons


def title_music(toggle=False):
    """Start (or keep going) the title theme; call every frame on the title and join screens.
    toggle=True flips the music setting (M on the title screen)."""
    global _title_music
    from . import audio
    if _title_music is None:
        _title_music = audio.Music(prefs.load().get("music", True))
    if toggle:
        p = prefs.load()
        p["music"] = not p.get("music", True)
        prefs.save(p)
        _title_music.set_enabled(p["music"])
    if audio.NOW["track"] != "title" and _title_music.pending is None:
        _title_music.current = None              # a game played something else since: start the theme again
        _title_music.enabled = prefs.load().get("music", True)   # (the setting may have changed in the game)
    _title_music.want("title")
    _title_music.update()


def title_screen(screen, sprites, message=None):
    """Returns 'play', 'host', 'join', 'controls', 'hud', 'performance', 'update' or 'quit'."""
    fonts = Fonts()
    clock = pygame.time.Clock()
    open_controllers()
    items = [("play", "Play"), ("host", "Host net game"), ("join", "Join net game"),
             ("controls", "Controls"), ("hud", "HUD"), ("performance", "Performance"), ("update", "Update game"), ("quit", "Quit")]
    sel = 0
    t = 0.0
    fps = prefs.load().get("fps", FPS)          # (Performance setting: the spinning island is a lot to draw)
    sprites.set_snow(False)                       # (a Winter Wonderland game may have left the trees snowy)
    while True:
        t += clock.tick(fps) / 1000.0
        title_music()
        rects = []
        for ev in pygame.event.get():
            if common_events(ev):
                continue
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_m:
                title_music(toggle=True)
                continue
            k = nav_key(ev)
            if k == "up":
                sel = (sel - 1) % len(items)
            elif k == "down":
                sel = (sel + 1) % len(items)
            elif k == "ok":
                return items[sel][0]
            elif ev.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
                for i, r in enumerate(menu_list(screen, fonts, [l for _, l in items], sel, Y0)):
                    if r.collidepoint(ev.pos):
                        sel = i
                        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                            return items[i][0]
        backdrop(screen, sprites, fonts, t)
        menu_list(screen, fonts, [l for _, l in items], sel, Y0)
        text(screen, "In a game, more players can join any time: press START on another controller",
             (WIDTH / 2, Y0 + len(items) * 50 + 4), fonts.small, GREY, center=True)
        if message:
            text(screen, message, (WIDTH / 2, Y0 + len(items) * 50 + 34), fonts.font, RED, center=True)
        text(screen, "Arrows / D-pad choose    Enter / A select    F11 fullscreen    M music", (WIDTH / 2, HEIGHT - 12), fonts.small, GREY, center=True)
        pygame.display.flip()


def controls_screen(screen, sprites):
    """The controls editor over the title backdrop. Returns on Back."""
    from .controls_ui import ControlsEditor
    fonts = Fonts()
    clock = pygame.time.Clock()
    open_controllers()
    p = prefs.load()
    ed = ControlsEditor(p, "pad" if _PADS else "keys")
    t = 0.0
    while not ed.done:
        dt = clock.tick(FPS) / 1000.0
        t += dt
        title_music()
        for ev in pygame.event.get():
            if common_events(ev):
                continue
            ed.handle(ev)
        backdrop(screen, sprites, fonts, t)
        ed.draw(screen, dt)
        pygame.display.flip()


MODES = [("normal", "Normal", "The full caveman challenge: get tired, hungry and thirsty at the usual rate."),
         ("kids", "Kids (easy)", "Tiredness, hunger and thirst build up ten times slower - more time to explore "
                                 "and play.")]


def difficulty_screen(screen, sprites):
    """Pick how hard the new game is, before it starts. Returns 'normal', 'kids' or None (Back)."""
    from .ui import wrap
    fonts = Fonts()
    clock = pygame.time.Clock()
    open_controllers()
    p = prefs.load()
    items = [(m, label) for m, label, _ in MODES] + [("back", "Back")]
    sel = next((i for i, (m, _) in enumerate(items) if m == p.get("mode", "normal")), 0)   # last time's choice
    t = 0.0
    y0 = 330
    while True:
        t += clock.tick(FPS) / 1000.0
        title_music()
        choice = None
        for ev in pygame.event.get():
            if common_events(ev):
                continue
            k = nav_key(ev)
            if k == "up":
                sel = (sel - 1) % len(items)
            elif k == "down":
                sel = (sel + 1) % len(items)
            elif k == "ok":
                choice = items[sel][0]
            elif k == "back":
                choice = "back"
            elif ev.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
                for i, r in enumerate(menu_list(screen, fonts, [l for _, l in items], sel, y0)):
                    if r.collidepoint(ev.pos):
                        sel = i
                        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                            choice = items[i][0]
        if choice == "back":
            return None
        if choice:
            p = prefs.load()
            p["mode"] = choice
            prefs.save(p)
            return choice
        backdrop(screen, sprites, fonts, t)
        text(screen, "Choose difficulty", (WIDTH / 2, 280), fonts.big, GOLD, center=True)
        menu_list(screen, fonts, [l for _, l in items], sel, y0)
        desc = next((d for m, _, d in MODES if m == items[sel][0]), "Back to the title screen.")
        for k, line in enumerate(wrap(desc, fonts.font, 640)):
            text(screen, line, (WIDTH / 2, y0 + len(items) * 58 + 10 + k * 26), fonts.font, WHITE, center=True)
        text(screen, "Arrows / D-pad choose    Enter / A start    Esc / B back", (WIDTH / 2, HEIGHT - 12), fonts.small,
             GREY, center=True)
        pygame.display.flip()


def perf_screen(screen, sprites, which="performance"):
    """The Performance (or HUD) settings over the title backdrop. Returns on Back."""
    from .perf_ui import PerfScreen, HudScreen
    fonts = Fonts()
    clock = pygame.time.Clock()
    ps = (HudScreen if which == "hud" else PerfScreen)(prefs.load())
    t = 0.0
    while not ps.done:
        dt = clock.tick(FPS) / 1000.0
        t += dt
        title_music()
        for ev in pygame.event.get():
            if common_events(ev):
                continue
            ps.handle(ev)
        backdrop(screen, sprites, fonts, t)
        ps.draw(screen, dt)
        pygame.display.flip()


def update_screen(screen, sprites):
    """Check GitHub for a newer version and install it. Restarts the game after updating; otherwise returns."""
    from .updater import Updater, restart
    fonts = Fonts()
    clock = pygame.time.Clock()
    up = Updater()
    t = 0.0
    done_at = None
    while True:
        t += clock.tick(FPS) / 1000.0
        if up.state in ("downloading", "installing", "done"):
            pygame.mixer.music.stop()                  # (the playing track's file may need replacing)
            pygame.mixer.music.unload()
        else:
            title_music()
        if up.state == "available":
            items = [("install", "Download and install"), ("back", "Back")]
        elif up.state in ("downloading", "installing", "done"):
            items = []
        else:
            items = [("back", "Back")]
        sel = getattr(update_screen, "_sel", 0) % max(1, len(items))
        for ev in pygame.event.get():
            if common_events(ev):
                continue
            k = nav_key(ev)
            choice = None
            if k == "up" and items:
                sel = (sel - 1) % len(items)
            elif k == "down" and items:
                sel = (sel + 1) % len(items)
            elif k == "ok" and items:
                choice = items[sel][0]
            elif k == "back" and up.state not in ("downloading", "installing", "done"):
                choice = "back"
            elif ev.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN) and items:
                for i, r in enumerate(menu_list(screen, fonts, [l for _, l in items], sel, 400)):
                    if r.collidepoint(ev.pos):
                        sel = i
                        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                            choice = items[i][0]
            if choice == "back":
                update_screen._sel = 0
                return
            if choice == "install":
                up.install()
        update_screen._sel = sel
        backdrop(screen, sprites, fonts, t)
        box = pygame.Rect(WIDTH / 2 - 330, 248, 660, 136)
        panel = pygame.Surface(box.size, pygame.SRCALPHA)
        pygame.draw.rect(panel, (*PANEL, 225), panel.get_rect(), border_radius=10)
        screen.blit(panel, box)
        pygame.draw.rect(screen, GOLD, box, 2, border_radius=10)
        text(screen, "Update", (WIDTH / 2, box.y + 24), fonts.big, GOLD, center=True)
        dots = "." * (int(t * 3) % 4) if up.state in ("checking", "downloading", "installing") else ""
        col = RED if up.state == "error" else WHITE
        text(screen, up.status.rstrip(".") + (dots or ("." if up.status.endswith(".") else "")), (WIDTH / 2, box.y + 64), fonts.font, col, center=True)
        if up.detail:
            from .ui import wrap
            line = wrap(up.detail, fonts.small, box.w - 40)[0]
            text(screen, line, (WIDTH / 2, box.y + 92), fonts.small, GREY, center=True)
        if up.progress is not None and up.state in ("downloading", "installing"):
            bar = pygame.Rect(box.x + 40, box.bottom - 22, box.w - 80, 10)
            pygame.draw.rect(screen, (20, 15, 10), bar, border_radius=5)
            pygame.draw.rect(screen, GOLD, (bar.x, bar.y, int(bar.w * up.progress), bar.h), border_radius=5)
        menu_list(screen, fonts, [l for _, l in items], sel, 400)
        if up.state in ("downloading", "installing"):
            text(screen, "Please don't close the game while it updates", (WIDTH / 2, 420), fonts.small, GREY, center=True)
        else:
            text(screen, "Gets the newest Ug from GitHub. Your settings are kept.", (WIDTH / 2, HEIGHT - 12), fonts.small, GREY, center=True)
        pygame.display.flip()
        if up.state == "done":
            done_at = done_at or t
            if t - done_at > 1.5:
                restart()


def join_screen(screen, sprites):
    """Pick or type a host, type the game name. Returns (conn, game name, your name) or None (back)."""
    fonts = Fonts()
    clock = pygame.time.Clock()
    finder = net.Finder()
    fields = {"addr": "", "game": "", "name": prefs.load().get("player_name", "")}
    labels = {"addr": "Host address", "game": "Game name (ask the host)", "name": "Your name"}
    focus = 0
    connector = None
    status, status_col = "", GREY
    open_controllers()
    pygame.key.start_text_input()
    t = 0.0
    try:
        while True:
            t += clock.tick(FPS) / 1000.0
            title_music()
            games = finder.poll()
            rows = [("game", ip, info) for ip, (info, _) in games] + [("addr",), ("game_name",), ("name",), ("join",), ("back",)]
            focus = min(focus, len(rows) - 1)
            field_of = {"addr": "addr", "game_name": "game", "name": "name"}
            for ev in pygame.event.get():
                if common_events(ev):
                    continue
                kind = rows[focus][0]
                if ev.type == pygame.TEXTINPUT and kind in field_of:
                    f = field_of[kind]
                    fields[f] = (fields[f] + "".join(c for c in ev.text if net.name_char_ok(c) or c in ":.[]"))[:40]
                    continue
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_BACKSPACE and kind in field_of:
                    f = field_of[kind]
                    fields[f] = fields[f][:-1]
                    continue
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_F1:
                    net.open_link(net.TAILSCALE_DOWNLOAD)
                    continue
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_TAB:
                    focus = (focus + 1) % len(rows)
                    continue
                k = nav_key(ev)
                if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_w, pygame.K_s, pygame.K_SPACE) and kind in field_of:
                    k = None                                   # those are letters while typing
                if k == "up":
                    focus = (focus - 1) % len(rows)
                elif k == "down":
                    focus = (focus + 1) % len(rows)
                elif k == "back":
                    return None
                elif k == "ok":
                    if kind == "game":
                        fields["addr"] = "%s:%s" % (rows[focus][1], rows[focus][2].get("port", net.PORT))
                        focus = rows.index(("game_name",))
                    elif kind in field_of:
                        focus = min(len(rows) - 1, focus + 1)
                    elif kind == "back":
                        return None
                    elif kind == "join" and connector is None:
                        if not fields["addr"].strip():
                            status, status_col = "Pick a game from the list or type the host's address.", RED
                        elif not net.norm_name(fields["game"]):
                            status, status_col = "Type the game name the host gave you.", RED
                        else:
                            connector = net.Connector(fields["addr"])
                            status, status_col = "Connecting to %s..." % fields["addr"], GREY
            if connector is not None:
                conn = connector.poll()
                if conn is not None:
                    p = prefs.load()
                    p["player_name"] = net.clean_player_name(fields["name"])
                    prefs.save(p)
                    return conn, fields["game"], net.clean_player_name(fields["name"])
                if connector.error:
                    status, status_col = connector.error, RED
                    connector = None
            # draw
            backdrop(screen, sprites, fonts, t)
            box = pygame.Rect(WIDTH / 2 - 330, 230, 660, 330)
            panel = pygame.Surface(box.size, pygame.SRCALPHA)
            panel.fill((*PANEL, 235))
            screen.blit(panel, box)
            pygame.draw.rect(screen, GOLD, box, 2, border_radius=8)
            y = box.y + 12
            text(screen, "Games on your network", (box.x + 16, y), fonts.small, GREY)
            y += 22
            if not games:
                text(screen, "(none found - type the host's address below)", (box.x + 24, y), fonts.small, GREY)
                y += 24
            for i, row in enumerate(rows):
                on = i == focus
                if row[0] == "game":
                    info = row[2]
                    label = "%s's island  -  %s/%s cavemen  -  %s" % (info.get("host", "?"), info.get("n", "?"), net.MAX_PLAYERS, row[1])
                    r = pygame.Rect(box.x + 16, y, box.w - 32, 26)
                    if on:
                        pygame.draw.rect(screen, (110, 86, 40), r, border_radius=5)
                    text(screen, label, (r.x + 8, r.y + 3), fonts.small, WHITE if on else GREY)
                    y += 30
                elif row[0] in field_of:
                    f = field_of[row[0]]
                    r = pygame.Rect(box.x + 200, y, box.w - 216, 30)
                    text(screen, labels[f], (box.x + 16, y + 5), fonts.small, GOLD if on else GREY)
                    pygame.draw.rect(screen, (20, 16, 12), r, border_radius=5)
                    pygame.draw.rect(screen, GOLD if on else (90, 72, 50), r, 2, border_radius=5)
                    caret = "_" if on and int(t * 2) % 2 else ""
                    text(screen, fields[f] + caret, (r.x + 8, r.y + 4), fonts.font if f != "addr" else fonts.font, WHITE)
                    y += 38
                else:
                    label = "Join" if row[0] == "join" else "Back"
                    r = pygame.Rect(box.x + (150 if row[0] == "join" else 350), box.bottom - 56, 160, 40)
                    pygame.draw.rect(screen, (110, 86, 40) if on else (52, 42, 32), r, border_radius=8)
                    if on:
                        pygame.draw.rect(screen, GOLD, r, 2, border_radius=8)
                    text(screen, label, r.center, fonts.font, WHITE if on else GREY, center=True)
            text(screen, status, (WIDTH / 2, box.bottom + 18), fonts.small, status_col, center=True)
            text(screen, "Over the internet: use the host's Tailscale address (100.x.x.x) - F1 opens tailscale.com",
                 (WIDTH / 2, box.bottom + 40), fonts.small, GREY, center=True)
            text(screen, "Up / Down or Tab move    type into boxes    Enter select    Esc back", (WIDTH / 2, HEIGHT - 12),
                 fonts.small, GREY, center=True)
            pygame.display.flip()
    finally:
        pygame.key.stop_text_input()
        finder.close()


def waiting_screen(screen, sprites, line):
    fonts = Fonts()
    backdrop(screen, sprites, fonts, pygame.time.get_ticks() / 1000.0)
    text(screen, line, (WIDTH / 2, 330), fonts.big, WHITE, center=True)
    text(screen, "Esc to give up", (WIDTH / 2, 380), fonts.small, GREY, center=True)
    pygame.display.flip()

"""Ug - entry point.  Run:  python -m game.main"""
import os
import sys

# Read controller buttons by position, not by the letter printed on them: the bottom face button is "A" on every
# pad, so a Nintendo pad's top X button is the same button as an Xbox pad's top Y (see controls.py).
os.environ.setdefault("SDL_GAMECONTROLLER_USE_BUTTON_LABELS", "0")

import time  # noqa: E402

import pygame  # noqa: E402  (after the SDL hint above)

from .config import WIDTH, HEIGHT, FPS, TITLE


def run_game(screen, game):
    """Play until the player quits to the title (returns a message to show there, or None)."""
    from .menus import waiting_screen
    clock = pygame.time.Clock()
    prof = None
    if "--profile" in sys.argv:
        from .profiler import FrameProfiler
        prof = FrameProfiler()
    while True:
        t_wait = time.perf_counter()
        dt = min(clock.tick(game.prefs.get("fps", FPS)) / 1000.0, 0.05)
        game.fps_now = clock.get_fps()
        t0 = time.perf_counter()
        timing = prof is not None and prof.begin(game)
        c = game.client
        if c is not None and c.state != "playing":                 # joining: wait for the host's island
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    c.leave()
                    game.drop_gpu()
                    pygame.quit()
                    sys.exit()
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                    c.leave()
                    return None
            c.poll(game)
            if c.error:
                return c.error
            waiting_screen(screen, game.sprites, "Saying hello to the host..." if c.state == "hello" else "Waiting for the island...")
            continue
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:      # closing the window still quits straight away
                game.quit = True
            elif game.perf_ui is not None:         # the Performance screen, likewise
                game.pad.translate(ev, game)
                game.perf_ui.handle(ev)
                if game.perf_ui.done:
                    game.perf_ui = None
                    game.apply_perf()                # (a new render scale reloads the sprites)
            elif game.controls_ui is not None:     # the controls editor wants the raw keys and buttons
                game.pad.translate(ev, game)         # (still notices controllers coming and going)
                game.controls_ui.handle(ev)
                if game.controls_ui.done:
                    game.controls_ui = None
            else:
                pad_keys = game.pad.translate(ev, game)   # controller buttons -> (player slot, matching key)
                game.handle(ev)              # keyboard / mouse belong to player 1
                for slot, k in pad_keys:
                    if slot == "join":
                        game.join_local(k)   # a spare controller pressed START: another player drops in
                    else:
                        game.handle(k, slot)
        if game.controls_ui is None and game.perf_ui is None:
            for slot, k in game.pad.update(dt, game):  # left stick scrolling menus
                game.handle(k, slot)
        if game.quit or game.to_title:
            if prof is not None:
                if prof.on:
                    prof.prof.disable()
                path = prof.report(game)
                print("Profile report written to", path) if path else print("(no gameplay frames to report)")
            if game.host is not None:
                game.host.close()
            if game.client is not None:
                game.client.leave()
            pygame.mixer.music.fadeout(400)
            game.drop_gpu()
            if game.quit:
                pygame.quit()
                sys.exit()
            return None
        t1 = time.perf_counter()
        game.update(dt)
        t2 = time.perf_counter()
        if game.client is not None and game.client.error:
            pygame.mixer.music.fadeout(400)
            return game.client.error
        game.draw()
        t3 = time.perf_counter()
        game.present()
        if prof is not None:
            w, sc, ov = game.draw_times
            prof.end({"wait": t0 - t_wait, "events": t1 - t0, "update": t2 - t1, "world": w, "scale": sc,
                      "overlay": ov, "flip": time.perf_counter() - t3} if timing else {})


def main():
    pygame.init()
    from . import settings
    # SCALED keeps the game at 1280x720 and scales it (sharply, letterboxed) to any window or monitor
    flags = pygame.SCALED | (pygame.FULLSCREEN if settings.load()["fullscreen"] else 0)
    screen = pygame.display.set_mode((WIDTH, HEIGHT), flags)
    pygame.display.set_caption(TITLE)
    from .sprites import SpriteBank
    from .game import Game
    from .menus import title_screen, join_screen, update_screen, controls_screen, perf_screen, difficulty_screen
    from .netplay import NetHost, NetClient
    try:
        from pygame._sdl2 import controller
        controller.init()
    except ImportError:
        pass
    sprites = SpriteBank()
    message = None
    while True:
        choice = title_screen(screen, sprites, message)
        message = None
        if choice == "quit":
            break
        if choice == "update":
            update_screen(screen, sprites)
            continue
        if choice == "controls":
            controls_screen(screen, sprites)
            continue
        if choice in ("performance", "hud"):
            perf_screen(screen, sprites, choice)
            continue
        if choice == "join":
            picked = join_screen(screen, sprites)
            if not picked:
                continue
            conn, game_name, player_name = picked
            game = Game(screen, sprites, client=NetClient(conn, game_name, player_name))
        elif choice == "host":
            mode = difficulty_screen(screen, sprites)
            if mode is None:
                continue
            try:
                host = NetHost()
            except OSError as ex:
                message = "Couldn't start hosting: %s" % ex
                continue
            game = Game(screen, sprites, host=host, mode=mode)
        else:
            mode = difficulty_screen(screen, sprites)
            if mode is None:
                continue
            game = Game(screen, sprites, mode=mode)
        try:
            message = run_game(screen, game)
        finally:
            game.drop_gpu()                      # (its textures must go before the window does)
    pygame.quit()


if __name__ == "__main__":
    main()

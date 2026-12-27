"""--profile: where does each frame's time go? (run_game.sh --profile, or python -m game.main --profile)

Plays normally. On gameplay frames (not paused, not on a menu) it times each part of the frame. Every 4th such
frame it also runs Python's profiler, which slows that frame down, so the part timings come only from the other
three. When you go back to the title or quit, it writes profile_report.txt in the game folder: short enough to
paste into a message.
"""
import cProfile
import io
import os
import platform
import pstats
import sys
import time

import pygame

from .config import ROOT

PARTS = (("events", "input / events"), ("update", "game logic (update)"), ("world", "drawing the world"),
         ("scale", "stretching the world"), ("overlay", "HUD, menus, overlays"),
         ("flip", "showing the frame (display flip)"), ("wait", "waiting for the frame-rate cap"))
PATH = os.path.join(ROOT, "profile_report.txt")


class FrameProfiler:
    def __init__(self):
        self.sums = {k: 0.0 for k, _ in PARTS}
        self.frames = 0
        self.profiled = 0
        self.prof = cProfile.Profile()
        self.on = False
        self.wall0 = None
        self.wall = 0.0
        self.counted = 0

    def begin(self, game):
        """Call at the top of a frame. Returns True when this frame's parts should be timed."""
        self.keep = game.state == "play" and game.menu is None and not any(q.crafting for q in game.local_players)
        self.profile_this = self.keep and (self.frames + self.profiled) % 4 == 3
        if self.profile_this:
            self.prof.enable()
            self.on = True
        return self.keep

    def end(self, parts):
        """Call at the end of a frame with {part: seconds}."""
        if self.on:
            self.prof.disable()
            self.on = False
        if not self.keep:
            self.wall0 = None
            return
        now = time.perf_counter()
        if self.wall0 is not None:
            self.wall += now - self.wall0
            self.counted += 1
        self.wall0 = now
        if self.profile_this:
            self.profiled += 1
            return
        self.frames += 1
        for k, v in parts.items():
            self.sums[k] += v

    def report(self, game):
        if not self.frames:
            return None
        out = io.StringIO()
        w = out.write
        n = self.frames
        fps = self.counted / self.wall if self.wall else 0
        w("Ug profile report\n")
        w("machine %s  |  %s  |  Python %s  |  pygame-ce %s, SDL %s  |  video driver %s\n" % (
            platform.machine(), platform.platform(terse=True), platform.python_version(), pygame.version.ver,
            ".".join(map(str, pygame.get_sdl_version())), pygame.display.get_driver()))
        w("settings: fps cap %s, far animals %s, nearby animals %s, effects %s, render scale %s, graphics chip %s, fullscreen %s\n" % (
            game.prefs.get("fps"), game.prefs.get("far_ai"), game.prefs.get("near_ai"), game.prefs.get("effects"), game.prefs.get("render_scale"),
            game.gpu is not None if game.prefs.get("gpu") else False,
            game.prefs.get("fullscreen")))
        w("%d frames timed (+%d profiled), about %.1f fps while playing, %d animals, %d props\n\n" % (
            n, self.profiled, fps, len(game.animals), len(game.props)))
        total = sum(self.sums[k] for k, _ in PARTS if k != "wait")
        w("Average per frame (ms)          ms   share of work\n")
        for k, label in PARTS:
            ms = self.sums[k] / n * 1000
            share = "" if k == "wait" else "%5.0f%%" % (100 * self.sums[k] / total if total else 0)
            w("  %-28s %6.2f  %s\n" % (label, ms, share))
        w("  %-28s %6.2f\n\n" % ("total work", total / n * 1000))
        for key, count in (("tottime", 25), ("cumulative", 15)):
            s = io.StringIO()
            st = pstats.Stats(self.prof, stream=s)
            st.sort_stats(key).print_stats(count)
            lines = s.getvalue().splitlines()
            start = next((i for i, l in enumerate(lines) if l.strip().startswith("ncalls")), 0)
            w("Top functions by %s (Python profiler, every 4th frame):\n" % ("own time" if key == "tottime" else
                                                                           "time including what they call"))
            for l in lines[start:]:
                if l.strip():
                    w("  " + l.replace(ROOT + os.sep, "").replace(sys.prefix, "<py>")[:150] + "\n")
            w("\n")
        text = out.getvalue()
        try:
            with open(PATH, "w") as fh:
                fh.write(text)
        except OSError as e:
            print("!! couldn't write the profile report:", e)
            return None
        return PATH

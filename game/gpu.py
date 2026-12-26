"""Lets the graphics chip put the picture together (Performance > Screen drawing).

The world is still drawn by the processor, but at its own small size: the graphics chip stretches it over the
window for nothing. The HUD is a separate see-through layer on top, so it only has to be redrawn and sent over about
ten times a second instead of every frame. On a Raspberry Pi that's a large part of the frame.

It borrows the renderer that pygame's SCALED window already has, so the window, the mouse, full screen and the
menus (which draw to the ordinary screen and flip) all work as before. Anything going wrong raises, and Game falls back
to doing it all on the processor. Drop every Compositor before the window changes or closes: its textures belong to it.
"""
import time
import warnings

import pygame

from .config import WIDTH, HEIGHT

FULL = pygame.Rect(0, 0, WIDTH, HEIGHT)
HALVES = (pygame.Rect(0, 0, WIDTH, HEIGHT // 2), pygame.Rect(0, HEIGHT // 2, WIDTH, HEIGHT - HEIGHT // 2))
HUD_EVERY = 0.1            # seconds between HUD redraws while playing...
MENU_EVERY = 1 / 15        # ...and with a menu open (key presses and clicks redraw it at once)


class Compositor:
    def __init__(self):
        from pygame._sdl2 import video
        self.video = video
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self.ren = video.Renderer.from_window(video.Window.from_display_module())
        if tuple(self.ren.logical_size) != (WIDTH, HEIGHT):
            raise pygame.error("the window isn't a scaled one")
        self.canvas = None                 # what the world is drawn on (small at a lower render resolution)
        self.canvas_tex = None
        self.hud = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self.hud_tex = [self.texture(r.size, 1) for r in HALVES]   # (whole textures: sending part of one isn't reliable)
        self.hud_at = -99.0
        self.send = []                     # still to be sent to the graphics chip: which halves, frame by frame
        self.tags = {}                     # id(surface) -> (surface, texture): name tags
        self.labels = []                   # (surface, where, the view it's clipped to) this frame
        self.fills = []                    # (rect, colour with alpha) this frame: hurt flashes, fades

    def texture(self, size, blend):
        t = self.video.Texture(self.ren, size, streaming=True)
        t.blend_mode = blend
        return t

    def world(self, size):
        """The surface to draw this frame's world on."""
        if self.canvas is None or self.canvas.get_size() != size:
            self.canvas = pygame.Surface(size).convert()
            self.canvas_tex = self.texture(size, 0)
        self.labels, self.fills = [], []
        return self.canvas

    def hud_due(self, now, busy):
        """Time to redraw the HUD? now: redraw and send it this frame, whatever the clock says."""
        t = time.perf_counter()
        if not now and (self.send or t - self.hud_at < (MENU_EVERY if busy else HUD_EVERY)):
            return False
        self.hud_at = t
        # sent in halves over the next two frames, so no single frame carries all of the work
        self.send = [(0, 1)] if now or busy else [(), (0,), (1,)]
        self.hud.fill((0, 0, 0, 0))
        return True

    def present(self):
        ren = self.ren
        self.canvas_tex.update(self.canvas)
        if self.send:
            for i in self.send.pop(0):
                self.hud_tex[i].update(self.hud.subsurface(HALVES[i]))
        ren.draw_color = (0, 0, 0, 255)
        ren.clear()
        self.canvas_tex.draw(dstrect=FULL)
        for img, r, view in self.labels:
            c = r.clip(view)
            if c.w and c.h:
                got = self.tags.get(id(img))
                if got is None:
                    if len(self.tags) > 60:
                        self.tags.clear()
                    tex = self.video.Texture.from_surface(self.ren, img)
                    tex.blend_mode = 1
                    got = self.tags[id(img)] = (img, tex)
                got[1].draw(srcrect=c.move(-r.x, -r.y), dstrect=c)
        if self.fills:
            ren.draw_blend_mode = 1
            for r, col in self.fills:
                ren.draw_color = col
                ren.fill_rect(r)
            ren.draw_blend_mode = 0
            ren.draw_color = (0, 0, 0, 255)
        for tex, r in zip(self.hud_tex, HALVES):
            tex.draw(dstrect=r)
        ren.present()

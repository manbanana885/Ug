"""Camera: a fixed 45 degree elevation orthographic view that yaws around the player.

World space: x, y on the ground plane (metres), z up.
Camera space: rotate the ground by the yaw, giving rx (screen right) and ry (toward the viewer,
i.e. screen down). Screen position:
    sx = rx * ppu
    sy = ry * ppu * sin(45) - z * ppu * cos(45)
Larger ry = nearer the viewer, which is also the painter's-algorithm draw order.

The camera rests on 45 degree steps (the 8 rendered sprite directions, and the angles the terrain
cache is built for) but turns smoothly between them.
"""
import copy
import math
from .config import WIDTH, HEIGHT, SIN_E, COS_E, YAW_STEPS

STEP = 2 * math.pi / YAW_STEPS
TURN_TIME = 0.45          # seconds for one 45 degree turn


class Camera:
    def __init__(self, ppu, w=WIDTH, h=HEIGHT):
        self.ppu = ppu
        self.w, self.h = w, h         # the size of the surface the world is drawn on (smaller at a lower render scale)
        self.step = 0                 # the 45 degree step we're resting on / turning toward
        self.angle = 0.0              # current yaw in radians (unwrapped, eases toward target)
        self.target = 0.0
        self.turn_from = 0.0
        self.turn_t = 1.0
        self.fx = self.fy = self.fz = 0.0
        self._update_trig()

    def _update_trig(self):
        self.c = math.cos(self.angle)
        self.s = math.sin(self.angle)

    @property
    def turning(self):
        return self.turn_t < 1.0

    def rotate(self, delta):
        """Start (or extend) a smooth turn by `delta` 45 degree steps."""
        self.step = (self.step + delta) % YAW_STEPS
        self.turn_from = self.angle
        self.target += delta * STEP
        self.turn_t = 0.0

    def update(self, dt):
        if self.turn_t >= 1.0:
            return
        span = abs(self.target - self.turn_from) / STEP          # several queued turns take longer
        self.turn_t = min(1.0, self.turn_t + dt / (TURN_TIME * max(1.0, span ** 0.6)))
        t = self.turn_t
        e = t * t * (3 - 2 * t)                                   # ease in/out
        self.angle = self.turn_from + (self.target - self.turn_from) * e
        if self.turn_t >= 1.0:
            self.angle = self.target = self.step * STEP           # snap exactly, drop the unwrapped turns
        self._update_trig()

    def at_rest(self):
        """A copy of this camera parked on its target step (used to pre-build the terrain cache)."""
        cam = copy.copy(self)
        cam.angle = cam.target = self.step * STEP
        cam.turn_t = 1.0
        cam._update_trig()
        return cam

    def focus(self, x, y, z):
        self.fx, self.fy, self.fz = x, y, z

    # --- transforms -----------------------------------------------------------------
    def rot(self, x, y):
        return x * self.c - y * self.s, x * self.s + y * self.c

    def unrot(self, rx, ry):
        return rx * self.c + ry * self.s, -rx * self.s + ry * self.c

    def origin_px(self):
        """Camera-space pixel position of the focus point (what lands at the screen centre)."""
        rx, ry = self.rot(self.fx, self.fy)
        return rx * self.ppu, ry * self.ppu * SIN_E - self.fz * self.ppu * COS_E

    def to_screen(self, x, y, z):
        rx, ry = self.rot(x - self.fx, y - self.fy)
        return (self.w / 2 + rx * self.ppu,
                self.h / 2 + ry * self.ppu * SIN_E - (z - self.fz) * self.ppu * COS_E)

    def depth(self, x, y):
        return x * self.s + y * self.c

    def screen_dir_to_world(self, dx, dy):
        """A direction on screen (dy down) -> a world ground direction."""
        return self.unrot(dx, dy)

    def sprite_dir(self, facing):
        """Which of the 8 rendered directions best shows an object facing `facing` (radians, world)."""
        return int(round((facing + self.angle) / STEP)) % 8

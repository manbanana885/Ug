"""Global settings for Ug."""
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPRITES = os.path.join(ROOT, "assets", "sprites")
DATA = os.path.join(ROOT, "data")

WIDTH, HEIGHT = 1280, 720
FPS = 60
TITLE = "Ug - Caveman Island"

# World: 1 world unit = 1 metre = 1 terrain tile.
MAP = 384                 # tiles per side (the island is generated to fill most of it)
CHUNK = 16                # terrain tiles per cached chunk
DEFAULT_PPU = 48          # pixels per metre; the sprite manifest overrides this

# 45 degree camera elevation: ground depth is foreshortened by sin(45), heights by cos(45).
ELEV = math.radians(45)
SIN_E = math.sin(ELEV)
COS_E = math.cos(ELEV)
YAW_STEPS = 8             # camera rotates in 45 degree steps (matches the 8 rendered sprite directions)

# Key light, fixed relative to the camera, in camera space (screen-right, toward-viewer, up).
# Matches the "Key" sun in blender/build_assets.py so terrain and sprites are lit alike.
_L = (-0.7, 0.5, 1.0)
_n = math.sqrt(sum(c * c for c in _L))
LIGHT = tuple(c / _n for c in _L)

OCEAN_DEEP = (31, 95, 139)

DAY_LENGTH = 300.0        # seconds for a full day/night cycle

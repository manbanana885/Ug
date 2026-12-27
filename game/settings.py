"""Player preferences, remembered between runs in settings.json."""
import json
import os
from .config import ROOT

PATH = os.path.join(ROOT, "settings.json")


def is_pi():
    """Running on a Raspberry Pi? (Then the performance settings start on the Low preset.)"""
    try:
        with open("/proc/device-tree/model") as fh:
            return "raspberry pi" in fh.read().lower()
    except OSError:
        return False


# Performance presets (see perf_ui.py): fps cap, how often far-off animals think, effects, world render scale,
# and whether the graphics chip puts the picture together (gpu.py)
PRESETS = {
    "high": {"fps": 60, "far_ai": "full", "near_ai": "full", "effects": "full", "render_scale": 1.0, "gpu": False},
    "low": {"fps": 30, "far_ai": "throttled", "near_ai": "full", "effects": "light", "render_scale": 0.5, "gpu": True},
    "lowest": {"fps": 30, "far_ai": "asleep", "near_ai": "turns", "effects": "light", "render_scale": 0.25, "gpu": True},
}
DEFAULTS = {"fullscreen": True, "music": True, "sfx": True, "show_fps": False, "hud_compact": "auto", "split": "auto", "hud_items": True, "hud_guide": True,
            **PRESETS["low" if is_pi() else "high"]}


def load():
    s = dict(DEFAULTS)
    try:
        with open(PATH) as fh:
            s.update(json.load(fh))
    except (OSError, ValueError):
        pass
    return s


def save(s):
    try:
        with open(PATH, "w") as fh:
            json.dump(s, fh, indent=1)
    except OSError as e:
        print("!! couldn't save settings:", e)

"""Player preferences, remembered between runs in settings.json."""
import json
import os
from .config import ROOT

PATH = os.path.join(ROOT, "settings.json")
DEFAULTS = {"fullscreen": True, "music": True, "sfx": True}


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

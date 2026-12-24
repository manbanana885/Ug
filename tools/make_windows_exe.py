"""Build the Windows version that needs no Python installed: dist/Ug-windows-<version>.zip

    python tools/make_windows_exe.py

Unzip it anywhere and double-click Ug.exe. Inside the zip, in a folder called Ug:
    Ug.exe, _internal/     Python, pygame-ce and numpy (frozen with PyInstaller)
    game/, assets/, data/  the game itself as ordinary files, so "Update game" can replace them

The first run makes a build environment in build/exe-venv (with Python 3.13 if the py launcher has it,
since PyInstaller lags behind the newest Python; otherwise the Python running this script). The game's
imports are scanned every build, so any standard module the game starts using gets bundled. If the game ever
needs a new pip package, add it to requirements.txt and rebuild.
"""
import ast
import os
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build")
VENV = os.path.join(BUILD, "exe-venv")
VPY = os.path.join(VENV, "Scripts", "python.exe")
OUT = os.path.join(BUILD, "exe")              # PyInstaller's output
DIST = os.path.join(ROOT, "dist")
COPY = ["game", "assets", "data", "README.md", "requirements.txt"]
SKIP_DIRS = {"__pycache__"}
SKIP_EXT = {".pyc", ".pyo"}
# a few standard modules a future version might well reach for: bundled now so an update doesn't need a new .exe
EXTRA = ["dataclasses", "itertools", "functools", "enum", "typing", "datetime", "traceback", "ctypes", "queue",
         "bisect", "array", "statistics", "colorsys", "pathlib", "glob", "re", "string", "textwrap", "base64",
         "gzip", "tarfile", "logging", "uuid", "fractions", "decimal", "operator", "weakref", "pickle", "sqlite3",
         "urllib.error", "http.client", "ssl", "email", "html", "xml.dom.minidom", "concurrent.futures", "wave",
         "locale", "calendar", "zoneinfo", "difflib", "pprint", "shlex", "signal", "atexit", "gc"]


def run(*cmd, **kw):
    print(">", " ".join(cmd))
    subprocess.run(cmd, check=True, **kw)


def git(*args):
    try:
        p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=30)
        return p.stdout.strip() if p.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def game_imports():
    """Every top-level module the game's code imports (except the game itself)."""
    mods = set()
    for dirpath, _, files in os.walk(os.path.join(ROOT, "game")):
        for fn in files:
            if fn.endswith(".py"):
                tree = ast.parse(open(os.path.join(dirpath, fn), encoding="utf-8").read())
                for n in ast.walk(tree):
                    if isinstance(n, ast.Import):
                        mods.update(a.name for a in n.names)
                    elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
                        mods.add(n.module)
    return sorted(m for m in mods if m.split(".")[0] != "game")


def make_venv():
    if os.path.exists(VPY):
        return
    base = [sys.executable]
    if shutil.which("py"):
        ok = subprocess.run(["py", "-3.13", "-c", "pass"], capture_output=True).returncode == 0
        if ok:
            base = ["py", "-3.13"]
    run(*base, "-m", "venv", VENV)
    run(VPY, "-m", "pip", "install", "--upgrade", "pip", "-q")
    run(VPY, "-m", "pip", "install", "-q", "pyinstaller", "-r", os.path.join(ROOT, "requirements.txt"))


def copy_game(dest):
    for item in COPY:
        src = os.path.join(ROOT, item)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(dest, item))
            continue
        for dirpath, dirnames, files in os.walk(src):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            rel = os.path.relpath(dirpath, ROOT)
            os.makedirs(os.path.join(dest, rel), exist_ok=True)
            for fn in files:
                if os.path.splitext(fn)[1] not in SKIP_EXT:
                    shutil.copy2(os.path.join(dirpath, fn), os.path.join(dest, rel, fn))


def main():
    os.makedirs(BUILD, exist_ok=True)
    os.makedirs(DIST, exist_ok=True)
    make_venv()
    # the icon
    subprocess.run([VPY, "-c", "import sys; sys.path.insert(0, r'%s'); import win_setup; win_setup.make_icon()"
                    % os.path.join(ROOT, "tools")], check=True)
    icon = os.path.join(ROOT, "ug.ico")
    hidden = []
    for m in game_imports() + EXTRA:
        hidden += ["--hidden-import", m]
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    run(VPY, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--name", "Ug",
        "--icon", icon, "--distpath", OUT, "--workpath", os.path.join(BUILD, "exe-work"),
        "--specpath", BUILD, "--exclude-module", "game", "--collect-submodules", "pygame", *hidden,
        os.path.join(ROOT, "tools", "ug_launcher.py"))
    app = os.path.join(OUT, "Ug")
    copy_game(app)
    shutil.copy2(icon, os.path.join(app, "ug.ico"))
    # version stamp, so "Update game" knows what this copy is (only when the working tree is clean)
    sha = git("rev-parse", "HEAD")
    dirty = git("status", "--porcelain", "--untracked-files=no")
    if sha and not dirty:
        with open(os.path.join(app, ".ug_version"), "w") as fh:
            fh.write(sha + "\n")
    tag = (sha or "dev")[:7] + ("-dirty" if dirty else "")
    zpath = os.path.join(DIST, "Ug-windows-%s.zip" % tag)
    print("Zipping", zpath)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for dirpath, _, files in os.walk(app):
            for fn in files:
                full = os.path.join(dirpath, fn)
                z.write(full, os.path.join("Ug", os.path.relpath(full, app)))
    print("Done: %s (%.0f MB)%s" % (zpath, os.path.getsize(zpath) / 1e6,
                                     "" if sha and not dirty else "  - uncommitted changes, so no version stamp"))


if __name__ == "__main__":
    main()

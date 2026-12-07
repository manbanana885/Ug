"""Pack the game into dist/Ug-pi-<version>.tar.gz for a Raspberry Pi (or any Linux box).

    python tools/make_pi_dist.py

On the Pi:  tar xzf Ug-pi-*.tar.gz && cd Ug && ./install_pi.sh   (once), then ./run_game.sh

Only what the game needs goes in (game code, assets, data, the launch scripts) - not the Blender sources,
the build tools or your settings.json. Shell scripts get Unix line endings and the executable bit. When the
working tree is clean, the commit is stamped into .ug_version so the in-game "Update game" knows what it has.
"""
import os
import subprocess
import sys
import tarfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INCLUDE = ["game", "assets", "data", "README.md", "requirements.txt", "run_game.sh", "install_pi.sh"]
SKIP_DIRS = {"__pycache__"}
SKIP_EXT = {".pyc", ".pyo", ".blend", ".blend1"}
EXECUTABLE = {"run_game.sh", "install_pi.sh"}


def git(*args):
    try:
        p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=30)
        return p.stdout.strip() if p.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def files():
    for item in INCLUDE:
        path = os.path.join(ROOT, item)
        if os.path.isfile(path):
            yield item
            continue
        for dirpath, dirnames, filenames in os.walk(path):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
            for fn in sorted(filenames):
                if os.path.splitext(fn)[1].lower() not in SKIP_EXT:
                    yield os.path.relpath(os.path.join(dirpath, fn), ROOT).replace(os.sep, "/")


def add_bytes(tar, name, data, mode=0o644):
    import io
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mode = mode
    info.mtime = int(time.time())
    tar.addfile(info, io.BytesIO(data))


def main():
    sha = git("rev-parse", "HEAD")
    clean = git("status", "--porcelain") == ""
    version = (sha[:7] if sha else "local") + ("" if clean else "-dev")
    os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
    out = os.path.join(ROOT, "dist", "Ug-pi-%s.tar.gz" % version)
    n = 0
    with tarfile.open(out, "w:gz", compresslevel=6) as tar:
        for rel in files():
            full = os.path.join(ROOT, rel)
            arc = "Ug/" + rel
            if rel.endswith(".sh"):
                with open(full, "rb") as fh:
                    data = fh.read().replace(b"\r\n", b"\n")
                add_bytes(tar, arc, data, 0o755 if os.path.basename(rel) in EXECUTABLE else 0o644)
            else:
                info = tar.gettarinfo(full, arc)
                info.mode = 0o644
                info.uid = info.gid = 0
                info.uname = info.gname = ""
                with open(full, "rb") as fh:
                    tar.addfile(info, fh)
            n += 1
        if sha and clean:
            add_bytes(tar, "Ug/.ug_version", (sha + "\n").encode())
    print("%d files -> %s (%.0f MB)%s" % (n, out, os.path.getsize(out) / 1e6,
                                         "" if clean else "\n(uncommitted changes: built as a -dev package)"))


if __name__ == "__main__":
    sys.exit(main())

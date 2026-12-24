"""Grab the latest version of the game from GitHub (the "Update game" button on the title screen).

Two ways, picked automatically:
  * the game folder is a git clone and git is installed -> fetch, then fast-forward (refuses if you changed files);
  * otherwise (a downloaded zip) -> download the newest zip and unpack it over the game folder.
    The commit it came from is remembered in .ug_version so the next check knows what you have.
Your settings.json is never touched. Network and disk work happen on a thread; the menu polls `state`.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request
import zipfile

from .config import ROOT

REPO = "manbanana885/Ug"
BRANCH = "main"
API = "https://api.github.com/repos/%s/commits/%s" % (REPO, BRANCH)
ZIP = "https://codeload.github.com/%s/zip/%s"            # % (REPO, commit sha)
VERSION_FILE = os.path.join(ROOT, ".ug_version")
KEEP = {"settings.json"}                                  # files of yours an update never overwrites
AGENT = {"User-Agent": "Ug-game-updater"}                 # a generic client name, nothing personal


def _git(*args, timeout=60):
    """Run git in the game folder; returns (ok, output)."""
    try:
        flags = 0x08000000 if os.name == "nt" else 0      # CREATE_NO_WINDOW: no console flashing up
        # core.fileMode=false: a script made executable (install_pi.sh does chmod +x) isn't a "change" to protect
        p = subprocess.run(["git", "-c", "core.fileMode=false", *args], cwd=ROOT, capture_output=True, text=True, timeout=timeout, creationflags=flags)
        return p.returncode == 0, (p.stdout + p.stderr).strip()
    except (OSError, subprocess.SubprocessError) as ex:
        return False, str(ex)


def uses_git():
    return os.path.isdir(os.path.join(ROOT, ".git")) and _git("--version", timeout=10)[0]


def _get(url, accept=None, timeout=20):
    req = urllib.request.Request(url, headers=dict(AGENT, **({"Accept": accept} if accept else {})))
    return urllib.request.urlopen(req, timeout=timeout)


def _short(sha):
    return (sha or "?")[:7]


class Updater:
    """state: checking -> current | ahead | available | error;  then (after install()) downloading -> installing -> done | error.
    `status` is a line for the screen, `detail` an optional second line, `progress` 0..1 or None."""

    def __init__(self):
        self.git = uses_git()
        self.state, self.status, self.detail, self.progress = "checking", "Asking GitHub for the latest version...", "", None
        self.latest = None
        self._run(self._check)

    def _run(self, fn):
        def wrapped():
            try:
                fn()
            except Exception as ex:                       # no internet, GitHub down, disk full...
                self._fail("Update failed: %s" % (getattr(ex, "reason", None) or ex))
        threading.Thread(target=wrapped, daemon=True).start()

    def _fail(self, msg, detail=""):
        self.state, self.status, self.detail, self.progress = "error", msg, detail, None

    # ---- checking ----
    def _check(self):
        if self.git:
            ok, out = _git("fetch", "--quiet", "origin", BRANCH)
            if not ok:
                return self._fail("Couldn't reach GitHub.", out.splitlines()[-1] if out else "")
            ok, out = _git("rev-list", "--left-right", "--count", "HEAD...origin/" + BRANCH)
            if not ok:
                return self._fail("Couldn't compare versions.", out)
            mine, theirs = (int(n) for n in out.split())
            here, there = _git("rev-parse", "HEAD")[1], _git("rev-parse", "origin/" + BRANCH)[1]
            self.latest = there
            if theirs == 0:
                self.state = "ahead" if mine else "current"
                self.status = "Your copy has changes GitHub doesn't have yet." if mine else "You have the latest version."
                self.detail = "Version %s" % _short(here)
                return
            ok, log = _git("log", "--format=%s", "-n", "3", "HEAD..origin/" + BRANCH)
            self.state = "available"
            self.status = "A new version is ready (%d update%s)." % (theirs, "s" if theirs != 1 else "")
            self.detail = log.splitlines()[0] if ok and log else ""
            return
        with _get(API) as r:
            import json
            info = json.load(r)
        self.latest = info["sha"]
        msg = info.get("commit", {}).get("message", "").splitlines()
        have = open(VERSION_FILE).read().strip() if os.path.exists(VERSION_FILE) else None
        if have == self.latest:
            self.state, self.status, self.detail = "current", "You have the latest version.", "Version %s" % _short(have)
            return
        self.state = "available"
        self.status = "A new version is ready (%s)." % _short(self.latest) if have else \
            "Latest version: %s (yours is unknown, so updating is safe)." % _short(self.latest)
        self.detail = msg[0] if msg else ""

    # ---- installing ----
    def install(self):
        if self.state != "available":
            return
        self.state, self.progress = "downloading", None
        self._run(self._pull if self.git else self._download)

    def _pull(self):
        self.status, self.detail = "Updating with git...", ""
        ok, out = _git("status", "--porcelain", "--untracked-files=no")
        if ok and out:
            names = [line[3:].strip() for line in out.splitlines() if line.strip()]
            return self._fail("You've changed some game files, so git won't overwrite them.",
                              "Changed: %s%s. Commit or stash them first." %
                              (", ".join(names[:3]), " and %d more" % (len(names) - 3) if len(names) > 3 else ""))
        self.state = "installing"
        ok, out = _git("merge", "--ff-only", "origin/" + BRANCH, timeout=300)
        if not ok:
            return self._fail("git couldn't update.", out.splitlines()[-1] if out else "")
        self._done()

    def _download(self):
        sha = self.latest
        fd, tmp = tempfile.mkstemp(suffix=".zip", prefix="ug_update_")
        try:
            with os.fdopen(fd, "wb") as f, _get(ZIP % (REPO, sha), timeout=60) as r:
                total = int(r.headers.get("Content-Length") or 0)
                got = 0
                while True:
                    chunk = r.read(256 * 1024)
                    if not chunk:
                        break
                    f.write(chunk)
                    got += len(chunk)
                    self.progress = got / total if total else None
                    self.status = "Downloading... %.1f MB" % (got / 1e6) + (" of %.1f MB" % (total / 1e6) if total else "")
            self.state, self.status, self.progress = "installing", "Unpacking...", 0.0
            self._unpack(tmp)
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass
        with open(VERSION_FILE, "w") as f:
            f.write(sha + "\n")
        self._done()

    def _unpack(self, path):
        root = os.path.realpath(ROOT)
        failed = []
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if not n.endswith("/")]
            for i, name in enumerate(names):
                rel = name.split("/", 1)[1] if "/" in name else ""     # strip the "Ug-<sha>/" top folder
                if not rel or rel in KEEP:
                    continue
                dest = os.path.realpath(os.path.join(root, rel))
                if os.path.commonpath([root, dest]) != root:           # never write outside the game folder
                    continue
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                part = dest + ".ug_new"
                try:
                    with z.open(name) as src, open(part, "wb") as out:
                        shutil.copyfileobj(src, out)
                    os.replace(part, dest)                             # swap in whole files only
                except OSError:
                    failed.append(rel)
                    try:
                        os.remove(part)
                    except OSError:
                        pass
                self.progress = (i + 1) / len(names)
        if failed:
            raise OSError("%d file(s) couldn't be replaced, e.g. %s (is the game open twice?)" % (len(failed), failed[0]))

    def _done(self):
        self.state, self.status, self.progress = "done", "Updated! Restarting the game...", 1.0
        self.detail = ""


def restart():
    """Start a fresh copy of the game (so the new code loads) and end this one."""
    import pygame
    pygame.quit()
    if getattr(sys, "frozen", False):                     # Ug.exe (the Windows build): just start it again
        subprocess.Popen([sys.executable], cwd=ROOT)
    else:
        subprocess.Popen([sys.executable, "-m", "game.main"], cwd=ROOT)
    sys.exit(0)

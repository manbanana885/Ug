"""Ug.exe's starting point (see tools/make_windows_exe.py).

The .exe carries Python, pygame-ce and numpy. The game itself (game/, assets/, data/) sits beside it as ordinary
files and is loaded from there, so "Update game" on the title screen can replace them, just like any other copy.
If the game crashes, the error is written to ug_crash.txt beside the .exe and shown in a message box (there's
no console window to show it in).
"""
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
if not getattr(sys, "frozen", False):
    HERE = os.path.dirname(HERE)              # (run from tools/ while testing: the game folder is one up)
sys.path.insert(0, HERE)
os.chdir(HERE)


def crashed(text):
    path = os.path.join(HERE, "ug_crash.txt")
    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    except OSError:
        path = "(couldn't save it)"
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, "Ug ran into a problem and has to close.\n\n%s\n\nThe details are in %s"
                                         % (text.strip().splitlines()[-1][:300], path), "Ug", 0x10)
    except Exception:
        pass


if __name__ == "__main__":
    try:
        from game.main import main
        main()
    except SystemExit:
        raise
    except BaseException:
        crashed(traceback.format_exc())
        sys.exit(1)

"""Finishing touches for install_windows.bat: a caveman icon (ug.ico) and Ug shortcuts on the Desktop and in
the Start menu. Run with the game's own Python (.venv), from the game folder:

    .venv\\Scripts\\python.exe tools\\win_setup.py
"""
import io
import os
import struct
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICON_SRC = os.path.join(ROOT, "assets", "sprites", "caveman", "idle_02_00.png")
ICON = os.path.join(ROOT, "ug.ico")


def make_icon():
    """ug.ico from the caveman sprite: square, transparent, PNG-in-ICO (fine on Windows Vista and later)."""
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    import pygame
    img = pygame.image.load(ICON_SRC)
    box = img.get_bounding_rect()
    img = img.subsurface(box).copy()
    images = []
    for size in (256, 48, 32, 16):
        k = (size * 0.94) / max(img.get_width(), img.get_height())
        small = pygame.transform.smoothscale(img, (max(1, round(img.get_width() * k)), max(1, round(img.get_height() * k))))
        sq = pygame.Surface((size, size), pygame.SRCALPHA)
        sq.blit(small, small.get_rect(center=(size // 2, size // 2)))
        if size >= 256:                         # the big one as PNG...
            buf = io.BytesIO()
            pygame.image.save(sq, buf, "icon.png")
            images.append((size, buf.getvalue()))
        else:                                   # ...the small ones as classic bitmaps (everything reads those)
            rows = pygame.image.tobytes(sq, "BGRA", True)          # bottom-up rows, as a DIB wants
            mask = b"\0" * (((size + 31) // 32) * 4 * size)       # (all see-through info is in the alpha)
            dib = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, len(rows) + len(mask), 0, 0, 0, 0)
            images.append((size, dib + rows + mask))
    head = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries, blobs = b"", b""
    for size, data in images:
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
        blobs += data
    with open(ICON, "wb") as fh:
        fh.write(head + entries + blobs)


def make_shortcuts():
    """Ug.lnk on the Desktop and in the Start menu: runs the game with no console window."""
    pyw = os.path.join(ROOT, ".venv", "Scripts", "pythonw.exe")
    if not os.path.exists(pyw):
        pyw = sys.executable.replace("python.exe", "pythonw.exe")
    ps = r"""
$sh = New-Object -ComObject WScript.Shell
$places = @([Environment]::GetFolderPath('Desktop'), (Join-Path ([Environment]::GetFolderPath('Programs')) ''))
foreach ($dir in $places) {
    if (-not $dir -or -not (Test-Path $dir)) { continue }
    $lnk = $sh.CreateShortcut((Join-Path $dir 'Ug.lnk'))
    $lnk.TargetPath = $env:UG_PYW
    $lnk.Arguments = '-m game.main'
    $lnk.WorkingDirectory = $env:UG_ROOT
    $lnk.IconLocation = $env:UG_ICON
    $lnk.Description = 'Ug - caveman island survival'
    $lnk.Save()
    Write-Output ('   ' + (Join-Path $dir 'Ug.lnk'))
}
"""
    env = dict(os.environ, UG_PYW=pyw, UG_ROOT=ROOT, UG_ICON=ICON if os.path.exists(ICON) else pyw)
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                       env=env, capture_output=True, text=True)
    print(r.stdout.rstrip())
    if r.returncode != 0:
        print("   (couldn't make the shortcuts - start the game with run_game.bat instead)")
        print("  ", r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "")


if __name__ == "__main__":
    try:
        make_icon()
    except Exception as ex:                     # no icon is no reason to stop
        print("   (couldn't make the icon: %s)" % ex)
    make_shortcuts()

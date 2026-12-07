#!/usr/bin/env bash
# Ug - one-time setup on a Raspberry Pi 4 (Raspberry Pi OS Bookworm or newer; the 64-bit OS is recommended).
# Installs the few system libraries the game needs, makes a private Python environment in .venv with
# pygame-ce and numpy, and adds Ug to the desktop's Games menu. Safe to run again (e.g. after an update).
set -e
cd "$(dirname "$(readlink -f "$0")")"
HERE="$(pwd)"

echo "== Ug setup =="
if command -v apt-get >/dev/null 2>&1; then
    echo "-- Installing system packages (sudo may ask for your password)"
    sudo apt-get update
    for pkg in python3 python3-venv python3-pip libsdl2-2.0-0 libsdl2-mixer-2.0-0 libsdl2-image-2.0-0 \
               libsdl2-ttf-2.0-0 libopenblas0 fonts-dejavu-core; do
        sudo apt-get install -y "$pkg" || echo "   (couldn't install $pkg - carrying on)"
    done
fi

echo "-- Making the Python environment (.venv)"
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt

chmod +x run_game.sh install_pi.sh 2>/dev/null || true

echo "-- Adding Ug to the Games menu"
ICON="$HERE/assets/sprites/caveman/idle_02_00.png"
mkdir -p "$HOME/.local/share/applications"
cat > "$HOME/.local/share/applications/ug.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Ug
Comment=Caveman island survival
Exec=bash "$HERE/run_game.sh"
Path=$HERE
Icon=$ICON
Terminal=false
Categories=Game;
DESKTOP
if [ -d "$HOME/Desktop" ]; then
    cp "$HOME/.local/share/applications/ug.desktop" "$HOME/Desktop/ug.desktop"
    chmod +x "$HOME/Desktop/ug.desktop"
fi

echo
echo "All set. Start Ug from the Games menu, or run:  ./run_game.sh"

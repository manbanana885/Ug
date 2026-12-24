#!/usr/bin/env bash
# Ug - start the game (Linux / Raspberry Pi). Run install_pi.sh once first.
cd "$(dirname "$(readlink -f "$0")")" || exit 1
if [ -x .venv/bin/python ]; then
    PY=.venv/bin/python
else
    PY=python3
fi
exec "$PY" -m game.main "$@"

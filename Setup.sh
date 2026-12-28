#!/usr/bin/env bash
# Opens the setup window: choose your ROM and .obb, it builds dist/DragonQuestIV (see README.md).
cd "$(dirname "$(readlink -f "$0")")"
for python in python3 python; do
    if command -v "$python" >/dev/null && "$python" -c 'import sys, tkinter; sys.exit(sys.version_info < (3, 8))' 2>/dev/null; then
        exec "$python" -m installer.gui "$@"
    fi
done
message="The setup window needs Python 3.8 or later with Tkinter.
Debian/Ubuntu: sudo apt install python3-tk
Fedora: sudo dnf install python3-tkinter
Arch: sudo pacman -S tk
(Or build without the window: ./build.sh)"
echo "$message" >&2
command -v notify-send >/dev/null && notify-send "Dragon Quest IV" "$message"
command -v zenity >/dev/null && zenity --error --title="Dragon Quest IV" --text="$message" 2>/dev/null
exit 1

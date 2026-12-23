#!/bin/sh
# Builds the simulator if needed, then opens the GUI.
cd "$(dirname "$0")" || exit 1
python3 -c "import PyQt5" 2>/dev/null || { echo "Install the GUI library first:  sudo apt install python3-pyqt5"; exit 1; }
make || exit 1
exec python3 gui.py

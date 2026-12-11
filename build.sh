#!/bin/sh
# Same as build_windows.bat for Linux/macOS (the result is a Linux/macOS program, NOT a Windows .exe: PyInstaller cannot cross-compile).
set -e
cd "$(dirname "$0")"
python3 -m pip install -r requirements-build.txt
python3 -c "import tkinter"
WS_ONEDIR= python3 -m PyInstaller windowsmith.spec --noconfirm --clean --workpath build/onefile --distpath dist
WS_ONEDIR=1 python3 -m PyInstaller windowsmith.spec --noconfirm --clean --workpath build/onedir --distpath dist
dist/Windowsmith --selftest
python3 scripts/smoke_test.py dist/Windowsmith

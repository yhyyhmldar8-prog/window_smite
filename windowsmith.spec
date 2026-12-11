# -*- mode: python ; coding: utf-8 -*-
# PyInstaller specification of Windowsmith.exe.
#   one-file  (default) : python -m PyInstaller windowsmith.spec --noconfirm --clean            -> dist/Windowsmith.exe
#   one-folder (fallback): set WS_ONEDIR=1 first                                                  -> dist/Windowsmith/Windowsmith.exe (+ its files)
# Optional: WS_ICON=path\to\icon.ico
#
# What goes in (and why):
#   windowsmith_app.py     the entry point (launcher) ............ imports windowsmith_local.py, which holds the runner AND the embedded page
#   customtkinter + data   themes, fonts and images of the library ... the applications Windowsmith generates run with it
#   Pillow (all plug-ins)  images in generated applications .......... ImageTk needs PIL._tkinter_finder
#   darkdetect, packaging  dependencies of CustomTkinter
#   the whole standard library ... generated applications may import anything of it; the program starts them through its own "python mode"
# The console stays (console=True): its window is the log and the way to quit (closing it shuts everything down), and the programs that are
# started in python mode need working standard streams.
import importlib.util
import os
import sys

from PyInstaller.utils.hooks import collect_all, collect_submodules

HERE = os.path.abspath(SPECPATH)            # noqa: F821 - provided by PyInstaller
ONEDIR = os.environ.get("WS_ONEDIR") == "1"
ICON = os.environ.get("WS_ICON") or None
if ICON and not os.path.exists(ICON):
    raise SystemExit("WS_ICON does not exist: %s" % ICON)

datas, binaries, hiddenimports = [], [], []
for pkg in ("customtkinter", "darkdetect", "PIL"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h
hiddenimports += ["PIL._tkinter_finder", "PIL.ImageTk", "tkinter", "tkinter.ttk", "tkinter.font", "tkinter.filedialog", "tkinter.messagebox",
                  "tkinter.colorchooser", "tkinter.simpledialog", "tkinter.scrolledtext"]

SKIP = {"idlelib", "test", "tests", "turtledemo", "lib2to3", "antigravity", "this", "__main__", "__hello__", "__phello__", "distutils", "ensurepip",
        "pydoc_data", "setuptools", "pip"}


def _keep_module(name):
    return not any(part in ("test", "tests", "idlelib", "turtledemo") for part in name.split("."))


stdlib = set()
for top in sorted(getattr(sys, "stdlib_module_names", ())):
    if top in SKIP or top.startswith("_test") or top.startswith("test"):
        continue
    try:
        spec = importlib.util.find_spec(top)
    except (ImportError, ValueError, AttributeError):
        spec = None
    if spec is None:                                         # not on this platform (pwd on Windows, msvcrt elsewhere, ...)
        continue
    stdlib.add(top)
    if spec.submodule_search_locations:
        try:
            stdlib.update(collect_submodules(top, filter=_keep_module))
        except Exception as exc:                             # noqa: BLE001 - one odd package must not stop the build
            print("spec: submodules of %s skipped: %s" % (top, exc))
hiddenimports += sorted(stdlib)

a = Analysis(                                                # noqa: F821
    [os.path.join(HERE, "windowsmith_app.py")],
    pathex=[HERE],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["pkg_resources", "setuptools", "pip"],
    noarchive=False,
)
pyz = PYZ(a.pure)                                            # noqa: F821

if ONEDIR:
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Windowsmith", debug=False, strip=False, upx=False, console=True, icon=ICON)   # noqa: F821
    coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="Windowsmith")                                                      # noqa: F821
else:
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="Windowsmith", debug=False, strip=False, upx=False, runtime_tmpdir=None, console=True, icon=ICON)   # noqa: F821

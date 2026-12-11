@echo off
rem Builds Windowsmith.exe (one file) and the fallback folder build. Needs a 64-bit Python 3.10-3.13 from python.org (it includes Tcl/Tk) on PATH.
setlocal
cd /d "%~dp0"
where python >nul 2>nul || (echo Python was not found. Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH". & exit /b 1)
if not exist .venv-build ( python -m venv .venv-build || exit /b 1 )
call .venv-build\Scripts\activate.bat || exit /b 1
python -m pip install --upgrade pip || exit /b 1
python -m pip install -r requirements-build.txt || exit /b 1
python -c "import tkinter" || (echo This Python has no Tcl/Tk. Reinstall it from python.org and keep "tcl/tk and IDLE" ticked. & exit /b 1)

echo.
echo === One-file build: dist\Windowsmith.exe ===
set WS_ONEDIR=
python -m PyInstaller windowsmith.spec --noconfirm --clean --workpath build\onefile --distpath dist || exit /b 1

echo.
echo === One-folder build (fallback): dist\Windowsmith\Windowsmith.exe ===
set WS_ONEDIR=1
python -m PyInstaller windowsmith.spec --noconfirm --clean --workpath build\onedir --distpath dist || exit /b 1
set WS_ONEDIR=

echo.
echo === Checks ===
dist\Windowsmith.exe --selftest || (echo The self-test failed. & exit /b 1)
python scripts\smoke_test.py dist\Windowsmith.exe || (echo The smoke test failed. & exit /b 1)
echo.
echo Done. Double-click dist\Windowsmith.exe
endlocal

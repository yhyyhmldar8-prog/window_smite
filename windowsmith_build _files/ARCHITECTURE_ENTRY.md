## Packaging (standalone EXE)
`Windowsmith.exe` = PyInstaller(`windowsmith_app.py` + `windowsmith_local.py`). The page is embedded in the runner module, so no separate frontend files exist at run time. The launcher owns the lifecycle
(port → server thread → readiness → browser → shutdown); the runner owns everything else (API, checks, process control, AI proxy, build). Generated programs run in a child process started as
`Windowsmith.exe --ws-python …` ("python mode": `-c`, `-m`, script, `-u`), so they use the interpreter, standard library, CustomTkinter and Pillow bundled in the EXE; `--python` selects an external interpreter instead.
Paths: read-only → `bundle_dir()` (`sys._MEIPASS`); writable → `data_home()` (`~/.windowsmith`, `WINDOWSMITH_HOME`); the runner refuses a work folder inside the bundle. See README.md.

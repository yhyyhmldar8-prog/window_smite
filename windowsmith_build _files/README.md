# Windowsmith.exe — standalone build kit

Double-click `Windowsmith.exe`: it starts the local runner, waits until the server really answers, opens Windowsmith in your browser, and stops
everything when you close its window. No Python installation is needed to **use** it.

> **Status in one paragraph.** This kit was written and tested on Linux. The development session had no Windows machine, and no access to PyPI, so the
> real `Windowsmith.exe` has **not been built or run yet**. Everything that is launcher/runner logic was tested (66 + 21 checks, below); everything that
> only a real Windows + PyInstaller build can show is listed under *Not verified*. Building takes one command on Windows (or one click on GitHub).

## How to get the EXE

**A. On your Windows PC (about 5 minutes, needs internet once)**
1. Install 64-bit Python 3.10–3.13 from python.org (keep *tcl/tk and IDLE* ticked, tick *Add python.exe to PATH*).
2. Open this folder and double-click `build_windows.bat`.
3. Result: `dist\Windowsmith.exe` (one file) and `dist\Windowsmith\` (one-folder fallback). The script ends with `--selftest` and the smoke test; read their output.

**B. With GitHub (no local setup)**: put this folder in a repository and run *Actions → Build Windowsmith.exe → Run workflow*
(`.github/workflows/build-windows-exe.yml`). It builds on `windows-latest`, runs the same tests and offers `Windowsmith.exe` + `Windowsmith-folder.zip` as downloads.

If the one-file EXE gives trouble (antivirus scanning the extraction, slow start), use the one-folder build; it is the same program.

## Using it
* Double-click `Windowsmith.exe`. A console window opens (it is the log, and the way to quit) and your browser shows Windowsmith.
* Quit: close the console window, or Ctrl+C in it. A running program, a running build and the server are stopped and the port is released.
* Starting it twice opens the first one again (it does not start a second server).
* Options: `Windowsmith.exe --help` (`--port`, `--no-browser`, `--python PATH`, `--workdir`, `--selftest`, `--version`). The runner's own commands still work: `Windowsmith.exe check DIR`, `Windowsmith.exe run DIR --smoke`.
* Your projects, components, themes and AI settings are stored by the **browser** for the address `http://127.0.0.1:8765`. Keep using port 8765 (default). If it is busy,
  Windowsmith tells you and uses the next free port, but the browser then shows an empty Windowsmith for that other address.
* Work files and logs: `%USERPROFILE%\.windowsmith\` (`run\` = the project being run, `windowsmith.log`). Override with the environment variable `WINDOWSMITH_HOME`.
  Nothing of yours is ever written to the temporary folder the one-file EXE unpacks into.

## How it is put together
```
Windowsmith.exe  (PyInstaller, console program)
 ├─ windowsmith_app.py     launcher: port check, start server thread, wait until ready, open browser, shutdown, "python mode"
 ├─ windowsmith_local.py   the existing runner. It already contains the whole page (EMBEDDED_PAGE) → no separate HTML/JS/CSS files to bundle
 ├─ customtkinter (+ its themes/fonts), Pillow (all plug-ins), darkdetect, packaging
 └─ the Python standard library (every module, so generated programs can import anything of it)
```
* **Frontend ↔ runner**: unchanged. The page is served by the runner on `127.0.0.1`; the page finds the runner through a random token in the page it is served;
  every API call needs the token, the Host and Origin are checked, bodies are size-limited, paths are validated. None of this was touched.
* **Running a generated app without Python**: the runner starts programs with `Windowsmith.exe --ws-python -u <boot script> main.py`. "Python mode" is a small
  `python`-compatible entry (`-c`, `-m`, script, `-u`) inside the EXE, so the program uses the CustomTkinter, Pillow and standard library that are inside it.
  The checks (syntax, imports, assets) and the environment probe use the same mode. If you pass `--python C:\Python312\python.exe`, that interpreter is used instead
  (needed for packages that are not inside the EXE).
* **Resource paths**: `windowsmith_local.bundle_dir()` (read-only; `sys._MEIPASS` when frozen), `app_dir()` (folder of the EXE), `data_home()` (writable, per user). The runner refuses a work folder inside the
  extraction folder.
* **Shutdown**: Ctrl+C / SIGTERM / console close (Windows control handler) / the page's shut-down request / normal exit → stop the program (whole process tree via `taskkill /T`), cancel a build,
  stop the server, release the port. On Windows the launcher also joins a *job object with kill-on-close*, so processes it started cannot outlive it even if it is killed.
  Unrelated processes are never touched.
* **Build program (PyInstaller export of a generated project)**: a PyInstaller inside the EXE cannot build other programs, so the standalone Windowsmith looks for **your own Python with PyInstaller**
  (`py -3`, `python`, `python3` on PATH) and uses it. Without one, the Build button explains what to install; exporting a project as ZIP always works.

## What is inside (dependencies)
Python 3.12 runtime (the one you build with), Tcl/Tk 8.6, CustomTkinter ≥ 5.2.2 with its assets, Pillow ≥ 10 (all image plug-ins, `ImageTk`), darkdetect, packaging, the full standard library,
the PyInstaller bootloader. Build-only: PyInstaller ≥ 6.9. The page loads its fonts (Inter, JetBrains Mono, Roboto) from Google Fonts when online and falls back to system fonts offline (as before).

## What was tested, and where
| Test | Where | Result |
|---|---|---|
| `tests/test_launcher.py` — 66 checks: resource/data rules, python mode (-c/-m/script/-u/exit codes/UTF-8), start-up, token/Host/Origin/size/path checks, check → run → output → stop, error classes, missing-package hint, build refusal text, AI provider forwarding + key never logged, Ctrl+C / SIGTERM / page shutdown with a running program (no orphan, port freed), second launch, busy port, work-folder guard, `--selftest`, `--version`, `check DIR` | Linux, simulated frozen environment (`sys.frozen`, `sys._MEIPASS`, `sys.executable`), stub Tk | 66 / 66 passed |
| `scripts/smoke_test.py --plain` against the simulated program | Linux | 21 / 21 passed (mechanics of the script itself) |
| Un-frozen development workflow (`python windowsmith_local.py run/check`) | Linux | works as before |

## Not verified (needs a real Windows build — please run `build_windows.bat` or the workflow and read the output)
1. That PyInstaller builds the spec without errors/warnings that matter, and the size/speed of the result.
2. That the EXE starts, shows the page, and runs real **CustomTkinter + Pillow** programs (`--selftest` and `scripts/smoke_test.py` (without `--plain`) check exactly this).
3. The Windows-only code: job object (kill-on-close), console control handler, `taskkill /T` tree stop, `CREATE_NEW_PROCESS_GROUP` behaviour, the PyInstaller one-file bootloader's child/parent processes.
4. That a PyInstaller *windowed* variant is not needed (the console version was chosen on purpose, see below); that antivirus software does not flag a one-file EXE (common for PyInstaller programs: use the folder build or sign the EXE).
5. Real behaviour of the AI providers over HTTPS from inside the EXE (only a local mock provider over HTTP was tested). Windows' certificate store is used by Python's `ssl`.
6. The mock "hard kill" check in the smoke test is informational: Linux has no job object, so a killed launcher leaves its program running there; on Windows the job object should end it.

## Known limitations
* **No Windows EXE is delivered here** (see above): PyInstaller cannot cross-compile and this environment had no Windows and no PyPI access.
* A console window stays open while Windowsmith runs (deliberate: log + quit button + working standard streams for programs). A windowed/tray variant would need a separate control UI and was not adopted.
* Generated programs can use the standard library, CustomTkinter and Pillow only; other packages need `--python`. A program that starts `sys.executable` itself would start another Windowsmith, not Python.
* `PYTHONUTF8` cannot be forced inside a frozen interpreter; standard output is switched to UTF-8 by python mode, but `open()` without `encoding=` in a generated program uses the Windows locale encoding.
* Saved projects live in the browser per address (port); see *Using it*.
* One-file start-up unpacks ~50–100 MB on every start (a few seconds); the folder build starts faster.
* The development tree (`src/`, `build.js`, tests of earlier phases) was lost when the work session's container was replaced; this kit is based on the delivered `windowsmith_local.py` (page + runner).
  `runner_changes.patch` lists every change to the runner for merging into `src/runtime/runner.py`.

## Files
`windowsmith_app.py` launcher · `windowsmith_local.py` runner v1.1 (page embedded) · `windowsmith.spec` · `requirements-build.txt` · `build_windows.bat` / `build.sh` · `scripts/smoke_test.py` ·
`tests/` · `.github/workflows/build-windows-exe.yml` · `runner_changes.patch` · `README.md`, `CHANGELOG_ENTRY.md`, `PROJECT_STATUS_ENTRY.md`, `ARCHITECTURE_ENTRY.md`.

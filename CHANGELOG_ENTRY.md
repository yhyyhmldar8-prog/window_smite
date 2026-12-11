## 2026-12-11 — Standalone Windows EXE (runner 1.1) — build kit; EXE not yet built
- **New** `windowsmith_app.py`: launcher (port check, readiness wait, browser, clean shutdown, one-copy detection, `--selftest`, python mode `--ws-python`).
- **New** `windowsmith.spec`, `build_windows.bat`, `build.sh`, `requirements-build.txt`, GitHub Actions workflow, `scripts/smoke_test.py`, `tests/test_launcher.py`.
- **Runner 1.1** (`windowsmith_local.py`, full diff in `runner_changes.patch`): frozen-aware helpers (`bundle_dir/app_dir/data_home`), `Runner.pycmd` (own python mode or `--python`), work folder guard against the extraction folder,
  `WINDOWSMITH_HOME`, standalone hints instead of `pip install`, external Python for *Build program*, Windows process-tree stop with `taskkill /T`. Behaviour from source is unchanged.
- Earlier today: copy-button fallback when the clipboard is refused, inspector X/Y/W/H limits follow current geometry (see 2026-11-19).

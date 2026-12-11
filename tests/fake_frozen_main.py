"""Starts windowsmith_app.main() the way a PyInstaller program would see the world: sys.frozen, sys._MEIPASS and sys.executable (the program itself).
ONLY for tests on machines where PyInstaller cannot run; the real thing is tested by scripts/smoke_test.py against the built program."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.frozen = True
sys._MEIPASS = os.environ["WS_FAKE_MEIPASS"]
sys.executable = os.environ["WS_FAKE_EXE"]
sys.path.insert(0, ROOT)
import windowsmith_app
sys.exit(windowsmith_app.main())

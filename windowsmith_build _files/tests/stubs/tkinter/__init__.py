"""A minimal stand-in for tkinter, ONLY for tests on machines without Tk: just enough for the runner's start-up wrapper (window event, main loop that waits)."""
import time
TkVersion = 8.6
class TclError(Exception): pass
class Misc:
    def mainloop(self, n=0):
        while not getattr(self, "_quit", False):
            now = time.time(); due = [c for c in getattr(self, "_after", []) if c[0] <= now]
            self._after = [c for c in getattr(self, "_after", []) if c[0] > now]
            for _t, fn in due: fn()
            time.sleep(0.05)
    def update_idletasks(self): pass
    def update(self): pass
    def after(self, ms, fn=None, *a):
        self.__dict__.setdefault("_after", []).append((time.time() + ms / 1000.0, fn)); return "after#1"
    def winfo_children(self): return []
    def quit(self): self._quit = True
    def report_callback_exception(self, exc, val, tb): pass
class Tk(Misc):
    def __init__(self, *a, **k): self._title = ""
    def title(self, s=None):
        if s is not None: self._title = s
        return self._title
    def geometry(self, s=None): return "200x100+0+0"
    def destroy(self): self._quit = True

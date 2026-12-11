#!/usr/bin/env python3
"""Windowsmith - the program that a double-click starts (Windowsmith.exe), built with PyInstaller from this file and windowsmith_local.py.

It is a thin launcher around the existing runner (windowsmith_local.py); the page, the HTTP API, the checks and the security rules are the
runner's own and are not changed here. What this file adds:

  * start-up    check the port, start the runner's server in a thread, wait until it really answers, then open the browser;
                an error is printed (and kept in the log) instead of vanishing with the window;
  * one copy    if Windowsmith already answers on the port, that window is opened instead of starting a second server (a second
                server would use another port = another browser storage, and the projects saved in the first would seem lost);
  * shutdown    Ctrl+C, closing the console window, the page's own "shut down" request and a normal exit all stop the running program,
                a running build, the server and release the port. On Windows every process started from here is also put into a job
                object that ends with this program, so nothing stays behind even if this program is killed;
  * python mode "Windowsmith.exe --ws-python ARGS" behaves like "python ARGS" (-c, -m, script, -u) so the applications Windowsmith
                generates run with the standard library, CustomTkinter and Pillow that are inside the exe - no Python installation;
  * --selftest  checks that everything the program needs is inside it, without opening a browser.

Resource rules: read-only resources come from sys._MEIPASS (windowsmith_local.bundle_dir), the page is embedded in windowsmith_local.py
itself, and everything the person owns (work files, logs) lives in ~/.windowsmith (WINDOWSMITH_HOME), never in the extraction folder.
"""
from __future__ import annotations

import os
import sys

PY_FLAG = "--ws-python"          # must equal windowsmith_local.PY_FLAG (tests/test_launcher.py checks it)


# --------------------------------------------------------------------------------------------------------------------
# python mode: no runner is imported here, so a generated application starts quickly
# --------------------------------------------------------------------------------------------------------------------
def run_as_python(args):
    """Behave like `python [-u] [-B] (-c CODE | -m MODULE | SCRIPT) ARGS...`. Returns the exit code."""
    import runpy
    import traceback
    import types
    i, unbuffered = 0, False
    while i < len(args) and args[i] in ("-u", "-B", "-E", "-s", "-S", "-I", "-O", "-OO", "-q", "-v"):
        unbuffered = unbuffered or args[i] == "-u"
        i += 1
    # a windowed program has no standard streams; programs that print must not crash because of that
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
    enc = (os.environ.get("PYTHONIOENCODING") or "").split(":")[0]
    for stream in (sys.stdout, sys.stderr):
        try:
            if enc:
                stream.reconfigure(encoding=enc, errors="backslashreplace" if stream is sys.stderr else "replace")
            if unbuffered:
                stream.reconfigure(line_buffering=True, write_through=True)
        except (AttributeError, ValueError, OSError):
            pass
    if i >= len(args):
        sys.stderr.write("Windowsmith python mode needs -c CODE, -m MODULE or a script.\n")
        return 2
    first = args[i]
    try:
        if first == "-c":
            if i + 1 >= len(args):
                sys.stderr.write("Argument expected for the -c option\n")
                return 2
            sys.argv = ["-c"] + args[i + 2:]
            sys.path.insert(0, "")
            main_mod = types.ModuleType("__main__")
            main_mod.__builtins__ = __builtins__
            sys.modules["__main__"] = main_mod
            exec(compile(args[i + 1], "<string>", "exec"), main_mod.__dict__)
        elif first == "-m":
            if i + 1 >= len(args):
                sys.stderr.write("Argument expected for the -m option\n")
                return 2
            sys.argv = [args[i + 1]] + args[i + 2:]
            sys.path.insert(0, os.getcwd())
            runpy.run_module(args[i + 1], run_name="__main__", alter_sys=True)
        elif first.startswith("-"):
            sys.stderr.write("Unknown option %s (Windowsmith python mode supports -u -B -c -m and a script).\n" % first)
            return 2
        else:
            script = os.path.abspath(first)
            sys.argv = [first] + args[i + 1:]
            sys.path.insert(0, os.path.dirname(script))
            runpy.run_path(script, run_name="__main__")
    except SystemExit as e:
        code = e.code
        if code is None:
            return 0
        if isinstance(code, int):
            return code
        sys.stderr.write(str(code) + "\n")
        return 1
    except BaseException:                                   # noqa: BLE001 - what `python` does: print the traceback, exit code 1
        traceback.print_exc()
        return 1
    return 0


# --------------------------------------------------------------------------------------------------------------------
# helpers for the server mode
# --------------------------------------------------------------------------------------------------------------------
def make_logger(path):
    import threading
    import time
    lock = threading.Lock()

    def log(text, echo=True):
        line = "%s %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), text)
        if echo:
            try:
                print(text, flush=True)
            except (OSError, ValueError, AttributeError):
                pass
        with lock:
            try:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "a", encoding="utf-8") as fh:
                    fh.write(line + "\n")
                if os.path.getsize(path) > 256 * 1024:
                    with open(path, "rb") as fh:
                        tail = fh.read()[-100 * 1024:]
                    with open(path, "wb") as fh:
                        fh.write(tail)
            except OSError:
                pass
    return log


def http_get(url, timeout=2.0, limit=3 * 1024 * 1024):
    """-> (status, text). Never goes through a proxy. Raises OSError when nothing answers."""
    import urllib.error
    import urllib.request
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(urllib.request.Request(url), timeout=timeout) as r:
            return r.status, r.read(limit).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except urllib.error.URLError as e:
        raise OSError(str(e.reason))


def probe_port(port):
    """What answers on 127.0.0.1:port? -> "windowsmith" (a Windowsmith page with a runner token), "other" or "free"."""
    try:
        status, body = http_get("http://127.0.0.1:%d/" % port, timeout=2.0)
    except OSError:
        return "free"
    return "windowsmith" if status == 200 and 'name="ws-runner"' in body and "Windowsmith" in body else "other"


def wait_ready(url, seconds=20.0):
    """Wait until the server answers with the page. -> True / False."""
    import time
    end = time.time() + seconds
    while time.time() < end:
        try:
            status, body = http_get(url, timeout=2.0)
            if status == 200 and 'name="ws-runner"' in body:
                return True
        except OSError:
            pass
        time.sleep(0.1)
    return False


def kill_on_exit_job():
    """Windows: put this process into a job object that kills every process in it when this one ends (for any reason). Children started
    later (the applications, PyInstaller) belong to the job. Returns the handle (keep it alive) or None. A no-op elsewhere."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)

        class IO_COUNTERS(ctypes.Structure):
            _fields_ = [(n, ctypes.c_ulonglong) for n in ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                                                          "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

        class BASIC(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong), ("LimitFlags", wintypes.DWORD),
                        ("MinimumWorkingSetSize", ctypes.c_size_t), ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]

        class EXT(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", BASIC), ("IoInfo", IO_COUNTERS), ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]
        k.CreateJobObjectW.restype = wintypes.HANDLE
        k.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
        k.SetInformationJobObject.restype = wintypes.BOOL
        k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
        k.AssignProcessToJobObject.restype = wintypes.BOOL
        k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        k.GetCurrentProcess.restype = wintypes.HANDLE
        job = k.CreateJobObjectW(None, None)
        if not job:
            return None
        info = EXT()
        info.BasicLimitInformation.LimitFlags = 0x2000          # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not k.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):   # 9 = JobObjectExtendedLimitInformation
            return None
        if not k.AssignProcessToJobObject(job, k.GetCurrentProcess()):
            return None
        return job
    except Exception:                                           # noqa: BLE001 - an extra safety net must never stop the program from starting
        return None


def install_stop_handlers(request_stop, shutdown):
    """Ctrl+C / terminate / hang-up everywhere; on Windows also closing the console window, logging off and shutting down."""
    import signal
    keep = []

    def sig(_n, _f):
        request_stop("signal")
    for name in ("SIGINT", "SIGTERM", "SIGBREAK", "SIGHUP"):
        if hasattr(signal, name):
            try:
                signal.signal(getattr(signal, name), sig)
            except (ValueError, OSError):
                pass
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            handler_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.DWORD)

            def handler(event):
                if event in (0, 1, 2, 5, 6):                    # C, BREAK, CLOSE, LOGOFF, SHUTDOWN
                    request_stop("console event %d" % event)
                    shutdown("console event %d" % event)         # Windows ends the process a few seconds after the CLOSE event: do it now
                    return True
                return False
            fn = handler_t(handler)
            keep.append(fn)
            ctypes.WinDLL("kernel32").SetConsoleCtrlHandler(fn, True)
            try:
                ctypes.WinDLL("kernel32").SetConsoleTitleW("Windowsmith")
            except Exception:                                   # noqa: BLE001
                pass
        except Exception:                                       # noqa: BLE001
            pass
    return keep


# --------------------------------------------------------------------------------------------------------------------
# server mode
# --------------------------------------------------------------------------------------------------------------------
def serve(args, WL, log):
    import threading
    import webbrowser
    try:
        runner = WL.Runner(args.workdir, args.python)
    except (ValueError, OSError) as e:
        log("Windowsmith cannot start: %s" % e)
        return 2
    want = args.port
    if not args.no_reuse and want:
        what = probe_port(want)
        if what == "windowsmith":
            url = "http://127.0.0.1:%d/" % want
            log("Windowsmith is already running at %s - opening it." % url)
            if not args.no_browser:
                webbrowser.open(url)
            return 0
        if what == "other":
            log("Port %d is used by another program (not Windowsmith); looking for a free port nearby." % want)
    try:
        srv = WL.start_server(runner, want, args.page)
    except OSError as e:
        log("Windowsmith cannot start: no free port between %d and %d (%s). Close the program that uses it, or use --port." % (want, want + 19, e))
        return 2
    url = "http://127.0.0.1:%d/" % srv.port
    job = kill_on_exit_job()
    log("Windowsmith runner %s%s" % (WL.VERSION, " (standalone)" if WL.FROZEN else ""))
    log("  address:     %s" % url)
    log("  work folder: %s" % runner.workdir)
    log("  programs run with: %s" % (("the Python built into this program" if runner.own_python else runner.python)))
    if want and srv.port != want:
        log("  NOTE: port %d was not free, so port %d is used. The browser stores your saved projects, components and settings per address, "
            "so they will not appear here; free port %d (close the other program) to use them." % (want, srv.port, want))
    th = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.2}, name="ws-server", daemon=True)
    th.start()
    stop_ev = threading.Event()
    lock = threading.RLock()
    state = {"done": False}

    def shutdown(why):
        with lock:
            if state["done"]:
                return
            state["done"] = True
            log("Shutting down (%s)..." % why, echo=True)
            for what, fn in (("program", runner.stop), ("build", lambda: WL.build_cancel(runner))):
                try:
                    fn()
                except Exception as e:                           # noqa: BLE001 - keep going: the port must be released
                    log("  could not stop the %s: %s" % (what, e), echo=False)
            try:
                srv.shutdown()
            except Exception:                                    # noqa: BLE001
                pass
            try:
                srv.server_close()
            except Exception:                                    # noqa: BLE001
                pass
            log("Stopped. The port is free again.")

    keep = install_stop_handlers(lambda why: stop_ev.set(), shutdown)
    if not wait_ready(url):
        log("Windowsmith started but its page did not answer within 20 seconds (%s). Check the firewall/security software, or use --port." % url)
        shutdown("start-up failed")
        return 3
    log("  ready.")
    if not args.no_browser:
        try:
            ok = webbrowser.open(url)
        except Exception:                                        # noqa: BLE001
            ok = False
        if not ok:
            log("  Could not open a browser by itself. Open %s in your browser." % url)
    log("Close this window or press Ctrl+C to quit Windowsmith (a running program is stopped too).")
    try:
        while not stop_ev.is_set() and th.is_alive():            # the page's "shut down" request ends the server thread
            stop_ev.wait(0.3)
    except KeyboardInterrupt:
        pass
    shutdown("quit" if stop_ev.is_set() else "the page asked to shut down")
    del keep, job
    return 0


def selftest(args, WL, log):
    """Is everything inside the program? Prints one line per check and returns 0 when all passed. Opens no browser, uses a free port."""
    import json
    import tempfile
    import urllib.error
    import urllib.request
    results = []

    def check(ok, name, detail=""):
        results.append(bool(ok))
        log("%s | %s%s" % ("PASS" if ok else "FAIL", name, (" | " + str(detail)) if detail else ""))
    check(True, "program", "%s, %s%s" % (WL.VERSION, sys.version.split()[0], ", standalone (frozen)" if WL.FROZEN else ", from source"))
    page = WL.page_loader_for(None)()
    check(bool(page) and "Windowsmith" in page and len(page) > 500000, "the Windowsmith page is inside the program", "%d characters" % len(page or ""))
    wd = tempfile.mkdtemp(prefix="ws-selftest-")
    try:
        runner = WL.Runner(wd, args.python)
        check(not (WL.FROZEN and WL.inside(runner.workdir, WL.bundle_dir())), "work files are outside the temporary extraction folder", runner.workdir)
        home = WL.data_home()
        check(not (WL.FROZEN and WL.inside(home, WL.bundle_dir())), "the data folder is outside the temporary extraction folder", home)
        info = runner.info(fresh=True)
        check(info.get("python"), "the interpreter for generated programs starts", "%s (%s)" % (info.get("python"), info.get("executable")))
        check(info.get("tk"), "Tk is available", info.get("tk") or info.get("tk_error"))
        check(info.get("customtkinter"), "CustomTkinter is available", info.get("customtkinter"))
        check(info.get("pillow"), "Pillow is available", info.get("pillow"))
        srv = WL.start_server(runner, 0, None)
        import threading
        t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
        t.start()
        url = "http://127.0.0.1:%d/" % srv.port
        check(wait_ready(url, 10), "the server answers with the page on a free port", url)
        status, body = http_get(url)
        tok = body.split('name="ws-runner" content="', 1)[1].split('"', 1)[0] if 'name="ws-runner"' in body else ""
        check(len(tok) >= 20, "the page carries a random token", "%d characters" % len(tok))
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        def api(method, path, data=None, token=tok, host=None):
            req = urllib.request.Request(url.rstrip("/") + path, data=json.dumps(data).encode() if data is not None else None, method=method)
            req.add_header("X-WS-Token", token)
            req.add_header("Content-Type", "application/json")
            if host:
                req.add_header("Host", host)
            try:
                with opener.open(req, timeout=30) as r:
                    return r.status, json.loads(r.read().decode())
            except urllib.error.HTTPError as e:
                return e.code, {}
        check(api("GET", "/api/status")[0] == 200, "the API answers with the token")
        check(api("GET", "/api/status", token="wrong")[0] == 401, "the API refuses a wrong token")
        check(api("GET", "/api/status", host="evil.example:80")[0] == 403, "a foreign Host header is refused")
        files = [{"path": "main.py", "text": "import customtkinter as ctk\nroot = ctk.CTk()\nroot.title('x')\nroot.mainloop()\n"}]
        st, res = api("POST", "/api/check", {"files": files, "entry": "main.py"})
        errors = [i for i in res.get("issues", []) if i.get("level") == "error"]
        check(st == 200 and not errors, "a small project is checked (syntax, imports, assets)", errors[:1])
        srv.shutdown()
        srv.server_close()
    except Exception as e:                                       # noqa: BLE001
        check(False, "self-test crashed", "%s: %s" % (type(e).__name__, e))
    finally:
        import shutil
        shutil.rmtree(wd, ignore_errors=True)
    log("%d checks, %d failed" % (len(results), results.count(False)))
    return 0 if all(results) else 1


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == PY_FLAG:
        return run_as_python(argv[1:])
    try:
        import multiprocessing
        multiprocessing.freeze_support()
    except Exception:                                            # noqa: BLE001
        pass
    import argparse
    import windowsmith_local as WL
    assert WL.PY_FLAG == PY_FLAG, "the python-mode flag of the launcher and the runner differ"
    if argv and argv[0] in ("run", "check"):                     # the command line of the runner stays available
        return WL.main(argv)
    ap = argparse.ArgumentParser(prog="Windowsmith", description="Windowsmith: the visual CustomTkinter designer with its local runner")
    ap.add_argument("--port", type=int, default=8765, help="the port to use (default 8765; a free one nearby if it is busy)")
    ap.add_argument("--no-browser", action="store_true", help="do not open the browser")
    ap.add_argument("--no-reuse", action="store_true", help="start a new server even if Windowsmith already runs on the port")
    ap.add_argument("--python", help="run the applications with this Python instead of the one built into the program (needed for packages that are not inside it)")
    ap.add_argument("--workdir", help="where projects are written and logs are kept (default: ~/.windowsmith/run)")
    ap.add_argument("--page", help="serve this Windowsmith page file instead of the embedded one")
    ap.add_argument("--selftest", action="store_true", help="check that everything needed is inside the program, then exit")
    ap.add_argument("--version", action="store_true")
    args = ap.parse_args(argv)
    log = make_logger(os.path.join(WL.data_home(), "windowsmith.log"))
    if args.version:
        print("Windowsmith %s%s, Python %s" % (WL.VERSION, " (standalone)" if WL.FROZEN else "", sys.version.split()[0]))
        return 0
    try:
        if args.selftest:
            return selftest(args, WL, log)
        return serve(args, WL, log)
    except Exception as e:                                       # noqa: BLE001 - always say what went wrong
        import traceback
        log("Windowsmith stopped because of an unexpected error: %s: %s" % (type(e).__name__, e))
        log(traceback.format_exc(), echo=False)
        log("Details are in %s" % os.path.join(WL.data_home(), "windowsmith.log"))
        return 1


def _pause_if_needed(code):
    """A double-clicked console program closes its window at once: keep a failure readable."""
    if code and getattr(sys, "frozen", False) and os.name == "nt":
        try:
            input("\nPress Enter to close this window...")
        except (EOFError, OSError, RuntimeError):
            pass


if __name__ == "__main__":
    rc = main()
    _pause_if_needed(rc)
    sys.exit(rc)

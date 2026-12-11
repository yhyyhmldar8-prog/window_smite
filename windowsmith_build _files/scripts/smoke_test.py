#!/usr/bin/env python3
"""Checks a BUILT Windowsmith program like a person would use it: starts it, loads the page, calls the API, checks and runs Python programs
(with CustomTkinter, Pillow, files, the standard library), asks a mock AI provider, and shuts it down - then looks for processes left behind.

usage: python scripts/smoke_test.py PATH_TO_Windowsmith.exe [--plain] [--port N]
  --plain   only for tests on a machine without CustomTkinter (uses tkinter only); the real check is always done WITHOUT --plain
Needs an interactive desktop session for the programs that open windows (a normal Windows desktop, or GitHub's windows-latest runner).
Exit code 0 = everything passed. Uses a temporary data folder (WINDOWSMITH_HOME), never your own ~/.windowsmith."""
import http.server, json, os, re, shutil, socket, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request

EXE = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else None
PLAIN = "--plain" in sys.argv
PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 0
if not EXE or not os.path.exists(EXE):
    print(__doc__); sys.exit(2)
results = []
def check(ok, name, detail=""):
    results.append(bool(ok)); print(("PASS" if ok else "FAIL") + " | " + name + ((" | " + str(detail)[:260]) if detail else ""), flush=True)
def warn(name, detail=""): print("INFO | " + name + ((" | " + str(detail)[:260]) if detail else ""), flush=True)

HOME = tempfile.mkdtemp(prefix="ws-smoke-home-")
ENV = dict(os.environ, WINDOWSMITH_HOME=HOME)
for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"): ENV.pop(k, None)
ENV["NO_PROXY"] = "127.0.0.1"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p
def port_open(p):
    s = socket.socket(); s.settimeout(0.5)
    try: s.connect(("127.0.0.1", p)); return True
    except OSError: return False
    finally: s.close()
def pid_alive(pid):
    if not pid: return False
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout
        return str(pid) in out
    try: os.kill(pid, 0)
    except OSError: return False
    try:
        with open("/proc/%d/stat" % pid) as fh: return fh.read().split(")")[-1].split()[0] != "Z"
    except OSError: return True
def exe_processes():
    """How many processes of this program exist? (a one-file program is two per copy)"""
    name = os.path.basename(EXE)
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq " + name, "/FO", "CSV", "/NH"], capture_output=True, text=True).stdout
        return sum(1 for l in out.splitlines() if l.lower().startswith('"' + name.lower()))
    return None

proc = None; lines = []
def start(*args):
    global proc, lines
    lines = []
    flags = {"creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)} if os.name == "nt" else {}
    proc = subprocess.Popen([EXE] + list(args), env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, **flags)
    threading.Thread(target=lambda: [lines.append(l.rstrip()) for l in proc.stdout], daemon=True).start()
def wait_line(pat, t=90):
    end = time.time() + t
    while time.time() < end:
        for l in list(lines):
            m = re.search(pat, l)
            if m: return m
        if proc.poll() is not None and not any(re.search(pat, l) for l in lines): return None
        time.sleep(0.1)
    return None
url = token = None
def api(method, path, data=None, tok=None, headers=None, timeout=60):
    req = urllib.request.Request(url.rstrip("/") + path, data=json.dumps(data).encode() if data is not None else None, method=method)
    req.add_header("X-WS-Token", token if tok is None else tok); req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items(): req.add_header(k, v)
    try:
        with OPENER.open(req, timeout=timeout) as r: return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read().decode() or "{}")
        except ValueError: return e.code, {}
def wait_state(states, t=90):
    end = time.time() + t; st = {}
    while time.time() < end:
        st = api("GET", "/api/status")[1]
        if st.get("state") in states: return st
        time.sleep(0.3)
    return st
CURRENT = {"run": None}
def events():
    """The events of the latest run only."""
    ev = api("GET", "/api/events?since=0")[1]["events"]
    return [e for e in ev if CURRENT["run"] is None or e.get("run") == CURRENT["run"]]
def run(files, smoke=False, states=("exited", "crashed", "stopped", "blocked"), t=90):
    st, res = api("POST", "/api/run", {"files": files, "entry": "main.py", "smoke": smoke})
    CURRENT["run"] = res.get("run")
    return res, wait_state(set(states), t)

PROBE = ("import sqlite3, ssl, hashlib, zlib, uuid, datetime, random, statistics, urllib.request, http.server, email.mime.text, xml.etree.ElementTree, "
         "csv, json, decimal, fractions, ctypes, threading, queue, shutil, tempfile, webbrowser, logging.handlers, asyncio, tkinter.filedialog, tkinter.ttk, "
         "tkinter.messagebox, collections, itertools, functools, pathlib, subprocess, socket, struct, base64, re, math, time, os, sys\n"
         "con = sqlite3.connect(':memory:'); con.execute('create table t(x)'); con.execute('insert into t values (?)', ('\\u0641\\u0627\\u0631\\u0633\\u06cc',))\n"
         "print('STDLIB-OK', con.execute('select x from t').fetchone()[0], ssl.OPENSSL_VERSION.split()[0], hashlib.sha256(b'x').hexdigest()[:8])\n")
CTK_APP = ("import customtkinter as ctk\nfrom PIL import Image\nimport os\n"
           "app = ctk.CTk(); app.title('Smoke app'); app.geometry('320x200')\n"
           "img = ctk.CTkImage(light_image=Image.new('RGB', (16, 16), '#3478F6'), dark_image=Image.new('RGB', (16, 16), '#3478F6'), size=(16, 16))\n"
           "ok = open(os.path.join('assets', 'note.txt'), encoding='utf-8').read().strip()\n"
           "lab = ctk.CTkLabel(app, text='assets: ' + ok); lab.pack(pady=8)\n"
           "btn = ctk.CTkButton(app, text='Click me', image=img, command=lambda: print('CLICKED', flush=True)); btn.pack(pady=8)\n"
           "print('CTK', ctk.__version__, flush=True)\napp.mainloop()\n")
PLAIN_APP = "import tkinter as tk\nroot = tk.Tk()\nroot.title('Smoke app')\nprint('PLAIN-APP', flush=True)\nroot.mainloop()\n"

try:
    print("== the program on its own")
    if not PLAIN:
        p = subprocess.run([EXE, "--selftest"], capture_output=True, text=True, env=ENV, timeout=300)
        check(p.returncode == 0, "--selftest: everything the program needs is inside it (Tk, CustomTkinter, Pillow, page, API)", [l for l in p.stdout.splitlines() if l.startswith("FAIL")][:3] or p.stdout.splitlines()[-1:])
    p = subprocess.run([EXE, "--ws-python", "-c", "import sys; print('py', sys.version_info[0])"], capture_output=True, text=True, env=ENV, timeout=120)
    check(p.returncode == 0 and p.stdout.strip() == "py 3", "python mode runs code without any Python installation", p.stdout.strip() + p.stderr.strip()[:80])

    print("== start-up")
    t0 = time.time(); port = PORT or free_port(); start("--no-browser", "--port", str(port))
    check(wait_line(r"ready\.") is not None, "the program starts and reports ready (%.1f s)" % (time.time() - t0), "\n".join(lines)[-300:])
    url = re.search(r"address:\s+(\S+)", "\n".join(lines)).group(1)
    with OPENER.open(url, timeout=20) as r: page = r.read().decode()
    token = re.search(r'name="ws-runner" content="([^"]+)"', page).group(1)
    check(len(page) > 500000 and "Windowsmith" in page, "the Windowsmith page loads (all of it is inside the program)", "%d characters" % len(page))
    st = api("GET", "/api/status")[1]
    check(st.get("standalone") is True and st.get("python"), "/api/status answers; the interpreter for generated programs works", {k: st.get(k) for k in ("python", "tk", "customtkinter", "pillow", "standalone")})
    if not PLAIN: check(st.get("customtkinter") and st.get("pillow") and st.get("tk"), "CustomTkinter, Pillow and Tk are inside the program", {k: st.get(k) for k in ("customtkinter", "pillow", "tk")})
    check(os.path.normcase(os.path.abspath(st["workdir"])).startswith(os.path.normcase(HOME)), "work files are in the data folder (WINDOWSMITH_HOME), not in a temporary folder", st["workdir"])
    check(api("GET", "/api/status", tok="x")[0] == 401 and api("GET", "/api/status", headers={"Host": "evil.example:80"})[0] == 403, "wrong token (401) and foreign Host (403) are refused")

    print("== programs")
    res, st = run([{"path": "main.py", "text": PROBE}])
    out = " ".join(e.get("text", "") for e in events() if e["type"] == "out")
    check(st["state"] == "exited" and "STDLIB-OK" in out, "a program using ~40 standard-library modules (sqlite3, ssl, asyncio, tkinter.ttk, ...) runs", out[:200])
    files = [{"path": "main.py", "text": PLAIN_APP if PLAIN else CTK_APP}, {"path": "assets/note.txt", "text": "present"}]
    res, st = api("POST", "/api/check", {"files": files, "entry": "main.py"})[0:2]
    check(not [i for i in st.get("issues", []) if i["level"] == "error"], "the check (syntax, imports, assets) accepts a CustomTkinter + Pillow program", st.get("issues"))
    res, st = run(files, smoke=True)
    ev = events(); sm = [e for e in ev if e["type"] == "smoke"]
    out = " ".join(e.get("text", "") for e in ev if e["type"] == "out")
    errs = [e for e in ev if e["type"] == "error"]
    check(st["state"] == "exited" and not errs, "test mode opens the window, presses the buttons and closes it without errors", errs[:1] or st["state"])
    if not PLAIN:
        check(sm and sm[-1]["widgets"] >= 2 and "CLICKED" in out and "CTK" in out, "the button of the CustomTkinter program was really clicked, and the asset file was found", {"smoke": sm[-1:] , "out": out[:120]})
    res, st = run(files, states=("running", "crashed", "exited"))
    pid = st.get("pid"); check(st["state"] == "running" and pid, "Run: the window opens and the program keeps running", st["state"])
    ev = events(); check(any(e["type"] == "window" and e.get("title") == "Smoke app" for e in ev), "the window's title is reported")
    api("POST", "/api/stop", {}); st = wait_state({"stopped", "exited", "crashed"}, 30)
    time.sleep(1.5); check(st["state"] == "stopped" and not pid_alive(pid), "Stop ends the program", st["state"])
    res, st = run([{"path": "main.py", "text": "import definitely_missing_pkg\n"}])
    check(st["state"] == "blocked", "a missing package is caught before starting, with a hint", [i.get("hint", "")[:70] for i in res.get("issues", [])][:1])
    res, st = run([{"path": "main.py", "text": "raise ValueError('boom')\n"}])
    errs = [e for e in events() if e["type"] == "error"]
    check(st["state"] == "crashed" and errs and "ValueError" in json.dumps(errs[-1]), "an exception is reported with its type")

    print("== AI provider")
    seen = {}
    class Mock(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0)); seen["auth"] = self.headers.get("Authorization"); self.rfile.read(n)
            out = json.dumps({"choices": [{"message": {"content": "pong"}}]}).encode(); self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
        def log_message(self, *a): pass
    mock = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Mock); threading.Thread(target=mock.serve_forever, daemon=True).start()
    SECRET = "sk-smoke-SECRET-98765"
    st, res = api("POST", "/api/ai", {"url": "http://127.0.0.1:%d/v1/chat/completions" % mock.server_address[1], "headers": {"Authorization": "Bearer " + SECRET}, "body": {"model": "m", "messages": []}})
    check(st == 200 and res.get("ok") and seen.get("auth") == "Bearer " + SECRET, "an OpenAI-compatible (also Ollama/LM Studio-style) request is forwarded with its key", res)
    mock.shutdown()
    logs = ""
    for root, _d, fs in os.walk(HOME):
        for f in fs:
            if f.endswith((".log", ".jsonl", ".txt")):
                try: logs += open(os.path.join(root, f), errors="replace").read()
                except OSError: pass
    check(SECRET not in logs and SECRET not in "\n".join(lines), "the key is in no log file and not on the console")

    print("== Build program without a Python of your own")
    st, res = api("POST", "/api/build", {"files": [{"path": "main.py", "text": "print(1)\n"}], "options": {"name": "Demo", "onefile": True}})
    if st == 400: check("PyInstaller" in res.get("error", ""), "refused with a clear explanation (or: a Python with PyInstaller was found and the build started)", res.get("error", "")[:120])
    else:
        warn("a Python with PyInstaller exists on this machine: the build was started", res); api("POST", "/api/build/cancel", {})

    print("== shutdown")
    res, st = run(files, states=("running", "crashed", "exited")); pid = st.get("pid")
    check(st["state"] == "running" and pid_alive(pid), "a program is running while Windowsmith is closed")
    api("POST", "/api/shutdown", {})
    try: rc = proc.wait(30)
    except subprocess.TimeoutExpired: rc = None
    time.sleep(1.5)
    check(rc == 0, "the page's shut-down request ends Windowsmith (exit code 0)", rc)
    check(not port_open(port), "the port is released")
    check(not pid_alive(pid), "the running program was stopped with it (no orphan)", pid)
    n = exe_processes()
    if n is not None: check(n == 0, "no Windowsmith.exe process is left running", n)
    else: warn("process count by name only on Windows")

    print("== hard kill (informational: what happens when Windowsmith is killed without a chance to clean up)")
    start("--no-browser", "--port", str(free_port())); wait_line(r"ready\.")
    url = re.search(r"address:\s+(\S+)", "\n".join(lines)).group(1)
    with OPENER.open(url, timeout=20) as r: token = re.search(r'name="ws-runner" content="([^"]+)"', r.read().decode()).group(1)
    res, st = run(files, states=("running", "crashed", "exited")); pid = st.get("pid")
    if os.name == "nt": subprocess.run(["taskkill", "/F", "/PID", str(proc.pid)], capture_output=True)
    else: proc.kill()
    time.sleep(4)
    warn("after killing the top process, the program it ran is %s; processes of Windowsmith.exe left: %s" % ("GONE" if not pid_alive(pid) else "STILL RUNNING", exe_processes()))
    if pid_alive(pid):
        if os.name == "nt": subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
        else: os.kill(pid, 9)
finally:
    if proc is not None and proc.poll() is None:
        proc.kill()
    shutil.rmtree(HOME, ignore_errors=True)
print("\n%d checks, %d failed" % (len(results), results.count(False)))
sys.exit(1 if False in results else 0)

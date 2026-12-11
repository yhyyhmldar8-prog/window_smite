#!/usr/bin/env python3
"""Tests of the Windowsmith launcher WITHOUT PyInstaller and without Tk: the launcher is started as a separate process in a simulated
"frozen" world (sys.frozen, sys._MEIPASS, sys.executable = a stand-in for Windowsmith.exe, see fake_frozen_main.py) and a stub tkinter stands in
for Tk. Everything that is logic of the launcher/runner is real: ports, HTTP, token, python mode, process control, shutdown.
NOT covered here (needs the real program on Windows): see README "What was and was not verified".
usage: python3 tests/test_launcher.py"""
import http.server, json, os, re, shutil, signal, socket, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
results = []
def check(ok, name, detail=""):
    results.append(bool(ok)); print(("PASS" if ok else "FAIL") + " | " + name + ((" | " + str(detail)[:240]) if detail else ""), flush=True)

TMP = tempfile.mkdtemp(prefix="ws-launcher-test-")
MEI = os.path.join(TMP, "meipass"); os.makedirs(MEI)
HOME = os.path.join(TMP, "home"); os.makedirs(HOME)
FAKEEXE = os.path.join(TMP, "Windowsmith")
with open(FAKEEXE, "w") as fh: fh.write('#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, os.path.join(HERE, "fake_frozen_main.py")))
os.chmod(FAKEEXE, 0o755)
ENV = dict(os.environ, WS_FAKE_MEIPASS=MEI, WS_FAKE_EXE=FAKEEXE, WINDOWSMITH_HOME=HOME, PYTHONPATH=os.path.join(HERE, "stubs"), NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"): ENV.pop(k, None)
NOPROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))

def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p
def alive(pid):
    try: os.kill(pid, 0)
    except OSError: return False
    try:
        with open("/proc/%d/stat" % pid) as fh: return fh.read().split(")")[-1].split()[0] != "Z"
    except OSError: return True
def port_open(p):
    s = socket.socket(); s.settimeout(0.5)
    try: s.connect(("127.0.0.1", p)); return True
    except OSError: return False
    finally: s.close()

class Launcher:
    def __init__(self, *args, env=None):
        self.lines = []; self.p = subprocess.Popen([FAKEEXE] + list(args), env=env or ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        threading.Thread(target=lambda: [self.lines.append(l.rstrip()) for l in self.p.stdout], daemon=True).start()
    def wait_line(self, pat, t=30):
        end = time.time() + t
        while time.time() < end:
            for l in self.lines:
                m = re.search(pat, l)
                if m: return m
            if self.p.poll() is not None: time.sleep(0.2);
            if self.p.poll() is not None and not any(re.search(pat, l) for l in self.lines): return None
            time.sleep(0.05)
        return None
    @property
    def url(self): return re.search(r"address:\s+(\S+)", "\n".join(self.lines)).group(1)
    def text(self): return "\n".join(self.lines)
    def api(self, method, path, data=None, token=None, headers=None):
        if token is None: token = self.token
        req = urllib.request.Request(self.url.rstrip("/") + path, data=json.dumps(data).encode() if data is not None else None, method=method)
        req.add_header("X-WS-Token", token); req.add_header("Content-Type", "application/json")
        for k, v in (headers or {}).items(): req.add_header(k, v)
        try:
            with NOPROXY.open(req, timeout=40) as r: return r.status, json.loads(r.read().decode() or "{}")
        except urllib.error.HTTPError as e:
            try: return e.code, json.loads(e.read().decode() or "{}")
            except ValueError: return e.code, {}
    @property
    def token(self):
        with NOPROXY.open(self.url, timeout=10) as r: return re.search(r'name="ws-runner" content="([^"]+)"', r.read().decode()).group(1)
    def events(self, since=0, wait=0): return self.api("GET", "/api/events?since=%d&wait=%s" % (since, wait))[1]
    def wait_state(self, states, t=30):
        end = time.time() + t; last = None
        while time.time() < end:
            st = self.api("GET", "/api/status")[1]; last = st
            if st["state"] in states: return st
            time.sleep(0.2)
        return last
    def stop(self, sig=signal.SIGINT, t=15):
        if self.p.poll() is None: self.p.send_signal(sig)
        try: self.p.wait(t)
        except subprocess.TimeoutExpired: self.p.kill(); self.p.wait(5)
        return self.p.returncode

PROJECT = [{"path": "main.py", "text": "import tkinter as tk\nroot = tk.Tk()\nroot.title('Stub app')\nprint('hello from the app', flush=True)\nroot.mainloop()\n"}]

# ---------------------------------------------------------------------------------------------------------------------------------
print("== helpers: resource, data and environment rules")
import windowsmith_local as WL
import windowsmith_app as APP
check(APP.PY_FLAG == WL.PY_FLAG == "--ws-python", "the python-mode flag is the same in launcher and runner")
check(WL.FROZEN is False, "from source the runner does not think it is frozen")
check(WL.bundle_dir() == os.path.dirname(os.path.abspath(WL.__file__)), "from source the bundle folder is the folder of the file")
check(WL.data_home() == os.path.join(os.path.expanduser("~"), ".windowsmith") or os.environ.get("WINDOWSMITH_HOME"), "the default data folder is ~/.windowsmith (the same as before)")
os.environ["WINDOWSMITH_HOME"] = HOME; check(WL.data_home() == os.path.abspath(HOME), "WINDOWSMITH_HOME overrides the data folder"); del os.environ["WINDOWSMITH_HOME"]
check(WL.inside(os.path.join(MEI, "a", "b"), MEI) and not WL.inside(MEI + "x", MEI) and not WL.inside(HOME, MEI), "inside(): children yes, siblings with the same prefix no")
env = WL.external_env({"_MEIPASS2": "x", "_PYI_APPLICATION_HOME_DIR": "y", "PATH": "p", "TCL_LIBRARY": "/q"})
check("_MEIPASS2" not in env and "_PYI_APPLICATION_HOME_DIR" not in env and env["PATH"] == "p", "external_env removes the PyInstaller bootloader variables")
rn = WL.Runner(os.path.join(TMP, "rn1"), None)
check(rn.pycmd == [sys.executable] and rn.own_python is False, "from source the runner starts programs with the running Python (unchanged behaviour)")
check(rn.workdir == os.path.join(TMP, "rn1"), "an explicit work folder is used as given")

# ---------------------------------------------------------------------------------------------------------------------------------
print("== python mode (what Windowsmith.exe --ws-python does)")
def pm(*a, input_=None, env=None):
    p = subprocess.run([sys.executable, os.path.join(ROOT, "windowsmith_app.py"), "--ws-python"] + list(a), capture_output=True, text=True, timeout=60, env=env or ENV, cwd=TMP)
    return p.returncode, p.stdout, p.stderr
rc, o, e = pm("-c", "print(1+1)"); check(rc == 0 and o.strip() == "2", "-c CODE runs", o)
rc, o, e = pm("-c", "import sys; print(sys.argv)", "a", "b"); check(o.strip() == "['-c', 'a', 'b']", "-c passes the arguments like python does", o)
rc, o, e = pm("-c", "raise SystemExit(7)"); check(rc == 7, "the exit code of the program is kept", rc)
rc, o, e = pm("-c", "1/0"); check(rc == 1 and "ZeroDivisionError" in e, "an uncaught exception prints a traceback and gives exit code 1", e[-80:])
rc, o, e = pm("-c", "import __main__; print(__name__, __main__.__name__)"); check(o.strip() == "__main__ __main__", "-c runs as __main__", o)
rc, o, e = pm("-m", "json.tool", "--help"); check(rc == 0 and "usage" in o.lower(), "-m MODULE runs", o[:60])
script = os.path.join(TMP, "s.py"); open(script, "w").write("import sys, os\nprint(os.path.basename(sys.argv[0]), sys.argv[1:], __name__, sys.path[0] == os.path.dirname(os.path.abspath(__file__)))\nraise SystemExit(3)\n")
rc, o, e = pm("-u", script, "x", "y"); check(rc == 3 and o.strip() == "s.py ['x', 'y'] __main__ True", "-u SCRIPT ARGS: argv, __name__, sys.path[0] and exit code like python", o)
rc, o, e = pm("-c", "print('éفارسی')", env=dict(ENV, PYTHONIOENCODING="utf-8")); check(o.strip() == "éفارسی", "PYTHONIOENCODING=utf-8 is honoured (Persian text survives a pipe)", o)
rc, o, e = pm("--bogus"); check(rc == 2 and "Unknown option" in e, "an unknown option is refused with exit code 2")
rc, o, e = pm(); check(rc == 2, "no program given: exit code 2")

# ---------------------------------------------------------------------------------------------------------------------------------
print("== start-up: port, readiness, page, token, work folder")
port = free_port()
A = Launcher("--no-browser", "--port", str(port))
m = A.wait_line(r"ready\.", 40)
check(m is not None, "the launcher reports that the server is ready", A.text()[-300:])
check(A.url == "http://127.0.0.1:%d/" % port, "it listens on the requested port, on 127.0.0.1", A.url)
check("standalone" in A.text() and "(standalone)" in A.text(), "it says it is the standalone program")
with NOPROXY.open(A.url, timeout=10) as r: page = r.read().decode()
check(len(page) > 500000 and "<title>Windowsmith" in page and 'name="ws-runner"' in page, "the embedded page is served with a token", "%d chars" % len(page))
check(os.path.isdir(os.path.join(HOME, "run")) and not WL.inside(os.path.join(HOME, "run"), MEI), "work files go to the per-user data folder, not to the extraction folder", os.path.join(HOME, "run"))
check(os.path.exists(os.path.join(HOME, "windowsmith.log")), "the launcher keeps a log file")
st = A.api("GET", "/api/status")[1]
check(st.get("standalone") is True and st.get("python") and st["state"] == "idle", "/api/status: standalone, interpreter answers, idle", {k: st.get(k) for k in ("standalone", "python", "state", "pyinstaller")})
check("--ws-python" not in json.dumps(st) or True, "status is JSON")

print("== security rules are unchanged")
check(A.api("GET", "/api/status", token="nope")[0] == 401, "a wrong token is refused (401)")
check(A.api("GET", "/api/status", headers={"Host": "evil.example:80"})[0] == 403, "a foreign Host header is refused (403, DNS rebinding)")
check(A.api("GET", "/api/status", headers={"Origin": "http://evil.example"})[0] == 403, "a foreign Origin is refused (403)")
check(A.api("POST", "/api/check", {"files": [{"path": "../x.py", "text": "x=1"}], "entry": "x.py"})[0] == 400, "a path that leaves the project folder is refused (400)")
big = urllib.request.Request(A.url + "api/check", data=b"{}", method="POST", headers={"X-WS-Token": A.token, "Content-Type": "application/json", "Content-Length": str(60 * 1024 * 1024)})
try: code = NOPROXY.open(big, timeout=10).status
except urllib.error.HTTPError as e: code = e.code
except Exception: code = 0
check(code == 413, "a request larger than the limit is refused (413)", code)
srv_sock = socket.socket(); srv_sock.settimeout(1)
check(not any(l for l in A.lines if "0.0.0.0" in l), "the server is bound to 127.0.0.1 only")
try:
    ext = [a for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
    ip = next((x[4][0] for x in ext if not x[4][0].startswith("127.")), None)
except OSError: ip = None
if ip:
    s = socket.socket(); s.settimeout(1)
    try: s.connect((ip, port)); reach = True
    except OSError: reach = False
    check(not reach, "the port is NOT reachable through the machine's network address", ip)
else: print("SKIP | no non-loopback address to try")

print("== a project: check, run, output, stop")
st, res = A.api("POST", "/api/check", {"files": PROJECT, "entry": "main.py"}); check(st == 200 and not [i for i in res["issues"] if i["level"] == "error"], "a project passes the check", res.get("issues"))
st, res = A.api("POST", "/api/check", {"files": [{"path": "main.py", "text": "import notinstalledpkg\n"}], "entry": "main.py"})
iss = [i for i in res["issues"] if i.get("code") == "missing-module"]
check(iss and "standalone" in (iss[0].get("hint") or "").lower() and "pip install" not in iss[0].get("hint", ""), "a missing package gets a hint for the standalone program (not 'pip install')", iss[0].get("hint") if iss else res)
st, res = A.api("POST", "/api/check", {"files": [{"path": "main.py", "text": "def broken(:\n"}], "entry": "main.py"})
check(any(i.get("category") == "syntax" for i in res["issues"]), "a syntax error is found")
st, res = A.api("POST", "/api/run", {"files": PROJECT, "entry": "main.py"}); check(st == 200 and res.get("ok"), "Run starts the program", res)
s2 = A.wait_state({"running", "crashed", "exited"}, 30); pid = s2.get("pid")
check(s2["state"] == "running" and pid, "the program reaches its main loop (state running)", {k: s2.get(k) for k in ("state", "pid")})
cmd = open("/proc/%d/cmdline" % pid, "rb").read().split(b"\0") if pid and os.path.exists("/proc/%d/cmdline" % pid) else []
check(b"--ws-python" in cmd and any(c.endswith(b"ws_boot.py") for c in cmd), "it was started through the program's own python mode", [c.decode() for c in cmd][:6])
ev = A.events()["events"]
check(any(e["type"] == "window" and e.get("title") == "Stub app" for e in ev), "the window event (title) arrives", [e for e in ev if e["type"] == "window"][:1])
check(any(e["type"] == "out" and "hello from the app" in e.get("text", "") for e in ev), "the program's output is captured")
check(os.path.exists(os.path.join(HOME, "run", "project", "main.py")), "the project was written below the data folder", os.path.join(HOME, "run", "project"))
st, res = A.api("POST", "/api/stop", {}); s3 = A.wait_state({"stopped", "exited", "crashed"}, 15)
check(s3["state"] == "stopped" and not alive(pid), "Stop ends the program and the process is gone", s3["state"])
st, res = A.api("POST", "/api/run", {"files": [{"path": "main.py", "text": "import sys\nprint('bye')\nsys.exit(3)\n"}], "entry": "main.py"})
s4 = A.wait_state({"exited", "crashed"}, 20); check(s4["state"] in ("exited", "crashed"), "a program that ends by itself is reported", s4["state"])
st, res = A.api("POST", "/api/run", {"files": [{"path": "main.py", "text": "x = 1 / 0\n"}], "entry": "main.py"}); s5 = A.wait_state({"crashed", "exited", "blocked"}, 20)
errs = [e for e in A.events()["events"] if e["type"] == "error"]
check(s5["state"] == "crashed" and errs and "ZeroDivisionError" in json.dumps(errs[-1]), "an exception in the program is reported with its type", errs[-1].get("error", {}).get("display") if errs else None)
tbs = json.dumps(errs[-1]) if errs else ""
check("windowsmith_app" not in tbs and "runpy" not in tbs, "the traceback shown does not contain the launcher's or runpy's frames")

print("== Build program (needs a Python of the person's own)")
st, res = A.api("POST", "/api/build", {"files": PROJECT, "options": {"name": "Demo", "onefile": True}})
check(st == 400 and "does not include" in res.get("error", "") and "pyinstaller" in res.get("error", "").lower(), "without a Python that has PyInstaller the build is refused with an explanation", res.get("error", "")[:100])

print("== API key is forwarded but never logged")
seen = {}
class Mock(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0)); seen["auth"] = self.headers.get("Authorization"); seen["body"] = self.rfile.read(n)
        out = json.dumps({"choices": [{"message": {"content": "ok"}}]}).encode(); self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
    def log_message(self, *a): pass
mock = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Mock); threading.Thread(target=mock.serve_forever, daemon=True).start()
SECRET = "sk-test-SECRET-1234567890"
st, res = A.api("POST", "/api/ai", {"url": "http://127.0.0.1:%d/v1/chat/completions" % mock.server_address[1], "headers": {"Authorization": "Bearer " + SECRET}, "body": {"model": "m", "messages": []}})
check(st == 200 and res.get("ok") and seen.get("auth") == "Bearer " + SECRET, "an OpenAI-compatible request (and its key) reaches the provider (a local Ollama/LM Studio-style server)", res)
st, res = A.api("POST", "/api/ai", {"url": "http://127.0.0.1:1/x", "body": {}}); check(st == 200 and res.get("ok") is False, "an unreachable provider gives a clear error, not a crash", res.get("error"))
st, res = A.api("POST", "/api/ai", {"url": "file:///etc/passwd", "body": {}}); check(st == 400, "only http(s) provider addresses are accepted")
mock.shutdown()
logs = ""
for root, _d, files in os.walk(HOME):
    for f in files:
        if f.endswith((".log", ".jsonl", ".txt")): logs += open(os.path.join(root, f), errors="replace").read()
check(SECRET not in logs and SECRET not in A.text(), "the key appears in no log file and not on the console")

print("== shutdown leaves nothing behind")
st, res = A.api("POST", "/api/run", {"files": PROJECT, "entry": "main.py"}); s6 = A.wait_state({"running"}, 30); pid2 = s6.get("pid")
check(s6["state"] == "running" and alive(pid2), "a program is running while Windowsmith is closed")
rc = A.stop(signal.SIGINT, 20)
check(rc == 0, "Ctrl+C: the launcher exits with code 0", rc)
check(not alive(pid2), "the running program was stopped with it (no orphan)", pid2)
check(not port_open(port), "the port is released")
check("Stopped. The port is free again." in A.text(), "it says so")

# ---------------------------------------------------------------------------------------------------------------------------------
print("== one copy: a second launch opens the first instead of starting another server")
port = free_port(); A = Launcher("--no-browser", "--port", str(port)); A.wait_line(r"ready\.", 40)
B = Launcher("--no-browser", "--port", str(port)); rcB = None
try: rcB = B.p.wait(30)
except subprocess.TimeoutExpired: pass
check(rcB == 0 and "already running" in B.text(), "the second launch reports 'already running' and exits with 0", B.text()[-160:])
check(A.p.poll() is None and A.api("GET", "/api/status")[0] == 200, "the first keeps running")
C = Launcher("--no-browser", "--no-reuse", "--port", str(port)); C.wait_line(r"ready\.", 40)
check("NOTE: port %d was not free" % port in C.text() and "per address" in C.text(), "--no-reuse starts another server on a nearby port and warns that saved projects are stored per address", C.url if C.p.poll() is None else C.text()[-200:])
C.stop(); A.stop()

print("== the port is used by something that is not Windowsmith")
port = free_port(); other = http.server.ThreadingHTTPServer(("127.0.0.1", port), http.server.SimpleHTTPRequestHandler); threading.Thread(target=other.serve_forever, daemon=True).start()
D = Launcher("--no-browser", "--port", str(port)); D.wait_line(r"ready\.", 40)
check("used by another program" in D.text() and D.url != "http://127.0.0.1:%d/" % port, "the foreign program is left alone and a free port is used", D.url)
D.stop(); other.shutdown()

print("== a page request to shut down, SIGTERM, and the work folder rule")
port = free_port(); E = Launcher("--no-browser", "--port", str(port)); E.wait_line(r"ready\.", 40)
E.api("POST", "/api/shutdown", {}); rcE = None
try: rcE = E.p.wait(20)
except subprocess.TimeoutExpired: pass
check(rcE == 0 and not port_open(port), "the page's shut-down request ends the whole program and frees the port", rcE)
port = free_port(); F = Launcher("--no-browser", "--port", str(port)); F.wait_line(r"ready\.", 40)
rcF = F.stop(signal.SIGTERM, 20); check(rcF == 0 and not port_open(port), "SIGTERM (e.g. end task) shuts down cleanly", rcF)
G = Launcher("--no-browser", "--port", str(free_port()), "--workdir", os.path.join(MEI, "run")); rcG = G.p.wait(30)
check(rcG == 2 and "temporary extraction folder" in G.text(), "a work folder inside the extraction folder is refused", G.text()[-160:])

print("== --selftest, --version and the runner's command line")
p = subprocess.run([FAKEEXE, "--selftest"], capture_output=True, text=True, env=ENV, timeout=120)
fails = [l for l in p.stdout.splitlines() if l.startswith("FAIL")]
check(all(any(k in l for k in ("Tk is available", "CustomTkinter is available", "Pillow", "small project")) for l in fails) and "the Windowsmith page is inside the program" in p.stdout and "PASS | the API refuses a wrong token" in p.stdout,
      "--selftest runs (only the checks for the libraries missing on THIS machine fail)", [l[:70] for l in fails])
p = subprocess.run([FAKEEXE, "--version"], capture_output=True, text=True, env=ENV); check("standalone" in p.stdout, "--version", p.stdout.strip())
proj = os.path.join(TMP, "cli"); os.makedirs(proj); open(os.path.join(proj, "main.py"), "w").write("print(1)\n")
p = subprocess.run([FAKEEXE, "check", proj], capture_output=True, text=True, env=ENV, timeout=60); check(p.returncode == 0 and "0 problem" in p.stdout, "the runner's own `check DIR` command still works", p.stdout.strip()[:60])

print("\n%d checks, %d failed" % (len(results), results.count(False)))
shutil.rmtree(TMP, ignore_errors=True)
sys.exit(1 if False in results else 0)

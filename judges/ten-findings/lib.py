"""Judge's own bench: throwaway clones driven by either build through the command line."""
import sys, json, os, re, shutil, subprocess, sys, random, itertools
from pathlib import Path
H = Path(__file__).resolve().parent
T = Path("/home/user/lab/trials/verdict5")
SRC = {"main": H/"main/src", "build": H/"build/src"}
home = T/"home"; home.mkdir(parents=True, exist_ok=True)
(home/".gitconfig").write_text('[user]\n\tname = j\n\temail = j@example.invalid\n[init]\n\tdefaultBranch = main\n[protocol "file"]\n\tallow = always\n[core]\n\tautocrlf = false\n')
def env(b):
    src = SRC.get(b, b)
    shim = T/"shim"/re.sub(r"\W","_",str(b)); shim.mkdir(parents=True, exist_ok=True)
    f = shim/"tessr"
    if not f.exists():
        t = shim/f"t{os.getpid()}"; t.write_text(f'#!/bin/sh\nPYTHONPATH={src} exec /home/user/venv/bin/python3 -m tessr "$@"\n'); t.chmod(0o755); t.rename(f)
    return {"HOME": str(home), "PATH": f"{shim}:/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8", "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0", "PYTHONPATH": str(src), "TESSR_ENGINE_IDLE_SECONDS": "15", "GIT_EDITOR": "true"}
class R:
    def __init__(s, path, build="build"): s.p, s.b = Path(path), build
    def sh(s, cmd, ok=False, data=None):
        d = subprocess.run(cmd if isinstance(cmd, list) else ["bash","-c",cmd], cwd=s.p, env=env(s.b), capture_output=True, input=data, timeout=170)
        d.out, d.err = d.stdout.decode("utf-8","replace"), d.stderr.decode("utf-8","replace"); d.t = d.out + d.err; d.code = d.returncode
        if ok and d.code: raise RuntimeError(f"{cmd}: exit {d.code}\n{d.t}")
        return d
    def git(s, *a): return s.sh(["git", *a], True).out.strip()
    def t(s, *a, ok=False): return s.sh(["/home/user/venv/bin/python3","-m","tessr",*a], ok)
    def w(s, rel, text):
        f = s.p/rel; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(text if isinstance(text, bytes) else text.encode())
    def r(s, rel): return (s.p/rel).read_bytes()
    def commit(s, m="c"): s.git("add","-A"); s.git("commit","-q","--no-verify","--allow-empty","-m",m); return s.git("rev-parse","HEAD")
    def land(s, m="c"): c = s.commit(m); s.git("push","-q","origin","HEAD:main"); return c
    def check(s, *a):
        d = s.t("check","--json",*a)
        try: d.j = json.loads(d.out)
        except Exception: d.j = {"errors":[{"code":"REFUSED "+x,"location":"","message":d.t} for x in re.findall(r'E-[A-Z-]+', d.t)[:1]] , "raw": d.t}
        if "errors" not in d.j: d.j = {"errors":[{"code":"REFUSED "+str(d.j.get("code") or d.j.get("error",{}).get("code")),"location":str(d.j)[:300]}]}
        d.f = [(e["code"], e["location"]) for e in d.j["errors"]]
        return d
    def copy(s, name, build=None):
        q = s.p.parent/name; shutil.rmtree(q, ignore_errors=True); shutil.copytree(s.p, q, symlinks=True, ignore=shutil.ignore_patterns("engine*","*.sock"))
        return R(q, build or s.b)
def fresh(name, files, build="build", remote=True):
    root = T/f"{name}-{os.getpid()}"; import atexit; atexit.register(lambda: os.environ.get("KEEP") or shutil.rmtree(root, ignore_errors=True)); shutil.rmtree(root, ignore_errors=True); (root/"w").mkdir(parents=True)
    r = R(root/"w", build); r.git("init","-q")
    if remote:
        subprocess.run(["git","init","-q","--bare","-b","main",str(root/"o.git")], check=True, env=env(build)); r.git("remote","add","origin",str(root/"o.git"))
    for k, v in files.items(): r.w(k, v)
    r.commit("base")
    if remote: r.git("push","-q","origin","HEAD:main"); r.git("fetch","-q"); r.git("remote","set-head","origin","main")
    return r

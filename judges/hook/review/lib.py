"""Throwaway repositories judged in process: SRC names the source tree."""
import os, subprocess, sys, shutil, tempfile, re
from pathlib import Path
SRC = os.environ.get("SRC", "/home/user/lab/trials/review4/proto/src"); sys.path.insert(0, SRC)
T = "/home/user/lab/trials/review4"
from tessr.engine.service import Service
from tessr.foundation.errors import CATALOG
def conf(debt="", extra="", glob=True, remote="", adr=None, path="docs/adr", shape="", top="", schema=15, prefix="REC", policy=""):
    return f'''schema = {schema}
[project]
name = "x"
{"" if remote else 'default_branch = "main"'}
[allocator]
remote = "{remote}"
{policy}[registries.adr]
prefix = "{prefix}"
title = "D"
counter_start = 1
[registries.adr.storage]
kind = "directory"
path = "{path}"
{top}[registries.adr.document]
kind = "markdown"
[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{{label}}. "
{shape}''' + ('''[global]
files = ["docs/n1.md", "docs/n2.md"]
prefix = "TERM"
title = "Names"
[global.rows]
on = "table"
column = "Name"
''' if glob else "") + extra + (debt and "[citations]\n" + debt)
class Repo:
    def __init__(s, name, files, converge=True, remote=False):
        s.root = Path(tempfile.mkdtemp(prefix=name + "-", dir=T)); s.p = s.root / "r"; s.p.mkdir()
        s.env = {**os.environ, "HOME": str(s.root), "XDG_RUNTIME_DIR": str(s.root), "PYTHONPATH": SRC,
                 **{f"GIT_{w}_{k}": v for w in ("AUTHOR", "COMMITTER") for k, v in (("NAME", "a"), ("EMAIL", "a@b"))}}
        os.environ.update({k: s.env[k] for k in s.env})
        s.git("init", "-q", "-b", "main")
        if remote:
            subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(s.root / "o.git")], check=True); s.git("remote", "add", "origin", str(s.root / "o.git"))
        s.write(files); s.commit("0")
        if remote: s.git("push", "-q", "-u", "origin", "main")
        if converge:
            r = s.tessr("setup", "converge"); assert r.returncode == 0, r.stdout + r.stderr
            s.commit("1");
            if remote: s.git("push", "-q")
        s.stop()
    def stop(s): s.tessr("system", "engine", "stop")
    def git(s, *a, ok=True):
        r = subprocess.run(["git", *a], cwd=s.p, env=s.env, capture_output=True, text=True)
        if ok and r.returncode: raise RuntimeError(f"{a}: {r.stdout}{r.stderr}")
        return r.stdout.strip()
    def tessr(s, *a): return subprocess.run([sys.executable, "-m", "tessr", *a], cwd=s.p, env=s.env, capture_output=True, text=True)
    def write(s, files):
        for p, t in files.items():
            f = s.p / p
            if t is None: f.unlink()
            else: f.parent.mkdir(parents=True, exist_ok=True); f.write_text(t)
    def commit(s, m): s.git("add", "-A"); s.git("commit", "-q", "--no-verify", "--allow-empty", "-m", m)
    def stage(s, files): s.write(files); s.git("add", "-A")
    def check(s, tree="staged", changed=False, **k):
        if not hasattr(s, "svc"): s.svc = Service(s.p)
        s.svc.begin_operation(); return s.svc.check(tree, changed, None, **k)
    def close(s): s.stop(); shutil.rmtree(s.root, ignore_errors=True)
def key(e): return e["code"], e["location"], e["message"]
def show(r, note=""):
    """The three verdicts of what is staged."""
    h, f, c = r.check("HEAD"), r.check("staged"), r.check("staged", True)
    print("==", note)
    for n, o in (("HEAD", h), ("full", f), ("hook", c)):
        print(f"  {n}:", *(f"\n     {e['code']} {e['location']} | {e['message']}" for e in o["errors"]) or ["-"])
    return h, f, c

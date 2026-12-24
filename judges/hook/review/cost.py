"""cost.py <kind> <new|main src root>...: commits through the hook, the versions interleaved, median of n."""
import os, sys, subprocess, time, statistics, shutil
from pathlib import Path
kind, n = sys.argv[1], int(sys.argv[2]); roots = {"main": "/home/user/lab/trials/review4/build", "new": "/home/user/lab/trials/review4/proto"}
T = Path("/home/user/lab/trials/review4") / f"cost-{kind}"; shutil.rmtree(T, ignore_errors=True); T.mkdir(parents=True)
CONF = '''schema = 15
[project]
name = "b"
default_branch = "main"
[allocator]
remote = ""
[registries.adr]
prefix = "REC"
title = "D"
counter_start = 1
[registries.adr.storage]
kind = "directory"
path = "docs/adr"
[registries.adr.document]
kind = "markdown"
[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
'''
W = {}
for v, root in roots.items():
    home = T / v; (home / "bin").mkdir(parents=True); b = home / "bin/tessr"
    b.write_text(f'#!/bin/sh\nPYTHONPATH={root}/src exec {sys.executable} -m tessr "$@"\n'); b.chmod(0o755)
    env = {**os.environ, "PATH": f"{home}/bin:{os.environ['PATH']}", "HOME": str(home), "XDG_RUNTIME_DIR": str(home), **{f"GIT_{w}_{k}": x for w in ("AUTHOR", "COMMITTER") for k, x in (("NAME", "a"), ("EMAIL", "a@b"))}}
    env.pop("PYTHONPATH", None); W[v] = (home / "r", env)
def run(v, *a, ok=True):
    r = subprocess.run(a, cwd=W[v][0], env=W[v][1], capture_output=True, text=True)
    if ok and r.returncode: raise SystemExit(f"{v} {a}: {r.stdout}{r.stderr}")
    return r
def write(v, p, t): f = W[v][0] / p; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(t)
rec = lambda i, k=1: f"# REC-{k} — One\n\n## 1. First\n\nText {i}.\n\n## 2. Second\n\nMore.\n"
def start(v, files):
    W[v][0].mkdir(); 
    for p, t in files.items(): write(v, p, t)
    run(v, "git", "init", "-q", "-b", "main"); run(v, "git", "add", "-A"); run(v, "git", "commit", "-qm", "0")
    run(v, "tessr", "setup", "converge"); run(v, "git", "add", "-A"); run(v, "git", "commit", "-qm", "1", "--allow-empty"); run(v, "tessr", "setup", "hooks")
def time_(name, edit, k=n, merge=False):
    out = {v: [] for v in W}; codes = {v: set() for v in W}
    for i in range(k):
        for v in (W if i % 2 else reversed(list(W))):
            edit(v, i); 
            if not merge: run(v, "git", "add", "-A")
            t = time.perf_counter(); r = run(v, "git", "commit", "-qm", "x", ok=False); out[v].append(time.perf_counter() - t); codes[v].add(r.returncode)
            if r.returncode: run(v, "git", "commit", "-qm", "x", "--no-verify")
    print(f"{kind}: {name}: " + "; ".join(f"{v} median {statistics.median(x):.2f} s [{min(x):.2f}-{max(x):.2f}] exit {sorted(codes[v])}" for v, x in out.items()) + f"; n {k}", flush=True)
def merges(v, i):
    b = f"s{time.time_ns()}"; run(v, "git", "checkout", "-qb", b); write(v, "side.md", str(time.time_ns())); run(v, "git", "add", "-A"); run(v, "git", "commit", "-qm", "s", "--no-verify")
    run(v, "git", "checkout", "-q", "main"); write(v, "mine.md", str(time.time_ns())); run(v, "git", "add", "-A"); run(v, "git", "commit", "-qm", "m", "--no-verify"); run(v, "git", "merge", "-q", "--no-commit", "--no-ff", b)
readme = lambda v, i: write(v, "README.md", f"# R\n\n{time.time_ns()}\n")
if kind == "debt":
    F = {".tessera/registries.toml": CONF + "[citations]\ndebt = [" + ", ".join(f'"notes/d{i:03}.md"' for i in range(500)) + "]\n", "docs/adr/REC-1.md": rec(0), "README.md": "# R\n", **{f"notes/d{i:03}.md": f"# N\n\nSee REC-1.1 for it. And REC-9.\n" for i in range(500)}}
    for v in W: start(v, F)
    time_("warm", readme, 2); time_("readme", readme)
    time_("text of the cited section", lambda v, i: write(v, "docs/adr/REC-1.md", rec(time.time_ns())))
    time_("one debt file", lambda v, i: write(v, "notes/d003.md", f"# N\n\nSee REC-1.1 for it. And REC-9.\n\n{time.time_ns()}\n"))
    time_("a section added", lambda v, i: write(v, "docs/adr/REC-1.md", rec(9) + "".join(f"\n## {j+3}. S{j}\n\nx\n" for j in range(i + 1))))
    time_("cited section retitled", lambda v, i: write(v, "docs/adr/REC-1.md", rec(9).replace("First", f"F{i}")), 3)
    time_("a key", lambda v, i: write(v, ".tessera/registries.toml", F[".tessera/registries.toml"].replace('"D"', f'"D{i}"')), 3)
elif kind.startswith("old"):
    k = int(kind[3:])
    F = {".tessera/registries.toml": CONF, "README.md": "# R\n", "gone.md": "x", **{f"docs/adr/REC-{i}.md": rec(i, i) + f"\nSee REC-{max(1, i-1)}.1.\n" for i in range(1, k + 1)}}
    for v in W: start(v, F)
    time_("warm", readme, 2); time_(f"{k} entries, readme, no old finding", readme)
    for v in W: (W[v][0] / f"docs/adr/REC-{k}.md").unlink(); run(v, "git", "add", "-A"); run(v, "git", "commit", "-qm", "unbound", "--no-verify")
    time_(f"{k} entries, readme, one old E-ENTRY-UNBOUND", readme)
    time_(f"{k} entries, one entry edited, old finding", lambda v, i: write(v, "docs/adr/REC-1.md", rec(time.time_ns())))
    time_(f"{k} entries, merge commit, old finding", merges, 5, True)
else:   # this repository
    for v in W:
        subprocess.run(["git", "clone", "-q", "--no-local", "--branch", "main", "/home/user/lab/trials/verdict6/full.git", str(W[v][0])], check=True)
        run(v, "git", "fetch", "-q", "origin", "+refs/tessera/*:refs/tessera/*", ok=False); print(run(v, "tessr", "setup", "hooks", ok=False).stdout[-200:], run(v, "tessr", "check", ok=False).stdout[-300:])
    app = lambda p: (lambda v, i: (W[v][0] / p).open("a").write(f"\nx{time.time_ns()}\n"))
    time_("warm", app("README.md"), 3); time_("readme", app("README.md")); time_("an ADR's last section", app("docs/adr/ADR-007-citations-in-every-tracked-text-file.md") if (W["new"][0] / "docs/adr/ADR-007-citations-in-every-tracked-text-file.md").exists() else app("docs/user-guide/007-a-commit-refused.md"))
    time_("a code file", app("src/tessr/quantity.py") if (W["new"][0] / "src/tessr/quantity.py").exists() else app("tools/suite.py"))
    time_("merge commit", merges, 5, True)
    for v in W: write(v, "old.md", "See ADR-9999.\n"); run(v, "git", "add", "-A"); run(v, "git", "commit", "-qm", "old", "--no-verify")
    time_("readme over an old E-CITE-UNKNOWN", app("README.md"))
    for v in W: run(v, "git", "mv", "docs/user-guide/007-a-commit-refused.md", "docs/moved-out.md"); run(v, "git", "commit", "-qm", "old", "--no-verify")
    time_("readme over an old E-ENTRY-UNBOUND and dead links", app("README.md"))
    time_("a key", lambda v, i: write(v, ".tessera/registries.toml", (W[v][0] / ".tessera/registries.toml").read_text() + f"# {i}\n"), 3)
for v in W: run(v, "tessr", "system", "engine", "stop", ok=False)
shutil.rmtree(T, ignore_errors=True)

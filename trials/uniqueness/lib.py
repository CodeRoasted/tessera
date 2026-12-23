"""Throwaway worlds for the uniqueness trials: one bare remote, several clones, one build of tessr (its `src`), a git
wrapper that fails, delays or stops a chosen git command, and a kill switch at every write step of an engine.

A document carries a token, `tokNNN`, in its title: a number whose files show two tokens has two holders."""
from __future__ import annotations
import json, os, re, shutil, signal, subprocess, sys, time
from pathlib import Path

GIT = shutil.which("git")
CONFIG = '''schema = 15

[project]
name = "t"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
file_name = "{PREFIX}-{n:03}-{title}.md"

[registries.not]
prefix = "NOT"
title = "Notes"
counter_start = 1

[registries.not.storage]
kind = "directory"
path = "docs/not"
'''
ALLOC = '\n[allocator]\nremote = "%s"\n'

WRAPPER = r'''#!/bin/sh
# $TRIAL_FAULT/<clone>.git: "<mode> <word> <nth>"; absent, git runs untouched.
p="$TRIAL_FAULT/$TRIAL_CLONE.git"
[ -f "$p" ] || exec __GIT__ "$@"
read -r mode word nth < "$p"
hit=
for a in "$@"; do [ "$a" = "$word" ] && hit=1 && break; done
[ -n "$hit" ] || exec __GIT__ "$@"
echo x >> "$p.seen"
[ "$(wc -l < "$p.seen")" -eq "$nth" ] || exec __GIT__ "$@"
echo "$mode $word $nth" >> "$TRIAL_FAULT/fired"
case $mode in
  fail) echo "fatal: planned failure" >&2; exit 128;;              # git did nothing
  lost) __GIT__ "$@" >/dev/null 2>&1; echo "fatal: connection lost" >&2; exit 128;;  # git did it, its answer lost
  delay) sleep 0.4; exec __GIT__ "$@";;                             # late
  hold) i=0; while [ ! -f "$TRIAL_FAULT/go" ] && [ $i -lt 400 ]; do sleep 0.05; i=$((i+1)); done; exec __GIT__ "$@";;  # until told
  late) __GIT__ "$@"; s=$?; sleep 0.4; exit $s;;                    # done, its answer late
  stop) kill -9 $PPID; exit 137;;                                   # the engine dies before git acts
  stopafter) __GIT__ "$@" >/dev/null 2>&1; kill -9 $PPID; exit 137;; # the engine dies after git acted
esac
'''

# Engine side: every audited write (open for writing, rename, unlink, mkdir, a process started) is a step. With
# $TRIAL_FAULT/<clone>.kill holding N, the engine is killed by SIGKILL just before its Nth step after the file appears.
SITE = r'''
import sys, os
_a = sys.orig_argv
if "tessr.engine.engine" in _a and os.environ.get("TRIAL_FAULT"):
    import signal, threading
    _p = os.path.join(os.environ["TRIAL_FAULT"], os.environ.get("TRIAL_CLONE", "") + ".kill")
    _n = [0]; _busy = threading.local()
    _SKIP = ("engine.log", "engine.json", "engine.lock")
    def _hook(event, args):
        if event == "open":
            f = args[2]
            if not isinstance(f, int) or not f & (os.O_WRONLY | os.O_RDWR | os.O_CREAT): return
            what = str(args[0])
        elif event in ("os.rename", "os.remove", "os.mkdir", "os.link", "os.symlink", "os.truncate"): what = str(args[0])
        elif event == "subprocess.Popen": what = "git " + " ".join(str(x) for x in list(args[1])[3:7])
        else: return
        if getattr(_busy, "on", False) or what == "/dev/null" or what.startswith(os.environ["TRIAL_FAULT"]) or "__pycache__" in what: return
        _busy.on = True
        try:
            if os.path.exists(_p):
                _n[0] += 1
                fd = os.open(_p + ".steps", os.O_WRONLY | os.O_CREAT | os.O_APPEND)
                os.write(fd, (f"{_n[0]} {event} {what}"[:300].replace("\n", " ") + "\n").encode()); os.close(fd)
                with open(_p) as h: at = int(h.read() or 0)
                if at and _n[0] == at: os.kill(os.getpid(), signal.SIGKILL)
        finally: _busy.on = False
    sys.addaudithook(_hook)
'''
TOK = re.compile(r"tok\d+")


class R:
    def __init__(self, argv, rc, out, err): self.argv, self.rc, self.out, self.err = argv, rc, out, err
    def __repr__(self): return f"$ tessr {' '.join(self.argv)}\n[{self.rc}] {self.out}{self.err}"
    @property
    def nexts(self): return [l.strip()[6:] for l in (self.out + self.err).splitlines() if l.strip().startswith("next: ")]


class World:
    def __init__(self, root: Path, src: Path, clones=("a", "b"), config=CONFIG, remote="origin", files=None, converge=True, plant=""):
        self.root, self.src = Path(root), Path(src)
        shutil.rmtree(root, ignore_errors=True)
        for d in ("home", "bin", "site", "fault"): (self.root / d).mkdir(parents=True)
        (self.root / "home/.gitconfig").write_text("[user]\n\tname = T\n\temail = t@example.invalid\n[init]\n\tdefaultBranch = main\n"
            "[advice]\n\tdetachedHead = false\n[gc]\n\tauto = 0\n[core]\n\tfsync = none\n")
        self._exe("git", WRAPPER.replace("__GIT__", GIT)); self._exe("tessr", f'#!/bin/sh\nexec {sys.executable} -m tessr "$@"\n')
        (self.root / "site/sitecustomize.py").write_text(SITE + plant)
        self.base = {"HOME": str(self.root / "home"), "GIT_CONFIG_GLOBAL": str(self.root / "home/.gitconfig"), "GIT_CONFIG_NOSYSTEM": "1",
            "PATH": f"{self.root}/bin:/usr/bin:/bin", "PYTHONPATH": f"{self.root}/site:{self.src}", "TESSR_ENGINE_IDLE_SECONDS": "30",
            "XDG_CACHE_HOME": str(self.root / "home/.cache"), "LANG": "C.UTF-8", "PYTHONUTF8": "1", "TRIAL_FAULT": str(self.root / "fault"),
            "TESSR_MINT_RETRY_SECONDS": "3"}
        self.names, self.log, self.tok, self.remote = [], [], 0, self.root / "r.git"
        self.git(self.root, "init", "-q", "--bare", "r.git")
        seed = self.root / "seed"; self.git(self.root, "init", "-q", "seed")
        (seed / ".tessera").mkdir()
        (seed / ".tessera/registries.toml").write_text((config + ALLOC % remote) if remote else config.replace('schema = 15\n', 'schema = 15\ndefault_branch = "main"\n', 1) + ALLOC % "")
        for p, t in (files or {}).items():
            (seed / p).parent.mkdir(parents=True, exist_ok=True); (seed / p).write_text(t)
        self.git(seed, "add", "-A"); self.git(seed, "commit", "-qm", "configuration"); self.git(seed, "push", "-q", str(self.remote), "main")
        for c in clones: self.clone(c)
        if converge and clones: self.converge(clones[0])

    @classmethod
    def copy(cls, made: "World", root: Path):
        """`made`, its engines stopped, copied to `root`: each clone draws a clone id of its own (another inode)."""
        w = cls.__new__(cls); shutil.rmtree(root, ignore_errors=True); shutil.copytree(made.root, root, symlinks=True)
        w.__dict__.update({**made.__dict__, "root": Path(root), "remote": Path(root) / "r.git", "log": list(made.log), "names": list(made.names)})
        w.base = {k: v.replace(str(made.root), str(root)) for k, v in made.base.items()}
        for n in w.names:
            w.git(n, "remote", "set-url", "origin", str(w.remote), check=False)
            for f in ("engine.json", "engine.lock"): (w.root / n / ".git/tessera" / f).unlink(missing_ok=True)
        return w

    def _exe(self, n, t): p = self.root / "bin" / n; p.write_text(t); p.chmod(0o755)
    def clone(self, name, url=None): self.git(self.root, "clone", "-q", str(url or self.remote), name); self.names.append(name); return self.root / name
    def env(self, clone): return {**self.base, "TRIAL_CLONE": clone}

    def git(self, cwd, *a, check=True):
        cwd = self.root / cwd
        p = subprocess.run([GIT, *a], cwd=cwd, env=self.base, capture_output=True, text=True)
        if hasattr(self, "log"): self.log.append(f"[{cwd.name}] $ git {' '.join(a)}" + (f"  -> {p.returncode} {p.stderr.strip()[:200]}" if p.returncode else ""))
        if check and p.returncode: raise RuntimeError(f"git {a} in {cwd}: {p.stderr}")
        return p.stdout.strip()

    def popen(self, clone, *a):
        return subprocess.Popen([sys.executable, "-m", "tessr", *a], cwd=self.root / clone, env=self.env(clone), stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    def end(self, clone, a, p):
        try: out, err = p.communicate(timeout=90)
        except subprocess.TimeoutExpired: p.kill(); out, err = p.communicate(); err += "\nTRIAL TIMEOUT"
        r = R(a, p.returncode, out, err); self.log.append(f"[{clone}] {r!r}"); return r
    def t(self, clone, *a): return self.end(clone, a, self.popen(clone, *a))
    def sh(self, clone, line):
        """A printed `next:` line, run as printed by a shell in the clone."""
        p = subprocess.run(["sh", "-c", line], cwd=self.root / clone, env=self.env(clone), capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=90)
        r = R(["(sh)", line], p.returncode, p.stdout, p.stderr); self.log.append(f"[{clone}] {r!r}"); return r

    def converge(self, clone):
        r = self.t(clone, "setup", "converge")
        if "E-ALLOC-ABSENT" in r.err:  # the second branch asks for a person's word: given here by the option that types it
            keys = re.findall(r"^\[registries\.([a-z0-9-]+)\]", (self.root / clone / ".tessera/registries.toml").read_text(), re.M)
            r = self.t(clone, "setup", "converge", *(x for k in keys for x in ("--new-ledger", k)))
        return r
    def title(self): self.tok += 1; return f"tok{self.tok:03}"
    def fault(self, clone, mode, word, nth=1):
        p = self.root / "fault" / f"{clone}.git"; (self.root / "fault" / f"{clone}.git.seen").unlink(missing_ok=True); p.write_text(f"{mode} {word} {nth}\n")
    def kill_at(self, clone, n): (self.root / "fault" / f"{clone}.kill").write_text(str(n))
    def steps(self, clone):
        p = self.root / "fault" / f"{clone}.kill.steps"; return p.read_text().splitlines() if p.exists() else []
    def unfault(self, clone):
        for p in (self.root / "fault").glob(f"{clone}.*"): p.unlink()

    # -- what is true, read by git alone ----------------------------------------------------------------------------
    def ledger(self, key, repo=None):
        """(counter, {number: (state, locator)}) at the head on the remote, read by git alone; None with no ledger."""
        repo = repo or self.remote; ref = f"refs/tessera/alloc/{key}"
        if not self.git(repo, "for-each-ref", ref): return None
        return self.git(repo, "rev-parse", ref), self.git(repo, "show", f"{ref}:")
    def holders(self, extra=()):
        """{number id: {token: places}}, over every worktree and every branch of every clone and of the remote."""
        out = {}
        def see(path, text, place):
            m = re.match(r"(DEC|NOT)-0*(\d+)(?:[-.]|$)", path.rsplit("/", 1)[-1])
            toks = TOK.findall(text.split("\n", 1)[0])
            if m and toks: out.setdefault(f"{m[1]}-{int(m[2])}", {}).setdefault(toks[0], set()).add(place)
        for n in self.names:
            for f in (self.root / n / "docs").rglob("*.md"):
                if f.is_file(): see(str(f), f.read_text(), f"{n}:worktree")
        for n in [*self.names, "r.git"]:
            for br in self.git(n, "for-each-ref", "--format=%(refname)", "refs/heads").splitlines():
                for path in self.git(n, "ls-tree", "-r", "--name-only", br, "docs").splitlines():
                    if path.endswith(".md"): see(path, self.git(n, "show", f"{br}:{path}"), f"{n}:{br[11:]}")
        return out
    def twice(self): return {k: v for k, v in self.holders().items() if len(v) > 1}
    def close(self):
        for n in self.names: subprocess.run([sys.executable, "-m", "tessr", "system", "engine", "stop"], cwd=self.root / n, env=self.env(n), capture_output=True, timeout=60)

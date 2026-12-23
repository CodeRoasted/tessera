"""Throwaway worlds for the uniqueness search: a bare remote, several clones, one build of tessr (its `src`), and
- a journal the remote itself writes (a git hook): every value any ref ever had, in order, beside each command's begin and end;
- a git wrapper that fails, delays, stops or gates a chosen git command, and a kill switch at each write of an engine;
- a terminal on which a person answers the questions, truthfully unless a trial says otherwise.
Nothing here reads the product's code or trusts its answers: truth.py judges from git objects and from what was printed."""
from __future__ import annotations
import errno, os, pty, re, select, shutil, signal, subprocess, sys, termios, time
from pathlib import Path

GIT = shutil.which("git", path="/usr/bin:/bin:/usr/local/bin")
KEYS = {"dec": "DEC", "not": "NOT", "wip": "WIP", "lexicon": "TERM"}
KEY_OF = {v: k for k, v in KEYS.items()}
WIP_HEAD, LEX_HEAD = "| Work | Note |\n|---|---|\n", "| Name | Aliases | Meaning |\n|---|---|---|\n"
REG = {"dec": '''
[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1
[registries.dec.storage]
kind = "directory"
path = "docs/dec"
file_name = "{PREFIX}-{n:03}-{title}.md"
''', "not": '''
[registries.not]
prefix = "NOT"
title = "Notes"
counter_start = 1
[registries.not.storage]
kind = "directory"
path = "docs/not"
''', "wip": '''
[registries.wip]
prefix = "WIP"
title = "Work"
counter_start = 1
[registries.wip.storage]
kind = "file"
path = "docs/wip.md"
[registries.wip.rows]
on = "table"
column = "Work"
key = "text"
''', "lexicon": '''
[global]
key = "lexicon"
prefix = "TERM"
title = "Lexicon"
files = ["docs/lexicon.md"]
[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
'''}

def config(keys, remote="origin"):
    head = 'schema = 15\n\n[project]\nname = "t"\n' + ("" if remote else 'default_branch = "main"\n')
    return head + f'\n[allocator]\nremote = "{remote or ""}"\n' + "".join(REG[k] for k in keys)

WRAPPER = r'''#!/bin/sh
# $TRIAL_FAULT/<clone>.git: "<mode> <word> <nth>"; absent, git runs untouched.
[ -f "$TRIAL_FAULT/plant" ] && . "$TRIAL_FAULT/plant"
p="$TRIAL_FAULT/$TRIAL_CLONE.git"
[ -f "$p" ] || exec __GIT__ "$@"
read -r mode word nth < "$p"
if [ "$mode" = gate ]; then
  w=
  for a in "$@"; do case $a in push|fetch) w=$a; break;; esac; done
  [ -n "$w" ] || exec __GIT__ "$@"
  g="$TRIAL_FAULT/at.$TRIAL_CLONE.$$"; mkfifo "$g.fifo"; echo "$w" > "$g.tmp"; mv "$g.tmp" "$g.before"
  read -r act < "$g.fifo"
  case $act in fail) echo "fatal: planned failure" >&2; exit 128;; stop) kill -9 $PPID; exit 137;; esac
  __GIT__ "$@" > "$g.out" 2> "$g.err"; s=$?
  echo "$w" > "$g.tmp"; mv "$g.tmp" "$g.after"; read -r act < "$g.fifo"
  case $act in lost) echo "fatal: connection lost" >&2; exit 128;; stop) kill -9 $PPID; exit 137;; esac
  cat "$g.err" >&2; cat "$g.out"; exit $s
fi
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
  late) __GIT__ "$@"; s=$?; sleep 0.4; exit $s;;                    # done, its answer late
  stop) kill -9 $PPID; exit 137;;                                   # the engine dies before git acts
  stopafter) __GIT__ "$@" >/dev/null 2>&1; kill -9 $PPID; exit 137;; # the engine dies after git acted
esac
'''
HOOK = '''#!/bin/sh
[ "$1" = committed ] || exit 0
while read -r old new ref; do echo "ref __REPO__ $new $ref"; done >> "__JOURNAL__"
'''
# Engine side: every audited write (open for writing, rename, unlink, mkdir, a process started) is a step. With
# $TRIAL_FAULT/<clone>.kill holding N, the engine is killed by SIGKILL just before its Nth step after the file appears; holding
# `/word word`, before the first step that holds each word.
SITE = r'''
import sys, os
_a = sys.orig_argv
if any("tessr" in x and "engine" in x for x in _a) and os.environ.get("TRIAL_FAULT"):
    import signal, threading
    _p = os.path.join(os.environ["TRIAL_FAULT"], os.environ.get("TRIAL_CLONE", "") + ".kill")
    _n = [0]; _busy = threading.local()
    def _hook(event, args):
        if event == "open":
            f = args[2]
            if not isinstance(f, int) or not f & (os.O_WRONLY | os.O_RDWR | os.O_CREAT): return
            what = str(args[0])
        elif event in ("os.rename", "os.remove", "os.mkdir", "os.link", "os.symlink", "os.truncate"): what = str(args[0])
        elif event == "subprocess.Popen": what = "git " + " ".join(str(x) for x in list(args[1])[1:9])
        else: return
        if getattr(_busy, "on", False) or what == "/dev/null" or what.startswith(os.environ["TRIAL_FAULT"]) or "__pycache__" in what: return
        _busy.on = True
        try:
            if os.path.exists(_p):
                _n[0] += 1
                fd = os.open(_p + ".steps", os.O_WRONLY | os.O_CREAT | os.O_APPEND)
                os.write(fd, (f"{_n[0]} {event} {what}"[:300].replace("\n", " ") + "\n").encode()); os.close(fd)
                with open(_p) as h: at = h.read().strip() or "0"
                if at == str(_n[0]) or at[0] == "/" and all(x in event + " " + what for x in at[1:].split(" ")): os.kill(os.getpid(), signal.SIGKILL)
        finally: _busy.on = False
    sys.addaudithook(_hook)
'''
TOK = re.compile(r"tok\d+")
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
MINTED = re.compile(r"^((?:DEC|NOT|WIP|TERM)-\d+)\t(\S+)", re.M)
ADOPTED = re.compile(r"^adopted ((?:DEC|NOT|WIP|TERM)-\d+)\t(\S+)", re.M)
SYNCED = re.compile(r"^granted (?:adopt )?(\S+)(?:\t\S+)? -> ((?:DEC|NOT|WIP|TERM)-\d+)[ \t]*(\S*)", re.M)
BOUND = re.compile(r'^bound "([^"]+)" to (TERM-\d+)', re.M)
NUMBERED = re.compile(r"(DEC|NOT)-0*(\d+)(?:[-.]|$)")
def slug(t): return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


class R:
    def __init__(self, argv, rc, out, err, asked=()): self.argv, self.rc, self.out, self.err, self.asked = tuple(argv), rc, out, err, list(asked)
    def __repr__(self): return f"$ tessr {' '.join(self.argv)}\n[{self.rc}] {self.out}{self.err}"
    @property
    def nexts(self): return [l.strip()[6:] for l in (self.out + "\n" + self.err).splitlines() if l.strip().startswith("next: ")]
    @property
    def code(self):
        m = re.search(r"error\[(E-[A-Z-]+)\]", self.err + self.out); return m[1] if m else ""


class World:
    def __init__(self, root, src, clones=("a", "b"), keys=("dec", "not"), local=False, files=None, start=True, plant=""):
        self.root, self.src, self.keys, self.local = Path(root), Path(src).resolve(), tuple(keys), local
        shutil.rmtree(root, ignore_errors=True)
        for d in ("home", "bin", "site", "fault"): (self.root / d).mkdir(parents=True)
        (self.root / "home/.gitconfig").write_text("[user]\n\tname = T\n\temail = t@example.invalid\n[init]\n\tdefaultBranch = main\n"
            "[advice]\n\tdetachedHead = false\n[gc]\n\tauto = 0\n[core]\n\tfsync = none\n[receive]\n\tautogc = false\n[protocol \"file\"]\n\tallow = always\n")
        self._exe("git", WRAPPER.replace("__GIT__", GIT)); self._exe("tessr", f'#!/bin/sh\nexec {sys.executable} -m tessr "$@"\n')
        (self.root / "site/sitecustomize.py").write_text(SITE); self.plant = plant
        self.base = {"HOME": str(self.root / "home"), "GIT_CONFIG_GLOBAL": str(self.root / "home/.gitconfig"), "GIT_CONFIG_NOSYSTEM": "1",
            "PATH": f"{self.root}/bin:/usr/bin:/bin", "PYTHONPATH": f"{self.root}/site:{self.src}", "TESSR_ENGINE_IDLE_SECONDS": "60",
            "XDG_CACHE_HOME": str(self.root / "home/.cache"), "LANG": "C.UTF-8", "PYTHONUTF8": "1", "TRIAL_FAULT": str(self.root / "fault"),
            "TESSR_MINT_RETRY_SECONDS": "3", "NO_COLOR": "1", "TERM": "dumb", "GIT_TERMINAL_PROMPT": "0"}
        self._reset(); (self.root / "journal").touch()
        self.git(self.root, "init", "-q", "--bare", "r.git"); self.hook("r.git")
        seed = self.root / "seed"; self.git(self.root, "init", "-q", "seed"); (seed / ".tessera").mkdir()
        (seed / ".tessera/registries.toml").write_text(config(keys, None if local else "origin"))
        files = {**({"docs/wip.md": WIP_HEAD} if "wip" in keys else {}), **({"docs/lexicon.md": LEX_HEAD} if "lexicon" in keys else {}), **(files or {})}
        for p, t in files.items(): (seed / p).parent.mkdir(parents=True, exist_ok=True); (seed / p).write_text(t)
        self.git(seed, "add", "-A"); self.git(seed, "commit", "-qm", "configuration"); self.git(seed, "push", "-q", str(self.root / "r.git"), "main")
        for c in clones: self.clone(c)
        if start and clones:
            self.note("setup"); self.start(clones[0]); self.git(clones[0], "add", "-A")
            if self.git(clones[0], "status", "--porcelain"): self.git(clones[0], "commit", "-qm", "converged", "--no-verify"); self.git(clones[0], "push", "-q", "origin", "main")
            for c in clones[1:]: self.git(c, "pull", "-q", "--ff-only"); self.run(c, "status")
            self.note("ready")
        if plant: self.set_plant(plant)

    def _reset(self):
        self.names, self.log, self.tok = [], [], 0
        self.reports, self.commands, self.seen, self.vanished, self.stuck, self.flags, self.facts = [], [], [], [], [], set(), {}
        self.excluded, self.reused, self.limits, self.hits = set(), {}, [], []
    @classmethod
    def copy(cls, made, root):
        """`made`, its engines stopped, copied to `root`: each clone draws a clone id of its own (another inode)."""
        import copy
        w = cls.__new__(cls); shutil.rmtree(root, ignore_errors=True); shutil.copytree(made.root, root, symlinks=True)
        for k, v in made.__dict__.items(): setattr(w, k, copy.deepcopy(v) if isinstance(v, (list, dict, set)) else v)
        w.root = Path(root); w.base = {k: v.replace(str(made.root), str(root)) for k, v in made.base.items()}
        w.hook("r.git"); hooks = [n for n in w.names if (w.root / n / ".git/hooks/reference-transaction").exists()]
        for n in w.names:
            w.git(n, "remote", "set-url", "origin", str(w.root / "r.git"), check=False)
            if n in hooks: w.hook(n)
            for f in ("engine.json", "engine.lock"): (w.root / n / ".git/tessera" / f).unlink(missing_ok=True)
        return w
    def set_plant(self, name): (self.root / "fault/plant").write_text(PLANTS[name][1].replace("__GIT__", GIT)) if name else None
    def hook(self, repo):
        """The repository writes each value its refs take into the journal, whoever pushes."""
        d = self.root / repo; d = d if repo.endswith(".git") else d / ".git"; (d / "hooks").mkdir(exist_ok=True); p = d / "hooks/reference-transaction"
        p.write_text(HOOK.replace("__REPO__", repo).replace("__JOURNAL__", str(self.root / "journal"))); p.chmod(0o755)
        for l in self.git(repo, "for-each-ref", "--format=%(objectname) %(refname)").splitlines(): self.note("ref", repo, *l.split(" "))
    def note(self, *words):
        with open(self.root / "journal", "a") as f: f.write(" ".join(str(x).replace("\n", " ") for x in words) + "\n")
    def _exe(self, n, t): p = self.root / "bin" / n; p.write_text(t); p.chmod(0o755)
    def clone(self, name, url=None, *opts):
        self.git(self.root, "clone", "-q", *opts, str(url or self.root / "r.git"), name); self.names.append(name)
        if self.local: self.hook(name)
        return self.root / name
    def env(self, clone): return {**self.base, "TRIAL_CLONE": clone}
    def git(self, cwd, *a, check=True, inp=None):
        cwd = self.root / cwd
        p = subprocess.run([GIT, *a], cwd=cwd, env=self.base, capture_output=True, text=True, input=inp)
        if a[0] not in ("for-each-ref", "show", "ls-tree", "rev-parse", "rev-list", "cat-file", "log", "status", "branch"):
            self.log.append(f"[{cwd.name}] $ git {' '.join(a)}" + (f"  -> {p.returncode} {p.stderr.strip()[:200]}" if p.returncode else ""))
        if check and p.returncode: raise RuntimeError(f"git {a} in {cwd}: {p.stderr}")
        return p.stdout.strip()

    # -- one command of the product, its report and what the clone then saw --------------------------------------------
    def begin(self, clone, a):
        i = len(self.commands); self.commands.append(dict(i=i, clone=clone, argv=a, tokens=self.texts(clone), pids=self.pids(clone))); self.note("begin", i, clone); return i
    def popen(self, clone, a):
        return subprocess.Popen([sys.executable, "-m", "tessr", *a], cwd=self.root / clone, env=self.env(clone), stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    def end(self, i, p, timeout=90):
        try: out, err = p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired: p.kill(); out, err = p.communicate(); err += "\nTRIAL TIMEOUT"
        return self.ended(i, R(self.commands[i]["argv"], p.returncode, out, err))
    def ended(self, i, r):
        cmd = self.commands[i]; c = cmd["clone"]; self.note("end", i, r.rc); cmd["rc"], cmd["code"] = r.rc, r.code
        self.log.append(f"[{c}] {r!r}"); self.collect(i, r); self.saw(c)
        gone = {t for t in cmd["tokens"] - self.texts(c)}
        if gone: self.vanished.append((i, sorted(gone)))
        return r
    def run(self, clone, *a): i = self.begin(clone, a); return self.end(i, self.popen(clone, a))
    def sh(self, clone, line):
        """A printed line, run as printed by a shell in the clone."""
        i = self.begin(clone, ("(printed)", line))
        try: p = subprocess.run(["sh", "-c", line], cwd=self.root / clone, env=self.env(clone), capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=90)
        except subprocess.TimeoutExpired: return self.ended(i, R(("(printed)", line), 124, "", "TRIAL TIMEOUT"))
        return self.ended(i, R(("(printed)", line), p.returncode, p.stdout, p.stderr))
    def word(self, clone, *a, answer=None):
        """The command at a terminal. `answer(question)` says what the person types; None: the owner's true answer."""
        i = self.begin(clone, a); m, s = pty.openpty(); t = termios.tcgetattr(s); t[3] &= ~termios.ECHO; termios.tcsetattr(s, termios.TCSANOW, t)
        p = subprocess.Popen([sys.executable, "-m", "tessr", *a], cwd=self.root / clone, env=self.env(clone), stdin=s, stderr=s, stdout=subprocess.PIPE, start_new_session=True)
        os.close(s); out, err, at, asked, end, open_ = b"", b"", 0, [], time.time() + 90, {m, p.stdout.fileno()}
        while open_ and time.time() < end:
            for fd in select.select(list(open_), [], [], 1)[0]:
                try: got = os.read(fd, 65536)
                except OSError as e:
                    if e.errno != errno.EIO: raise
                    got = b""
                if not got: open_.discard(fd); continue
                if fd == m: err += got
                else: out += got
            text = ANSI.sub("", err.decode("utf-8", "replace"))
            if "[y/N]" in text[at:]:
                q = text[at:].split("[y/N]")[0].strip().splitlines()[-1]; at = text.rindex("[y/N]") + 5; asked.append(q)
                say = (self.owner(clone, q) if answer is None else answer(q) if callable(answer) else answer)
                if say == "y": self.note("word", i, *re.findall(r"[a-z0-9-]+", re.search(r"ledgers? of ([a-z0-9, -]+)", q)[1].split(" which")[0]) if re.search(r"ledgers? of ([a-z0-9, -]+)", q) else ["?"])
                self.log.append(f"[{clone}] asked: {q} [y/N] -> {say}"); os.write(m, (say + "\n").encode())
        if p.poll() is None and time.time() >= end: os.killpg(p.pid, signal.SIGKILL)
        p.wait(); os.close(m); p.stdout.close()
        return self.ended(i, R(a, p.returncode, out.decode("utf-8", "replace"), ANSI.sub("", err.decode("utf-8", "replace")).replace("\r\n", "\n"), asked))
    def owner(self, clone, q):
        """What the owner of the numbers, who knows everything that was granted, answers to a question."""
        import truth
        m = re.search(r"ledgers? of ([a-z0-9, -]+)", q); keys = [k for k in KEYS if m and re.search(rf"\b{k}\b", m[1])]; t = truth.read(self)
        if "no longer holds" in q:
            return "y" if not self.facts.get("fork") and all(t.best(clone, k) >= t.greatest(k) for k in keys) else "n"
        if self.facts.get("fork"): return "n"
        return "y" if self.facts.get("restart") or all(t.greatest(k) <= t.record_at(10**9, KEYS[k], clone if self.local else "r.git") for k in keys) else "n"
    def start(self, clone):
        """The first ledgers, on the word of a person at a terminal; a build that asks nothing starts them all the same."""
        r = self.word(clone, "setup", "converge", answer="y")
        if r.rc: raise RuntimeError(f"no first ledger: {r!r}")
        return r

    # -- what was reported, kept as (number, document) -----------------------------------------------------------------
    def collect(self, i, r):
        cmd = self.commands[i]; c, a = cmd["clone"], cmd["argv"]
        if r.rc: return
        def add(gid, doc, pid=None): self.reports.append(dict(id=gid, doc=doc, clone=c, i=i, pid=pid))
        if a[0] == "mint" and "--plan" not in a:
            titles = [a[2]] + [a[k + 1] for k, x in enumerate(a) if x == "--also"]
            for (gid, path), title in zip(MINTED.findall(r.out), titles): add(gid, title)
        for gid, path in ADOPTED.findall(r.out): add(gid, self.doc_at(c, path))
        for src, gid, path in SYNCED.findall(r.out):
            pid = src if "-draft-" in src else cmd["pids"].get(src); add(gid, self.doc_at(c, src if "#" in src else path or src), pid)
        for name, gid in BOUND.findall(r.out): add(gid, name, cmd["pids"].get("docs/lexicon.md#" + slug(name)))
    def doc_at(self, c, path):
        if "#" in path: return path.split("#", 1)[1]
        p = self.root / c / path; m = TOK.search(p.read_text().split("\n")[0]) if p.is_file() else None
        return m[0] if m else path
    def texts(self, c):
        return {t for f in (self.root / c / "docs").rglob("*.md") if f.is_file() for t in TOK.findall(f.read_text(errors="replace"))} if (self.root / c / "docs").exists() else set()
    def pids(self, c):
        p = self.root / c / ".tessera/moves"
        return {l.split("\t")[2]: l.split("\t")[1] for l in p.read_text().splitlines() if l.startswith("draft\t") and l.count("\t") > 1} if p.exists() else {}
    def saw(self, c):
        """The ledger heads this clone's refs hold once a command of the product ran: what the clone saw."""
        for l in self.git(c, "for-each-ref", "--format=%(objectname) %(refname)", "refs/tessera/fetched", "refs/tessera/alloc", check=False).splitlines():
            sha, ref = l.split(" "); s = (c, ref.rsplit("/", 1)[1], sha)
            if s not in {x[:3] for x in self.seen}: self.seen.append((*s, len(self.commands) - 1))
    def forget(self, c): self.seen = [s for s in self.seen if s[0] != c]

    # -- what people and hosts do ---------------------------------------------------------------------------------------
    def title(self): self.tok += 1; return f"tok{self.tok:03}"
    def mint(self, c, key="dec", title=None, *o): return self.run(c, "mint", key, title or self.title(), *o)
    def head(self, key, repo="r.git"): return self.git(repo, "for-each-ref", "--format=%(objectname)", f"refs/tessera/alloc/{key}")
    def act(self, name, *w): self.note("act", name, *w); self.log.append(f"# {name} {' '.join(map(str, w))}")
    def rewind(self, key, sha, repo="r.git"): self.act("rewind", key, sha[:12]); self.git(repo, "update-ref", f"refs/tessera/alloc/{key}", sha)
    def delete(self, key, repo="r.git"): self.act("delete", key); self.git(repo, "update-ref", "-d", f"refs/tessera/alloc/{key}")
    def limit(self, why):
        """What the contract says can happen; `OPEN:` where it can and no sentence says so: a finding on the text, not on the build."""
        self.limits.append(why); self.log.append(f"# stated limit: {why}")
    def file(self, c, path, title, body=""):
        p = self.root / c / path; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(f"# {title}\n{body}"); return path
    def hand(self, c, key, n, title=None):
        """A numbered file written by hand, no number asked."""
        t = title or self.title(); return self.file(c, f"docs/dec/DEC-{n:03}-{t}.md" if key == "dec" else f"docs/not/NOT-{n}.md", t if key == "not" else f"DEC-{n} — {t}")
    def commit(self, c, m="work"): self.git(c, "add", "-A"); self.git(c, "commit", "-qm", m, "--no-verify", check=False)
    def land(self, c, m="work"):
        """Commit, take main in, push to main past every gate. False where git stops the merge."""
        self.commit(c, m)
        for _ in range(3):
            self.git(c, "fetch", "-q", "origin", "main", check=False); self.git(c, "merge", "-q", "--no-edit", "FETCH_HEAD", check=False)
            if (self.root / c / ".git/MERGE_HEAD").exists(): self.git(c, "merge", "--abort"); return False
            if "drafting" in (self.root / c / ".tessera/moves").read_text() if (self.root / c / ".tessera/moves").exists() else False: return False
            self.git(c, "push", "-q", "origin", "HEAD:refs/heads/main", check=False)
            if self.git(c, "rev-parse", "HEAD") == self.git("r.git", "rev-parse", "main"): return True
        return False
    def push(self, c): self.git(c, "push", "-q", "-f", "origin", "HEAD", check=False)
    def pull(self, c): self.git(c, "fetch", "-q", "origin", check=False); self.git(c, "merge", "-q", "--no-edit", "origin/main", check=False)
    def drafting(self, c, branch): self.git(c, "switch", "-qc", branch); return self.run(c, "draft", "start")
    def validate(self, c, answer=None, commit=True):
        """What a person does: commit, read the plan, apply its digest at a terminal, commit what it wrote."""
        self.commit(c, "draft"); r = self.run(c, "draft", "stop", "--plan"); d = re.search(r"^digest (\w+)", r.out, re.M)
        if d: r = self.word(c, "draft", "stop", "--digest", d[1], answer=answer)
        if commit and not r.rc: self.commit(c, "validated")
        return r
    def button(self, c, typed, *a):
        """A red button: its plan, then its apply with the key typed and the plan's digest."""
        r = self.run(c, *a, "--plan"); d = re.findall(r"^digest (\w+)", r.out, re.M)
        return self.run(c, *a, "--confirm", typed, "--digest", d[-1]) if d and not r.rc else r
    def undeclare(self, c, key):
        p = self.root / c / ".tessera/registries.toml"; self.facts.setdefault("config", p.read_text())
        p.write_text(config([k for k in self.keys if k != key])); shutil.rmtree(self.root / c / "docs" / key, ignore_errors=True); return self.land(c, f"withdraw {key}")
    def redeclare(self, c):
        p = self.root / c / ".tessera/registries.toml"; p.parent.mkdir(exist_ok=True); p.write_text(self.facts["config"]); return self.land(c, "declare again")
    def purge(self, c, key="dec"): self.undeclare(c, key); return self.button(c, key, "ledger", "purge", key)
    def clear(self, c):
        p = self.root / c / ".tessera/registries.toml"; self.facts["config"] = p.read_text()
        self.button(c, "t", "setup", "clear"); self.land(c, "clear"); return self.button(c, c, "setup", "clear")

    # -- faults ---------------------------------------------------------------------------------------------------------
    def fault(self, clone, mode, word="", nth=1):
        p = self.root / "fault" / f"{clone}.git"; (self.root / "fault" / f"{clone}.git.seen").unlink(missing_ok=True); p.write_text(f"{mode} {word} {nth}\n")
    def kill_at(self, clone, n): (self.root / "fault" / f"{clone}.kill").write_text(str(n))
    def steps(self, clone): p = self.root / "fault" / f"{clone}.kill.steps"; return p.read_text().splitlines() if p.exists() else []
    def unfault(self, clone):
        for p in (self.root / "fault").glob(f"{clone}.*"): p.unlink(missing_ok=True)
    def stop(self, *clones):
        """End the engines of these clones, all when none is named, as a power cut does."""
        want = {str(self.root / "fault").encode()}; names = {c.encode() for c in clones}
        for d in Path("/proc").iterdir():
            if not d.name.isdigit() or int(d.name) == os.getpid(): continue
            try: env = dict(x.split(b"=", 1) for x in (d / "environ").read_bytes().split(b"\0") if b"=" in x)
            except (OSError, ValueError): continue
            if env.get(b"TRIAL_FAULT") in want and (not names or env.get(b"TRIAL_CLONE") in names):
                try:
                    if b"resource_tracker" in (d / "cmdline").read_bytes(): continue   # it ends by itself, and frees the semaphores
                    os.kill(int(d.name), signal.SIGKILL)
                except OSError: pass
        for n in clones or self.names:
            for _ in range(100):
                if not (self.root / n / ".git/tessera/engine.lock").exists() or self._free(n): break
                time.sleep(.02)
    def _free(self, n):
        import fcntl
        try:
            with open(self.root / n / ".git/tessera/engine.lock", "a") as f: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError: return False
    def close(self): self.stop(); shutil.rmtree(self.root, ignore_errors=True)


# Faults planted under the product, through its git, so that they fit any build. {name: (rule, shell, what it does)}
LOOP = 'for a in "$@"; do shift; case $a in %s) ;; *) set -- "$@" "$a";; esac; done\n'
PLANTS = {
 "force": ("R0", 'case " $* " in *" push "*) ' + LOOP % "--force-with-lease=*|--atomic" + '  set -- "$@" ; n=; for a in "$@"; do shift; set -- "$@" "$a"; [ "$a" = push ] && set -- "$@" --force; done;; esac\n',
           "every push of a ledger is forced: the head it names is not compared"),
 "deaf": ("R0", 'case " $* " in *" push "*refs/tessera/alloc/*) __GIT__ "$@" >/dev/null 2>&1 || { for a in "$@"; do case $a in *:refs/tessera/alloc/*) __GIT__ update-ref "refs/tessera/fetched/origin/${a##*/}" "${a%%:*}";; esac; done; : > "$TRIAL_FAULT/$TRIAL_CLONE.deaf"; }; exit 0;; '
          '*" fetch "*) [ -f "$TRIAL_FAULT/$TRIAL_CLONE.deaf" ] && { rm "$TRIAL_FAULT/$TRIAL_CLONE.deaf"; exit 0; };; esac\n',
          "a lost push is read back as won: the grant is reported, and the ledger never held it"),
 "blind-record": ("R3", 'case " $* " in *" fetch "*) ' + LOOP % "*refs/tessera/floor/*|*refs/tessera/cleared*" + ';; esac\n', "the floors and the clear's witness are never fetched"),
 "blind-main": ("R2", 'case " $* " in *" fetch "*refs/tessera/*) ' + LOOP % "*refs/heads/*:*" + ';; esac\n', "a grant's fetch brings the ledgers and not the default branch"),
 "forget-mark": ("R6", 'rm -f "$TRIAL_FAULT/../$TRIAL_CLONE/.git/tessera/high-water.json"\n', "the clone keeps no mark of the newest head it saw"),
}


def sweep(scratch):
    """End every process a trial under `scratch` left, and remove the scratch."""
    want = str(scratch).encode()
    for _ in range(20):                                              # an engine that is ending can still write: until nothing is left
        for d in Path("/proc").iterdir():
            if d.name.isdigit() and int(d.name) != os.getpid():
                try:
                    if b"TRIAL_FAULT=" + want in (d / "environ").read_bytes() and b"resource_tracker" not in (d / "cmdline").read_bytes(): os.kill(int(d.name), signal.SIGKILL)
                except OSError: pass
        shutil.rmtree(scratch, ignore_errors=True)
        if not Path(scratch).exists(): return
        time.sleep(.1)

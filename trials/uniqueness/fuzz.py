"""Random runs. fuzz.py <build src> <scratch> <first seed> <count> <seconds> [plant]: each seed replays the same choices
(the engines' own races and nonces are not seeded). One JSON line per run; a broken run keeps its transcript."""
import json, random, re, sys, time, traceback
from lib import *
from oracle import judge, follow, chain
PLANT = '''
if "tessr.engine.engine" in _a:
    from tessr.registries.allocator import Allocator, WON
    _v = Allocator._verdicts
    Allocator._verdicts = lambda self, writes, heads, written: {k: WON for k in writes}
'''  # planted fault: the read-back is ignored, every push counts as won
GRANT = re.compile(r"^((?:DEC|NOT)-\d+)\t(\S+\.md)", re.M)
SYNCED = re.compile(r"^(?!would).*-> ((?:DEC|NOT)-\d+)\b\s*\t?\s*(docs/\S+\.md)", re.M)
FAULTS = ["fail", "lost", "delay", "late", "stop", "stopafter"]
WORDS = ["push", "push", "fetch", "for-each-ref", "merge-base", "cat-file", "ls-files", "rev-parse"]

class Run:
    def __init__(self, seed, src, root, plant=""):
        self.rng = random.Random(seed); self.seed = seed; r = self.rng
        self.w = World(root, src, clones="abc"[:r.choice([2, 2, 3])], plant=plant)
        self.grants, self.notes, self.faults, self.kills, self.branch, self.hand = [], [], 0, [], 0, {}
        for c in self.w.names: self.w.t(c, "setup", "hooks") if r.random() < .15 else None
    def token_at(self, c, path):
        p = self.w.root / c / path; m = TOK.findall(p.read_text().split("\n")[0]) if p.is_file() else None
        return m[0] if m else None
    def collect(self, c, res, titles=()):
        if res.rc: return
        for gid, path in GRANT.findall(res.out) + SYNCED.findall(res.out):
            tok = self.token_at(c, path)
            if tok is None: self.notes.append(f"granted {gid} but {path} shows no token"); continue
            self.grants.append((gid, tok))
    def cur(self, c): return self.w.git(c, "branch", "--show-current")
    def commit(self, c, msg="work"):
        self.w.git(c, "add", "-A", check=False); self.w.git(c, "commit", "-qm", msg, "--no-verify", check=False)
    # each op returns argv to run (so two run at once), or None when it did its work alone
    def op(self, c):
        w, r = self.w, self.rng; key = r.choice(["dec", "dec", "not"])
        kind = r.choices(["mint", "prov", "sync", "hand", "adopt", "branch", "stop", "land", "retire", "fetch", "take", "check"],
                         [30, 10, 10, 8, 5, 7, 12, 14, 4, 3, 7, 4])[0]
        if kind == "mint": return ("mint", key, w.title(), *(x for _ in range(r.choice([0, 0, 0, 2])) for x in ("--also", w.title())))
        if kind == "prov": return ("mint", key, w.title(), "--provisional")
        if kind == "sync": return ("sync",)
        if kind == "fetch": return ("system", "fetch")
        if kind == "check": return ("check",)
        if kind == "branch":
            if self.cur(c) == "main": self.branch += 1; w.git(c, "switch", "-qc", f"{c}{self.branch}", check=False)
            return ("draft", "start")
        if kind == "stop":
            plan = w.t(c, "draft", "stop", "--plan"); m = re.search(r"^digest (\w+)", plan.out, re.M)
            return ("draft", "stop", "--digest", m[1]) if m else ("draft", "stop")
        if kind in ("hand", "adopt"):
            n = max(1, self.top(key) + r.randint(-2, 3)); tok = w.title()
            name = f"DEC-{n:03}-{tok}.md" if key == "dec" else f"NOT-{n}.md"
            if kind == "adopt" and key == "dec": name = f"{tok}.md"
            p = w.root / c / "docs" / key / name
            if p.exists(): return None
            p.parent.mkdir(parents=True, exist_ok=True); p.write_text(f"# {tok}\n"); rel = f"docs/{key}/{name}"
            self.hand[(c, rel)] = tok
            return ("adopt", rel, *(["--provisional"] if r.random() < .3 else []))
        if kind == "retire":
            mine = [g for g, _ in self.grants]
            return ("retire", r.choice(mine), "--force", "--now") if mine else None
        if kind == "land":
            self.commit(c); b = self.cur(c); w.git(c, "fetch", "-q", "origin", check=False)
            if r.random() < .5:
                w.git(c, "merge", "-q", "--no-edit", "origin/main", check=False)
                if (w.root / c / ".git/MERGE_HEAD").exists(): w.git(c, "merge", "--abort"); return None
                if b != "main" and "drafting" in ((w.root / c / ".tessera/moves").read_text() if (w.root / c / ".tessera/moves").exists() else ""): pass
                elif w.t(c, "check", "--tree", "HEAD").rc == 0: w.git(c, "push", "-q", "origin", "HEAD:main", check=False)
            w.git(c, "push", "-q", "origin", f"HEAD:refs/heads/{b}" if b != "main" else f"HEAD:refs/heads/side-{c}", check=False)
            return None
        if kind == "take":  # another clone's pushed branch, so one draft is validated from two clones
            self.commit(c); w.git(c, "fetch", "-q", "origin", check=False)
            there = [x[7:] for x in w.git(c, "branch", "-r", "--format=%(refname:short)").split() if x.startswith("origin/") and x not in ("origin/HEAD", "origin/main")]
            if there:
                b = r.choice(there); w.git(c, "switch", "-q", b, check=False); w.git(c, "merge", "-q", "--ff-only", f"origin/{b}", check=False)
            return None
    def top(self, key):
        ch = chain(self.w, key); return ch[-1][1] if ch else 0
    def go(self, rounds):
        w, r = self.w, self.rng
        for _ in range(rounds):
            cs = r.sample(w.names, r.choice([1, 2, 2, len(w.names)])); todo = [(c, a) for c in cs if (a := self.op(c))]
            for c, _ in todo:
                if r.random() < .3:
                    self.faults += 1
                    if r.random() < .5: w.fault(c, r.choice(FAULTS), r.choice(WORDS), r.randint(1, 4))
                    else: w.kill_at(c, r.randint(1, 110))
            procs = [(c, a, w.popen(c, *a)) for c, a in todo]
            for c, a, p in procs:
                res = w.end(c, a, p)
                if any((w.root / "fault").glob(f"{c}.kill.steps")): self.kills += [s.split(" ", 2)[2] for s in w.steps(c)[-1:] if len(w.steps(c)) == int((w.root / "fault" / f"{c}.kill").read_text())]
                w.unfault(c); self.collect(c, res)
                if a[0] == "adopt":
                    rel = a[1]; f = w.root / c / rel
                    if res.rc and f.exists():   # not granted: check must refuse it once staged, then it goes
                        w.git(c, "add", "-A", check=False); ck = w.t(c, "check", "--tree", "staged")
                        if ck.rc == 0 and "E-ALLOC" not in res.err and "TRIAL" not in res.err:
                            row = chain(w, rel.split("/")[1])[-1][3]
                            if f"\t{f.name}\t" not in row: self.notes.append(f"CHECK passes a refused hand file {c} {rel}: {res.err[:200]}")
                        if f"\t{f.name}\t" not in chain(w, rel.split("/")[1])[-1][3]: f.unlink(); w.git(c, "add", "-A", check=False)
        return self.finish()
    def finish(self):
        w = self.w; broken = []
        for c in w.names:
            first = w.t(c, "system", "fetch"); steps, ok, last = follow(w, c, first)
            if not ok: broken.append(f"UNREPAIRED fetch in {c}: {last.err[:300]}")
            s = w.t(c, "sync"); self.collect(c, s); steps, ok, last = follow(w, c, s)
            if not ok: self.notes.append(f"sync in {c} stays refused: {last.err[:260]}")
        broken += judge(w, self.grants, set(self.hand.values()) - {t for _, t in self.grants})
        for c in w.names:
            ck = w.t(c, "check"); mine = {}
            for f in (w.root / c / "docs").rglob("*.md"):
                m = re.match(r"((?:DEC|NOT)-0*\d+)", f.name)
                if m: mine.setdefault(m[1], []).append(f.name)
            if any(len(v) > 1 for v in mine.values()) and ck.rc == 0 and "unfinished" not in ck.out + ck.err: broken.append(f"CHECK exits 0 over two files of one number in {c}: {mine}")
        return broken

if __name__ == "__main__":
    src, scratch, first, count, seconds = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), float(sys.argv[5])
    plant = PLANT if sys.argv[6:] == ["plant"] else ""; end = time.time() + seconds
    for seed in range(first, first + count):
        if time.time() > end: break
        root = scratch / f"s{seed}"; run = None; t = time.time()
        try:
            run = Run(seed, src, root, plant); broken = run.go(run.rng.randint(8, 18)); err = None
        except Exception: broken, err = [], traceback.format_exc()[-900:]
        rec = {"seed": seed, "broken": broken, "error": err, "secs": round(time.time() - t, 1)}
        if run:
            f = root / "fault/fired"; rec |= {"clones": len(run.w.names), "grants": len(run.grants), "faults": run.faults, "notes": run.notes, "kills": run.kills, "fired": f.read_text().splitlines() if f.exists() else []}
            run.w.close()
            if broken or err or run.notes: (scratch / f"s{seed}.log").write_text("\n".join(run.w.log) + "\n" + json.dumps(rec, indent=1))
        shutil.rmtree(root, ignore_errors=True); print(json.dumps(rec), flush=True)

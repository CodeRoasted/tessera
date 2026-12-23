"""Interleavings, black box: two or three commands at once, each stopped before and after every `git fetch` and `git push` it
runs. The seed picks who goes on, whether git fails, loses its answer or the engine dies there, and what somebody else does
meanwhile: lands a number, starts, deletes, rewinds or purges a ledger. No product code is imported."""
import re, time
from out import must

class Gate:
    """One command, held at each of its git connections."""
    def __init__(self, w, clone, argv, person=False):
        self.w, self.clone, self.argv, self.done = w, clone, argv, None; w.fault(clone, "gate"); self.i = w.begin(clone, argv); self.p = w.popen(clone, argv)
    def at(self):
        """("before"|"after", "push"|"fetch", its file) once it stops there; None once the command ended."""
        end = time.time() + 60
        while time.time() < end:
            for f in (self.w.root / "fault").glob(f"at.{self.clone}.*"):
                if f.suffix in (".before", ".after"):
                    try: return f.suffix[1:], f.read_text().strip(), f
                    except FileNotFoundError: pass
            if self.p.poll() is not None: return None
            time.sleep(.002)
        raise RuntimeError("HARNESS: neither at a gate nor ended")
    def go(self, at, act="go"):
        fifo = at[2].with_suffix(".fifo"); at[2].unlink()
        with open(fifo, "w") as f: f.write(act + "\n")
        if at[0] == "after" or act in ("fail", "stop"): time.sleep(.002)
    def finish(self):
        while (x := self.at()): self.go(x)
        return self.end()
    def end(self):
        r = self.w.end(self.i, self.p)
        for f in [*(self.w.root / "fault").glob(f"at.{self.clone}.*"), self.w.root / "fault" / f"{self.clone}.git"]: f.unlink(missing_ok=True)
        return r

def held(w, clone, argv, word, meanwhile, when="before"):
    """`argv` runs up to just before (or after) its first `word`; `meanwhile` happens; it goes on."""
    w.run(clone, "status"); g = Gate(w, clone, argv); did = False
    while (x := g.at()):
        if not did and x[:2] == (when, word): w.log.append(f"# {clone} is held {when} its {word}"); meanwhile(); did = True
        g.go(x)
    return g.end()

KINDS = ("plain", "landing", "missing", "place", "loss", "drafts", "buttons")
def weave(w, rng, seed):
    """One seeded run. World: dec, not, wip; clones a, b, c."""
    kind = KINDS[seed % len(KINDS)]; w.log.append(f"# weave: {kind}")
    w.mint("a"); one = w.head("dec"); w.mint("b"); jobs = []; events = []; rate = rng.choice([0, .05, .15])
    if kind == "missing": w.delete("not"); [w.forget(c) for c in "abc"]; w.stop(); [(w.root / c / ".git/tessera/high-water.json").unlink(missing_ok=True) for c in "abc"]
    if kind == "loss": w.mint("c"); w.land("c"); w.rewind("dec", one)
    if kind == "landing": w.hand("c", "dec", 3 + rng.randint(0, 1)); events.append(lambda: w.land("c"))
    if kind == "loss" and rng.random() < .5: events.append(lambda: w.rewind("dec", one))
    clones = rng.sample("abc" if kind != "landing" else "ab", 2 if kind == "landing" else rng.choice([2, 3])); t = w.title()
    if kind == "drafts":
        w.drafting("a", "f"); w.mint("a"); w.mint("a", "wip"); w.commit("a", "draft"); w.push("a")
        for c in clones:
            if c != "a": w.git(c, "fetch", "-q"); w.git(c, "switch", "-q", "f")
    for n, c in enumerate(clones):
        if kind == "missing": a = rng.choice([("setup", "converge"), ("setup", "converge", "--new-ledger", "not"), ("mint", "not", w.title())])
        elif kind == "place": a = ("mint", "wip", t + rng.choice([" login", ", login", " Login", "  login"]))
        elif kind == "drafts":
            r = w.run(c, "draft", "stop", "--plan"); d = re.search(r"^digest (\w+)", r.out, re.M); a = ("draft", "stop", "--digest", d[1]) if d else ("mint", "dec", w.title())
        elif kind == "buttons" and n == 0:
            r = w.run(c, "ledger", "reset", "dec", "--floor", "7", "--plan"); d = re.findall(r"^digest (\w+)", r.out, re.M); a = ("ledger", "reset", "dec", "--floor", "7", "--confirm", "dec", "--digest", d[-1]) if d else ("mint", "dec", w.title())
        else: a = ("mint", rng.choice(["dec", "dec", "not"]), w.title(), *(("--also", w.title()) if rng.random() < .3 else ()))
        w.run(c, "status"); jobs.append(Gate(w, c, a))
    live = list(jobs)
    while live:
        ats = [(g, g.at()) for g in live]
        for g, x in ats:
            if x is None: g.end(); live.remove(g)
        ats = [(g, x) for g, x in ats if x]
        if not ats: continue
        if events and rng.random() < .3: events.pop()()
        g, x = ats[rng.randrange(len(ats))]; act = "go"
        if rng.random() < rate: act = rng.choice(["fail", "stop"] if x[0] == "before" else ["lost", "stop"])
        w.log.append(f"# {g.clone} {x[0]} {x[1]}: {act}"); g.go(x, act)
    for e in events: e()
    for c in "abc":                                                   # then each clone works again, with no fault
        w.unfault(c)
        if kind == "missing": w.facts["restart"] = True
        if kind == "drafts": w.commit(c, "validated"); must(w, c, "mint", "not", w.title(), "--provisional")
        else: must(w, c, "mint", "not" if kind == "missing" else "dec", w.title())

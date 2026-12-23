"""Seeded interleavings of the Ledger write protocol, in one process: 2 to 4 minters over 2 or 3 clones, the product's own
Allocator and git, one step at a time. A step ends before and after each `git fetch` and `git push`; the seed picks who
goes on, and at each such step whether git fails with nothing done, does it and loses its answer, or the minter dies.
interleave.py <build src> <scratch> <first seed> <count> <seconds> [plant]"""
import json, os, random, sys, threading, time, traceback
sys.path.insert(0, sys.argv[1])
from lib import *
from oracle import chain

class Died(BaseException): pass
class Turns:
    """One thread runs at a time; the seed's generator picks which."""
    def __init__(self, rng): self.rng, self.cv, self.ready, self.now, self.trace = rng, threading.Condition(), set(), None, []
    def start(self, names): self.ready = set(names); self._pick()
    def _pick(self): self.now = self.rng.choice(sorted(self.ready)) if self.ready else None; self.cv.notify_all() if self.cv._is_owned() else None
    def wait(self, me):
        with self.cv:
            if not self.cv.wait_for(lambda: self.now == me, 60): raise RuntimeError("scheduler stuck")
    def turn(self, me):
        with self.cv: self._pick()
        self.wait(me)
    def leave(self, me):
        with self.cv: self.ready.discard(me); self._pick()

def one(seed, made, root, plant):
    from tessr.engine.service import Service
    from tessr.foundation.gitio import Completed
    from tessr.registries.allocator import Allocator, Wanting, WON
    rng = random.Random(seed); w = World.copy(made, root); os.environ.update({k: v for k, v in w.base.items() if k.startswith("GIT_") or k == "HOME"})
    turns, got, refused, died, faults = Turns(rng), [], [], [], []
    n = rng.choice([2, 2, 3, 4]); rate = rng.choice([0, .08, .2])
    def minter(me, clone, jobs):
        try:
            turns.wait(me)
            s = Service(w.root / clone); state = s.desired(); run = s.git.run
            def gated(*args, **kw):
                if args[0] not in ("fetch", "push"): return run(*args, **kw)
                turns.turn(me); x = rng.random(); turns.trace.append(f"{me} {args[0]}")
                if x < rate:
                    f = rng.choice(["fail", "lost", "die", "die after"]); faults.append(f"{f} {args[0]}"); turns.trace[-1] += f" [{f}]"
                    if f == "die": raise Died()
                    if f == "fail": return Completed(128, b"", b"fatal: planned")
                    out = run(*args, **kw)
                    if f == "die after": raise Died()
                    turns.turn(me); return Completed(128, b"", b"fatal: planned")
                out = run(*args, **kw); turns.turn(me); return out
            s.git.run = gated
            alloc = Allocator(s.git, s.runtime, state, retry_seconds=30, sleep=lambda _: None, rng=rng)
            if plant: alloc._verdicts = lambda writes, heads, written: {k: WON for k in writes}
            for keys, titles, first in jobs:
                want = {k: Wanting(state.registries[k], [f"{k}-{t}" for t in titles]) for k in keys}; done = None
                try:
                    if first:   # a mint that pushes first, on whatever the clone's view holds, stale or not
                        done = alloc.mint_first(want, alloc.local_view())
                    if done is None: res = alloc.mint(want)
                    else:
                        res = dict(done.won); rest = {k: v for k, v in want.items() if k not in res}
                        if rest: res |= alloc.mint(rest, done.heads, done.started, done.landing)
                    for k, granted in res.items():
                        for m, t in zip(granted.minted, titles): got.append((k, m.number, f"{k}-{t}"))
                except Exception as e: refused.append(f"{me}: {type(e).__name__} {str(e)[:120]}")
        except Died: died.append(me)
        except BaseException as e: refused.append(f"{me} HARNESS {traceback.format_exc()[-400:]}")
        finally: turns.leave(me)
    names = [f"{'abc'[i % len(w.names)]}{i}" for i in range(n)]
    # two minters of one clone never run at once in the product (one engine a clone): give each its own clone, or a later turn
    names = names[:len(w.names)]
    count = 0; ts = []
    for me in names:
        jobs = []
        for _ in range(rng.choice([1, 2, 3])):
            titles = []
            for _ in range(rng.choice([1, 1, 2])): count += 1; titles.append(f"tok{count:03}")
            jobs.append((rng.choice([["dec"], ["dec"], ["dec", "not"]]), titles, rng.random() < .5))
        ts.append(threading.Thread(target=minter, args=(me, me[0], jobs), daemon=True))
    with turns.cv: turns.start(names)
    for t in ts: t.start()
    for t in ts: t.join(90)
    if any(t.is_alive() for t in ts): refused.append("HARNESS a thread is stuck")
    # a clone whose minter died starts again and mints once more, with no fault
    for me in list(died):
        try:
            s = Service(w.root / me[0]); st = s.desired(); m, = Allocator(s.git, s.runtime, st).mint({"dec": Wanting(st.registries["dec"], [f"again-{me}"])})["dec"].minted
            got.append(("dec", m.number, f"again-{me}"))
        except Exception as e: refused.append(f"UNREPAIRED {me}: {e}")
    bad, by = [], {}
    for k, num, t in got:
        if by.setdefault((k, num), t) != t: bad.append(f"TWICE {k} {num}: {by[(k, num)]} and {t}")
    for k in ("dec", "not"):
        before, ops = 0, {}
        for sha, counter, op, rows in chain(w, k):
            for line in op.splitlines():
                m = re.match(r"mint (\d+) (.*)", line)
                if m and int(m[1]) <= before: bad.append(f"REGRANT {k} {m[1]}")
                if m: ops[int(m[1])] = m[2]
            if counter < before: bad.append(f"COUNTER {k} fell")
            before = counter
        for (key, num), t in by.items():
            if key == k and ops.get(num) != t: bad.append(f"LOST {k} {num} {t}: the ledger says {ops.get(num)}")
    bad += [r for r in refused if "HARNESS" in r or "UNREPAIRED" in r]
    return dict(seed=seed, broken=bad, minters=len(names), grants=len(got), faults=faults, died=len(died), refused=len(refused), trace=turns.trace if bad else len(turns.trace))

if __name__ == "__main__":
    src, scratch, first, count, secs = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), float(sys.argv[5])
    os.environ["PATH"] = "/usr/bin:/bin"; end = time.time() + secs
    made = World(scratch / "made", src, clones="abc"); made.t("a", "mint", "dec", "tok900", "--also", "tok901"); made.t("a", "mint", "not", "tok902")
    for c in "bc": made.t(c, "system", "fetch")
    made.close()
    for seed in range(first, first + count):
        if time.time() > end: break
        m = made
        print(json.dumps(one(seed, m, scratch / "run", sys.argv[6:] == ["plant"])), flush=True)

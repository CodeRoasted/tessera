"""Is a number ever given to a second document? One command runs the whole search over one build of tessr:

    python trials/uniqueness/run.py --src <worktree>/src [--budget 60] [--seed 1] [--jobs 3] [--part cases,weave,walk,kill]

Four parts, each with the budget in seconds: `cases`, one scenario per way the contract closes (always run whole); `weave`,
seeded interleavings; `walk`, seeded random work; `kill`, engines killed at each write. It prints a verdict per rule, and for
each counterexample its replay: `--replay walk:17` runs that one alone and prints its transcript. `--plant <fault>` puts a
fault under the build, through its git, to see the search find it; `--list` names cases and plants. Exit: 0 every rule held,
1 a rule is broken, 2 the harness itself failed or a rule was never put to the test.

It takes the machine's heavy slot itself, slice by slice: never run it under /opt/numbers/heavy, which would wait for ever."""
import argparse, fcntl, json, multiprocessing as mp, os, random, re, sys, time, traceback
sys.dont_write_bytecode = True
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cases, kill, lib, truth, walk, weave
from lib import World

SLICE = 240                                                          # seconds the machine's slot is held at a stretch, a trial more at most
SLOT = "/opt/numbers/heavy.lock"

def shape_of(job):
    part, name = job.split(":", 1)
    if part == "cases": return json.dumps(cases.CASES[name][1], sort_keys=True)
    if part == "kill": return "kill-" + name.rsplit(".", 1)[0]
    return part
def build(shape, root, src):
    if shape.startswith("kill-"): return kill.make(shape[5:], root, src)
    if shape == "weave": return World(root, src, clones="abc", keys=("dec", "not", "wip"))
    if shape == "walk": return World(root, src, clones="abc", keys=("dec", "not", "wip", "lexicon"))
    name = next(n for n, (_, s, _) in cases.CASES.items() if json.dumps(s, sort_keys=True) == shape); return cases.world(name, root, src)

def one(args):
    """One trial, in its own process: a line of findings, and its transcript."""
    job, scratch, src, plant, made = args; part, name = job.split(":", 1); t0 = time.time(); w = None; steps = []
    root = Path(scratch) / re.sub(r"\W", "-", job)
    try:
        w = World.copy(made, root); w.log.clear(); w.set_plant(plant)
        if part == "cases": cases.CASES[name][2](w)
        elif part == "weave": weave.weave(w, random.Random(int(name)), int(name))
        elif part == "walk": walk.walk(w, random.Random(int(name)), int(name))
        else: _, steps = kill.trial(w, name.rsplit(".", 1)[0], (lambda w: w.kill_at("a", 0)) if name.endswith(".dry") else kill.injector(name.rsplit(".", 1)[1]))
        w.stop(); bad, tested = truth.judge(w); err = None
    except Exception: bad, tested, err = [], {}, traceback.format_exc()[-1500:]
    r = dict(job=job, bad=bad, tested=tested, limits=w.limits if w else [], hits=w.hits if w else [], error=err, secs=round(time.time() - t0, 1), log="\n".join(w.log) if w else "", steps=steps,
             grants=len(w.reports) if w else 0, commands=len(w.commands) if w else 0)
    if w: w.close()
    return r

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--src"); p.add_argument("--budget", type=float, default=60); p.add_argument("--seed", type=int, default=1); p.add_argument("--jobs", type=int, default=3)
    p.add_argument("--part", default="cases,weave,walk,kill"); p.add_argument("--plant", default="", choices=["", *lib.PLANTS]); p.add_argument("--replay"); p.add_argument("--only", help="the cases whose `<rule>:<name>` matches")
    p.add_argument("--logs", help="keep the transcript of each counterexample there"); p.add_argument("--all-logs", action="store_true", help="of every trial"); p.add_argument("--json", help="one line per trial, appended there"); p.add_argument("--list", action="store_true"); p.add_argument("--slot", default=SLOT if os.path.exists(SLOT) else "", help="a lock file held while trials run, for at most 4 minutes at a stretch; empty for none"); a = p.parse_args()
    if a.list:
        for n, (rule, _, f) in cases.CASES.items(): print(f"{rule}  cases:{n}")
        for n, (rule, _, d) in lib.PLANTS.items(): print(f"{rule}  --plant {n}: {d}")
        return 0
    if not a.src or not (Path(a.src) / "tessr").is_dir(): p.error("--src: a folder that holds the package tessr")
    scratch = Path("/dev/shm" if os.path.isdir("/dev/shm") else "/tmp") / f"tessera-trust-{os.getpid()}"; scratch.mkdir(); made, done = {}, []
    def template(shape):
        if shape not in made:
            root = scratch / f"made-{len(made)}"
            try: w = build(shape, root, Path(a.src)); w.stop(); made[shape] = w
            except Exception: made[shape] = traceback.format_exc()[-1500:]
        return made[shape]
    slot = open(a.slot, "a") if a.slot else None
    def take():
        if slot: fcntl.flock(slot, fcntl.LOCK_EX)
        return time.time()
    def run(jobs, budget):
        """Trials in parallel until the budget is spent, in slices: the machine's slot is given back after each, and the
        time spent waiting for it is no part of the budget. A trial already started ends."""
        jobs = iter(jobs); running = []; since = take(); spent = 0
        try:
            while True:
                more = slice_(jobs, running, None if budget is None else since + budget - spent, since + SLICE); spent += time.time() - since
                if not more: return spent
                if slot: fcntl.flock(slot, fcntl.LOCK_UN); time.sleep(3)
                since = take()
        finally:
            if slot: fcntl.flock(slot, fcntl.LOCK_UN)
    def slice_(jobs, running, deadline, stop):
        """True where the slice ended before the work did."""
        while True:
            while len(running) < a.jobs and (deadline is None or time.time() < deadline):
                if time.time() > stop:
                    if running: break
                    return True
                job = next(jobs, None)
                if job is None: deadline = 0; break
                m = template(shape_of(job))
                if isinstance(m, str): done.append(dict(job=job, bad=[], tested={}, limits=[], error="template: " + m, secs=0, log="", steps=[], grants=0, commands=0)); continue
                running.append(pool.apply_async(one, ((job, str(scratch), a.src, a.plant, m),)))
            if not running: return False
            for r in [r for r in running if r.ready()]:
                running.remove(r); done.append(r.get()); d = done[-1]
                if a.json: open(a.json, "a").write(json.dumps({k: v for k, v in d.items() if k not in ("log", "steps")}) + "\n")
                if a.logs and (d["bad"] or d["error"] or a.all_logs): Path(a.logs).mkdir(parents=True, exist_ok=True); (Path(a.logs) / (re.sub(r"\W", "-", d["job"]) + ".log")).write_text(d["log"] + "\n" + json.dumps(d["bad"], indent=1) + "\n" + (d["error"] or ""))
            time.sleep(.01)
    with mp.get_context("fork").Pool(a.jobs, maxtasksperchild=20) as pool:
        try:
            if a.replay:
                run([a.replay], None); d = done[0]; print(d["log"])
                for rule, text in d["bad"]: print(f"BROKEN {rule}: {text}")
                for l in d["limits"] + d["hits"]: print("a limit:", l)
                print(d["error"] or ("held" if not d["bad"] else "broken")); return 2 if d["error"] else bool(d["bad"])
            for part in a.part.split(","):
                n0 = len(done)
                if part == "cases": ran = run([f"cases:{n}" for n, c in cases.CASES.items() if not a.only or re.search(a.only, f"{c[0]}:{n}")], None)
                elif part in ("weave", "walk"): ran = run((f"{part}:{s}" for s in range(a.seed, 10**9)), a.budget)
                elif part == "kill":
                    names = list(kill.S); ran = run([f"kill:{n}.dry" for n in names], None); every = [f"{d['job'][5:-4]}.{x}" for d in done[n0:] if d["job"].endswith(".dry") for x in kill.points(d["steps"])]
                    random.Random(a.seed).shuffle(every); ran += run((f"kill:{x}" for x in every), a.budget)
                    for d in done[n0:]:
                        if d["job"].endswith(".dry") and not d["steps"] and not d["error"]: d["error"] = "the kill switch found no engine to watch"
                    print(f"kill: {len(done) - n0 - len(names)} of {len(every)} points")
                got = done[n0:]; print(f"{part}: {len(got)} trials, {sum(d['commands'] for d in got)} commands, {sum(d['grants'] for d in got)} numbers reported, {sum(bool(d['bad']) for d in got)} broken, {ran:.0f} s", flush=True)
        finally: pool.terminate(); pool.join(); lib.sweep(scratch)
    print(); code = 0
    for rule, what in truth.RULES.items():
        hits = [(d["job"], t) for d in done for r, t in d["bad"] if r == rule]; tested = sum(d["tested"].get(rule, 0) for d in done); jobs = list(dict.fromkeys(j for j, _ in hits))
        verdict = f"BROKEN in {len(jobs)} trials" if hits else "held" if tested else "NEVER PUT TO THE TEST"; code = max(code, 1 if hits else 0 if tested else 2) if not a.only else code or bool(hits)
        print(f"{rule} {verdict} ({tested} tests): {what}"); shown = set()
        for j, t in hits:
            kind = re.sub(r"tok\d+|\d+|[0-9a-f]{8,}", "#", t)[:70]
            if kind in shown and len(shown) > 0 or len(shown) >= 8: continue
            shown.add(kind); print(f"    --replay {j}: {t[:300]}")
        if len(jobs) > 1: print(f"    all: {' '.join(jobs[:40])}{' …' if len(jobs) > 40 else ''}")
    lim = {}
    for d in done:
        for l in set(d["limits"]): lim.setdefault(l, []).append(d["job"])
    twice = {d["job"] for d in done if d.get("hits")}
    for l, js in sorted(lim.items()):
        got = [j for j in js if j in twice]; print(f"{'the text leaves open' if l.startswith('OPEN') else 'a stated limit'}: {l.removeprefix('OPEN: ')}: met in {len(js)} trials, a number given twice in {len(got)}" + (f", --replay {got[0]}" if got else ""))
    for d in done:
        if d["error"]: print(f"HARNESS {d['job']}: {d['error'].strip().splitlines()[-1][:300]}"); code = code or 2
    return code
if __name__ == "__main__": sys.exit(main())

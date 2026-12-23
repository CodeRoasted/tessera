"""The kill sweep: one engine killed (SIGKILL) just before each write step of each command, and each git command failed,
lost, or the engine killed around it. sweep.py <build src> <scratch> <worker> <workers> [scenario…]
After each: the printed `next:` lines are followed, the command is run again, and the oracle judges."""
import json, sys, time, traceback
from lib import *
from oracle import *
import fuzz

def commit(w, c, m="x"): w.git(c, "add", "-A"); w.git(c, "commit", "-qm", m, "--no-verify", check=False)
def base(w):
    r = [w.t("a", "mint", "dec", w.title()), w.t("a", "mint", "not", w.title())]
    commit(w, "a"); w.git("a", "push", "-q", "origin", "main"); w.git("b", "pull", "-q"); w.t("b", "status"); return r
def drafts(w):
    w.git("a", "switch", "-qc", "f"); w.t("a", "draft", "start")
    w.t("a", "mint", "dec", w.title(), "--also", w.title()); w.t("a", "mint", "not", w.title())
    p = w.root / "a/docs/dec/tok090.md"; p.write_text("# tok090\n\nSee " + next((w.root / "a/docs/not").glob("NOT-draft*")).stem + ".\n"); w.t("a", "adopt", "docs/dec/tok090.md")
    commit(w, "a")
def hand(w):
    for n, t in ((4, "tok080"), (6, "tok081")): (w.root / f"a/docs/dec/DEC-{n:03}-{t}.md").write_text(f"# DEC-{n} — {t}\n")
def digest(w, c, *a): return re.search(r"digest:? (\w{16})", w.t(c, *a, "--plan").out)[1]
FLOOR = ("ledger", "reset", "dec", "--floor", "9")   # a reset that raises the counter: one that changes nothing is refused
def undeclare(w):
    p = w.root / "a/.tessera/registries.toml"; t = p.read_text(); i, j = t.index("[registries.not]"), t.index("[allocator]")
    p.write_text(t[:i] + t[j:]); shutil.rmtree(w.root / "a/docs/not"); commit(w, "a"); w.git("a", "push", "-q", "origin", "main"); w.git("b", "pull", "-q")
S = {  # name: (setup, command, whether the world starts with no Ledger)
 "mint": (lambda w: None, lambda w: ("mint", "dec", "tok070", "--also", "tok071"), 0),
 "mint-first": (lambda w: w.t("a", "mint", "dec", w.title()), lambda w: ("mint", "dec", "tok070"), 0),
 "draft-mint": (lambda w: None, lambda w: ("mint", "not", "tok070", "--provisional"), 0),
 "validate": (drafts, lambda w: ("draft", "stop", "--digest", digest(w, "a", "draft", "stop")), 0),
 "sync": (lambda w: (drafts(w), (w.root / "a/.tessera/moves").write_text((w.root / "a/.tessera/moves").read_text().replace("drafting\n", "")), commit(w, "a")), lambda w: ("sync",), 0),
 "adopt": (hand, lambda w: ("adopt", "docs/dec"), 0),
 "retire": (lambda w: None, lambda w: ("retire", "DEC-1", "--force", "--now"), 0),
 "reset": (lambda w: w.t("a", "mint", "dec", w.title()), lambda w: (*FLOOR, "--confirm", "dec", "--digest", digest(w, "a", *FLOOR)), 0),
 "purge": (undeclare, lambda w: ("ledger", "purge", "not", "--confirm", "not", "--digest", digest(w, "a", "ledger", "purge", "not")), 0),
 "converge": (None, lambda w: ("setup", "converge", *(("--new-ledger", "dec", "--new-ledger", "not") if w.trust else ())), 1),
}
MADE = {}
def world(root, src, name):
    setup, cmd, bare = S[name]
    if name not in MADE:
        w = World(Path(f"{root}-{name}"), src, converge=not bare); w.trust = "trust" in str(src); g = []
        if not bare: g = [(m, w_tok(w, "a", p)) for r in base(w) for m, p in fuzz.GRANT.findall(r.out)]; setup(w)
        w.close(); MADE[name] = w, g
    w = World.copy(MADE[name][0], root); g = list(MADE[name][1])
    w.t("a", "status")  # the engine is up before a kill is planned
    argv = cmd(w); w.git("a", "status"); return w, argv, g
def w_tok(w, c, p): return TOK.findall((w.root / c / p).read_text().split("\n")[0])[0]
def collect(w, c, r): return [(m, w_tok(w, c, p)) for m, p in fuzz.GRANT.findall(r.out) + fuzz.SYNCED.findall(r.out) if r.rc == 0]
def trial(root, src, name, inject):
    w, argv, grants = world(root, src, name)
    try:
        inject(w); first = w.t("a", *argv); seen = w.steps("a"); w.unfault("a")
        grants += collect(w, "a", first)
        steps, ok, last = follow(w, "a", first)          # the printed next, literally
        again = w.t("a", *argv) if first.rc and argv[0] in ("draft", "sync", "adopt", "setup", "retire") else None
        if again and again.rc and argv[0] in ("draft", "sync"):  # E-SYNC-MOVED: read the plan again, apply it by its digest
            follow(w, "a", again); again = w.t("a", *argv[:argv.index("--digest")] if "--digest" in argv else argv, "--digest", digest(w, "a", *(x for x in argv[:2] if x[:2] != "--")))
        if argv[0] in ("draft", "sync"): commit(w, "a")
        if again and again.rc: s2, ok2, last2 = follow(w, "a", again); steps += s2
        else: ok2, last2 = True, again
        other = w.t("b", "mint", "dec", "tok060"); grants += collect(w, "b", other)
        mine = w.t("a", "mint", "dec", "tok061", *(["--provisional"] if name == "validate" and not ok2 else [])); grants += collect(w, "a", mine)
        if name == "purge":   # the Ledger is gone by design: its floor must stand once the purge is done
            grants = [g for g in grants if g[0][:3] == "DEC"]; floor = w.git("r.git", "show", "refs/tessera/floor/NOT:counter", check=False)
            if not w.ledger("not") and floor != "1": raise RuntimeError(f"purged with floor {floor!r}")
        broken = judge(w, grants, {"tok080", "tok081", "tok090"} if name == "adopt" else frozenset())
        commit(w, "a"); ck = w.t("a", "check", "--tree", "HEAD")
        notes = []
        if first.rc and not ok: notes.append(f"next stops: {last.err[:200]!r}")
        if first.rc and not first.nexts: notes.append(f"no next printed: {first.err[:200]!r}")
        if not ok2: notes.append(f"rerun stays refused: {last2.err[:300]!r}")
        if other.rc: notes.append(f"b cannot mint: {other.err[:300]!r}")
        if mine.rc: notes.append(f"a cannot mint: {mine.err[:300]!r}")
        if ck.rc: notes.append(f"check after: {ck.err[:400]!r}")
        return dict(rc=first.rc, steps=steps, broken=broken, notes=notes, seen=seen, log="\n".join(w.log))
    finally: w.close()
if __name__ == "__main__":
    src, scratch, me, of = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]); names = sys.argv[5:] or ["mint", "validate", "adopt", "reset", "retire", "converge", "sync", "mint-first", "draft-mint"]
    scratch.mkdir(parents=True, exist_ok=True); i = 0
    for name in names:
        dry = trial(scratch / f"w{me}", src, name, lambda w: w.kill_at("a", 0)); total = len(dry["seen"])
        words = sorted({s.split(" ")[3] for s in dry["seen"] if "Popen" in s and s.split(" ")[3][:1] != "-"})
        count = {x: sum(f" git {x} " in s + " " for s in dry["seen"]) for x in words}
        # A kill just before a read leaves what a kill just before the next write leaves: only writes are kill points.
        reads = {"for-each-ref", "rev-parse", "merge-base", "cat-file", "ls-files", "status", "diff-index", "config", "show", "log", "rev-list", "ls-tree", "version", "--version", "diff-tree", "check-ignore", "check-attr", "remote", "symbolic-ref", "diff", "check-ref-format", "diff-files", "hash-object", "ls-remote"}
        def writes(s): return not re.fullmatch(r"\d+ open \d+", s) if "Popen" not in s else not any(x in reads for x in s.split(" ")[3:7])
        points = [n for n, s in enumerate(dry["seen"], 1) if writes(s)]; 
        # A loose object nothing names yet is inert: the first and the last object written stand for the others.
        objs = [n for n in points if "/.git/objects/" in dry["seen"][n - 1] or "tessr-objects" in dry["seen"][n - 1]]
        cache = [n for n in points if "/.git/tessera/index/" in dry["seen"][n - 1]]  # the Derived index, a cache: likewise
        points = [n for n in points if n not in cache or n in (*cache[:2], *cache[-2:])]
        points = [n for n in points if n not in objs or n in (*objs[:3], *objs[-3:])]; total = len(points)
        plans = [("kill", n) for n in points] + [(m, x, k) for x in ("push", "fetch", "update-ref") for k in range(1, count.get(x, 0) + 1) for m in ("fail", "lost", "stop", "stopafter")]
        if me == 0: print(json.dumps({"scenario": name, "steps": len(dry["seen"]), "kill points": total, "git faults": len(plans) - total, "dry": [dry["rc"], dry["broken"], dry["notes"]]}), flush=True)
        for plan in plans:
            i += 1
            if i % of != me: continue
            try: r = trial(scratch / f"w{me}", src, name, (lambda w: w.kill_at("a", plan[1])) if plan[0] == "kill" else (lambda w: w.fault("a", *plan)))
            except Exception: r = dict(rc=None, steps=[], broken=[], notes=["HARNESS " + traceback.format_exc()[-500:]], seen=[], log="")
            log = r.pop("log"); at = r.pop("seen")
            if r["broken"] or r["notes"]: (scratch / f"{name}-{'-'.join(map(str, plan))}.log").write_text(log)
            print(json.dumps({"scenario": name, "plan": plan, "at": (at[-1] if at else "")[:140], **r}), flush=True)

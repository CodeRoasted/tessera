"""The kill sweep: a command's engine killed (SIGKILL) just before each of its writes, and each of its git connections
failed, done with the answer lost, or the engine killed around it. Then the printed lines are followed, the command is run
again, both clones mint, and the oracle judges. A point is named `<scenario>.<plan>`: `validate.kill-31`, `mint.lost-push-1`."""
import re
from lib import World
from out import must, must_validate

def digest(w, c, *a): return re.findall(r"^digest (\w+)", w.run(c, *a, "--plan").out, re.M)[-1]
def base(w): w.mint("a"); w.mint("a", "not"); w.land("a"); w.pull("b"); w.run("b", "status")
def drafts(w):
    w.drafting("a", "f"); w.run("a", "mint", "dec", w.title(), "--also", w.title()); w.mint("a", "not"); w.mint("a", "wip"); w.file("a", "docs/dec/loose.md", w.title()); w.run("a", "adopt", "docs/dec/loose.md"); w.commit("a", "draft")
def hands(w): w.hand("a", "dec", 4); w.file("a", "docs/dec/loose.md", w.title()); w.git("a", "add", "-A")
def gone(w): w.undeclare("a", "not"); w.pull("b"); w.flags.add("purged")
FLOOR = ("ledger", "reset", "dec", "--floor", "9")
S = {  # name: (what comes before, the command, what a person then does to finish it)
 "mint": (lambda w: None, lambda w: ("mint", "dec", "tok970", "--also", "tok971"), None),
 "mint-first": (lambda w: (w.mint("a"), w.mint("a")), lambda w: ("mint", "dec", "tok970"), None),
 "validate": (drafts, lambda w: ("draft", "stop", "--digest", digest(w, "a", "draft", "stop")), lambda w: must_validate(w, "a")),
 "adopt": (hands, lambda w: ("adopt", "docs/dec"), lambda w: must(w, "a", "adopt", "docs/dec")),
 "retire": (lambda w: None, lambda w: ("retire", "DEC-1", "--force", "--now"), None),
 "reset": (lambda w: w.mint("a"), lambda w: (*FLOOR, "--confirm", "dec", "--digest", digest(w, "a", *FLOOR)), None),
 "purge": (gone, lambda w: ("ledger", "purge", "not", "--confirm", "not", "--digest", digest(w, "a", "ledger", "purge", "not")), None),
 "start": (None, lambda w: ("setup", "converge"), lambda w: must(w, "a", "mint", "not", w.title())),
 "put-back": (lambda w: (w.mint("a"), w.delete("dec")), lambda w: ("setup", "converge"), None),
}
READS = {"for-each-ref", "rev-parse", "merge-base", "cat-file", "ls-files", "status", "diff-index", "config", "show", "log", "rev-list", "ls-tree", "version", "--version", "diff-tree", "check-ignore",
         "check-attr", "remote", "symbolic-ref", "diff", "check-ref-format", "diff-files", "hash-object", "ls-remote"}
KEYS_OF = ("dec", "not", "wip")

def make(name, root, src):
    w = World(root, src, keys=KEYS_OF, start=name != "start"); setup = S[name][0]
    if setup: base(w); setup(w)
    w.stop(); return w

def trial(w, name, inject):
    w.run("a", "status"); argv = S[name][1](w); w.git("a", "status"); inject(w)
    at_terminal = name in ("start", "put-back"); r = w.word("a", *argv) if at_terminal else w.run("a", *argv); seen = w.steps("a"); w.unfault("a")
    if S[name][2]: S[name][2](w)
    if name == "validate": w.commit("a", "validated")
    if name == "purge": w.button("a", "not", "ledger", "purge", "not")
    must(w, "b", "mint", "dec", w.title())
    if name != "validate": must(w, "a", "mint", "dec", w.title())
    return r, seen

def points(steps):
    """The plans one dry run gives: a kill just before a read leaves what a kill before the next write leaves, so only
    writes count; of git's loose objects and of the derived index, the first and the last two stand for the others."""
    def git(s): return next((x for x in s.split(" ")[3:] if x[:1] != "-" and "=" not in x and "/" not in x), "")
    def writes(s): return git(s) not in READS if "Popen" in s else not re.fullmatch(r"\d+ open \d+", s) and not re.search(r"engine\.(log|json|lock)", s)
    got = [n for n, s in enumerate(steps, 1) if writes(s)]
    for part in ("/objects/", "tessr-objects", "/.git/tessera/index"):
        some = [n for n in got if part in steps[n - 1]]; got = [n for n in got if n not in some or n in (*some[:2], *some[-2:])]
    count = {x: sum(1 for s in steps if "Popen" in s and git(s) == x) for x in ("push", "fetch")}
    return [f"kill-{n}" for n in got] + [f"{m}-{x}-{k}" for x in count for k in range(1, count[x] + 1) for m in ("fail", "lost", "stop", "stopafter")]

def injector(plan):
    if plan.startswith("kill-"): return lambda w: w.kill_at("a", int(plan[5:]))
    m, x, k = plan.split("-"); return lambda w: w.fault("a", m, x, int(k))

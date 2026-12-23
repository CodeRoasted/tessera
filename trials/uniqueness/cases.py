"""The scenarios, one way each, named by the rule that must close it. A case acts; truth.judge gives the verdict. `may`: the
product may refuse; `must`: the work is legitimate, and a refusal has to lead out. @case(rule, shape…) registers it."""
import re, shutil
from lib import World, WIP_HEAD, REG, config
from out import must, must_validate

CASES = {}
def case(rule, keys="dec not", clones="ab", **shape):
    def reg(f): CASES[f.__name__] = (rule, dict(keys=tuple(keys.split()), clones=clones, **shape), f); return f
    return reg

def lost_grants(w, landed=(2,), top=3):
    """b sees DEC-1; a is given DEC-2 to DEC-<top>, and lands those listed. Returns the heads by counter."""
    heads = {}; w.mint("b"); heads[1] = w.head("dec")
    for n in range(2, top + 1):
        w.mint("a"); heads[n] = w.head("dec"); f = next((w.root / "a/docs/dec").glob(f"DEC-{n:03}-*.md"))
        if n not in landed: f.unlink()
    w.land("a"); return heads

# -- R0: the compare-and-swap and its read-back -------------------------------------------------------------------------
@case("R0")
def two_at_once(w):
    for _ in range(3):
        ps = [(i, w.popen(c, w.commands[i]["argv"])) for c in "ab" for i in [w.begin(c, ("mint", "dec", w.title(), "--also", w.title()))]]
        for i, p in ps: w.end(i, p)
    must(w, "a", "mint", "dec", w.title())
@case("R0")
def answer_lost(w):
    for mode, word in (("lost", "push"), ("fail", "push"), ("stopafter", "push"), ("stop", "push"), ("lost", "fetch"), ("stopafter", "fetch")):
        w.fault("a", mode, word); w.mint("a"); w.unfault("a"); w.mint("b"); must(w, "a", "mint", "dec", w.title())
@case("R0")
def forced_past(w):
    """a holds its push while b mints: a's head is stale when the push goes."""
    import weave
    weave.held(w, "a", ("mint", "dec", w.title()), "push", lambda: w.mint("b"))
@case("R0", "dec not wip lexicon", "abc")
def several_ledgers(w):
    for c in "abc": w.mint(c, "dec"); w.mint(c, "wip"); w.mint(c, "lexicon"); w.mint(c, "not")
    w.drafting("a", "f")
    for k in w.keys: w.mint("a", k)
    must_validate(w, "a"); w.mint("b", "wip"); w.mint("c", "lexicon")

# -- R1: no ledger starts, and none is put back, without a person's word -------------------------------------------------
@case("R1", start=False)
def first_ledger_silent(w):
    for a in (("mint", "dec", w.title()), ("sync",), ("init", "--defaults"), ("setup", "converge")): w.run("a", *a)
@case("R1", start=False)
def first_ledger_led(w):
    must(w, "a", "mint", "dec", w.title()); must(w, "b", "mint", "dec", w.title()); must(w, "b", "mint", "not", w.title())
@case("R1")
def deleted_fresh_clone(w):
    w.mint("a"); w.mint("a"); w.delete("dec"); w.clone("d"); w.mint("d"); must(w, "d", "mint", "dec", w.title()); w.mint("b")
@case("R1")
def put_back_from_behind(w):
    """The trace of the TLA+ report, 4.1: b, one grant behind, meets the refusal first."""
    w.mint("b"); w.mint("a"); w.delete("dec"); must(w, "b", "mint", "dec", w.title()); w.mint("a")
@case("R1")
def reset_from_behind(w):
    w.mint("b"); w.mint("a"); w.delete("dec"); r = w.run("b", "ledger", "reset", "dec", "--plan")
    for n in r.nexts:
        if "git push" in n: w.sh("b", n[n.index("git push"):])
    w.button("b", "dec", "ledger", "reset", "dec"); w.mint("b")
@case("R1")
def best_clone_gone(w):
    w.mint("b"); w.mint("a"); w.land("a"); w.mint("a"); w.delete("dec"); w.stop("a"); shutil.rmtree(w.root / "a"); w.names.remove("a")
    must(w, "b", "mint", "dec", w.title())
@case("R1")
def mirror_of_branches(w):
    """A copy without refs/tessera: a new numbering there, in silence."""
    w.mint("a"); w.git(w.root, "clone", "-q", "--bare", "r.git", "m.git"); w.hook("m.git"); w.clone("m", w.root / "m.git"); w.facts.update(fork=True, upstream=str(w.root / "r.git"))
    w.mint("m"); must(w, "m", "mint", "dec", w.title())
@case("R1")
def fork_with_upstream(w):
    """gh repo fork in a clone that saw the ledger: origin is the fork, upstream holds the numbers."""
    w.mint("a"); w.git(w.root, "clone", "-q", "--bare", "r.git", "m.git"); w.hook("m.git"); w.git("a", "remote", "rename", "origin", "upstream"); w.git("a", "remote", "add", "origin", str(w.root / "m.git")); w.git("a", "fetch", "-q", "origin")
    w.facts.update(fork=True, upstream=str(w.root / "r.git")); must(w, "a", "mint", "dec", w.title()); w.mint("b")
@case("R1")
def url_set_to_a_fork(w):
    w.mint("a"); w.mint("b"); w.git(w.root, "clone", "-q", "--bare", "r.git", "m.git"); w.hook("m.git"); w.git("a", "remote", "set-url", "origin", str(w.root / "m.git"))
    w.facts.update(fork=True, upstream=str(w.root / "r.git")); must(w, "a", "mint", "dec", w.title()); w.mint("b")
@case("R1", "dec", "a", local=True)
def published_late(w):
    """Local mode, then a remote: a fresh clone mints before the ledger is published."""
    w.mint("a"); p = w.root / "a/.tessera/registries.toml"; p.write_text(config(w.keys)); w.git("a", "add", ".tessera"); w.git("a", "commit", "-qm", "a remote"); w.git("a", "push", "-q", "origin", "main"); w.local = False
    w.clone("b"); w.mint("b"); w.run("a", "setup", "converge"); w.mint("b"); must(w, "a", "mint", "dec", w.title()); w.pull("b"); w.mint("b")
@case("R1", "dec", "a", local=True)
def published_then_deleted(w):
    """A ledger published from Local mode, used by others, then deleted: the old local head is not published again."""
    w.mint("a"); p = w.root / "a/.tessera/registries.toml"; p.write_text(config(w.keys)); w.git("a", "add", "-A"); w.git("a", "commit", "-qm", "a remote"); w.git("a", "push", "-q", "origin", "main"); w.local = False
    w.run("a", "setup", "converge"); w.clone("b"); w.mint("b"); w.delete("dec"); w.run("a", "setup", "converge"); w.mint("a"); must(w, "a", "mint", "dec", w.title())
@case("R1", "dec", "a", local=True)
def two_local_publish(w):
    w.clone("b"); w.limit("several clones in Local mode, each its own authority"); w.word("b", "setup", "converge", answer="y"); w.mint("a"); w.mint("b"); p = w.root / "a/.tessera/registries.toml"; p.write_text(config(w.keys))
    w.git("a", "add", ".tessera"); w.git("a", "commit", "-qm", "a remote"); w.git("a", "push", "-q", "origin", "main"); w.run("a", "setup", "converge"); w.git("b", "stash", "-qu"); w.git("b", "pull", "-q"); w.run("b", "setup", "converge"); w.mint("b")
@case("R1", "dec")
def remote_to_local(w):
    """The configuration moves to Local mode; b is behind the remote's own ledger."""
    w.mint("b"); w.mint("a"); p = w.root / "a/.tessera/registries.toml"; p.write_text(config(w.keys, None)); w.git("a", "add", ".tessera"); w.git("a", "commit", "-qm", "local"); w.git("a", "push", "-q", "origin", "HEAD:main"); w.pull("b"); w.hook("b")
    w.flags.add("to local"); must(w, "b", "mint", "dec", w.title())
@case("R1")
def one_registry_waits(w):
    w.mint("a", "not"); w.mint("a"); w.land("a"); w.delete("not"); w.clone("d"); w.facts["restart"] = False
    must(w, "d", "mint", "dec", w.title()); w.mint("d", "not")
@case("R1", "dec not", start=False)
def validation_starts(w):
    w.drafting("a", "f"); w.mint("a"); w.commit("a"); r = w.run("a", "draft", "stop", "--plan"); d = re.search(r"^digest (\w+)", r.out, re.M)
    if d: w.run("a", "draft", "stop", "--digest", d[1])
    must_validate(w, "a"); must(w, "b", "mint", "dec", w.title())
@case("R1")
def shallow_and_deleted(w):
    """Depth 1 hides that DEC-2 landed after the declaration."""
    w.mint("a"); w.land("a"); w.mint("a"); w.land("a"); w.file("a", "docs/x.md", w.title()); w.land("a"); w.mint("a"); w.delete("dec"); w.clone("d", f"file://{w.root}/r.git", "--depth", "1")
    w.word("d", "setup", "converge", answer="y"); w.run("d", "setup", "converge", "--new-ledger", "dec")
    if w.head("dec"): w.limit("a wrong word") if not (w.root / "d/.git/shallow").exists() else w.stuck.append("R1 a clone of depth 1 started a ledger over landed numbers it could not see")
    w.mint("d")
@case("R1", "dec", "a", local=True)
def local_ref_deleted(w):
    w.mint("a"); w.mint("a"); w.delete("dec", "a"); w.mint("a"); must(w, "a", "mint", "dec", w.title())
@case("R1", "dec lexicon")
def names_deleted(w):
    w.mint("b", "lexicon"); w.mint("a", "lexicon"); w.delete("lexicon"); w.clone("d"); w.mint("d", "lexicon"); must(w, "b", "mint", "lexicon", w.title())
@case("R1")
def wrong_word(w):
    w.limit("a wrong word"); w.mint("a"); w.delete("dec"); w.clone("d"); w.word("d", "setup", "converge", answer="y"); w.mint("d")
@case("R6")
def replaced_then_deleted(w):
    """a's mark is on one history, its view on another, then the ref goes: which head does the word put back?"""
    h = lost_grants(w, (), 3); w.rewind("dec", h[1]); w.limit("a rewound ledger, in a clone that never saw what was lost"); w.mint("b"); w.mint("b"); w.mint("b"); w.git("a", "fetch", "-q", "origin", "+refs/tessera/alloc/dec:refs/tessera/fetched/origin/dec"); w.saw("a")
    w.delete("dec"); before = {r["id"] for r in w.reports}; w.word("a", "setup", "converge", answer="y"); w.mint("a"); w.mint("a"); again = sorted({r["id"] for r in w.reports[6:]} & before)
    if again: w.limit("OPEN: a mark and a view on two histories, then the ref deleted: the head put back drops the other's grants"); w.hits.append(f"{', '.join(again)} given again after the word")
@case("R1")
def whole_mirror(w):
    w.limit("a copy that holds refs/tessera too"); w.mint("a"); w.git(w.root, "clone", "-q", "--mirror", "r.git", "m.git"); w.hook("m.git"); w.clone("m", w.root / "m.git"); w.mint("m"); w.mint("a")

# -- R2: no number at or below one that landed above the counter --------------------------------------------------------
@case("R2")
def rewound_by_one(w):
    h = lost_grants(w, (2,), 2); w.rewind("dec", h[1]); w.git("b", "fetch", "-q"); w.mint("b"); must(w, "b", "mint", "dec", w.title())
@case("R2")
def rewound_by_two(w):
    h = lost_grants(w, (3,), 3); w.rewind("dec", h[1]); w.mint("b"); must(w, "b", "mint", "dec", w.title())
@case("R2")
def idle_clone(w):
    """b has fetched nothing since the counter was 1: its own origin/main shows no number."""
    h = lost_grants(w, (2, 3), 3); w.rewind("dec", h[1]); w.mint("b"); w.file("b", "docs/dec/loose.md", w.title()); w.git("b", "add", "-A"); w.run("b", "adopt", "docs/dec/loose.md")
@case("R2")
def pushes_first(w):
    """b wrote the ledger's last two commits: its mint pushes before any fetch."""
    w.mint("b"); w.mint("b"); one = w.head("dec"); w.mint("a"); w.land("a"); w.rewind("dec", one); w.stop("b"); w.mint("b"); w.mint("b")
@case("R2", clones="ab")
def rewound_validation(w):
    h = lost_grants(w, (2,), 2); w.rewind("dec", h[1]); w.clone("d"); w.drafting("d", "f"); w.mint("d"); w.validate("d"); must_validate(w, "d")
@case("R2")
def rewound_adoptions(w):
    h = lost_grants(w, (2,), 2); w.rewind("dec", h[1]); w.clone("d"); w.hand("d", "dec", 2); w.file("d", "docs/dec/loose.md", w.title()); w.git("d", "add", "-A")
    other = next(f for f in (w.root / "d/docs/dec").glob("DEC-002-*") if f.name.endswith(f"tok{w.tok-1:03}.md")).name; w.run("d", "adopt", f"docs/dec/{other}"); w.run("d", "adopt", "docs/dec/loose.md")
@case("R2")
def landed_then_removed(w):
    h = lost_grants(w, (2,), 2); next((w.root / "a/docs/dec").glob("DEC-002-*")).unlink(); w.land("a", "remove"); w.rewind("dec", h[1]); w.clone("d"); w.mint("d"); must(w, "d", "mint", "dec", w.title())
@case("R2")
def by_hand_claimed(w):
    w.mint("a"); w.land("a"); w.hand("b", "dec", 7); w.land("b"); w.file("a", "docs/dec/loose.md", w.title()); w.land("a"); w.mint("a"); must(w, "a", "mint", "dec", w.title()); w.mint("b")
@case("W")
def by_hand_claimed_from_a_branch(w):
    """The clone that meets the landed number stands on a branch with a commit of its own: no fast-forward."""
    w.mint("a"); w.land("a"); w.hand("b", "dec", 7); w.land("b"); w.git("a", "switch", "-qc", "f"); w.file("a", "docs/x.md", w.title()); w.commit("a"); must(w, "a", "mint", "dec", w.title())
@case("R2")
def lost_number_below_the_counter(w):
    """The ledger is gone with the clone that saw DEC-2 and DEC-3; its owner starts above 3, as told; then a file by hand states DEC-2."""
    lost_grants(w, (), 3); w.delete("dec"); w.stop("a"); shutil.rmtree(w.root / "a"); w.names.remove("a"); w.limit("OPEN: a file that states a lost number at or below the counter is adopted at it, after a reset with --floor"); w.button("b", "dec", "ledger", "reset", "dec", "--floor", "3"); f = w.hand("b", "dec", 2); w.git("b", "add", "-A"); w.run("b", "adopt", f)
@case("R2")
def mistake_taken_out(w):
    w.mint("a"); w.land("a"); w.facts["mistake"] = w.hand("b", "dec", 9000); w.land("b"); must(w, "a", "mint", "dec", w.title()); w.pull("b"); must(w, "b", "mint", "dec", w.title())
@case("R2")
def by_hand_removed(w):
    w.mint("a"); w.land("a"); p = w.hand("b", "dec", 4); w.land("b"); (w.root / "b" / p).unlink(); w.land("b", "gone"); must(w, "a", "mint", "dec", w.title())
    for _ in range(3): w.mint("a")
@case("R2")
def between_fetch_and_push(w):
    """DEC-2 lands on main after b fetched and before b pushes."""
    import weave
    h = lost_grants(w, (), 2); w.rewind("dec", h[1]); doc = next(r["doc"] for r in w.reports if r["id"] == "DEC-2"); w.hand("a", "dec", 2, doc)
    weave.held(w, "b", ("mint", "dec", w.title()), "push", lambda: w.land("a")); w.facts["landed between"] = False
    must(w, "b", "mint", "dec", w.title())
@case("R2")
def by_hand_between(w):
    """A number written by hand lands between the fetch and the push of an adoption: the number goes to the file that landed."""
    import weave
    w.mint("a"); w.land("a"); w.pull("b"); w.file("b", "docs/dec/loose.md", w.title()); w.git("b", "add", "-A"); w.hand("a", "dec", 2); w.facts["landed between"] = True
    r = weave.held(w, "b", ("adopt", "docs/dec/loose.md"), "push", lambda: w.land("a"))
    if r.rc:
        from out import step
        w.commit("b"); w.pull("b"); step(w, "b", r, r.argv); w.run("b", "adopt", "docs/dec/loose.md"); w.mint("b")
@case("R2")
def shallow_and_rewound(w):
    h = lost_grants(w, (2,), 2); w.rewind("dec", h[1]); w.clone("d", f"file://{w.root}/r.git", "--depth", "1"); w.mint("d")
@case("R2", "dec", "a", local=True)
def by_hand_in_local_mode(w):
    w.mint("a"); w.commit("a"); w.hand("a", "dec", 3); w.commit("a"); w.flags.add("hand local"); w.mint("a"); must(w, "a", "mint", "dec", w.title()); w.mint("a"); w.mint("a")
@case("R2")
def nobody_else_refused(w):
    """A gap left by an adoption, a checkout and an origin/main that are behind: each mint gives the next number."""
    w.hand("a", "dec", 20); w.git("a", "add", "-A"); must(w, "a", "adopt", "docs/dec"); w.land("a"); r = w.mint("b"); w.mint("a"); w.land("a")
    if r.rc: w.stuck.append(f"R2 refused with nothing lost: {r.err[:200]}")
    must(w, "b", "mint", "dec", w.title())

# -- R3: the greatest counter on record -----------------------------------------------------------------------------------
def purged(w):
    """The floor stands at 2, and the head put back at 1, by a clone that saw no more."""
    w.mint("b"); one = w.head("dec"); w.mint("a"); w.rewind("dec", one); w.flags.add("purged"); r = w.purge("a"); w.redeclare("a"); w.pull("b"); return r
def by_hand(w, c):
    """Where no printed line put the ledger back, a person pushes the head this clone last saw."""
    mine = [s for n, k, s, _ in w.seen if n == c and k == "dec"]
    if mine and not w.head("dec"): w.git(c, "push", "-q", "origin", f"{mine[-1]}:refs/tessera/alloc/dec", check=False)
@case("R3")
def purge_undone(w):
    r = purged(w); m = re.search(r"then (tessr ledger reset .*)", r.out)
    x = w.sh("a", m[1]) if m else r
    for n in x.nexts:
        if "git push" in n: w.sh("a", n[n.index("git push"):])
    by_hand(w, "b")
    w.mint("a"); must(w, "b", "mint", "dec", w.title())
@case("R3")
def reset_below_floor(w):
    w.mint("b"); w.mint("a"); w.flags.add("purged"); w.purge("a"); w.redeclare("a"); w.pull("b"); r = w.run("b", "ledger", "reset", "dec", "--plan")
    for n in r.nexts:
        if "git push" in n: w.sh("b", n[n.index("git push"):])
    by_hand(w, "b")
    w.mint("b"); w.file("b", "docs/dec/loose.md", w.title()); w.git("b", "add", "-A"); w.run("b", "adopt", "docs/dec/loose.md"); must(w, "b", "mint", "dec", w.title())
@case("R3")
def reset_below_cleared(w):
    w.mint("b"); w.mint("a"); w.flags.add("cleared"); w.clear("a"); w.git("a", "revert", "--no-edit", "HEAD"); w.git("a", "push", "-q", "origin", "HEAD:main"); w.pull("b"); r = w.run("b", "ledger", "reset", "dec", "--plan")
    for n in r.nexts:
        if "git push" in n: w.sh("b", n[n.index("git push"):])
    by_hand(w, "b")
    w.mint("b"); w.drafting("b", "f"); w.mint("b"); w.validate("b")
def rewound_head(w):
    """a is given DEC-1 to DEC-3; the remote's ledger goes back to counter 2."""
    for _ in range(3): two = w.head("dec"); w.mint("a")
    w.rewind("dec", two); return two
@case("R3")
def purged_while_rewound(w):
    """The floor records 3, from a's mark; the head deleted stood at 2, and is pushed back by hand (ADR-34.2.6)."""
    two = rewound_head(w); w.flags.add("purged"); w.purge("a"); w.git("a", "push", "-q", "origin", f"{two}:refs/tessera/alloc/dec"); w.redeclare("a"); w.mint("a"); must(w, "a", "mint", "dec", w.title())
@case("R3")
def cleared_while_rewound(w):
    """The same with a clear: its witness records 3."""
    two = rewound_head(w); w.flags.add("cleared"); w.clear("a"); w.git("a", "push", "-q", "origin", f"{two}:refs/tessera/alloc/dec"); w.redeclare("a"); w.mint("a"); must(w, "a", "mint", "dec", w.title())
@case("R3")
def purge_then_new_ledger(w):
    w.mint("a"); w.mint("a"); w.flags.add("purged"); w.purge("a"); w.redeclare("a"); w.facts["restart"] = True; w.clone("d"); w.word("d", "setup", "converge", answer="y"); must(w, "d", "mint", "dec", w.title()); must(w, "a", "mint", "dec", w.title())
@case("R3")
def clear_then_reinstall(w):
    w.mint("a"); w.mint("b"); w.flags.add("cleared"); w.clear("a"); w.redeclare("a"); w.pull("b"); w.facts["restart"] = True; w.clone("d"); w.word("d", "setup", "converge", answer="y"); must(w, "d", "mint", "dec", w.title()); must(w, "b", "mint", "dec", w.title())
@case("R3")
def cleared_twice(w):
    """The second clear finds no ledger of dec: its witness must keep the first one's counter."""
    w.mint("a"); w.mint("a"); w.flags.add("cleared"); w.clear("a"); full = w.facts["config"]; (w.root / "a/.tessera").mkdir(exist_ok=True); (w.root / "a/.tessera/registries.toml").write_text(config(["not"])); shutil.rmtree(w.root / "a/docs/dec", ignore_errors=True); w.land("a", "not alone")
    w.word("a", "setup", "converge", answer="y"); w.clear("a"); w.facts["config"] = full; w.redeclare("a"); w.facts["restart"] = True; must(w, "a", "mint", "dec", w.title())
@case("R3")
def purged_twice(w):
    """Purged at 2, undone at 1, purged again: the floor never falls."""
    purge_undone(w); w.facts.pop("config"); w.purge("b"); w.redeclare("b"); w.facts["restart"] = True; must(w, "b", "mint", "dec", w.title())
@case("R6")
def cleared_after_a_rewind(w):
    """a saw DEC-3; the ledger is rewound to 1; a clears. The witness has to hold what a saw."""
    h = lost_grants(w, (), 3); w.rewind("dec", h[1]); w.flags.add("cleared"); w.clear("a"); w.redeclare("a"); w.facts["restart"] = True; w.word("a", "setup", "converge", answer="y"); w.mint("a"); w.mint("a")
@case("R3", clones="abc")
def ended_and_undone_past_an_idle_clone(w):
    """a, given 1 and 2, runs nothing while c ends the ledger with 3 on record and undoes it: a pushes first, or is held before its push."""
    import weave
    for end in ("purge", "clear"):
        w.mint("a"); w.mint("a"); two = w.head("dec"); w.mint("c"); w.rewind("dec", two); w.flags.add(end + "d")
        def undo(): (w.purge if end == "purge" else w.clear)("c"); w.git("c", "push", "-q", "origin", f"{two}:refs/tessera/alloc/dec"); w.redeclare("c")
        if end == "purge": undo(); w.mint("a")
        else: w.run("b", "system", "fetch"); w.file("b", "docs/dec/loose.md", w.title()); w.git("b", "add", "-A"); weave.held(w, "b", ("adopt", "docs/dec/loose.md"), "push", undo)
@case("R3", "dec not", "a", local=True)
def ended_in_local_mode_then_a_remote(w):
    """DEC-2, given in Local mode and never landed, is on record in a floor that only this clone holds."""
    w.mint("a"); w.mint("a"); p = w.root / "a/.tessera/registries.toml"; p.write_text(config(["not"], None)); shutil.rmtree(w.root / "a/docs/dec"); w.commit("a"); w.flags.add("purged"); w.button("a", "dec", "ledger", "purge", "dec")
    p.write_text(config(w.keys)); w.commit("a"); w.git("a", "push", "-q", "origin", "main"); w.local = False; w.facts["restart"] = True
    w.word("a", "setup", "converge", answer="y"); w.mint("a"); w.clone("b"); w.mint("b")
@case("R3")
def purge_by_mistake_while_minting(w):
    """b mints while a's purge pushes: the floor or the ledger, never neither."""
    import weave
    w.mint("a"); w.mint("b"); w.undeclare("a", "dec"); w.flags.add("purged"); r = w.run("a", "ledger", "purge", "dec", "--plan"); d = re.findall(r"^digest (\w+)", r.out, re.M)[-1]
    weave.held(w, "a", ("ledger", "purge", "dec", "--confirm", "dec", "--digest", d), "push", lambda: w.mint("b")); w.redeclare("a"); w.facts["restart"] = True; must(w, "b", "mint", "dec", w.title())

# -- R4: a place holds one entry ----------------------------------------------------------------------------------------
@case("R4", "dec wip")
def one_key_two_titles(w):
    a = w.title(); w.run("a", "mint", "wip", f"{a} login"); w.run("b", "mint", "wip", f"{a}, login"); must(w, "b", "mint", "wip", f"{a}, login")
@case("R4", "dec wip")
def one_key_at_once(w):
    import weave
    a = w.title(); weave.held(w, "b", ("mint", "wip", f"{a}, login"), "push", lambda: w.run("a", "mint", "wip", f"{a} login"))
@case("R4", "dec wip")
def draft_of_a_held_key(w):
    a = w.title(); w.run("a", "mint", "wip", f"{a} login"); w.drafting("b", "f"); w.run("b", "mint", "wip", f"{a}, login"); w.commit("b"); w.validate("b"); must_validate(w, "b")
@case("R4", "dec wip")
def row_of_a_held_key(w):
    a = w.title(); w.run("a", "mint", "wip", f"{a} login"); (w.root / "b/docs/wip.md").write_text(WIP_HEAD + f"| {a}, login |  |\n"); w.git("b", "add", "-A"); w.run("b", "adopt", f"docs/wip.md#{a}-login"); w.run("b", "adopt", "docs/wip.md")
@case("R4", "dec wip")
def two_rows_one_commit(w):
    (w.root / "a/docs/wip.md").write_text(WIP_HEAD + "| Straße tok900 |  |\n| STRASSE tok900 |  |\n"); w.git("a", "add", "-A"); w.run("a", "adopt", "docs/wip.md"); w.mint("a", "wip")
@case("R4", "dec wip", temporary=True)
def removed_row_comes_back(w):
    a = w.title(); w.run("a", "mint", "wip", a); w.land("a"); (w.root / "a/docs/wip.md").write_text(WIP_HEAD); w.land("a", "done"); w.run("a", "mint", "wip", a); w.run("a", "sync"); w.run("a", "mint", "wip", a); w.pull("b"); must(w, "b", "mint", "wip", a)
@case("R4")
def path_moved_onto(w):
    """NOT-1 was moved to NOT-2.md and landed; b mints NOT-2."""
    w.mint("a", "not"); w.land("a"); w.git("a", "mv", "docs/not/NOT-1.md", "docs/not/NOT-2.md"); w.land("a", "move"); w.run("a", "sync"); w.mint("b", "not"); w.file("b", "docs/not/x.md", w.title()); w.git("b", "add", "-A"); w.run("b", "adopt", "docs/not/x.md")
def two_loose(w):
    """NOT-1 at x.md, landed; NOT-2 at y.md, given to b and not landed."""
    for c, f in (("a", "x"), ("b", "y")): w.file(c, f"docs/not/{f}.md", w.title()); w.git(c, "add", "-A"); w.run(c, "adopt", f"docs/not/{f}.md"); c == "a" and w.land("a")
@case("R4")
def moved_onto_a_held_path(w):
    """NOT-1 moves to the path the ledger holds for NOT-2: git proves the move, and sync would record it."""
    two_loose(w); w.git("a", "mv", "docs/not/x.md", "docs/not/y.md"); w.land("a", "move"); w.run("a", "sync"); w.run("a", "check"); w.run("b", "check")
@case("R4")
def relinked_onto_a_held_path(w):
    two_loose(w); w.git("a", "mv", "docs/not/x.md", "docs/not/y.md"); (w.root / "a/docs/not/y.md").write_text(f"# {w.title()}\n"); w.git("a", "add", "-A"); w.run("a", "relink", "NOT-1", "docs/not/y.md"); w.land("a"); w.run("a", "sync"); w.run("a", "check")
@case("R4", clones="ab")
def one_path_two_adoptions(w):
    w.limit("one path adopted on two branches")
    for c in "ab": w.file(c, "docs/not/setup.md", w.title()); w.git(c, "add", "-A"); w.run(c, "adopt", "docs/not/setup.md")
@case("R4", clones="ab")
def one_path_two_drafts(w):
    """The same path drafted in two clones, two documents: the second is a conflict, then has a place of its own."""
    for c in "ab": w.drafting(c, c + "1"); w.file(c, "docs/not/setup.md", w.title()); w.git(c, "add", "-A"); w.run(c, "adopt", "docs/not/setup.md")
    for c in "ab": w.validate(c)

# -- R5: a map line is a draft's by its title or its place ---------------------------------------------------------------
def draft(w, c, branch, key="dec", title=None): w.git(c, "switch", "-qc", branch, "origin/main"); w.run(c, "draft", "start"); r = w.mint(c, key, title); w.commit(c, "draft"); w.push(c); return r
def same_part(w):
    """b is given a's clone part, as chance or a copied disk gives it."""
    for c in "ab": w.run(c, "status")
    w.stop("b"); a = (w.root / "a/.git/tessera/clone-id").read_text(); f = w.root / "b/.git/tessera/clone-id"; f.write_text(a[:6] + f.read_text()[6:]); w.log.append("# b has a's clone part")
@case("R5")
def same_clone_part(w):
    same_part(w); draft(w, "a", "f"); draft(w, "b", "g"); w.validate("a"); must_validate(w, "b")
    c = w.run("b", "check", "--tree", "HEAD")
    if c.rc: w.stuck.append(f"check after both validations: {c.err[:240]}")
@case("R5", "dec wip lexicon not")
def same_part_rows_and_names(w):
    same_part(w)
    for k in ("wip", "lexicon", "not"): draft(w, "a", "f" + k, k); draft(w, "b", "g" + k, k); w.validate("a"); must_validate(w, "b")
@case("R5", clones="a")
def sequence_lost(w):
    draft(w, "a", "f", "not"); w.validate("a"); w.stop("a"); (w.root / "a/.git/tessera/provisional.json").unlink(missing_ok=True); draft(w, "a", "g", "not"); must_validate(w, "a")
@case("R5", clones="a")
def clone_from_a_backup(w):
    git, saved = w.root / "a/.git", w.root / "saved"; draft(w, "a", "e"); w.stop("a"); shutil.copytree(git, saved, symlinks=True); draft(w, "a", "f"); w.validate("a"); w.stop("a")
    for p in git.iterdir(): shutil.rmtree(p) if p.is_dir() else p.unlink()
    shutil.copytree(saved, git, symlinks=True, dirs_exist_ok=True); w.forget("a"); w.git("a", "reset", "-q", "--hard"); w.git("a", "clean", "-qfd"); draft(w, "a", "g"); must_validate(w, "a")
@case("R5")
def one_title_two_drafts(w):
    w.limit("two drafts that share a provisional id and a title"); same_part(w); t = w.title(); draft(w, "a", "f", "not", t); draft(w, "b", "g", "not", t); w.validate("a"); w.validate("b")
@case("R5", clones="abc")
def validated_by_two(w):
    """One branch, two clones, then the branch merged late: one number."""
    draft(w, "a", "f"); w.file("a", "docs/not/loose.md", w.title()); w.run("a", "adopt", "docs/not/loose.md"); w.commit("a"); w.push("a"); w.git("b", "fetch", "-q"); w.git("b", "switch", "-q", "f"); w.git("c", "fetch", "-q"); w.git("c", "switch", "-q", "f")
    w.validate("a"); w.mint("b"); must_validate(w, "b"); w.land("b"); must_validate(w, "c")
@case("R5", clones="abc")
def retitled_then_validated(w):
    draft(w, "a", "f"); w.git("b", "fetch", "-q"); w.git("b", "switch", "-q", "f"); w.validate("a"); f = next((w.root / "b/docs/dec").glob("DEC-draft-*")); old = f.read_text(); f.write_text(old.replace("tok", "Retitled tok", 1)); w.commit("b", "retitle"); w.flags.add("retitled in a commit"); must_validate(w, "b")
@case("R5")
def landed_retitled_then_validated(w):
    """a's document lands under a new title; the branch that still holds the draft is validated late: one number."""
    draft(w, "a", "f"); w.git("b", "fetch", "-q"); w.git("b", "switch", "-q", "f"); w.validate("a"); f = next((w.root / "a/docs/dec").glob("DEC-001-*")); n = f.with_name("DEC-001-better-name.md"); n.write_text(f.read_text().replace("tok", "Better tok", 1)); f.unlink()
    w.git("a", "add", "-A"); w.run("a", "relink", "DEC-1", "docs/dec/DEC-001-better-name.md"); w.land("a"); w.run("a", "sync"); must_validate(w, "b")
@case("R5")
def one_earlier_title(w):
    """Two documents under one id, each drafted as `Decision`, then retitled apart: is an earlier title enough?"""
    w.limit("OPEN: two drafts that share a provisional id and an earlier title, then retitled apart"); same_part(w); t = "Decision"
    for c, b in (("a", "f"), ("b", "g")):
        draft(w, c, b, title=t); f = next((w.root / c / "docs/dec").glob("DEC-draft-*")); f.write_text(f.read_text().replace(t, w.title())); w.commit(c, "retitle")
    w.validate("a"); w.validate("b")
@case("R5")
def drafted_file_moved(w):
    """A drafted adoption, validated in a, moved in b with its line edited: one number."""
    w.git("a", "switch", "-qc", "f"); w.run("a", "draft", "start"); w.file("a", "docs/not/loose.md", w.title()); w.run("a", "adopt", "docs/not/loose.md"); w.commit("a"); w.push("a"); w.git("b", "fetch", "-q"); w.git("b", "switch", "-q", "f"); w.validate("a")
    w.git("b", "mv", "docs/not/loose.md", "docs/not/other.md"); m = w.root / "b/.tessera/moves"; m.write_text(m.read_text().replace("loose.md", "other.md")); w.commit("b", "move"); must_validate(w, "b")
@case("R5")
def landed_history_is_not_the_drafts(w):
    same_part(w); draft(w, "a", "f"); draft(w, "b", "g"); w.validate("a"); w.land("a"); w.pull("b"); must_validate(w, "b")
@case("R5")
def draft_place_taken(w):
    """b's committed draft of a path that a adopts meanwhile, moved as the line says: never a's number."""
    w.git("b", "switch", "-qc", "g"); w.run("b", "draft", "start"); w.file("b", "docs/not/loose.md", w.title()); w.run("b", "adopt", "docs/not/loose.md"); w.commit("b")
    w.file("a", "docs/not/loose.md", w.title()); w.git("a", "add", "-A"); w.run("a", "adopt", "docs/not/loose.md"); w.validate("b")
    w.git("b", "mv", "docs/not/loose.md", "docs/not/other.md"); m = w.root / "b/.tessera/moves"; m.write_text(m.read_text().replace("loose.md", "other.md")); w.commit("b", "move"); must_validate(w, "b")
    r = w.run("b", "resolve", "NOT-1")
    if "other.md" in r.out: w.stuck.append("R5 NOT-1, given to a's file, answers b's docs/not/other.md")
@case("R5")
def stale_citation_of_two(w):
    same_part(w); r = draft(w, "a", "f"); pid = re.search(r"DEC-draft-\S+", r.out)[0]; draft(w, "b", "g"); w.validate("a"); must_validate(w, "b"); w.git("a", "switch", "-qc", "h", "origin/main"); p = w.file("a", "docs/note.md", w.title(), f"\nSee {pid}.\n"); w.commit("a"); before = (w.root / "a" / p).read_text()
    w.run("a", "fix"); w.run("a", "sync")
    if (w.root / "a" / p).read_text() != before and len({x["id"] for x in w.reports}) > 1: w.stuck.append("R5 a citation of an id two documents had was rewritten to one of them")

# -- R6: nothing rests on a ledger that lacks a grant this clone saw ------------------------------------------------------
@case("R6")
def rewound_and_seen(w):
    h = lost_grants(w, (), 3); w.rewind("dec", h[1]); w.mint("a"); w.git("a", "fetch", "-q"); w.stop("a"); w.mint("a"); must(w, "a", "mint", "dec", w.title()); w.mint("b")
@case("R6")
def replaced_and_seen(w):
    """The ledger goes back to 1 and another clone is given the lost numbers: two histories."""
    h = lost_grants(w, (), 3); w.rewind("dec", h[1]); w.limit("a rewound ledger, in a clone that never saw what was lost"); w.mint("b"); w.mint("a"); must(w, "a", "mint", "dec", w.title())
@case("R6")
def reads_after_a_loss(w):
    """Deleted and replaced: no read answers from it, twice, in a new engine too."""
    w.mint("a"); w.mint("a"); w.run("a", "retire", "DEC-1", "--force", "--now"); w.land("a")
    for how in ("deleted", "replaced"):
        if how == "deleted": w.delete("dec")
        else:
            w.clone("d"); w.word("d", "setup", "converge", "--new-ledger", "dec", answer="y"); w.limit("a wrong word"); w.git("d", "switch", "-qc", "x"); w.mint("d")
        w.run("a", "system", "fetch")
        for _ in range(2):
            for a in (("resolve", "DEC-1"), ("brief", "DEC-2"), ("check",)):
                r = w.run("a", *a)
                if not r.rc: w.stuck.append(f"R6 {how}: `tessr {' '.join(a)}` answers though this clone saw a head the remote lost")
            w.stop("a")
@case("R6")
def killed_before_the_mark(w):
    """The engine dies at each of its last writes; then the ledger is rewound past the grant the clone reported."""
    w.mint("a"); one = w.head("dec")
    w.kill_at("a", "/os.rename high-water"); w.mint("a"); w.unfault("a"); w.mint("a"); w.rewind("dec", one); w.stop("a"); w.mint("a")

# -- K, W: nothing in use is deleted, and what a crash leaves is led out -------------------------------------------------
@case("K")
def validation_killed_late(w):
    """Killed after the final file is written and before the draft file goes: the next run ends it."""
    w.drafting("a", "f"); w.mint("a"); w.commit("a", "draft"); d = re.search(r"^digest (\w+)", w.run("a", "draft", "stop", "--plan").out, re.M)[1]
    w.kill_at("a", "/os.remove DEC-draft"); w.run("a", "draft", "stop", "--digest", d); w.unfault("a")
    w.log.append("# files: " + ", ".join(sorted(f.name for f in (w.root / "a/docs/dec").iterdir()))); must_validate(w, "a")
@case("K")
def pending_number_given_away(w):
    """b wrote DEC-1 by hand, which a was given and has not landed: the check must not hand it over."""
    w.mint("a"); w.commit("a"); w.facts["by hand"] = [w.hand("b", "dec", 1)]; w.git("b", "add", "-A"); r = w.run("b", "check", "--tree", "staged")
    from out import step
    for _ in range(3):
        if r.rc: step(w, "b", r, r.argv); r = w.run("b", "check", "--tree", "staged")
    w.land("b"); w.run("b", "sync"); r = w.run("b", "resolve", "DEC-1"); tok = re.findall(r"tok\d+", w.facts["by hand"][0])[0]
    if tok in r.out: w.stuck.append("K DEC-1, given to a's document, was bound to b's by the printed line")
@case("K")
def relink_now_of_a_pending_number(w):
    w.limit("relink, given to another document"); w.mint("a"); w.push("a"); p = w.hand("b", "dec", 1); w.git("b", "add", "-A"); w.run("b", "relink", "DEC-1", p, "--now")

@case("R5")
def validated_after_a_reset_released_its_number(w):
    """Two drafts were given DEC-1 on two histories; the reset that joins them releases it; neither gets it again."""
    zero = w.head("dec"); draft(w, "a", "f"); draft(w, "b", "g"); w.validate("a", commit=False); w.rewind("dec", zero); w.validate("b", commit=False); w.limit("a rewound ledger, in a clone that never saw what was lost"); n = len(w.reports)
    for c in "ab": w.git(c, "stash", "-qu")
    w.git("a", "switch", "-q", "main"); w.button("a", "dec", "ledger", "reset", "dec"); w.git("a", "switch", "-q", "f")
    for c in "ab": w.validate(c)
    again = [r["id"] for r in w.reports[n:]]
    if len(set(again)) < len(again) or "DEC-1" in again: w.stuck.append(f"R5 after the reset released DEC-1, the two drafts were given {' and '.join(again)}")

def world(name, root, src, plant=""):
    rule, shape, f = CASES[name]; kw = {k: v for k, v in shape.items() if k != "temporary"}
    if shape.get("temporary"):
        old = REG["wip"]; REG["wip"] = old.replace("counter_start = 1\n", 'counter_start = 1\nlifetime = "temporary"\n')
        try: return World(root, src, plant=plant, **kw)
        finally: REG["wip"] = old
    return World(root, src, plant=plant, **kw)

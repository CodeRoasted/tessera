"""A mint takes a path the Ledger already records for another Entry: NOT-1's file was moved to NOT-2.md and sync recorded
it, then a clone without that file mints NOT-2 at NOT-2.md. Two Entries hold one locator, each clone's file is both."""
from dra_lib import run


def case(w):
    w.t("a", "mint", "not", w.title()); w.save("a"); w.git("b", "pull", "-q", "origin", "main"); w.git("b", "switch", "-qc", "g")
    w.git("a", "mv", "docs/not/NOT-1.md", "docs/not/NOT-2.md"); w.save("a"); w.t("a", "sync"); w.t("a", "check")
    w.t("b", "mint", "not", w.title()); w.save("b"); w.t("b", "check"); w.t("a", "system", "fetch"); seen = {}
    for c in "ab":
        r = w.t(c, "brief", "NOT-2"); seen[c] = [t for t in ("tok001", "tok002") if t in r.out.split("== cites")[0]]
    w.log.append("entries: " + w.git("r.git", "show", "refs/tessera/alloc/not:entries").replace("\n", " / "))
    return {"NOT-2": seen} if seen["a"] != seen["b"] else {}


run(case)

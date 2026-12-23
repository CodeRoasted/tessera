"""One clone, `provisional.json` gone and `clone-id` kept: the sequence starts again at 1 under the same clone part.
In a registry whose file names hold no title, both documents take one path and `tessr check` is green in both branches."""
from dra_lib import run


def case(w):
    w.draft("a", "f", "not"); w.validate("a")
    (w.root / "a/.git/tessera/provisional.json").unlink(); w.log.append("[a] $ rm .git/tessera/provisional.json")
    w.draft("a", "g", "not"); w.validate("a"); w.t("a", "check")


run(case, clones=("a",))

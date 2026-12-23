"""One clone, `provisional.json` gone and `clone-id` kept: the sequence starts again at 1 under the same clone part."""
from dra_lib import run


def case(w):
    w.draft("a", "f"); w.validate("a")
    (w.root / "a/.git/tessera/provisional.json").unlink(); w.log.append("[a] $ rm .git/tessera/provisional.json")
    w.draft("a", "g"); w.validate("a")


run(case, clones=("a",))

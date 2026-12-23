"""Known: a mirror of the branches alone, without refs/tessera/*. Main starts a new Ledger there in silence."""
from dra_lib import run


def case(w):
    w.t("a", "mint", "dec", w.title())                                    # DEC-1, never landed
    w.git(w.root, "init", "-q", "--bare", "m.git"); w.git("r.git", "push", "-q", str(w.root / "m.git"), "refs/heads/*:refs/heads/*")
    w.clone("m", w.root / "m.git"); w.t("m", "mint", "dec", w.title())


run(case)

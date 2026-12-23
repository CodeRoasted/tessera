"""One path written by two clones on two branches, two documents: the first is adopted, the second is read as it."""
from dra_lib import run


def case(w):
    for c, how in (("a", "one"), ("b", "two")):
        w.git(c, "switch", "-qc", how); f = w.root / c / "docs/not/setup.md"; f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(f"# {w.title()}\n\nThe document of {c}.\n"); w.git(c, "add", "-A")
        w.t(c, "adopt", "docs/not/setup.md"); w.t(c, "setup", "converge"); w.save(c); w.t(c, "check"); w.t(c, "brief", "NOT-1")


run(case)

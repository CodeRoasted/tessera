"""One path written by two clones on two branches, two documents: the first is adopted as NOT-1; the second's adoption is
refused, but its file already reads as NOT-1 and its `tessr check` is green."""
from dra_lib import run


def case(w):
    seen = {}
    for c in "ab":
        w.git(c, "switch", "-qc", c + "1"); f = w.root / c / "docs/not/setup.md"; f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(f"# {w.title()}\n\nThe document of {c}.\n"); w.git(c, "add", "-A")
        w.t(c, "adopt", "docs/not/setup.md"); w.save(c); green = w.t(c, "check").rc == 0; r = w.t(c, "brief", "NOT-1")
        seen[c] = f"The document of {c}." in r.out and green
    return {"NOT-1": ["The document of a.", "The document of b."]} if all(seen.values()) else {}


run(case)

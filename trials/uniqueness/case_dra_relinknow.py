"""`relink --now` gives a number minted on a branch that has not landed to another document; both branches pass check."""
from dra_lib import run


def case(w):
    w.git("a", "switch", "-qc", "f"); w.t("a", "mint", "dec", w.title()); w.save("a")
    w.git("b", "switch", "-qc", "g"); f = w.root / "b/docs/dec/DEC-001-other.md"; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(f"# DEC-1 — {w.title()}\n"); w.git("b", "add", "-A")
    w.t("b", "adopt", "docs/dec/DEC-001-other.md"); w.t("b", "relink", "DEC-1", "docs/dec/DEC-001-other.md", "--now")
    w.save("b"); w.t("b", "check"); w.t("a", "check")


run(case)

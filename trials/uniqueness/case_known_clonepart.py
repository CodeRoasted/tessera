"""Known: two clones whose random clone parts match in 24 bits. The match is forced here by writing b's clone-id."""
from dra_lib import run


def case(w):
    w.t("b", "status"); w.t("b", "system", "engine", "stop"); a = (w.root / "a/.git/tessera/clone-id").read_text(); f = w.root / "b/.git/tessera/clone-id"
    f.write_text(a[:6] + f.read_text()[6:]); w.log.append("[b] clone-id given a's first 6 hexadecimal digits")
    for c, b in (("a", "f"), ("b", "g")): w.draft(c, b); w.validate(c)


run(case)

"""An accepted finding that changes through an Entry its Citation never names: a released id whose document is adopted again."""
from citations.test_released import adopted_again, RENAMED, ok, write_lf
import pytest
def errs(world, b, *a):
    r = world.tessr(b, "check", "--tree", "staged", "--json", *a); return r.code, [(e["code"], e["location"], e["message"]) for e in r.json()["errors"]]
@pytest.mark.parametrize("accept", ["item", "debt"])
@pytest.mark.parametrize("edit", ["retitle", "back"])
def test_released(world, accept, edit):
    _, b = adopted_again(world)
    text = (b / RENAMED).read_text("utf-8").replace("DEC-2", "DEC-3")
    if edit == "back": write_lf(b / RENAMED, text.replace("## Decision", "## Choice"))
    else: write_lf(b / RENAMED, text)
    write_lf(b / ".tessera/moves", "released\tDEC-2\tDEC-3\n"); write_lf(b / "docs/plan.md", "# Plan\n\nSee DEC-2.decision.\n")
    world.git(b, "add", "-A"); print("before", errs(world, b))
    code = "E-CITE-STALE" if edit == "retitle" else "E-CITE-RELEASED"
    world.git(b, "commit", "-q", "--no-verify", "-m", "x"); world.git(b, "push", "-q", "--no-verify", "origin", "main")
    if accept == "item": write_lf(b / ".tessera/ignore.toml", f'schema = 1\n\n[[ignore]]\ncode = "{code}"\npath = "docs/plan.md"\naddress = "DEC-2.decision"\ncount = 1\nreason = "q"\n')
    else:
        p = b / ".tessera/registries.toml"; write_lf(p, p.read_text("utf-8") + '\n[citations]\ndebt = ["docs/plan.md"]\n')
    world.git(b, "add", "-A"); world.git(b, "commit", "-q", "--no-verify", "-m", "accept"); world.git(b, "push", "-q", "--no-verify", "origin", "main")
    print("HEAD", errs(world, b))
    write_lf(b / RENAMED, text if edit == "back" else text.replace("## Decision", "## Choice")); world.git(b, "add", "-A"); print(world.git(b, "diff", "--cached", "--name-only"))
    f, c = errs(world, b), errs(world, b, "--changed"); print("full", f); print("hook", c); assert f == c

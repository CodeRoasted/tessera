"""Two clones mint in a text-keyed table: titles of one key take two numbers at one locator, so each number names each
clone's own row, and once the first row lands, the second clone's number names it."""
from dra_lib import run
from lib import CONFIG

ROWS = '''
[registries.wip]
prefix = "WIP"
title = "Work"
counter_start = 1
[registries.wip.storage]
kind = "file"
path = "docs/wip.md"
[registries.wip.rows]
on = "table"
column = "Work"
key = "text"
'''


def case(w):
    for c, title in (("a", "tok001 login"), ("b", "tok001, login")):
        w.git(c, "switch", "-qc", c + "1"); w.t(c, "mint", "wip", title)
        f = w.root / c / "docs/wip.md"; f.write_text(f.read_text().replace(f"{title} |  |", f"{title} | the work of {c} |")); w.save(c); w.t(c, "check")
    w.t("a", "system", "fetch"); seen = {}
    for c in "ab":
        for n in ("WIP-1", "WIP-2"):
            r = w.t(c, "brief", n)
            seen.setdefault(n, set()).update(x for x in ("the work of a", "the work of b") if x in r.out)
    w.log.append("entries: " + w.git("r.git", "show", "refs/tessera/alloc/wip:entries").replace("\n", " / "))
    return {n: sorted(v) for n, v in seen.items() if len(v) > 1}


run(case, config=CONFIG + ROWS, files={"docs/wip.md": "| Work | Note |\n|---|---|\n"})

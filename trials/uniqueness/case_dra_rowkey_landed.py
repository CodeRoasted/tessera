"""The rows of case_dra_rowkey landed as `next:` says: the second clone was told WIP-2 for its row; at the end WIP-2 names
the other clone's row, its own row is WIP-3, and `tessr check` is green."""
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
HEAD = "| Work | Note |\n|---|---|\n"


def case(w):
    w.git("b", "switch", "-qc", "g")
    w.t("a", "mint", "wip", "fix login"); w.t("b", "mint", "wip", "fix, login")        # WIP-1, then WIP-2
    a, b = "| fix login | the work of a |\n", "| fix, login | the work of b |\n"
    (w.root / "a/docs/wip.md").write_text(HEAD + a); w.save("a")
    f = w.root / "b/docs/wip.md"; f.write_text(HEAD + b); w.save("b"); w.t("b", "brief", "WIP-2")
    w.git("b", "fetch", "-q"); w.git("b", "merge", "-q", "--no-edit", "origin/main", check=False)
    f.write_text(HEAD + a + b); w.git("b", "add", "-A"); w.t("b", "check")             # "change one of the two rows"
    f.write_text(HEAD + a + b.replace("fix, login", "repair login")); w.git("b", "add", "-A")
    w.t("b", "adopt", "docs/wip.md#repair-login"); w.save("b"); w.t("b", "check"); r = w.t("b", "brief", "WIP-2")
    return {"WIP-2": ["the work of b, then the work of a"]} if "the work of a" in r.out else {}


run(case, config=CONFIG + ROWS, files={"docs/wip.md": HEAD})

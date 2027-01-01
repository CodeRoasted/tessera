"""The refused-citation fixture (AC-223): a citation of every state a citation can be refused or left grey in, a
retired entry with its reason, a released number and a removed temporary entry among them. The LSP and warm-graph tests
read it."""

from __future__ import annotations

from pathlib import Path

from support.world import SPEC_FORM, local_repo_with, write_lf


REFUSED_REGISTRIES = """\
schema = 15

[project]
name = "refused"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1
cite_policy = "strict"

[registries.dec.storage]
kind = "directory"
path = "docs/dec"

[registries.spec]
prefix = "SPEC"
title = "Specs"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "docs/spec"
""" + SPEC_FORM + """
[registries.lexicon]
prefix = "LEX"
title = "Lexicon"
counter_start = 1

[registries.lexicon.storage]
kind = "file"
path = "docs/lexicon.md"

[registries.lexicon.rows]
on = "table"
column = "Term"
key = "text"

[registries.item]
prefix = "ITEM"
title = "Items"
counter_start = 1
lifetime = "temporary"

[registries.item.storage]
kind = "file"
path = "docs/items.md"

[registries.item.rows]
on = "heading"
level = 2

[registries.rel]
prefix = "REL"
title = "Releasable"
counter_start = 1

[registries.rel.storage]
kind = "directory"
path = "docs/rel"
file_name = "{n:04}-{title}.md"

[citations]
history = ["docs/record.md"]
"""
SECTIONED = ("# DEC-1 — One\n\nBody.\n\n## Alpha\n\nAlpha body.\n\n## Xray {#x}\n\nXray body.\n\n"
             "## Gone\n\nGone body.\n")
ITEMS = "# Items\n\n## ITEM-1 — First\n\nFirst.\n\n## ITEM-2 — Second\n\nSecond.\n"
REFUSED_FILES = {
    "docs/dec/DEC-1.md": SECTIONED,
    "docs/dec/DEC-2.md": "# DEC-2 — Retired, its file gone\n\nBody.\n",
    "docs/dec/DEC-3.md": "# DEC-3 — Retired, its file kept\n\nBody.\n",
    "docs/dec/DEC-4.md": "# DEC-4 — Unbound\n\nBody.\n",
    "docs/spec/SPEC-1.md": "# SPEC-1 — Forms\n\n## 4 Forms\n\nBody.\n\n## Unlabelled\n\nA form error.\n",
    "docs/lexicon.md": "# Lexicon\n\n| Term | Meaning |\n|---|---|\n| Engine | The process. |\n"
                       "| DEC-01 quorum | Keyed with a lookalike. |\n",
    "docs/items.md": ITEMS,
    "docs/rel/notes-x.md": "# Notes x\n\nUnnumbered, so a reset releases it.\n",
}
CITES = "docs/cites.md"
RECORD = "docs/record.md"
CITES_TEXT = ("# Cites\n\n"
              "Opens DEC-1 and DEC-3, retired with its file.\n"
              "Never allocated DEC-99; pending DEC-5; released REL-1; removed ITEM-2.\n"
              "A row has no section: LEX-1.x. No such section: DEC-1.nowhere.\n"
              "Renamed: DEC-1.alpha. Moved away: DEC-1.x. Deleted: DEC-1.gone.\n"
              "Padded DEC-007. Retired, gone: DEC-2.\n"
              "Allowed: DEC-draft-abc123-1, unbound DEC-4, form error SPEC-1.4.\n"
              "Ignored: DEC-98.\n")
RECORD_TEXT = "# Record\n\nOnce cited DEC-97 and DEC-2.\n"
IGNORED_UNKNOWN = ('\n[[ignore]]\ncode = "E-CITE-UNKNOWN"\npath = "docs/cites.md"\naddress = "DEC-98"\n'
                   'reason = "A quoted number."\n')


def refused_repo(world, ignored: str = IGNORED_UNKNOWN, cites: str = CITES_TEXT, name: str = "repo") -> Path:
    """A citation of every kind AC-223 names, in `docs/cites.md` (`cites`), `docs/record.md` (a record) and the
    text-keyed file `lexicon`, committed with the ignore list (`ignored`'s entries) on main; then, in the working tree only, `DEC-1`'s
    `Alpha` put under a new section `Beta` (`DEC-1.alpha` stale, naming no node), its anchor `x` moved to `y` and a new section given
    `x` (`DEC-1.x` stale, still naming a node), its `Gone` deleted (`DEC-1.gone`, identity, naming no node), and the
    retired `DEC-2`'s file moved away. `DEC-3` is retired with its file kept, `DEC-4` unbound (its file deleted),
    `DEC-5` pending (minted on a branch), `ITEM-2` removed from a temporary registry, `REL-1` released by a reset,
    `SPEC-1` holds a form error, and the `lexicon` row `DEC-01 quorum` a zero-padded lookalike in its key."""
    repo = local_repo_with(world, REFUSED_FILES, registries=REFUSED_REGISTRIES, name=name,
                           adopt=("docs/dec", "docs/spec", "docs/lexicon.md", "docs/items.md", "docs/rel"))
    for retired in ("DEC-2", "DEC-3"):
        assert world.tessr(repo, "retire", "--now", retired, "--force", "--reason", "superseded").code == 0
    write_lf(repo / "docs/items.md", ITEMS.replace("\n\n## ITEM-2 — Second\n\nSecond.\n", "\n"))
    world.commit_all(repo, "ITEM-2 is done")
    assert world.tessr(repo, "sync", "--json").code == 0
    plan = world.tessr(repo, "ledger", "reset", "rel", "--plan", "--json")
    assert [item["id"] for item in plan.json()["released"]] == ["REL-1"], plan.out
    reset = world.tessr(repo, "ledger", "reset", "rel", "--confirm", "rel", "--digest", plan.json()["digest"], "--json")
    assert reset.code == 0, reset.out
    (repo / "docs/dec/DEC-4.md").unlink()
    world.commit_all(repo, "DEC-4's file deleted")
    world.git(repo, "switch", "-q", "-c", "feature")
    minted = world.tessr(repo, "mint", "dec", "Elsewhere", "--json")
    assert minted.json()["id"] == "DEC-5", minted.out
    world.commit_all(repo, "DEC-5 on a branch")
    world.git(repo, "switch", "-q", "main")
    write_lf(repo / CITES, cites)
    write_lf(repo / RECORD, RECORD_TEXT)
    write_lf(repo / ".tessera/ignore.toml", "schema = 1\n" + ignored)
    world.commit_all(repo, "the citations and the ignore list")
    write_lf(repo / "docs/dec/DEC-1.md", SECTIONED.replace("## Alpha", "## Beta\n\n### Alpha").replace("{#x}", "{#y}").replace(
        "## Gone\n\nGone body.\n", "## Other {#x}\n\nAnother body entirely.\n"))
    (repo / "docs/dec/DEC-2.md").rename(repo / "docs/gone.md")
    states = [line.split(" · ")[:2] for name in ("dec", "item", "rel")
              for line in world.tessr(repo, "status", name).out.splitlines()[1:-1] if " · " in line]
    assert states == [
        ['DEC-1 "One"', "bound"], ["DEC-2", "retired"],
        ['DEC-3 "Retired, its file kept"', "retired"], ["DEC-4", "unbound"], ["DEC-5", "pending"],
        ['ITEM-1 "First"', "bound"], ["ITEM-2", "removed"], ["REL-1", "released"]], states
    return repo

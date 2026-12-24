"""The fixture of AC-265: a bare remote `origin` whose default branch's commit C declares the directory registry `adr`
(prefix `ADR`, title "Architecture decision records", storage `docs/adr`, counter 2), the File registry `tasks` (prefix
`TASK`, title "Tasks", storage `docs/tasks.md`, counter 12) and the Global registry `lexicon` (prefix `TERM`, no
`title` key, declaring file `docs/lexicon.md`, counter 3), and a clone of it holding every Ledger fetched.

Built once per session and copied per test (`World.from_template`): the copy is one directory holding the remote and
the clone, so a test can push and fetch; `status_fixture` points the copied clone's `origin` at the copied remote."""

from __future__ import annotations

from pathlib import Path

from support.world import TEMPLATE_LEFT_BEHIND, World, configured, remove_tree, write_lf

HEAD = """\
schema = 15

[project]
name = "status"
"""

GLOBAL = """
[global]
key = "lexicon"
prefix = "TERM"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
"""The Global registry, declared with no `title` key: its title is the default, "Names"."""

REGISTRIES = """
[registries.adr]
prefix = "ADR"
title = "Architecture decision records"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.tasks]
prefix = "TASK"
title = "Tasks"
counter_start = 1

[registries.tasks.storage]
kind = "file"
path = "docs/tasks.md"

[registries.tasks.rows]
on = "heading"
level = 2
"""

SHAPE = """
[registries.tasks.shape]
enforce = "new"

[[registries.tasks.shape.fields]]
name = "Owner"
"""
"""`tasks`' entry shape on new entries only, requiring the field `Owner`."""


COUNTERS = {"adr": 2, "tasks": 12, "lexicon": 3}

LEXICON_HEADER = "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n"


def configuration(*, with_global: bool = True, shape: bool = False, remote: str = "origin") -> str:
    """The fixture's `.tessera/registries.toml`, `[global]` and `tasks`' shape as asked, the allocator naming
    `remote` ("" for Local mode)."""
    return configured(HEAD + (GLOBAL if with_global else "") + REGISTRIES + (SHAPE if shape else ""), remote)


def ok(result, what: str):
    assert result.code == 0, f"{what}: exit {result.code}\nstdout:\n{result.out}\nstderr:\n{result.err}"
    return result


def counters(world: World, clone: Path) -> dict[str, int | None]:
    rows = ok(world.tessr(clone, "status", "--json"), "status --json").json()["registries"]
    return {row["registry"]: row["counter"] for row in rows}


def _built(world: World, name: str) -> Path:
    """The remote and its clone under `world.root / name`, the clone's mints landed on the default branch."""
    home = world.root / name
    home.mkdir()
    remote = home / "remote.git"
    world.git(home, "init", "--bare", "-q", str(remote))
    world.owned.add(remote)
    seed = home / "seed"
    seed.mkdir()
    world.git(seed, "init", "-q")
    (seed / ".tessera").mkdir()
    write_lf(seed / ".tessera/registries.toml", configuration())
    (seed / "docs").mkdir()
    write_lf(seed / "docs/tasks.md", "# Tasks\n")
    write_lf(seed / "docs/lexicon.md", LEXICON_HEADER)
    world.commit_all(seed, "configuration")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    clone = home / "clone"
    world.git(home, "clone", "-q", str(remote), str(clone))
    ok(world.tessr(clone, "setup", "converge"), "converge")
    for number in range(1, COUNTERS["adr"] + 1):
        ok(world.tessr(clone, "mint", "adr", f"Decision {number}"), f"mint adr {number}")
    for number in range(1, COUNTERS["tasks"] + 1):
        ok(world.tessr(clone, "mint", "tasks", f"Task {number}"), f"mint tasks {number}")
    term = 0
    while counters(world, clone)["lexicon"] < COUNTERS["lexicon"]:
        term += 1
        ok(world.tessr(clone, "mint", "lexicon", f"Term {term}"), f"mint lexicon {term}")
    world.commit_all(clone, "the minted entries")
    world.git(clone, "push", "-q", "origin", "main")
    assert counters(world, clone) == COUNTERS, f"the fixture's counters: {counters(world, clone)}"
    return home


def status_fixture(world: World, name: str = "status") -> tuple[Path, Path]:
    """(remote, clone): a copy of the fixture at `world.root / name`, the clone's `origin` the copied remote, its
    working tree clean on `main` at C."""
    home = world.from_template(name, "status-fixture", _built)
    remote, clone = home / "remote.git", home / "clone"
    for left in TEMPLATE_LEFT_BEHIND:
        target = clone / ".git/tessera" / left
        if target.is_dir():
            remove_tree(target)
        elif target.exists():
            target.unlink()
    world.git(clone, "remote", "set-url", "origin", str(remote))
    world.clones.append(clone)
    return remote, clone


def land(world: World, clone: Path, message: str) -> str:
    """Commit everything in `clone` and push it to the default branch; returns the new C."""
    sha = world.commit_all(clone, message)
    world.git(clone, "push", "-q", "origin", "main")
    return sha

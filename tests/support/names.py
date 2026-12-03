"""The names fixture of AC-252, which AC-254 to AC-258 start from: a local-mode repository declaring the global registry
`global` (prefix `GLOBAL`, title "Names", declared in `docs/names.md`) beside the directory registry `dec` (prefix `DEC`,
title "Decisions", `names = ["Decisions"]`) holding one bound entry, `DEC-1`; its nine entries each minted by `tessr
mint`, so every name is bound in the ledger, and the rows the mints wrote committed on `main`.

The global ledger's creation binds the registry `dec` first, by the name its `names` lists, to `GLOBAL-1` (ADR-23.2.6,
AC-259: a title is a display string, a name only where `names` lists it); every
entry is then minted in the order `ENTRIES` lists it, so the number of each is its position, from 2: "Ledger" is
`GLOBAL-2`, "Engine" `GLOBAL-10`. Built once per session and copied per test (`World.from_template`)."""

from __future__ import annotations

from pathlib import Path

from support.world import World, padded_storage, write_lf

NAMES_REGISTRIES = """\
schema = 14

[project]
name = "names"

[registries.dec]
prefix = "DEC"
title = "Decisions"
names = ["Decisions"]
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "docs/dec"
"""

GLOBAL_REGISTRIES = """
[global]
files = ["docs/names.md"]
prefix = "GLOBAL"
title = "Names"

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""

NAMES_HEADER = "# Names\n\n| Name | Aliases | Meaning |\n|---|---|---|\n"
"""The declaring file before any mint: its declaring table's header alone."""

ENTRIES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Ledger", ()), ("Acceptance criteria", ("AC",)), ("Registry", ()), ("File registry", ()), ("ubCode", ()),
    ("Node.js", ()), ("Knowledge base", ()), ("Knowledge graph", ()), ("Engine", ()),
)
NUMBER = {name: position for position, (name, _) in enumerate(ENTRIES, start=2)}
LEDGER_REF = "refs/tessera/alloc/global"
NAMES = "docs/names.md"
"""The fixture's declaring file."""


PADDED_NAMES_REGISTRIES = padded_storage(NAMES_REGISTRIES, "docs/dec", 3)
"""The fixture's registries with `dec` naming its files `{PREFIX}-{n:03}.md`: `DEC-001` is padded to its own width,
`E-CITE-PADDED`, the padding `tessr fix` rewrites (ADR-7.2)."""

NAMED_REGISTRIES = NAMES_REGISTRIES.replace(
    'names = ["Decisions"]\n', 'names = ["Decisions", "DR"]\ndescription = "The decision records."\n', 1)
"""The fixture's registries with `dec` also declaring the alias "DR" and a description (AC-259)."""


def names_configuration(world: World, repo: Path, remote: str = "", registries: str = NAMES_REGISTRIES) -> None:
    """The fixture's configuration, its `[global]` table included, written into `repo`."""
    world.write_config(repo, registries + GLOBAL_REGISTRIES, remote=remote)


def _built(world: World, name: str, registries: str = NAMES_REGISTRIES) -> Path:
    repo = world.repo(name)
    names_configuration(world, repo, registries=registries)
    (repo / "docs").mkdir()
    write_lf(repo / "docs/names.md", NAMES_HEADER)
    world.commit_all(repo, "the names fixture's configuration")
    for argv in (("setup", "converge",), ("mint", "dec", "First decision")):
        result = world.tessr(repo, *argv, "--json")
        assert result.code == 0, f"{argv}: {result.out}{result.err}"
    for primary, aliases in ENTRIES:
        flags = [item for alias in aliases for item in ("--alias", alias)]
        minted = world.tessr(repo, "mint", "global", primary, *flags, "--json")
        assert (minted.code, minted.json()["number"]) == (0, NUMBER[primary]), minted.out + minted.err
    world.commit_all(repo, "DEC-1 and the nine names")
    return repo


def names_fixture(world: World, name: str = "repo", registries: str = NAMES_REGISTRIES) -> Path:
    """A copy of the names fixture at `world.root / name`, its working tree clean on `main`; with
    `PADDED_NAMES_REGISTRIES`, the fixture whose `dec` pads its file names to 3 digits."""
    if registries == PADDED_NAMES_REGISTRIES:
        return world.from_template(name, "padded-names-fixture", lambda w, n: _built(w, n, registries))
    assert registries == NAMES_REGISTRIES, "a names fixture is built from NAMES_REGISTRIES or PADDED_NAMES_REGISTRIES"
    return world.from_template(name, "names-fixture", _built)


def named_fixture(world: World, name: str = "repo") -> Path:
    """The names fixture built with `NAMED_REGISTRIES`: `dec`, `GLOBAL-1`, bound by "Decisions" and "DR" (AC-259)."""
    return world.from_template(name, "named-fixture", lambda w, n: _built(w, n, NAMED_REGISTRIES))


def ledger_head(world: World, repo: Path) -> str:
    """The global registry's ledger head in `repo`."""
    return world.git(repo, "rev-parse", LEDGER_REF)


def counter(world: World, repo: Path) -> int:
    """The highest number the global registry's ledger has granted."""
    return int(world.ledger_file(repo, LEDGER_REF, "counter"))


def name_bindings(world: World, repo: Path) -> dict[str, tuple[int, str]]:
    """The ledger's names record: each bound name's number and state."""
    record = world.ledger_file(repo, LEDGER_REF, "names") or ""
    return {name: (int(number), state) for name, number, state, _ in (line.split("\t") for line in record.splitlines())}


def findings(result) -> list[tuple[str, str]]:
    """The (code, location) of every error of a `check --json`, in its order."""
    return [(error["code"], error["location"]) for error in result.json()["errors"]]


def refusal(result) -> tuple[int, str, str]:
    """The exit, the code and the message of a refused command's `--json` answer."""
    error = result.error()
    return result.code, error["code"], error["message"]


# -- the rename of AC-256, which AC-257 and AC-258 start from ------------------------------------------------------

def gid(number: int) -> str:
    return f"GLOBAL-{number}"


def rename_branch(world: World, name: str = "repo") -> Path:
    """The fixture with `main` writing `the Ledger` in `docs/a.md` and `the Allocation ledger` in `docs/c.md`, checked
    out on a new branch `rename` (AC-256: a name is cited by its name, never its number)."""
    repo = names_fixture(world, name)
    write_lf(repo / "docs/a.md", "# A\n\nthe Ledger\n")
    write_lf(repo / "docs/c.md", "# C\n\nthe Allocation ledger\n")
    world.commit_all(repo, "a and c")
    world.git(repo, "checkout", "-q", "-b", "rename")
    return repo


def renamed(world: World, name: str = "repo") -> Path:
    """`rename_branch` once "Ledger" is retired by "Allocation ledger"."""
    repo = rename_branch(world, name)
    act = world.tessr(repo, "retire", "--now", "--name", "Ledger", "--by", "Allocation ledger", "--json")
    assert act.code == 0, act.out + act.err
    return repo


def clone_state(world: World, repo: Path) -> tuple[str, str, str, str]:
    """What an act that writes nothing leaves as it is: every ref, the ledger's names record, the index and working
    tree's status, and the declaring file."""
    return (world.git(repo, "for-each-ref", "--format=%(refname) %(objectname)"),
            world.ledger_file(repo, LEDGER_REF, "names") or "", world.git(repo, "status", "--porcelain"),
            (repo / NAMES).read_text(encoding="utf-8"))


def ledger_commit(world: World, repo: Path) -> tuple[str, str, str]:
    """The global ledger's head commit: its author, its op lines and its message."""
    return (world.git(repo, "log", "-1", "--format=%an <%ae>", LEDGER_REF),
            world.ledger_file(repo, LEDGER_REF, "op") or "", world.git(repo, "log", "-1", "--format=%B", LEDGER_REF))


def worktree_stamp(world: World, repo: Path) -> str:
    """The working tree's coordinate stamp, as `check` prints it, before the ledger heads its line goes on to name."""
    checked = world.tessr(repo, "check", "--tree", "worktree", "--verbose")
    stamp = next(line for line in checked.out.splitlines() if line.startswith("coordinate: "))
    return stamp.removeprefix("coordinate: ").split("; ")[0]


def errors(result) -> list[dict]:
    return result.json()["errors"]


def drop_row(repo: Path, name: str) -> None:
    text = (repo / NAMES).read_text(encoding="utf-8")
    write_lf(repo / NAMES, "".join(line + "\n" for line in text.splitlines() if not line.startswith(f"| {name} |")))


def name_citers(world: World, repo: Path, term: str, tree: str) -> list[tuple[str, int, str | None]]:
    """The citers `brief` lists of `term` in `tree`: path, line and the name each cites by (None for an address)."""
    answer = world.tessr(repo, "brief", term, "--tree", tree, "--json")
    assert answer.code == 0, answer.out + answer.err
    return [(citer["path"], citer["line"], citer.get("span")) for group in answer.json()["cited_by"]
            for citer in group["citers"]]


def edit_row(repo: Path, old: str, new: str) -> None:
    """The declaring file with the row whose name is `old` declaring `new` in its place."""
    text = (repo / NAMES).read_text(encoding="utf-8")
    assert text.count(f"| {old} |") == 1, text
    write_lf(repo / NAMES, text.replace(f"| {old} |", f"| {new} |"))


def landed(world: World, name: str = "repo") -> Path:
    """`renamed` once the branch `rename` landed on `main` with its `readdress`: its row declares "Allocation ledger",
    `docs/a.md` was rewritten, and `main`, fast-forwarded to it, no longer declares "Ledger"; checked out on `main`."""
    repo = renamed(world, name)
    edit_row(repo, "Ledger", "Allocation ledger")
    rewritten = world.tessr(repo, "fix", "name")
    assert rewritten.code == 0, rewritten.out + rewritten.err
    world.commit_all(repo, "the rename, its prose readdressed")
    world.git(repo, "checkout", "-q", "main")
    world.git(repo, "merge", "-q", "--ff-only", "rename")
    return repo


RECORD = "docs/record.md"


def record_configuration(world: World, repo: Path, registries: str = NAMES_REGISTRIES) -> None:
    """The fixture's configuration (`registries`) with `docs/record.md` declared a record (`citations.history`,
    UG-8.1)."""
    world.write_config(repo, registries.replace(
        "[registries.dec]", f'[citations]\nhistory = ["{RECORD}"]\n\n[registries.dec]', 1) + GLOBAL_REGISTRIES, remote="")

"""A clone that lacks Ledgers its remote holds, and what a read of its door must say (AC-560): the remote of three
registries, the clone that never fetched, the remote cut off, the Registries a pull brought
without their Ledgers, and each refusal compared with the one expected."""

from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from support.check import shim
from support.mcp import CLIENT, Mcp
from support.world import write_lf
from tessr.config.config import SCHEMA_VERSION

CONFIG = ".tessera/registries.toml"
FETCH = "tessr system fetch"


def declared(key: str, prefix: str) -> str:
    return (f'\n[registries.{key}]\nprefix = "{prefix}"\ntitle = "{key.title()}"\ncounter_start = 1\n\n'
            f'[registries.{key}.storage]\nkind = "directory"\npath = "docs/{key}"\n')


BASE = f'schema = {SCHEMA_VERSION}\n\n[project]\nname = "unread"\n\n[mcp]\nclients = ["{CLIENT}"]\n'
NAMES = ('\n[global]\nkey = "aaa"\nprefix = "WORD"\ntitle = "Names"\nfiles = ["docs/lexicon.md"]\n\n[global.rows]\n'
         'on = "table"\ncolumn = "Name"\naliases = "Aliases"\n')
REGISTRIES = BASE + declared("notes", "NOTE") + declared("doc", "DOC")
FILES = {"docs/doc/DOC-1.md": "# DOC-1 — Harbour\n\n## Scope\n\nIt follows DOC-2.\n",
         "docs/doc/DOC-2.md": "# DOC-2 — Quay\n\nA text.\n",
         "docs/notes/NOTE-1.md": "# NOTE-1 — Tide\n\nA text.\n"}
LEXICON = "# Names\n\n| Id | Name | Aliases | Meaning |\n|---|---|---|---|\n"


def published(world, registries: str = REGISTRIES, files: dict[str, str] = FILES, ledgers: bool = True) -> Path:
    """The remote: `files` under `registries`, and, with `ledgers`, a Ledger for each Registry, which a first clone
    converged."""
    remote = world.seeded_remote(registries, files)
    world.git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
    if ledgers:
        first = world.clone(remote, "first")
        converged = world.tessr(first, "setup", "converge", "--json")
        assert converged.code == 0, converged.out + converged.err
        assert world.tessr(first, "system", "engine", "stop").code == 0
    assert bool(world.remote_refs(remote, "refs/tessera/alloc/")) == ledgers
    return remote


def cut_off(world, clone: Path) -> str:
    """`clone`'s remote set to a path that holds no repository; the path it had."""
    url = world.git(clone, "remote", "get-url", "origin")
    world.git(clone, "remote", "set-url", "origin", str(world.root / "missing.git"))
    return url


def never_fetched(world, remote: Path) -> Path:
    clone = world.clone(remote, "widget")
    assert world.git(clone, "for-each-ref", "refs/tessera/") == "", "the premise: the clone holds no Ledger"
    return clone


def refusals(door: Mcp, asked: list[tuple[str, dict, str, str]]) -> dict[str, str]:
    """Each read of `asked` (tool, arguments, the Registry whose Ledger it needs, its `next:`) that is not refused
    `E-CHECK-LEDGER` at that Ledger with that `next:`, and what the door said instead."""
    wrong = {}
    for tool, arguments, key, following in asked:
        result = door.tool(tool, arguments)
        text = result["content"][0]["text"]
        lines = text.rstrip("\n").splitlines()
        if not (result.get("isError") is True and lines[-1].strip() == f"next: {following}"
                and text.startswith(f"tessr: error[E-CHECK-LEDGER]: refs/tessera/alloc/{key}: ")):
            wrong[f"{tool} {json.dumps(arguments)}"] = text
    return wrong


def then_brief(argument: str) -> str:
    return f"{FETCH} && tessr brief {argument}"


def then_status(key: str) -> str:
    return f"{FETCH} && tessr status {key}"


def or_start(following: str) -> str:
    """The `next:` of a refusal at the Global registry's Ledger: `following`, then the way out of whoever owns the
    numbers."""
    return f"with a network: {following}; if a fetch finds no ledger, whoever owns these numbers: tessr setup converge"


LOST_ROW = {"Vault": 1, "Keel": 2, "Quill": 3}
"""The names the Global registry grants, in order; the row of the first then leaves the file."""


def names_that_lost_a_row(world) -> Path:
    remote = published(world, REGISTRIES + NAMES, {**FILES, "docs/lexicon.md": LEXICON})
    first = world.root / "first"
    for name, number in LOST_ROW.items():
        minted = world.tessr(first, "mint", "aaa", name, "--json")
        assert minted.code == 0 and minted.json()["id"] == f"WORD-{number}", minted.out + minted.err
    lexicon = first / "docs/lexicon.md"
    rows = lexicon.read_text("utf-8").splitlines(keepends=True)
    write_lf(lexicon, "".join(row for row in rows if "Vault" not in row))
    world.commit_all(first, "names, the first one gone")
    world.git(first, "push", "-q", "origin", "HEAD:main")
    assert world.tessr(first, "system", "engine", "stop").code == 0
    return remote


def land(world, repo: Path, message: str) -> None:
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-q", "--no-verify", "-m", message)
    world.git(repo, "push", "-q", "origin", "main")


def ok(result):
    assert result.code == 0, result.out + result.err
    return result


def a_registry_more(world, colleague: Path, cited: bool = False) -> None:
    """`specs` and `aaa` declared, converged and used, from the colleague's clone; with `cited`, a landed text cites `SPEC-2`."""
    config = colleague / CONFIG
    write_lf(config, config.read_text("utf-8") + declared("specs", "SPEC") + NAMES)
    write_lf(colleague / "docs/lexicon.md", LEXICON)
    land(world, colleague, "two registries more")
    ok(world.tessr(colleague, "setup", "converge"))
    minted = ok(world.tessr(colleague, "mint", "specs", "Berth", "--json")).json()
    assert minted["id"] == "SPEC-1", minted
    for number, name in enumerate(("Vault", "Keel"), 1):
        assert ok(world.tessr(colleague, "mint", "aaa", name, "--json")).json()["id"] == f"WORD-{number}"
    lexicon = colleague / "docs/lexicon.md"
    write_lf(lexicon, "".join(row for row in lexicon.read_text("utf-8").splitlines(keepends=True) if "Vault" not in row))
    land(world, colleague, "SPEC-1, and one name of two")
    assert ok(world.tessr(colleague, "mint", "specs", "Later", "--json")).json()["id"] == "SPEC-2"
    if cited:
        write_lf(colleague / "NOTES.md", "It follows SPEC-2.\n")
        world.git(colleague, "add", "NOTES.md")
        world.git(colleague, "commit", "-q", "--no-verify", "-m", "a text that cites it")
        world.git(colleague, "push", "-q", "origin", "main")
    ok(world.tessr(colleague, "system", "engine", "stop"))


def pulled(world, tmp_path: Path, how: str = "never-set-up", cited: bool = False) -> Path:
    """A clone that fetched its Ledgers, `how` it was set up, then took `a_registry_more` by a pull."""
    remote = published(world)
    clone = never_fetched(world, remote)
    ok(world.tessr(clone, *{"never-set-up": ("system", "fetch"), "hooks-alone": ("setup", "hooks"), "set-up": ("init",)}[how],
                   env=shim(tmp_path)))
    if how == "hooks-alone":
        ok(world.tessr(clone, "system", "fetch"))
    a_registry_more(world, world.root / "first", cited)
    world.git(clone, "pull", "-q", *(("origin", "main") if how == "hooks-alone" else ()))
    held = world.git(clone, "for-each-ref", "--format=%(refname)", "refs/tessera/")
    if how != "set-up":
        assert "/doc" in held and "/specs" not in held and "/aaa" not in held, f"the premise: a pull left them\n{held}"
    return clone


class Traced:
    """The fetches started by the engines and doors of one world."""

    def __init__(self, world):
        self.log = world.root / "git-trace"
        world.env["GIT_TRACE2_EVENT"] = str(self.log)

    def fetches(self) -> int:
        return sum("fetch" in argv for argv in self.starts())

    def starts(self) -> list[list[str]]:
        """Processes the product started, not the children of git, whose session id names their parent."""
        lines = self.log.read_text("utf-8").splitlines() if self.log.exists() else []
        return [event["argv"] for event in map(json.loads, lines)
                if event["event"] == "start" and "/" not in event["sid"]]

    @contextmanager
    def count(self) -> Iterator[list[int]]:
        before = self.fetches()
        found: list[int] = []
        yield found
        found.append(self.fetches() - before)

"""The scopes fixture (ADR-33, AC-423): two bare remotes, `pub` and `priv`, each with a clone made by `tessr init
--defaults --preset decisions` and pushed. `pub` holds `@-1` "Engine", with a section `2`, and `@-2` retired with `@-1`
as its successor; `priv` declares `[scopes.pub]` at `pub`'s URL, holds its own `@-1`, and a file citing `pub::@-1`,
`pub::@-1.2`, `pub::@-9` and `pub::@-2`. Each clone's scope is the one `init` derived from its remote's URL. `pub`'s
`adr` registry declares a numbered heading label (`## 2. Second` is section `2`), so `@-1.2` is an Address there.

This repository declares the fixture's prefix and reads its tests' text whole, so every token of a fixture is spelled
with `@` for the prefix (`spelled`) and the source holds none."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from support.view import ok
from support.world import write_lf

PREFIX = "ADR"
CITING = "docs/notes.md"


def spelled(text: str) -> str:
    """`text` with each `@` written as the fixture's prefix."""
    return text.replace("@", PREFIX)


@dataclass
class Scopes:
    """The two remotes and their clones."""

    pub: Path
    priv: Path
    pub_remote: Path
    priv_remote: Path


def initialised(world, remote: Path, name: str) -> Path:
    """A clone of the bare `remote` checked out as `name`, set up by `tessr init --defaults --preset decisions`, its
    configuration committed and pushed, then `tessr init` run again, as the first run's `next:` says."""
    clone = world.clone(remote, name)
    world.git(clone, "commit", "-q", "--allow-empty", "-m", "root")
    world.git(clone, "push", "-q", "origin", "main")
    world.git(clone, "remote", "set-head", "origin", "--auto")
    ok(world.tessr(clone, "init", "--defaults", "--preset", "decisions"), f"init in {name}")
    world.commit_all(clone, "Declare Tessera registries")
    world.git(clone, "push", "-q", "origin", "main")
    ok(world.tessr(clone, "init"), f"init again in {name}")
    return clone


def landed(world, clone: Path, files: dict[str, str], message: str) -> None:
    for rel, text in files.items():
        (clone / spelled(rel)).parent.mkdir(parents=True, exist_ok=True)
        write_lf(clone / spelled(rel), spelled(text))
    world.commit_all(clone, message)
    world.git(clone, "push", "-q", "origin", "main")


def configured(world, clone: Path, extra: str, message: str) -> None:
    """`extra` appended to `clone`'s configuration, committed and pushed."""
    path = clone / ".tessera/registries.toml"
    write_lf(path, path.read_text("utf-8") + extra)
    world.commit_all(clone, message)
    world.git(clone, "push", "-q", "origin", "main")


NUMBERED = """
[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
"""
"""The numbered heading label of `pub`'s `adr` registry: `## 2. Second` is the section `@-1.2`."""
ENGINE = "# @-1 — Engine\n\n## 2. Second\n\nThe second section.\n"
"""`pub`'s `@-1`, holding the section `@-1.2`."""


def scopes_fixture(world) -> Scopes:
    pub_remote, priv_remote = world.bare("pub.git"), world.bare("priv.git")
    pub = initialised(world, pub_remote, "pub-clone")
    configured(world, pub, NUMBERED, "pub numbers its sections")
    minted = [ok(world.tessr(pub, "mint", "adr", title, "--json"), f"mint {title}").json()["id"]
              for title in ("Engine", "Old engine")]
    assert minted == [spelled("@-1"), spelled("@-2")], minted
    landed(world, pub, {"docs/adr/@-1.md": ENGINE}, "pub: two decisions")
    ok(world.tessr(pub, "retire", "--now", spelled("@-2"), "--by", spelled("@-1")), "retire in pub")
    priv = initialised(world, priv_remote, "priv-clone")
    ok(world.tessr(priv, "mint", "adr", "Own"), "mint in priv")
    configured(world, priv, f'\n[scopes.pub]\nurl = "{pub_remote.as_posix()}"\n', "priv cites pub")
    landed(world, priv, {CITING: "# Notes\n\nSee pub::@-1, pub::@-1.2, pub::@-9 and pub::@-2.\n"}, "priv: notes")
    return Scopes(pub, priv, pub_remote, priv_remote)


LEXICON = """
[global]
key = "lexicon"
prefix = "TERM"
title = "Names"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
"""`pub`'s Global registry (AC-434)."""
WORDS = LEXICON.replace('"lexicon"', '"words"').replace('"TERM"', '"WORD"').replace("docs/lexicon.md", "docs/words.md")
"""`priv`'s Global registry (AC-434)."""
HEADER = "| Name | Aliases | Meaning |\n|---|---|---|\n"
PUB_NAMES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Ledger", ("Epoch",)), ("Desired state", ("desired",)), ("Node.js", ()), ("Knowledge", ()),
    ("Knowledge base", ()), ("Old name", ()), ("Gone", ()), ("Straße", ()))
"""The names `pub` binds, each minted in this order, so `Ledger` is number 1 and `Old name` number 6; `Epoch` is an
alias of `Ledger`, since a name is released only while its Entry keeps another (AC-434)."""
TERM = "TERM"
"""`pub`'s Global registry's prefix, which this repository declares too: a number of it is spelled from this."""
NUMBER = {name: position for position, (name, _) in enumerate(PUB_NAMES, start=1)}


def edit_row(clone: Path, path: str, old: str, new: str | None) -> None:
    """The declaring file at `path` with the row whose name is `old` declaring `new` in its place, or dropped."""
    text = (clone / path).read_text("utf-8")
    assert text.count(f"| {old} |") == 1, text
    lines = [line if not line.startswith(f"| {old} |") else line.replace(f"| {old} |", f"| {new} |")
             for line in text.splitlines() if new is not None or not line.startswith(f"| {old} |")]
    write_lf(clone / path, "".join(line + "\n" for line in lines))


def global_declared(world, clone: Path, table: str, path: str, title: str) -> None:
    """`table` declared in `clone`'s configuration with its declaring file `path`, landed, and its Ledger created."""
    write_lf(clone / path, f"# {title}\n\n{HEADER}")
    configured(world, clone, table, f"declare {title}")
    ok(world.tessr(clone, "setup", "converge"), f"converge {title}")


def names_fixture(world) -> Scopes:
    """The names fixture of scopes (AC-434): the scopes fixture where `pub` declares `lexicon` (`TERM`) binding
    `PUB_NAMES`, `Old name` then retired with `New name` its successor, `Gone`, the one name of its Entry, retired
    with that Entry (`tessr retire <its id> --force`, since `--force` beside `--name` is `E-CLI-USAGE`, UG-2.1), and
    `Epoch`, an alias of `Ledger`, retired then released; and `priv` declares `words` (`WORD`) binding `State`. Both
    landed and pushed."""
    scopes = scopes_fixture(world)
    pub, priv = scopes.pub, scopes.priv
    global_declared(world, pub, LEXICON, "docs/lexicon.md", "Lexicon")
    for name, aliases in PUB_NAMES:
        flags = [item for alias in aliases for item in ("--alias", alias)]
        minted = ok(world.tessr(pub, "mint", "lexicon", name, *flags, "--json"), f"mint {name}")
        assert minted.json()["number"] == NUMBER[name], minted.out
    world.commit_all(pub, "pub's names")
    world.git(pub, "push", "-q", "origin", "main")
    ok(world.tessr(pub, "retire", "--now", "--name", "Old name", "--by", "New name"), "retire Old name")
    edit_row(pub, "docs/lexicon.md", "Old name", "New name")
    ok(world.tessr(pub, "retire", "--now", f"{TERM}-{NUMBER['Gone']}", "--force"), "retire Gone with its entry")
    edit_row(pub, "docs/lexicon.md", "Gone", None)
    lexicon = (pub / "docs/lexicon.md").read_text("utf-8")
    assert lexicon.count("| Ledger | Epoch |") == 1, lexicon
    write_lf(pub / "docs/lexicon.md", lexicon.replace("| Ledger | Epoch |", "| Ledger |  |"))
    ok(world.tessr(pub, "retire", "--now", "--name", "Epoch"), "retire Epoch")
    ok(world.tessr(pub, "retire", "--now", "--name", "Epoch", "--release"), "release Epoch")
    world.commit_all(pub, "pub renames, retires and releases")
    world.git(pub, "push", "-q", "origin", "main")
    global_declared(world, priv, WORDS, "docs/words.md", "Words")
    ok(world.tessr(priv, "mint", "words", "State"), "mint State")
    world.commit_all(priv, "priv's State")
    world.git(priv, "push", "-q", "origin", "main")
    return scopes

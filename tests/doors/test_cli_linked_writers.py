"""Every command that creates, replaces or deletes a file of the working tree, driven with the folder it writes in moved
out of the clone and a link in its place: the folder outside stays as it was, name for name and byte for byte. The link
is tried on the disk alone, where git still lists the files below it, and committed, where git lists one name.

Each row then runs again in the folder itself and has to write there, so that no row passes since its command had nothing
to write. `WRITERS` names each command once for each kind of folder it writes in."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

import pytest

from support.clearing import clear
from support.landedrepo import CONFIG, FIRST, REGISTRIES, SECOND, document, unhooked, write
from support.leading import (CITES, DEC, NAMES, NAMES_FILE, PROSE, ROWS_AND_NAMES, TASKS, changed, held, landing_place,
                             led_back, led_out, moved, standing)
from support.linked import Clone, outcome
from support.world import SYMLINKS, Result, World

pytestmark = SYMLINKS

VIEWS = "schema = 1\n\n[views.all]\ninclude = [\"dec\"]\n"
ON_DISK, COMMITTED = "on the disk", "committed"
EITHER, LISTED = (ON_DISK, COMMITTED), (ON_DISK,)
FAR, SKILLS, PLUGINS, HOOKS, OWN = "docs/far", ".claude/skills", ".claude/plugins", ".githooks", ".tessera"


def nothing(clone: Clone) -> None:
    pass


def done(clone: Clone, *lines: str) -> None:
    for line in lines:
        result = clone.run(*line.split())
        assert result.code == 0, outcome(result)


def confirmed(plan: str, apply: str) -> Callable[[Clone], Result]:
    """`apply` with the digest that `plan` gives in the same tree; the answer of `plan` where it gives none."""
    def run(clone: Clone) -> Result:
        planned = clone.run(*plan.split(), "--json")
        answer = planned.json()
        digest = answer.get("digest") or answer.get("sync", {}).get("digest")
        return clone.run(*apply.split(), "--digest", digest) if digest else planned
    return run


@dataclass(frozen=True)
class Writer:
    """A command, the folder it writes in, what makes it write there, and with which link it has to be refused: with either,
    but for a command that rewrites the files that git lists, to which a link that is committed leaves no file below it."""

    command: str
    folder: str
    prepare: Callable[[Clone], None] = nothing
    run: Callable[[Clone], Result] | None = None
    place: Callable[[World], Clone] = landing_place
    name: str = ""
    refused: tuple[str, ...] = EITHER

    def __str__(self) -> str:
        return f"{self.name or self.command} in {self.folder}".replace("/", "-").replace(" ", "-")

    def act(self, clone: Clone) -> Result:
        return self.run(clone) if self.run is not None else clone.run(*self.command.split())


def on_main(world: World) -> Clone:
    return landing_place(world, branch=None)


def nameless(world: World) -> Clone:
    return landing_place(world, registries=REGISTRIES)


def unlabelled(world: World) -> Clone:
    """The documents are declared in no form yet: the one that `as_tokens` declares is the first."""
    return landing_place(world, registries=REGISTRIES.partition("\n[registries.dec.document]")[0] + "\n" + ROWS_AND_NAMES,
                         files={CITES: "# Prose\n\nNothing cited.\n"})


def undeclared(world: World) -> Clone:
    """A repository that Tessera has never served, with a folder of numbered documents."""
    clone = Clone(world, world.repo("landed"), world.root / "outside/kept.md")
    clone.secret.parent.mkdir()
    write(clone.path, {"docs/decisions/DEC-1.md": "# DEC-1 — First\n", clone.secret.as_posix(): "Kept.\n"})
    world.bare()
    return clone


def section_moved(clone: Clone) -> None:
    write(clone.path, {FIRST: document(("Zero", "Text zero."), ("One", "Text one."), ("Two", "Text two."))})


def section_renamed(clone: Clone) -> None:
    write(clone.path, {FIRST: document(("Another", "Another text."), ("Two", "Text two."))})


def renamed_and_edited(clone: Clone) -> None:
    clone.world.git(clone.path, "mv", SECOND, f"{DEC}/DEC-002-other.md")
    write(clone.path, {f"{DEC}/DEC-002-other.md": "# Other\n\nAnother text altogether, of another length.\n"})


def unnumbered(clone: Clone) -> None:
    write(clone.path, {f"{DEC}/DEC-007-seventh.md": "# Seventh\n"})


def retired(clone: Clone) -> None:
    done(clone, "retire DEC-2 --by DEC-1 --now")


def name_retired(clone: Clone) -> None:
    done(clone, "mint lexicon Widget")
    write(clone.path, {CITES: "# Prose\n\nThe Widget turns.\n"})
    clone.commit()
    clone.world.git(clone.path, "push", "-q", "--no-verify", "origin", "HEAD:main")
    clone.world.git(clone.path, "fetch", "-q")
    done(clone, "retire --now --name Widget --by Gadget")
    write(clone.path, {NAMES_FILE: (clone.path / NAMES_FILE).read_text("utf-8").replace("Widget", "Gadget")})


def drafted(clone: Clone) -> None:
    """A draft of each kind of Registry, each cited from the folder of prose."""
    done(clone, "mint dec Third --provisional", "mint tasks Chore --provisional")
    drafts = [each.stem for each in sorted((clone.path / DEC).glob("DEC-draft-*.md"))]
    chore = next(word for word in (clone.path / TASKS / "tasks.md").read_text("utf-8").split() if word.startswith("JOB-draft-"))
    write(clone.path, {CITES: f"# Prose\n\nSee {drafts[0]} and {chore}.\n"})


def drafting(clone: Clone) -> None:
    done(clone, "draft start")
    drafted(clone)


def as_heading_rows(clone: Clone) -> None:
    text = (clone.path / CONFIG).read_text("utf-8")
    storage = f'kind = "directory"\npath = "{DEC}"\nfile_name = "{{PREFIX}}-{{n:03}}-{{title}}.md"\n'
    assert storage in text
    write(clone.path, {CONFIG: text.replace(storage, f'kind = "file"\npath = "{FAR}/dec.md"\n\n[registries.dec.rows]\non = "heading"\n'
                                            'level = 2\nsyntax = "{id} — {title}"\n')})


def as_tokens(clone: Clone) -> None:
    write(clone.path, {CONFIG: (clone.path / CONFIG).read_text("utf-8") + """
[registries.dec.document]
kind = "markdown"

[[registries.dec.document.labels]]
on = "heading"
shape = "token"
syntax = " {{#{label}}}"
at = "end"
required = true
"""})


def more(clone: Clone) -> None:
    write(clone.path, {"docs/more/first.md": "# A first note\n"})


def far_registry(clone: Clone) -> None:
    text = (clone.path / CONFIG).read_text("utf-8")
    write(clone.path, {CONFIG: text + f'\n[registries.far]\nprefix = "FAR"\ntitle = "Far"\ncounter_start = 1\n\n'
                       f'[registries.far.storage]\nkind = "directory"\npath = "{FAR}/far"\n'})
    unhooked(clone.world, clone.path, "a Registry with no folder", push=True)
    clone.world.git(clone.path, "fetch", "-q")


def agents(clone: Clone) -> None:
    done(clone, "setup agents")


def landed_agents(clone: Clone) -> None:
    agents(clone)
    unhooked(clone.world, clone.path, "the files for agents", push=True)
    clone.world.git(clone.path, "fetch", "-q")


def tracked_hooks(clone: Clone) -> None:
    write(clone.path, {f"{HOOKS}/other": "kept\n"})
    clone.world.git(clone.path, "config", "core.hooksPath", HOOKS)


def installed_hooks(clone: Clone) -> None:
    tracked_hooks(clone)
    done(clone, "setup hooks")
    unhooked(clone.world, clone.path, "the hooks", push=True)
    clone.world.git(clone.path, "fetch", "-q")


def views(clone: Clone) -> None:
    write(clone.path, {"views.toml": VIEWS, f"{FAR}/kept.md": "Kept.\n"})
    clone.commit()
    done(clone, "system identity")


def knowledge(clone: Clone) -> None:
    views(clone)
    folder = clone.world.root / "knowledge"
    folder.mkdir()
    done(clone, f"kb export all --out {folder}/landed.kb.zip")
    write(folder, {"trust.toml": 'schema = 1\n\n[files."landed.kb.zip"]\ntrusted = true\n'})


def merged(clone: Clone) -> Result:
    return clone.run("kb", "merge", str(clone.world.root / "knowledge"), "--out", f"{FAR}/merged.kb.zip")


def CLEAR(clone: Clone) -> Result:
    return clear(clone.world, clone.path)


STOP = confirmed("draft stop --plan", "draft stop")
WRITERS = [
    Writer("mint dec New", DEC), Writer("mint dec New --also Newer", DEC), Writer("mint dec New --provisional", DEC),
    Writer("mint tasks New", TASKS), Writer("mint tasks New --provisional", TASKS), Writer("mint lexicon Widget", NAMES),
    Writer("mint lexicon Widget --provisional", NAMES), Writer("mint far New", FAR, far_registry),
    Writer(f"adopt {DEC}/DEC-007-seventh.md --provisional", OWN, unnumbered, name="adopt"),
    Writer("retire DEC-2 --by DEC-1", OWN, name="retire"), Writer("ledger restore DEC-2", OWN, retired, name="restore"),
    Writer(f"relink DEC-2 {DEC}/DEC-002-other.md", OWN, renamed_and_edited, name="relink"),
    Writer("fix", PROSE, section_moved, refused=LISTED),
    Writer("fix renumber DEC-1.1=DEC-1.2", PROSE, section_renamed, name="fix renumber", refused=LISTED),
    Writer("fix confirm DEC-1.1", OWN, section_renamed, name="fix confirm"),
    Writer("fix name Widget Gadget", PROSE, name_retired, name="fix name", refused=LISTED),
    *(Writer("sync", folder, drafted, refused=LISTED) for folder in (DEC, TASKS, PROSE)),
    Writer("draft start", OWN),
    *(Writer("draft stop", folder, drafting, STOP, refused=LISTED) for folder in (DEC, TASKS, PROSE)),
    Writer("registry move dec --path docs/far/dec", FAR, name="registry move into"),
    *(Writer("registry move dec --path docs/near", folder, name="registry move", refused=()) for folder in (DEC, PROSE)),
    Writer("registry move tasks --path docs/far/tasks.md", FAR, name="registry move a file"),
    Writer("registry migrate dec", DEC, as_tokens, place=unlabelled, refused=()),
    Writer("registry migrate dec", FAR, as_heading_rows, name="registry migrate to rows"),
    Writer("registry migrate dec", DEC, as_heading_rows, name="registry migrate to rows", refused=()),
    Writer("setup declare docs/more --prefix MORE", OWN, more, name="setup declare"),
    Writer("setup declare --global docs/far/names.md", FAR, place=nameless, name="setup declare --global"),
    Writer("setup detect dec", OWN, place=unlabelled), Writer("setup horizon origin/main", OWN, name="setup horizon"),
    Writer("setup converge", FAR, far_registry),
    *(Writer("setup agents", folder) for folder in (SKILLS, PLUGINS, ".claude")),
    Writer("setup hooks", HOOKS, tracked_hooks),
    Writer("setup clear", SKILLS, landed_agents, CLEAR, on_main),
    Writer("setup clear", HOOKS, installed_hooks, CLEAR, on_main),
    Writer("init --defaults", OWN, place=undeclared, name="init"),
    Writer("kb export all --out docs/far/all.kb.zip", FAR, views, name="kb export"), Writer("kb merge", FAR, knowledge, merged),
]
"""A `registry move` or `migrate` of a folder that is a link on the disk is refused as one of uncommitted changes, before it
asks where the folder leads."""
NO_FILE = ("setup validate", "check", "brief", "find", "status", "explain", "resolve", "ledger reset",
           "kb verify", "kb text", "kb import")
"""The commands that write no file of the working tree, those of `tessr system` beside them: a Ledger, the git directory or
nothing."""


@pytest.mark.parametrize("writer", WRITERS, ids=str)
def test_no_writer_changes_a_file_in_a_folder_that_a_link_leads_out_of_the_clone(world, writer):
    # refs: AC-655
    clone = writer.place(world)
    writer.prepare(clone)
    clone.commit()
    base = world.git(clone.path, "rev-parse", "HEAD")
    for how in EITHER:
        away = led_out(clone, writer.folder)
        if how == COMMITTED:
            clone.commit()
        before = standing(clone)
        result = writer.act(clone)
        after = [what for what in moved(before, standing(clone)) if result.code != 0 or what.startswith("outside: ")]
        assert after == [], f"the link {how}: {outcome(result)}"
        assert "E-ENGINE-INTERNAL" not in outcome(result), f"the link {how}: {outcome(result)}"
        assert how not in writer.refused or (result.code, "E-ENGINE-UNREACHABLE" in outcome(result)) == (2, True), \
            f"the link {how}: {outcome(result)}"
        led_back(clone, base, writer.folder, away)
    before = held(clone.path / writer.folder)
    result = writer.act(clone)
    assert (result.code, changed(before, held(clone.path / writer.folder)) != []) == (0, True), \
        f"with no link, the row writes nothing in {writer.folder}: {outcome(result)}"


def test_every_command_is_a_row_or_is_known_to_write_no_file_of_the_working_tree(world):
    # refs: AC-655
    listed = world.tessr(world.root, "help", "--all")
    above: list[str] = []
    commands = []
    for line in listed.out.splitlines():
        if named := re.match(r"((?:  )+)([a-z][a-z-]*)  +\S", line):
            above[len(named[1]) // 2 - 1:] = [named[2]]
            commands.append(" ".join(above))
    leaves = {command for command in commands if not any(other.startswith(f"{command} ") for other in commands)} | {"fix"}
    rows = {command for command in leaves
            if any(f"{writer.command} ".startswith(f"{command} ") for writer in WRITERS)}
    none = {command for command in leaves if command in NO_FILE or command.startswith("system ")}
    assert ({"mint", "registry move"} <= rows, leaves - rows - none, rows & none) == (True, set(), set()), listed.out

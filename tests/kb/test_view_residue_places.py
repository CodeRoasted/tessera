"""What an `E-KB-RESIDUE` says and leads to (ADR-30.2.5): its places in four groups by what to do about them, and a
`next:` that a reader can follow, word by word and command by command, until the export writes its file.

One repository holds a place of each group and of each kind the last ones have a way out of their own for: two lines of
an Entry; a retirement's reason, served under `history = true`; the path of a shown Entry's file, and of a file that
holds several entries; a shown Registry's title, path and key; the view's `repository`, and its name. Every command runs
in the clone, as a person runs it. The places of strings that no command need write are judged by
test_view_residue_fields.py."""

from __future__ import annotations

import json
import re
import shutil
import tomllib
from pathlib import Path

import pytest

from support.kbrepos import CONFIG, TESSR, Sandbox
from support.paste import grammar_defects, printed_nexts
from support.planned import GROUPS, KEYS, listed
from support.withheld import A, TABLE, declared
from support.world import shell_path

TITLED = "The Acquire Initech decisions"
SLUG = "acquire-initech"
"""The slug of the title of `PRIV-1`, which the names below hold."""
ADR_2, ADR_3 = f"docs/adr/ADR-{2:03}-two.md", f"docs/adr/ADR-{3:03}-on-{SLUG}.md"
SEVERAL, MOVED = f"docs/{A.file.removesuffix('.md')}-log.md", f"docs/{SLUG}"
FILES = {
    f"docs/adr/ADR-{1:03}-one.md": "# ADR-1 — One\n",
    ADR_2: f"# ADR-2 — Two\n\nSee {A.file} there.\n\nWe {A.title} soon.\n",
    ADR_3: "# ADR-3 — On acquire initech\n",
    f"docs/adr/ADR-{4:03}-four.md": "# ADR-4 — Four\n",
    A.path: f"# {A.address} — {A.title}\n\nPrivate.\n",
    SEVERAL: "# Rows\n\n| Id | Row |\n|---|---|\n| SEV-1 | North |\n| SEV-2 | South |\n",
    f"{MOVED}/ACQ-{1:03}-moved.md": "# ACQ-1 — Moved\n",
    f"docs/keyed/KEYED-{1:03}-keyed.md": "# KEYED-1 — Keyed\n",
}
FOLDER = """
[registries.{key}]
prefix = "{prefix}"
title = "Rows {prefix}"
counter_start = 1

[registries.{key}.storage]
kind = "directory"
path = "{path}"
file_name = "{{PREFIX}}-{{n:03}}-{{title}}.md"

[registries.{key}.document]
kind = "markdown"

[[registries.{key}.document.labels]]
on = "heading"
shape = "number"
syntax = "{{label}}. "
"""
ADDED = TABLE.format(key="several", prefix="SEV").replace("docs/rows/several.md", SEVERAL) + FOLDER.format(
    key="moved", prefix="ACQ", path=MOVED) + FOLDER.format(key=SLUG, prefix="KEYED", path="docs/keyed")
WAYS = ("rewrite the line", "history = false", "rename it", "leave the Registry out")
"""Words of each group's way out, in the groups' order (ADR-30.2.5's table)."""
REPOSITORY = f"https://example.invalid/{A.file.removesuffix('.md')}"


def policy(name: str, repository: str = "") -> str:
    return (f'schema = 1\n\n[views.{name}]\ninclude = ["adr", "several", "moved", "{SLUG}"]\nexclude = ["priv"]\n'
            'dangling = "redact"\nhistory = true\n' + (f'repository = "{repository}"\n' if repository else ""))


@pytest.fixture(scope="module")
def holding(tmp_path_factory: pytest.TempPathFactory):
    """A repository with a place of each group, its default branch pushed; a test works in its clone and puts it back.
    `ACQ-1` is retired and its file gone, so that its Registry's path stands in the file and no path of its own does."""
    root = tmp_path_factory.mktemp("places")
    box = Sandbox(root / "sandbox")
    try:
        clone = declared(box, [])
        config = (clone / CONFIG).read_text("utf-8")
        box.write(clone / CONFIG, config.replace('"{PREFIX}-{n:03}.md"', '"{PREFIX}-{n:03}-{title}.md"') + ADDED)
        for path, text in FILES.items():
            box.write(clone / path, text)
        box.commit_all(clone, "entries", "--no-verify")
        box.push(clone)
        box.tessr(clone, "setup", "converge")
        box.tessr(clone, "adopt", "docs/adr", "docs/priv", SEVERAL, MOVED, "docs/keyed")
        box.tessr(clone, "retire", "--now", "ADR-4", "--force", "--reason", f"moved to {A.path}")
        box.tessr(clone, "retire", "--now", "ACQ-1", "--force", "--reason", "it ended")
        box.git(clone, "rm", "-q", f"{MOVED}/ACQ-{1:03}-moved.md")
        box.write(clone / MOVED / "notes.txt", "Kept.\n")
        config = (clone / CONFIG).read_text("utf-8")
        title = tomllib.loads(config)["registries"]["adr"]["title"]
        box.write(clone / CONFIG, config.replace(f'title = "{title}"', f'title = "{TITLED}"', 1))
        landed(box, clone, "the registry's title")
        box.tessr(clone, "system", "fetch")
        box.write(box.root / "home/bin/tessr", f'#!/bin/sh\nexec "{Path(TESSR[0]).as_posix()}" -m tessr "$@"\n')
        (box.root / "home/bin/tessr").chmod(0o755)
        yield box, clone
    finally:
        box.stop()
        shutil.rmtree(root, ignore_errors=True)


def landed(box: Sandbox, clone: Path, message: str) -> None:
    """Everything the working tree holds committed, on the default branch too, whichever branch is checked out."""
    box.commit_all(clone, message, "--no-verify")
    box.git(clone, "push", "-q", "origin", "HEAD:main")


def exported(box: Sandbox, clone: Path, *argv: str, view: str = "public"):
    return box.tessr(clone, "kb", "export", view, *argv, check=False)


@pytest.fixture
def written(holding):
    """The repository with `views.toml` in its clone, put back as it was after the test."""
    box, clone = holding
    start = box.git(clone, "rev-parse", "HEAD")
    box.write(clone / "views.toml", policy("public"))
    yield box, clone
    box.git(clone, "checkout", "-q", "-f", "main")
    box.git(clone, "reset", "-q", "--hard", start)
    box.git(clone, "clean", "-q", "-fd")
    box.git(clone, "push", "-q", "--force", "origin", "main")


def test_the_places_stand_in_four_groups_each_under_its_way_out(written):
    # refs: AC-645, ADR-30.2.5
    box, clone = written
    refused = exported(box, clone)
    assert refused.returncode == 1 and "error[E-KB-RESIDUE]" in refused.stderr, refused.stderr
    planned = exported(box, clone, "--plan")
    assert planned.returncode == 0, planned.stderr
    for printed in (refused.stderr.split("found", 1)[1], planned.stdout):
        body = "\n".join(line for line in printed.splitlines() if "next: " not in line)
        ways = [body.find(way) for way in WAYS]
        assert -1 not in ways and ways == sorted(ways), (ways, printed)
        under = [body[start:end] for start, end in zip(ways, [*ways[1:], len(body)])]
        assert f"{ADR_2}:3" in under[0] and f"{ADR_2}:5" in under[0] and 'dangling = "remove"' in under[0], printed
        assert "ADR-4" in under[1] and "reason" in under[1], printed
        assert "ADR-3" in under[2] and 'dangling = "remove"' not in under[2], printed
        assert "registries.adr" in under[3], printed


def test_the_plan_s_json_gives_each_place_its_group_its_root_and_the_thing_as_the_repository_writes_it(written):
    # refs: AC-645, ADR-30.2.5
    """The reason holds two withheld things, a file and the folder of a Registry the view shows nothing of. The contract does
    not say whether each row of a file whose path holds one lists it, or the first alone."""
    box, clone = written
    box.write(clone / "views.toml", policy("public", REPOSITORY))
    planned = exported(box, clone, "--plan", "--json")
    assert planned.returncode == 0, planned.stderr
    residue = json.loads(planned.stdout)["residue"]
    for place in residue:
        assert set(place) == set(KEYS), place
        assert place["line"] is None if place["field"] else place["line"], place
        assert (place["path"] is not None) == (place["field"] in (None, "path")), place
        assert (place["root"] is None) == (place["group"] == "configuration"), place
    places = listed(residue)
    assert [place.group for place in places] == sorted((place.group for place in places), key=GROUPS.index), places
    by_group = {group: [(place.root, place.path, place.line, place.literal) for place in places if place.group == group]
                for group in GROUPS}
    assert by_group["text"] == [("ADR-2", ADR_2, 3, A.file), ("ADR-2", ADR_2, 5, A.title)], places
    assert sorted(by_group["history"]) == [("ADR-4", None, None, A.file), ("ADR-4", None, None, "priv")], places
    assert {place.field for place in places if place.group == "history"} == {"reason"}, places
    page = A.file.removesuffix(".md")
    assert {place.path for place in places if place.group == "name"} == {ADR_3, SEVERAL}, places
    assert {(root, literal) for root, _, _, literal in by_group["name"]} in (
        {("ADR-3", A.title), *((row, page) for row in rows)} for rows in (("SEV-1",), ("SEV-2",), ("SEV-1", "SEV-2"))), \
        places
    fields = {place.field: place.literal for place in places if place.group == "configuration"}
    assert fields.pop("registries.adr.title") == A.title and fields.pop(f"registries.{SLUG}") == A.title, places
    assert fields.pop("views.public.repository") == page, places
    assert {field.split(".")[1]: literal for field, literal in fields.items()} == {
        "several": page, "moved": A.title}, places


TEXT = re.compile(r"rewrite (?P<path>\S+):(?P<line>[0-9]+), then run: ")
HISTORY = re.compile(r"write history = false under \[views\.(?P<view>\S+)\] in (?P<file>.+), then run: ")
EXCLUDE = re.compile(r'add "(?P<named>[^"]+)" to exclude under \[views\.(?P<view>\S+)\] in (?P<file>.+), then run: ')
CONFIGURED = re.compile(r"rewrite (?P<key>registries\.adr) in \.tessera/registries\.toml and land it on the default "
                        r"branch, then run: ")
MOVE = re.compile(r"move the files of (?P<key>\S+) to another folder and land the move on the default branch, then run: ")
VIEW = re.compile(r"rewrite \[views\.(?P<view>\S+)\] in (?P<file>.+), then run: ")
RENAME = re.compile(r"rename \[views\.(?P<view>\S+)\] in (?P<file>.+), then plan the view by its new name$")


class Reader:
    """Who follows each `next:` of the refusals of one export, `view` its view's name, `typed` its options."""

    def __init__(self, box: Sandbox, clone: Path, view: str, *typed: str):
        self.box, self.clone, self.view, self.typed = box, clone, view, typed

    def edit(self, path: str, change) -> None:
        file = self.clone / path.strip("'\"")
        text = file.read_text("utf-8")
        assert change(text) != text, path
        self.box.write(file, change(text))

    def follow(self, line: str) -> tuple[str, str]:
        """The edit the words of `next:` ask for, made; which it was, and the command after it."""
        if hit := TEXT.match(line):
            at = int(hit["line"]) - 1
            self.edit(hit["path"], lambda text: "".join(
                "Another line.\n" if index == at else one for index, one in enumerate(text.splitlines(True))))
            kind = "text"
        elif hit := HISTORY.match(line):
            self.edit(hit["file"], lambda text: text.replace("history = true", "history = false"))
            kind = "history"
        elif hit := EXCLUDE.match(line):
            self.edit(hit["file"], lambda text: text.replace("exclude = [", f"exclude = [{json.dumps(hit['named'])}, "))
            kind = f"exclude {hit['named']}"
        elif hit := CONFIGURED.match(line):
            self.edit(CONFIG, lambda text: text.replace(TITLED, "Decisions"))
            landed(self.box, self.clone, "the title")
            kind = "title"
        elif hit := MOVE.match(line):
            self.box.tessr(self.clone, "registry", "move", hit["key"], "--path", "docs/elsewhere")
            landed(self.box, self.clone, "the move")
            kind = f"move {hit['key']}"
        elif hit := RENAME.match(line):
            self.edit(hit["file"], lambda text: text.replace(f"[views.{self.view}]", "[views.public]"))
            assert hit["view"] == self.view, line
            self.view, kind = "public", "rename"
        else:
            hit = VIEW.match(line)
            assert hit and hit["view"] == self.view, f"no edit is asked for in the words of: {line}"
            self.edit(hit["file"], lambda text: text.replace(REPOSITORY, "https://example.invalid/acme/app"))
            kind = "view"
        return kind, line[hit.end():]

    def plan(self, command: str) -> list:
        """The places the plan `command` lists, run in a shell as printed."""
        ours = shell_path(str(self.box.root / "home/bin"))
        ran = self.box.run(self.clone, ["sh", "-c", f'PATH="{ours}:$PATH"; {command} --json'], check=False)
        assert ran.returncode == 0, (command, ran.stderr)
        return listed(json.loads(ran.stdout)["residue"])


SPACED = "the public views.toml"


@pytest.mark.parametrize(("policy_file", "tree"), [("views.toml", None), (SPACED, None), ("views.toml", "HEAD")],
                         ids=["default", "a policy file whose name holds a space", "from a branch"])
def test_each_next_followed_word_by_word_ends_on_a_written_file(written, policy_file, tree):
    # refs: AC-645, ADR-30.2.5, AC-39
    box, clone = written
    (clone / "views.toml").unlink()
    box.write(clone / policy_file, policy(SLUG, REPOSITORY))
    if tree:
        box.git(clone, "checkout", "-q", "-b", "side")
    box.commit_all(clone, "the policy", "--no-verify")
    typed = [*([f"--policy={policy_file}"] if policy_file == SPACED else []), *(["--tree", tree] if tree else [])]
    reader = Reader(box, clone, SLUG, *typed)
    if not tree:
        landed_all = lambda message: landed(box, clone, message)
        box.git(clone, "push", "-q", "origin", "main")
    else:
        landed_all = lambda message: box.commit_all(clone, message, "--no-verify")
    done: list[str] = []
    for _ in range(12):
        run = exported(box, clone, *typed, view=reader.view)
        if run.returncode == 0:
            break
        assert "error[E-KB-RESIDUE]" in run.stderr, (done, run.stderr)
        [line] = printed_nexts(run.stderr)
        assert not grammar_defects(line, None), line
        first = listed(json.loads(exported(box, clone, *typed, "--plan", "--json", view=reader.view).stdout)["residue"])[0]
        kind, command = reader.follow(line)
        if kind == "rename":
            assert command == "", line
            command = f"tessr kb export {reader.view} --plan" + ("" if policy_file != SPACED else f' --policy "{SPACED}"')
        else:
            assert command.startswith(f"tessr kb export {reader.view}") and command.endswith("--plan"), line
            assert (f'--policy "{SPACED}"' in command) == (policy_file == SPACED), line
            assert ("--tree worktree" in command) == (kind == "text"), line
            assert (f"--tree {tree}" in command) == (tree is not None and first.group in ("history", "name")), line
        assert first not in reader.plan(command), (line, first)
        done.append(kind)
        if box.git(clone, "status", "--porcelain"):
            landed_all(kind)
    assert run.returncode == 0 and (clone / "public.kb.zip").exists(), (done, run.stderr)
    assert done[:5] in ([*["text"] * 2, "history", *named] for named in (
        ["exclude ADR-3", "exclude several"], ["exclude several", "exclude ADR-3"])), done
    assert sorted(done[5:]) == [f"exclude {SLUG}", "move moved", "rename", "title", "view"], done

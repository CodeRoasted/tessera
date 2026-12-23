"""What an `E-KB-RESIDUE` says and leads to (ADR-30.2.5): its places in four groups by what to do about them, and a
`next:` that a reader can follow, word by word and command by command, until the export writes its file.

One repository holds a place of each group: two lines of an Entry; a retirement's reason, served under `history = true`;
the path of a shown Entry's file; and a shown Registry's title. Every command runs in the clone, as a person runs it."""

from __future__ import annotations

import json
import re
import shutil
import tomllib
from pathlib import Path

import pytest

from support.kbrepos import CONFIG, TESSR, Sandbox
from support.paste import grammar_defects, printed_nexts
from support.planned import KEYS, KINDS, listed
from support.withheld import A, declared

TITLED = "The Acquire Initech decisions"
ADR_2, ADR_3 = f"docs/adr/ADR-{2:03}-two.md", f"docs/adr/ADR-{3:03}-on-acquire-initech.md"
FILES = {
    f"docs/adr/ADR-{1:03}-one.md": "# ADR-1 — One\n",
    ADR_2: f"# ADR-2 — Two\n\nSee {A.file} there.\n\nWe {A.title} soon.\n",
    ADR_3: "# ADR-3 — On acquire initech\n",
    f"docs/adr/ADR-{4:03}-four.md": "# ADR-4 — Four\n",
    A.path: f"# {A.address} — {A.title}\n\nPrivate.\n",
}
GROUPS = ("rewrite the line", "history = false", "rename it", "leave the Registry out")
"""Words of each group's way out, in the groups' order (ADR-30.2.5's table)."""


def policy(name: str) -> str:
    return (f'schema = 1\n\n[views.{name}]\ninclude = ["adr"]\nexclude = ["priv"]\ndangling = "redact"\nhistory = true\n')


@pytest.fixture(scope="module")
def holding(tmp_path_factory: pytest.TempPathFactory):
    """A repository with a place of each group, its default branch pushed; a test works in a copy of its clone."""
    root = tmp_path_factory.mktemp("places")
    box = Sandbox(root / "sandbox")
    try:
        clone = declared(box, [])
        config = (clone / CONFIG).read_text("utf-8")
        box.write(clone / CONFIG, config.replace('"{PREFIX}-{n:03}.md"', '"{PREFIX}-{n:03}-{title}.md"'))
        for path, text in FILES.items():
            box.write(clone / path, text)
        box.commit_all(clone, "entries", "--no-verify")
        box.push(clone)
        box.tessr(clone, "adopt", "docs/adr", "docs/priv")
        box.tessr(clone, "retire", "--now", "ADR-4", "--force", "--reason", f"moved to {A.path}")
        config = (clone / CONFIG).read_text("utf-8")
        title = tomllib.loads(config)["registries"]["adr"]["title"]
        box.write(clone / CONFIG, config.replace(f'title = "{title}"', f'title = "{TITLED}"', 1))
        landed(box, clone, "the registry's title")
        yield box, clone
    finally:
        box.stop()
        shutil.rmtree(root, ignore_errors=True)


def landed(box: Sandbox, clone: Path, message: str) -> None:
    box.commit_all(clone, message, "--no-verify")
    box.push(clone)


def exported(box: Sandbox, clone: Path, *argv: str):
    return box.tessr(clone, "kb", "export", "public", *argv, check=False)


@pytest.fixture
def written(holding):
    """The repository with `views.toml` in its clone, put back as it was after the test."""
    box, clone = holding
    start = box.git(clone, "rev-parse", "HEAD")
    box.write(clone / "views.toml", policy("public"))
    yield box, clone
    box.git(clone, "reset", "-q", "--hard", start)
    box.git(clone, "clean", "-q", "-fd")
    box.git(clone, "push", "-q", "--force", "origin", "main")


def test_the_places_stand_in_four_groups_each_under_its_way_out(written):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    box, clone = written
    refused = exported(box, clone)
    assert refused.returncode == 1 and "error[E-KB-RESIDUE]" in refused.stderr, refused.stderr
    planned = exported(box, clone, "--plan")
    assert planned.returncode == 0, planned.stderr
    for printed in (refused.stderr.split("found", 1)[1], planned.stdout):
        body = "\n".join(line for line in printed.splitlines() if "next: " not in line)
        ways = [body.find(way) for way in GROUPS]
        assert -1 not in ways and ways == sorted(ways), (ways, printed)
        under = [body[start:end] for start, end in zip(ways, [*ways[1:], len(body)])]
        assert f"{ADR_2}:3" in under[0] and f"{ADR_2}:5" in under[0] and 'dangling = "remove"' in under[0], printed
        assert "ADR-4" in under[1] and "reason" in under[1], printed
        assert "ADR-3" in under[2], printed
        assert "registries.adr" in under[3], printed


def test_the_plan_s_json_gives_each_place_its_group_its_root_and_the_thing_as_the_repository_writes_it(written):
    # refs: AC-draft-dce5e6-1, ADR-30.2.5
    box, clone = written
    planned = exported(box, clone, "--plan", "--json")
    assert planned.returncode == 0, planned.stderr
    residue = json.loads(planned.stdout)["residue"]
    for place in residue:
        assert set(place) == set(KEYS), place
        assert (place["line"], place["path"]) == (None, None) if place["field"] else place["line"] and place["path"], place
        assert (place["root"] is None) == (place["group"] == "configuration"), place
    places = listed(residue)
    assert [place.root for place in places if place.line is not None] == ["ADR-2", "ADR-2"], places
    assert [(place.path, place.line) for place in places[:2]] == [(ADR_2, 3), (ADR_2, 5)], places
    assert [place.root for place in places[2:4]] == ["ADR-4", "ADR-3"] and places[2].field == "reason", places
    assert places[4].field.startswith("registries.adr"), places
    assert all(place.literal in (A.title, A.file, A.path, A.file.removesuffix(".md")) for place in places), places
    assert [place.group for place in places] == ["line", *KINDS], places


ONCE = re.compile(r"rewrite (?P<path>\S+):(?P<line>[0-9]+), then run: ")
HISTORY = re.compile(r"write history = false under \[views\.public\] in (?P<file>.+), then run: ")
EXCLUDE = re.compile(r'add "(?P<named>[^"]+)" to exclude under \[views\.public\] in (?P<file>.+), then run: ')
CONFIGURED = re.compile(r"rewrite registries\.(?P<key>\w+)\S* in \.tessera/registries\.toml and land it on the default "
                        r"branch, then run: ")


def followed(box: Sandbox, clone: Path, line: str) -> tuple[str, str]:
    """The edit the words of `next:` ask for, made; which of the four it was, and the command after it."""

    def edit(path: Path, change) -> None:
        text = path.read_text("utf-8")
        assert change(text) != text, (path, line)
        box.write(path, change(text))

    if hit := ONCE.match(line):
        at = int(hit["line"]) - 1
        edit(clone / hit["path"], lambda text: "".join(
            "Another line.\n" if index == at else one for index, one in enumerate(text.splitlines(True))))
        kind = "line"
    elif hit := HISTORY.match(line):
        edit(clone / hit["file"].strip("'\""), lambda text: text.replace("history = true", "history = false"))
        kind = "history"
    elif hit := EXCLUDE.match(line):
        edit(clone / hit["file"].strip("'\""),
             lambda text: text.replace("exclude = [", f"exclude = [{json.dumps(hit['named'])}, "))
        kind = "name"
    else:
        hit = CONFIGURED.match(line)
        assert hit, f"no edit is asked for in the words of: {line}"
        edit(clone / CONFIG, lambda text: text.replace(TITLED, "Decisions"))
        landed(box, clone, "the title")
        kind = "configuration"
    return kind, line[hit.end():]


@pytest.mark.parametrize("policy_file", ["views.toml", "the public views.toml", "-rf.toml"])
def test_each_next_followed_word_by_word_ends_on_a_written_file(written, policy_file):
    # refs: AC-draft-dce5e6-1, AC-draft-dce5e6-3, ADR-30.2.5, AC-39
    box, clone = written
    (clone / "views.toml").rename(clone / policy_file)
    box.write(box.root / "home/bin/tessr", f'#!/bin/sh\nexec "{TESSR[0]}" -m tessr "$@"\n')
    (box.root / "home/bin/tessr").chmod(0o755)
    named = () if policy_file == "views.toml" else (f"--policy={policy_file}",)
    done = []
    for _ in range(8):
        run = exported(box, clone, *named)
        if run.returncode == 0:
            break
        assert "error[E-KB-RESIDUE]" in run.stderr, (done, run.stderr)
        [line] = printed_nexts(run.stderr)
        assert not grammar_defects(line, None), line
        first = listed(json.loads(exported(box, clone, *named, "--plan", "--json").stdout)["residue"])[0]
        kind, command = followed(box, clone, line)
        assert command.startswith("tessr kb export public") and command.endswith("--plan"), line
        assert ("--policy ./-rf.toml" in command) == (policy_file == "-rf.toml"), line
        assert ("--tree worktree" in command) == (kind == "line"), line
        again = box.run(clone, ["bash", "-c", f'PATH="{box.root}/home/bin:$PATH"; {command} --json'], check=False)
        assert again.returncode == 0, (line, again.stderr)
        assert first not in listed(json.loads(again.stdout)["residue"]), (line, first)
        done.append(kind)
        if box.git(clone, "status", "--porcelain"):
            landed(box, clone, kind)
    assert run.returncode == 0 and (clone / "public.kb.zip").exists(), (done, run.stderr)
    assert done == ["line", "line", "history", "name", "configuration"]

"""`tessr registry move` and the citation patterns (UG-16.2, *records follow their files* and *No pattern changes what it
matches*; UGD-7.1): `citations.history` patterns under the old path are rewritten as `citations.exclude` ones are; no
pattern, rewritten or not, may match after the move a file it did not match before (`E-MOVE-PATTERN`, and
`E-CHECK-RELOCATE` on a relocation's tree); a pattern that stops matching a moved file at its new path, not under
the old path or naming a file `--template` renames (AC-247), is listed with its value after the move."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.world import configured, local_repo_with, write_lf

REGISTRIES = """\
schema = 14
{citations}
[project]
name = "patterns"

[registries.dec]
prefix = "DEC"
title = "Decisions"
counter_start = 1

[registries.dec.storage]
kind = "directory"
path = "{path}"
exclude = [{exclude}]
"""
ENTRIES = {"docs/dec/DEC-1.md": "# DEC-1 — One\n", "docs/dec/DEC-2.md": "# DEC-2 — Two\n"}
NOTES = {"docs/dec/notes/log.md": "# Log\n\nDEC-1 was decided, then DEC-9 was dropped.\n"}

RECORDS = [
    pytest.param('\n[citations]\nhistory = [\n  "docs/dec/notes/**",  # "docs/dec/notes/**" keeps the meeting notes\n'
                 '  "elsewhere/**",\n]\n',
                 '\n[citations]\nhistory = [\n  "docs/decisions/notes/**",  # "docs/dec/notes/**" keeps the meeting notes\n'
                 '  "elsewhere/**",\n]\n', id="a multi-line list with a comment"),
    pytest.param('citations.history = ["docs/dec/notes/**"]\n', 'citations.history = ["docs/decisions/notes/**"]\n',
                 id="a dotted line"),
    pytest.param("citations = { history = ['docs/dec/notes/**'] }\n",
                 'citations = { history = ["docs/decisions/notes/**"] }\n', id="an inline table"),
]


def repo_with(world, citations: str, files: dict[str, str], exclude: str = '"notes/**"') -> Path:
    return local_repo_with(world, files, REGISTRIES.format(citations=citations, path="docs/dec", exclude=exclude),
                           adopt=("docs/dec",))


@pytest.mark.parametrize(("declared", "expected"), RECORDS)
def test_move_rewrites_record_patterns_and_the_records_stay_records(world, declared, expected):
    repo = repo_with(world, declared, {**ENTRIES, **NOTES})
    moved = world.tessr(repo, "registry", "move", "dec", "--path", "docs/decisions", "--json")
    assert moved.code == 0, f"move --path: exit {moved.code}\n{moved.out}{moved.err}"
    written = (repo / ".tessera/registries.toml").read_text("utf-8")
    wanted = configured(REGISTRIES.format(citations=expected, path="docs/decisions", exclude='"notes/**"'), "")
    assert written == wanted, f"expected registries.toml:\n{wanted}\nwritten:\n{written}"
    world.git(repo, "checkout", "-q", "-b", "relocate")
    world.git(repo, "commit", "-q", "-m", "relocate dec")
    checked = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert checked.code == 0, f"the relocation's commit: exit {checked.code}\n{checked.out}{checked.err}"
    payload = checked.json()
    assert payload["configuration"].get("relocates") == ["dec"], payload["configuration"]
    assert {record["path"] for record in payload["history"]} == {"docs/decisions/notes/log.md"}, payload["history"]


@pytest.mark.parametrize("name", ["exclude", "history"])
def test_a_pattern_that_would_match_more_refuses_the_move_writing_nothing(world, name):
    citations = f'\n[citations]\n{name} = ["docs/dec/**"]\n'
    repo = repo_with(world, citations, {**ENTRIES, "archive/other.md": "# Another document\n"})
    status = world.git(repo, "status", "--porcelain")
    for mode in (("--plan",), ()):
        refused = world.tessr(repo, "registry", "move", "dec", "--path", "archive", *mode, "--json")
        assert refused.code == 1, f"{mode}: expected a refusal\n{refused.out}{refused.err}"
        error = refused.error()
        error = error[0] if isinstance(error, list) else error
        assert (error["code"], error["location"], error["found"]) == (
            "E-MOVE-PATTERN", f".tessera/registries.toml#citations.{name}", "archive/other.md"), error
        assert "archive/**" in error["message"], error
        assert world.git(repo, "status", "--porcelain") == status, f"{mode} wrote"


def test_a_relocation_commit_whose_rewritten_pattern_widens_is_refused_by_check(world):
    repo = repo_with(world, '\n[citations]\nexclude = ["docs/dec/**"]\n', {**ENTRIES, "archive/other.md": "# Other\n"})
    for name in ENTRIES:
        world.git(repo, "mv", name, name.replace("docs/dec/", "archive/"))
    write_lf(repo / ".tessera/registries.toml", configured(REGISTRIES.format(
        citations='\n[citations]\nexclude = ["archive/**"]\n', path="archive", exclude='"notes/**"'), ""))
    world.git(repo, "add", ".tessera")
    world.git(repo, "checkout", "-q", "-b", "relocate")
    world.git(repo, "commit", "-q", "-m", "a relocation by hand")
    checked = world.tessr(repo, "check", "--tree", "HEAD", "--json")
    assert checked.code == 1, f"expected a refusal\n{checked.out}{checked.err}"
    errors = checked.json()["errors"]
    assert [error["code"] for error in errors] == ["E-CHECK-RELOCATE"], errors
    assert "citations.exclude so that archive/** matches archive/other.md" in errors[0]["message"], errors[0]


def test_a_pattern_not_under_the_old_path_that_stops_matching_is_listed_not_rewritten(world):
    citations = '\n[citations]\nexclude = ["docs/*/CHANGELOG.md"]\n'
    repo = repo_with(world, citations, {**ENTRIES, "docs/dec/CHANGELOG.md": "# Changes\n"}, exclude='"CHANGELOG.md"')
    before = (repo / ".tessera/registries.toml").read_text("utf-8")
    plan = world.tessr(repo, "registry", "move", "dec", "--path", "dec", "--plan", "--json")
    assert plan.code == 0, f"move --plan: exit {plan.code}\n{plan.out}{plan.err}"
    assert plan.json()["patterns"] == [{"list": "exclude", "pattern": "docs/*/CHANGELOG.md",
                                        "from": "docs/dec/CHANGELOG.md", "to": "dec/CHANGELOG.md"}], plan.out
    text = world.tessr(repo, "registry", "move", "dec", "--path", "dec", "--plan")
    assert "pattern exclude docs/*/CHANGELOG.md no longer matches docs/dec/CHANGELOG.md -> dec/CHANGELOG.md" in \
        text.out.splitlines(), text.out
    applied = world.tessr(repo, "registry", "move", "dec", "--path", "dec", "--json")
    assert applied.code == 0, applied.out
    assert (repo / ".tessera/registries.toml").read_text("utf-8") == before.replace('path = "docs/dec"\n', 'path = "dec"\n'), \
        "the pattern was rewritten"


ADR_REGISTRIES = """\
schema = 14

[citations]
history = ["docs/adr/0003-notes.md"]

[project]
name = "renamed"

[registries.adr]
prefix = "ADR"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{n:04}-{title}.md"
"""
ADR_FILES = {"docs/adr/0003-notes.md": "# ADR-3 — Notes\n", "docs/adr/0004-x.md": "# ADR-4 — X\n",
             "docs/adr/notes.md": "# Notes on the decisions\n"}


@pytest.mark.parametrize(("arguments", "pattern", "target"), [
    pytest.param(("--path", "docs/decisions"), "docs/decisions/0003-notes.md", "docs/decisions/ADR-003-notes.md",
                 id="--path with --template"),
    pytest.param((), "docs/adr/0003-notes.md", "docs/adr/ADR-003-notes.md", id="--template alone"),
])
def test_ac247_a_pattern_a_renamed_file_leaves_is_listed_with_its_value_after_the_move(world, arguments, pattern,
                                                                                       target):
    repo = local_repo_with(world, ADR_FILES, ADR_REGISTRIES, name="renamed", adopt=("docs/adr",))
    move = ("registry", "move", "adr", *arguments, "--template", "ADR-{n:03}-{title}.md")
    plan = world.tessr(repo, *move, "--plan", "--json")
    assert plan.code == 0, f"move --plan: exit {plan.code}\n{plan.out}{plan.err}"
    assert plan.json()["patterns"] == [{"list": "history", "pattern": pattern, "from": "docs/adr/0003-notes.md",
                                        "to": target}], f"the pattern the renamed file leaves is not listed:\n{plan.out}"
    text = world.tessr(repo, *move, "--plan")
    line = f"pattern history {pattern} no longer matches docs/adr/0003-notes.md -> {target}"
    assert line in text.out.splitlines(), f"expected the line {line!r} in:\n{text.out}"
    applied = world.tessr(repo, *move, "--json")
    assert applied.code == 0, f"move --apply: exit {applied.code}\n{applied.out}{applied.err}"
    checked = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert checked.code == 0, f"the move's commit is refused: exit {checked.code}\n{checked.out}{checked.err}"
    assert checked.json()["configuration"].get("relocates") == ["adr"], checked.json()["configuration"]


def ac247_repo(world, citations: str, files: dict[str, str], template: str = "{n:04}-{title}.md") -> Path:
    """AC-247's fixture: the directory registry `adr` at `docs/adr` under `template`, its entries adopted, with
    `citations` as the `[citations]` table."""
    registries = (ADR_REGISTRIES.replace('history = ["docs/adr/0003-notes.md"]\n', citations)
                  .replace('"{n:04}-{title}.md"', f'"{template}"'))
    return local_repo_with(world, files, registries, name="renamed", adopt=("docs/adr",))


def stage_hand_relocation(world, repo: Path, renames: dict[str, str], before: str, after: str) -> None:
    """The commit AC-247 makes by hand, staged: each file of `renames` moved with `git mv`, and the file-name
    template `before` set to `after`, nothing else."""
    for source, target in renames.items():
        (repo / target).parent.mkdir(parents=True, exist_ok=True)
        world.git(repo, "mv", source, target)
    configuration = (repo / ".tessera/registries.toml").read_text("utf-8")
    assert f'"{before}"' in configuration, configuration
    write_lf(repo / ".tessera/registries.toml", configuration.replace(f'"{before}"', f'"{after}"'))
    world.git(repo, "add", ".tessera/registries.toml")


ENTRY_RENAMES = {"docs/adr/0003-notes.md": "docs/adr/ADR-003-notes.md", "docs/adr/0004-x.md": "docs/adr/ADR-004-x.md"}


def test_ac247_an_unchanged_pattern_a_renamed_entry_enters_refuses_the_relocation_and_no_other_arm_runs(world):
    # docs/cites.md cites ADR-9, which no row holds: C4 would refuse it, so a refused relocation that ran C4 shows it.
    files = {**ADR_FILES, "docs/cites.md": "# Cites\n\nSee ADR-9.\n"}
    repo = ac247_repo(world, 'history = ["docs/adr/ADR-*"]\n', files)
    plan = world.tessr(repo, "registry", "move", "adr", "--template", "ADR-{n:03}-{title}.md", "--plan", "--json")
    assert plan.code == 1, f"move --plan: expected a refusal\n{plan.out}{plan.err}"
    refused = plan.error()
    refused = refused if isinstance(refused, list) else [refused]
    assert [error["code"] for error in refused] == ["E-MOVE-PATTERN"], refused
    named = " ".join(f"{error['message']} {error['found']}" for error in refused)
    for path in ENTRY_RENAMES.values():
        assert path in named, f"move --plan's refusal does not name {path}: {refused}"
    stage_hand_relocation(world, repo, ENTRY_RENAMES, "{n:04}-{title}.md", "ADR-{n:03}-{title}.md")
    checked = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert checked.code == 1, f"check --tree staged: expected exit 1\n{checked.out}{checked.err}"
    payload = checked.json()
    errors = payload["errors"]
    assert [(error["code"], error["location"]) for error in errors] == [("E-CHECK-RELOCATE", ".tessera/registries.toml")], \
        f"a refused relocation holds its E-CHECK-RELOCATE and no finding of another arm:\n{checked.out}"
    for named in ("citations.history", *ENTRY_RENAMES.values()):
        assert named in errors[0]["message"], f"E-CHECK-RELOCATE does not name {named}: {errors[0]}"
    assert payload["arms_run"] == ["C1"], f"C2 to C4 ran on a refused relocation: {payload['arms_run']}"


def test_ac247_a_pattern_that_matched_the_old_names_lets_the_relocation_pass(world):
    repo = ac247_repo(world, 'history = ["docs/adr/**"]\n', ADR_FILES)
    stage_hand_relocation(world, repo, ENTRY_RENAMES, "{n:04}-{title}.md", "ADR-{n:03}-{title}.md")
    checked = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert checked.code == 0, f"check --tree staged: expected a relocation that passes\n{checked.out}{checked.err}"
    assert checked.json()["configuration"].get("relocates") == ["adr"], checked.json()["configuration"]
    text = world.tessr(repo, "check", "--tree", "staged", "--verbose")
    stamps = [line for line in text.out.splitlines() if "configuration:" in line]
    assert stamps and stamps[0].endswith("(relocates adr)"), f"the stamp line does not end (relocates adr):\n{text.out}"


def test_ac247_a_file_that_is_no_entry_renamed_by_hand_is_compared_at_its_new_name(world):
    repo = ac247_repo(world, 'history = ["docs/adr/*.txt"]\n', ADR_FILES)
    stage_hand_relocation(world, repo, {**ENTRY_RENAMES, "docs/adr/notes.md": "docs/adr/notes.txt"},
                          "{n:04}-{title}.md", "ADR-{n:03}-{title}.md")
    checked = world.tessr(repo, "check", "--tree", "staged", "--json")
    refusals = [error for error in checked.json()["errors"] if error["code"] == "E-CHECK-RELOCATE"]
    assert refusals == [], f"a hand rename of a file that is no entry refused the relocation:\n{checked.out}"
    assert checked.json()["configuration"].get("relocates") == ["adr"], checked.json()["configuration"]


def test_ac247_every_file_of_a_renamed_entry_directory_is_compared_at_its_old_directory(world):
    files = {"docs/adr/0003-notes/README.md": "# ADR-3 — Notes\n", "docs/adr/0003-notes/fig.png": "not a picture\n",
             "docs/adr/0004-x/README.md": "# ADR-4 — X\n", "docs/adr/0004-x/fig.png": "not a picture\n"}
    repo = ac247_repo(world, 'exclude = ["docs/adr/ADR-*/**"]\n', files, template="{n:04}-{title}/README.md")
    renames = {"docs/adr/0003-notes": "docs/adr/ADR-003-notes", "docs/adr/0004-x": "docs/adr/ADR-004-x"}
    stage_hand_relocation(world, repo, renames, "{n:04}-{title}/README.md", "ADR-{n:03}-{title}/README.md")
    checked = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert checked.code == 1, f"check --tree staged: expected exit 1\n{checked.out}{checked.err}"
    errors = checked.json()["errors"]
    assert [error["code"] for error in errors] == ["E-CHECK-RELOCATE"], \
        f"a refused relocation holds its E-CHECK-RELOCATE and no finding of another arm:\n{checked.out}"
    for directory in renames.values():
        for name in ("README.md", "fig.png"):
            assert f"{directory}/{name}" in errors[0]["message"], \
                f"E-CHECK-RELOCATE does not name {directory}/{name}: {errors[0]}"

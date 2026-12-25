"""A printed line that lands a commit in words, `land that commit on main (merge or pull request)`, then names a command:
the landing is made on the remote, so the command starts with `git fetch origin && ` (ADR-26.2.24.2).

The source is searched for every such line (`support.landingwords`), then the lines that name a command which reads the
default branch are printed, and run as printed once the landing is made by another clone. In Local mode the landing is
made in the repository itself, and no line fetches."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.check import shim
from support.declaring import CONFIG, Reader, project
from support.landingwords import Landings
from support.world import REPO, write_lf

FETCHES_ITSELF = ("tessr sync", "tessr ledger restore")
"""The two commands that fetch the default branch before they read it, so that no fetch comes before them."""
QUOTED_WITH_NO_FETCH = (re.compile(r"then validate \S+ there: tessr draft stop --plan"),
                        re.compile(r"then write \S+ back and adopt \S+: tessr adopt "))
"""The two lines a criterion quotes with no fetch: AC-482's, and AC-345's for a row."""


def with_no_fetch(after: set[tuple[str, str, str]]) -> list[str]:
    return sorted(f"{where}: {command} ({line!r})" for where, command, line in after
                  if not command.startswith(("git fetch", *FETCHES_ITSELF))
                  and not any(quoted.search(line) for quoted in QUOTED_WITH_NO_FETCH))


def test_every_text_of_the_package_that_names_a_command_after_a_landing_fetches_first():
    # refs: ADR-26.2.24.2, AC-318
    after = Landings(REPO / "src" / "tessr").after
    named = {command for _, command, _ in after}
    assert {"tessr sync", "tessr ledger restore", "git fetch"} <= named, f"the search reads too little: {named}"
    found = with_no_fetch(after)
    assert found == [], "\n".join(found)


AS = ('def lands_as(where, name):\n    if not where.here:\n        return f"land {name} on main (merge or pull request)"\n'
      '    return f"commit {name} and push it"\n')
HOW = '"(merge or pull request)" if remote else "(merge or cherry-pick)"'
PLANTED = {
    "in one string": ('def a(remote, branch):\n    return f"land that commit on {branch} (merge or pull request), and '
                      'run it again: tessr mint adr x"\n', ["tessr mint adr"]),
    "by the parameter of another function": (
        f'def land(remote, branch, then):\n    how = {HOW}\n    return f"land it on {{branch}} {{how}}, and go on: {{then}}"\n'
        'def one(remote):\n    return land(remote, "main", "tessr setup converge")\n'
        'def two(remote):\n    return land(remote, "main", f"git fetch {remote} && tessr setup detect")\n',
        ["tessr setup converge"]),
    "by a name bound before": (f'def a(remote, x):\n    then = "tessr adopt x " + x\n    where = {HOW}\n'
                               '    return f"land it on main {where}; then adopt again: {then}"\n', ["tessr adopt x"]),
    "after a helper that lands": (f'def lands(remote):\n    return "land it on main " + ({HOW})\n'
                                  'def a(remote):\n    return f"{lands(remote)}, then adopt it: tessr adopt x"\n',
                                  ["tessr adopt x"]),
    "by a flag given wrong": (
        f'def land(remote, then, fetches=False):\n    line = f"land it on main {{{HOW}}}"\n'
        '    return f"{line}, and go on: {then if fetches else after(remote, then)}" if then else line\n'
        'def after(remote, then):\n    return f"git fetch {remote} && {then}" if remote else then\n'
        'def one(remote):\n    return land(remote, "tessr sync", fetches=True)\n'
        'def two(remote):\n    return land(remote, "tessr adopt x", fetches=True)\n'
        'def three(remote):\n    return land(remote, "tessr mint adr")\n', ["tessr adopt x"]),
    "in the side of a choice where it lands": (
        AS + 'def a(where):\n    return "" if where.here else f"{lands_as(where, 1)}, and go on: tessr adopt x"\n',
        ["tessr adopt x"]),
    "under a choice on another value": (
        AS + 'def a(where, there):\n    return f"{lands_as(where, 1)}, and go on: tessr adopt x" if there.here else ""\n',
        ["tessr adopt x"]),
    "in a clause of its own": (f'def a(remote):\n    how = {HOW}\n    return " && ".join(("git add a", f"git commit; '
                               'then land it on main {how}, and go: tessr init"))\n', ["tessr init"]),
}
"""Packages that hold the defect, and the commands the search names in each."""


@pytest.mark.parametrize("case", PLANTED)
def test_the_search_names_a_planted_line_that_does_not_fetch(tmp_path, case):
    # refs: ADR-26.2.24.2
    text, commands = PLANTED[case]
    (tmp_path / "planted").mkdir()
    write_lf(tmp_path / "planted/lines.py", text)
    found = with_no_fetch(Landings(tmp_path / "planted").after)
    assert [line.split(": ", 1)[1].split(" (", 1)[0] for line in found] == commands, found


@pytest.mark.parametrize("text", [
    f'def a(remote, x):\n    fetch = f"git fetch {{remote}} && " if remote else ""\n    how = {HOW}\n'
    '    return f"land it on main {how}, and adopt again: {fetch}tessr adopt {x}"\n',
    'def a(remote):\n    if not remote:\n        return "land it on main (merge or cherry-pick), and go on: tessr init"\n'
    '    return f"land it on main (merge or pull request), and go on: git fetch {remote} && tessr init"\n',
    f'def a(remote):\n    return f"git commit; land it on main {{{HOW}}}"\n',
    'def a():\n    return "land it on main (merge or pull request), then record it: tessr sync"\n',
    AS + 'def a(where):\n    return f"{lands_as(where, 1)}, and go on: tessr adopt x" if where.here else ""\n',
], ids=["a-fetch-bound-before", "one-return-for-each-mode", "no-command", "a-command-that-fetches",
        "a-choice-that-lands-nothing"])
def test_the_search_passes_a_line_that_fetches_or_names_no_command(tmp_path, text):
    # refs: ADR-26.2.24.2
    (tmp_path / "planted").mkdir()
    write_lf(tmp_path / "planted/lines.py", text)
    assert with_no_fetch(Landings(tmp_path / "planted").after) == []


MODES = pytest.mark.parametrize("remote", [True, False], ids=["remote", "local"])
LEXICON = "docs/lexicon.md"
ROWED = "| Name | Aliases | Meaning |\n|---|---|---|\n| Keel | | The lowest part of a ship. |\n"
SPECS = ('\n[registries.specs]\nprefix = "SPEC"\ntitle = "Specifications"\ncounter_start = 1\n\n'
         '[registries.specs.storage]\nkind = "directory"\npath = "docs/specs"\n')


def on_a_branch(world, tmp_path, remote: bool, files: dict[str, str]) -> tuple[Path, Reader]:
    """The repository of the declaration's tests, `files` landed, on the branch `topic`."""
    repo = project(world, tmp_path, remote, True)
    for path, text in files.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / path, text)
    if files:
        world.git(repo, "add", "-A")
        world.git(repo, "commit", "-q", "--no-verify", "-m", "documents")
        if remote:
            world.git(repo, "push", "-q", "origin", "main")
    world.git(repo, "switch", "-q", "-c", "topic")
    return repo, Reader(world, tmp_path, repo, remote, False)


def last_next(result) -> str:
    lines = [line.strip() for line in (result.out + "\n" + result.err).splitlines() if line.strip()]
    assert lines[-1].startswith("next: "), result.out + result.err
    return lines[-1].removeprefix("next: ")


def after_the_landing(line: str, remote: bool) -> str:
    """The command `line` names after its landing on `main`, with the fetch before it and nowhere in Local mode."""
    how = "merge or pull request" if remote else "merge or cherry-pick"
    assert f" on main ({how}), " in line, line
    command = line.rsplit(": ", 1)[1]
    fetch = "git fetch origin && "
    assert command.startswith(fetch) if remote else "git fetch" not in line, line
    return command.removeprefix(fetch)


@MODES
def test_the_declaration_of_a_names_file_lands_then_binds_its_names(world, tmp_path, remote):
    # refs: AC-318, ADR-26.2.24.2
    repo, reader = on_a_branch(world, tmp_path, remote, {LEXICON: ROWED})
    line = last_next(world.tessr(repo, "setup", "declare", LEXICON, "--global", env=shim(tmp_path)))
    assert after_the_landing(line, remote) == "tessr setup converge" and ", and bind its names: " in line, line
    reader.follow(line)
    named = world.tessr(repo, "brief", "Keel", "--json")
    assert named.code == 0 and named.json()["node"]["address"] == "TERM" + "-1", named.err + "\n".join(reader.told)


@MODES
def test_a_mint_in_a_registry_that_waits_to_land_is_run_again_after_the_landing_and_mints(world, tmp_path, remote):
    # refs: AC-318, ADR-26.2.24.2
    repo, reader = on_a_branch(world, tmp_path, remote, {})
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8") + SPECS)
    refused = world.tessr(repo, "mint", "specs", "One")
    assert refused.code == 1 and "error[E-MINT-REGISTRY]" in refused.err, refused.err
    line = last_next(refused)
    assert after_the_landing(line, remote) == 'tessr setup converge && tessr mint specs "One"', line
    assert ", and run it again: " in line, line
    reader.follow(line)
    assert "SPEC-1\t" in reader.told[-1], "\n".join(reader.told)


@MODES
def test_an_adoption_that_waits_for_the_configuration_is_run_again_after_the_landing(world, tmp_path, remote):
    # refs: AC-318, ADR-26.2.24.2
    """The commit is asked for in words, or by a command: what the line leaves to the reader is done by hand."""
    repo, reader = on_a_branch(world, tmp_path, remote, {"docs/adr/a.md": "# A\n", "docs/adr/notes.md": "# Notes\n"})
    write_lf(repo / CONFIG, (repo / CONFIG).read_text("utf-8") + 'exclude = ["notes.md"]\n')
    refused = world.tessr(repo, "adopt", "docs/adr")
    assert refused.code == 1 and "error[E-ADOPT-CONFIG]" in refused.err, refused.err
    assert after_the_landing(last_next(refused), remote) == "tessr adopt docs/adr --plan", refused.err
    world.git(repo, "commit", "-q", "--no-verify", "-am", "keep the notes out")
    refused = world.tessr(repo, "adopt", "docs/adr")
    assert refused.code == 1 and "error[E-ADOPT-CONFIG]" in refused.err, refused.err
    line = last_next(refused)
    assert after_the_landing(line, remote) == "tessr adopt docs/adr --plan", line
    reader.follow(line)
    assert reader.landings == 1 and "adopted ADR-1\tdocs/adr/a.md" in reader.told[-1], "\n".join(reader.told)


@MODES
def test_a_proposal_written_part_by_part_is_detected_again_after_each_landing(world, tmp_path, remote):
    # refs: AC-318, ADR-26.2.24.2
    entries = {f"docs/adr/ADR-{n}.md": f"# {n}\n\n## 1. Topic {n}\n\nText.\n" for n in (1, 2)}
    repo, reader = on_a_branch(world, tmp_path, remote, {**entries, "docs/adr/README.md": "# Read me\n"})
    world.git(repo, "switch", "-q", "main")
    assert world.tessr(repo, "adopt", *entries).code == 0
    world.git(repo, "switch", "-q", "topic")
    for n in (4, 5, 6):
        write_lf(repo / f"docs/adr/ADR-00{n}-x{n}.md", f"# P{n}\n\n## 1. Topic {n}\n\nText.\n")
    first = world.tessr(repo, "setup", "detect", "adr")
    assert first.code == 0 and "after this part lands" in first.out, first.out + first.err
    said, parts = first.out, 0
    while "after this part lands" in said:
        parts += 1
        line = said.splitlines()[-1].removeprefix("next: ")
        assert after_the_landing(line, remote) == "tessr setup detect adr", line
        commit, landing = line.split("; ", 1)
        assert reader.sh(commit).returncode == 0, "\n".join(reader.told)
        reader.land()
        ran = reader.sh(landing.rsplit(": ", 1)[1])
        assert ran.returncode == 0, "\n".join(reader.told)
        said = ran.stdout
    assert parts == 2, "\n".join(reader.told)
